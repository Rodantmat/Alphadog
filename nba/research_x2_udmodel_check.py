#!/usr/bin/env python3
"""
Independent re-derivation of the Underdog 'p3model' slip result (research only).
Own band selection, pool assembly, slip composition, leg-gone rule and grading. From the engine only the data preparation is
reused (prepare_legs, rank_registry, tie_hash, month_folds, gone_mask); research_x2_pricing is the pricing reference the own
grader is asserted against. The Phase 3 driver is not imported.
Writes only nba_research.x2_udcheck_out (section, k, v jsonb) when WRITE=1.
Run: nba-research-run.yml, script=research_x2_udmodel_check.py, env="WRITE=1"
"""
import io
import json
import math
import multiprocessing as mp
import os
import time
import warnings
import zlib

import numpy as np
import pandas as pd
import psycopg

import research_x2_engine as E
import research_x2_engine_ext as X
import research_x2_pricing as PR
import research_x2_legs_build as LB

warnings.filterwarnings("ignore")
T0 = time.time()
OUT = []
MODEL_RANKS = ["m_blend", "m_app", "m_gbm", "m_mktcal", "e_blend", "e_app", "e_gbm"]
PERIODS = ("2425", "2526", "26A", "26B")


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def emit(section, k, v):
    def clean(x):
        if isinstance(x, dict):
            return {str(a): clean(b) for a, b in x.items()}
        if isinstance(x, (list, tuple)):
            return [clean(a) for a in x]
        if isinstance(x, (np.integer,)):
            return int(x)
        if isinstance(x, (float, np.floating)):
            return None if not np.isfinite(x) else round(float(x), 4)
        if isinstance(x, np.bool_):
            return bool(x)
        return x
    v = clean(v)
    OUT.append((section, str(k), json.dumps(v)))
    print(f"OUT {section} | {k} | {json.dumps(v)}", flush=True)


def copy_sql(conn, sql):
    buf = io.BytesIO()
    with conn.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT WITH (FORMAT csv, HEADER true)") as cp:
        for c in cp:
            buf.write(c)
    buf.seek(0)
    df = pd.read_csv(buf, low_memory=False)
    for c in df.columns:
        if not pd.api.types.is_numeric_dtype(df[c]) and len(df[c].dropna()) and set(df[c].dropna().unique()) <= {"t", "f"}:
            df[c] = df[c].map({"t": True, "f": False})
    return df


# ====================================================================== data
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
conn.execute("SET statement_timeout = '900s'")
raw = copy_sql(conn, "SELECT * FROM nba_research.x2_model_legs WHERE app='underdog'")
log(f"rows {len(raw):,}")
# default 1.0 regular lines of 2024-26 (X2_UD_REGULAR_AUDIT), admitted as real 1.0x legs
day = pd.to_datetime(raw.game_date).dt.strftime("%Y-%m-%d")
alt = ~raw.is_alt.map(lambda v: str(v).lower() in ("false", "f", "0", "0.0"))
adm = ((raw.mult_src == "default") & (raw.line_type == "regular") & ~alt & (day >= "2024-07-01") & (day <= "2026-06-30")).values
raw.loc[adm, "mult"] = 1.0
raw.loc[adm, "mult_src"] = "table_constant"
raw["ud_def"] = adm.astype(np.float32)
df, info = E.prepare_legs(raw, "underdog", E.Opts())
del raw
dates = np.asarray(info.pop("dates"), dtype=str)
log(f"prepared {info}")
R = E.rank_registry(df, extra=MODEL_RANKS)
log(f"ranks {len(R)}")

N, D = len(df), len(dates)
d = df.d.values.astype(np.int64)
tie = E.tie_hash(df)
y = df.y.values.astype(np.int8)
mult = df.mult.values.astype(float)
dec = df.dec.values.astype(float)
prop = df["prop"].astype(str).values
side = df.side.values.astype(str)
lt = df.line_type.astype(str).values
player = df.name_key.astype(str).values
team = [t if isinstance(t, str) else None for t in df.team]
opp = [t if isinstance(t, str) else None for t in df.opp]
game = [str(g) if not pd.isna(g) else ("-".join(sorted((t, p))) if t and p else (t or "p:" + n))
        for g, t, p, n in zip(df.game_id, team, opp, player)]
ud_def = df.ud_def.values > 0
gdate = dates[d]
per = np.where(gdate < "2025-07-01", 0, np.where(gdate < "2026-07-01", 1, np.where(gdate <= "2026-11-08", 2, 3)))
day_per = np.zeros(D, int)
day_per[d] = per
folds = X.month_folds(list(dates), 40)
test = np.zeros(D, bool)
for f in folds:
    test |= (dates >= f["test_from"]) & (dates <= f["test_to"])
log(f"folds {len(folds)} {folds[0]['test_from']}..{folds[-1]['test_to']}; test days {int(test.sum())}")


# ====================================================================== own walk-forward band selection
def positions(gid, score):
    idx = np.flatnonzero(np.isfinite(score))
    order = idx[np.lexsort((tie[idx], -score[idx], d[idx], gid[idx]))]
    if not len(order):
        return order, order
    g, dd = gid[order], d[order]
    start = np.flatnonzero(np.r_[True, (g[1:] != g[:-1]) | (dd[1:] != dd[:-1])])
    return order, np.arange(len(order)) - np.repeat(start, np.diff(np.r_[start, len(order)]))


LEVELS = {"psl": ["prop", "side", "line_type"], "sl": ["side", "line_type"], "l": ["line_type"], "all": []}
GROUPS = {}
for lev, cols in LEVELS.items():
    if cols:
        g = df.groupby(cols, sort=True, dropna=False)
        gid = g.ngroup().values.astype(np.int64)
        lab = df[cols].assign(_g=gid).drop_duplicates("_g").sort_values("_g").drop(columns="_g").reset_index(drop=True)
    else:
        gid, lab = np.zeros(N, np.int64), pd.DataFrame(index=[0])
    for c in ("prop", "side", "line_type"):
        if c not in lab:
            lab[c] = "ALL"
    GROUPS[lev] = (gid, lab)

MAXN = 100
fold_train = [np.flatnonzero(dates < f["test_from"]) for f in folds]
pnl_leg = np.where(y == 1, dec - 1, np.where(y == 0, -1.0, 0.0))
EDGES = np.array([e - 1 for e in E.STORE_EDGES if e <= MAXN])
BI, BJ = np.array([(a, b) for a in EDGES for b in EDGES if b >= a]).T
names = list(R)


def select_one(args):
    lev, name = args
    gid, lab = GROUPS[lev]
    G = len(lab)
    big = np.bincount(gid, minlength=G) >= 40
    order, pos = positions(gid, R[name])
    keep = (pos < MAXN) & big[gid[order]]
    order, pos = order[keep], pos[keep]
    out = []
    if not len(order):
        return out
    key = (gid[order] * D + d[order]) * MAXN + pos
    cnt = np.bincount(key, minlength=G * D * MAXN).reshape(G, D, MAXN)
    pnl = np.bincount(key, weights=pnl_leg[order], minlength=G * D * MAXN).reshape(G, D, MAXN)
    for fi, days in enumerate(fold_train):
        c, p = cnt[:, days].sum(1), pnl[:, days].sum(1)
        cc = np.concatenate([np.zeros((G, 1)), np.cumsum(c, 1)], 1)
        pc = np.concatenate([np.zeros((G, 1)), np.cumsum(p, 1)], 1)
        n = cc[:, BJ + 1] - cc[:, BI]
        pr = pc[:, BJ + 1] - pc[:, BI]
        z = np.where((n >= 40) & (c[:, BI] >= 20) & (pr > 0), pr / np.sqrt(np.maximum(n, 1)), -np.inf)
        b = z.argmax(1)
        for g in range(G):
            if np.isfinite(z[g, b[g]]):
                l = lab.iloc[g]
                out.append((fi, (lev, l["prop"], l["side"], l["line_type"]), dict(
                    level=lev, gid=g, rank=name, i=int(BI[b[g]]) + 1, j=int(BJ[b[g]]) + 1, z=float(z[g, b[g]]),
                    roi=float(pr[g, b[g]] / max(n[g, b[g]], 1)))))
    return out


with mp.get_context("fork").Pool(4) as pool:
    results = pool.map(select_one, [(lev, n) for lev in LEVELS for n in names], chunksize=4)
found = [dict() for _ in folds]
for res in results:
    for fi, key, c in res:
        found[fi].setdefault(key, []).append(c)
del results
log("band totals done")

POSC = {}


def band_mask(c):
    key = (c["level"], c["rank"])
    if key not in POSC:
        order, pos = positions(GROUPS[c["level"]][0], R[c["rank"]])
        a = np.zeros(N, np.int32)
        a[order] = pos + 1
        POSC[key] = a
    pos = POSC[key]
    return (GROUPS[c["level"]][0] == c["gid"]) & (pos >= c["i"]) & (pos <= c["j"]), pos


specs = []
for fi, f in enumerate(folds):
    tm = d < 0
    tm = dates[d] < f["test_from"]
    rows = []
    for gkey, cands in sorted(found[fi].items()):
        cands = sorted(cands, key=lambda c: (-c["z"], c["rank"]))[:12]
        kept, masks = [], []
        for c in cands:
            m = band_mask(c)[0] & tm
            ok = True
            for x in masks:
                u = np.count_nonzero(m | x)
                if u and np.count_nonzero(m & x) / u > 0.6:
                    ok = False
                    break
            if ok:
                kept.append(c)
                masks.append(m)
                if len(kept) == 2:
                    break
        for r, c in enumerate(kept, 1):
            rows.append(dict(c, fold=fi, slot="|".join(gkey) + f"|#{r}"))
    rows.sort(key=lambda c: (-c["z"], c["slot"]))
    specs += rows[:60]
log(f"base bands {len(specs)} over {len(folds)} folds")

first = {}
for s in sorted(specs, key=lambda s: s["fold"]):
    first.setdefault(s["slot"], s)
SLOTS = [s["slot"] for s in sorted(first.values(), key=lambda s: (folds[s["fold"]]["test_from"], -s["roi"], s["slot"]))][:15]
emit("decode", "slots", SLOTS)

member_scores, member_rank = [], []
for slot in SLOTS:
    score = np.full(N, np.nan)
    ranks = []
    for s in [s for s in specs if s["slot"] == slot]:
        f = folds[s["fold"]]
        m, pos = band_mask(s)
        idx = np.flatnonzero(m & (dates[d] >= f["test_from"]) & (dates[d] <= f["test_to"]))
        score[idx] = -pos[idx] + 1e-3 * np.clip(s["roi"], -1, 5)
        ranks.append(s["rank"])
    member_scores.append(score)
    member_rank.append(ranks)
    u = pd.Series(ranks).value_counts()
    emit("decode", "slot " + slot, dict(folds=len(ranks), legs=int(np.isfinite(score).sum()), ranks=u.head(6).to_dict()))
S = np.vstack([np.where(np.isfinite(s), s, -np.inf) for s in member_scores])
best_member = S.argmax(0)
mix = S[best_member, np.arange(N)]
mix = np.where(np.isfinite(mix), mix, np.nan)
rank_of_leg = np.full(N, "", object)
for k, slot in enumerate(SLOTS):
    for s in [s for s in specs if s["slot"] == slot]:
        f = folds[s["fold"]]
        rank_of_leg[(best_member == k) & (dates[d] >= f["test_from"]) & (dates[d] <= f["test_to"]) & np.isfinite(mix)] = s["rank"]


# ====================================================================== pools
def day_pools(score):
    idx = np.flatnonzero(np.isfinite(score))
    idx = idx[np.lexsort((tie[idx], -score[idx], d[idx]))]
    if not len(idx):
        return {}
    cut = np.flatnonzero(np.r_[True, d[idx][1:] != d[idx][:-1], True])
    return {int(d[idx[a]]): idx[a:b].tolist() for a, b in zip(cut[:-1], cut[1:])}


def pool_score(name):
    """mix:U / mix:O / mix:all, or rank:<rank>:<side>."""
    live = test[d]
    if name.startswith("mix:"):
        s = name[4:]
        return np.where((s == "all") | (side == s), mix, np.nan)
    _, rank, s = name.split(":")
    return np.where(live & ((s == "all") | (side == s)), R[rank], np.nan)


# ====================================================================== own slip construction
def fill(n, order, used_players, core, used, prior):
    cur = list(core)
    pl = {player[i] for i in cur}
    gm = {game[i] for i in cur}
    tm = {team[i] for i in cur}
    for i in order:
        if len(cur) == n:
            break
        if i in used or i in cur or player[i] in pl or game[i] in gm or team[i] is None or team[i] in tm:
            continue
        cur.append(i)
        pl.add(player[i])
        gm.add(game[i])
        tm.add(team[i])
        if len(cur) == n and prior is not None and any(len(pl & s) > 1 for s in prior):
            cur.pop()
            pl.discard(player[i])
            gm.discard(game[i])
            tm.discard(team[i])
    if len(cur) != n or (prior is not None and any(len(pl & s) > 1 for s in prior)):
        return None
    return cur


def compose(order, n, comp):
    """chunk: consecutive disjoint slips; wheel: the top leg in every slip. One per player, game and team."""
    out = []
    if comp == "chunk":
        used, prior = set(), []
        while True:
            s = fill(n, order, None, (), used, prior)
            if s is None:
                return out
            out.append(s)
            used |= set(s)
            prior.append({player[i] for i in s})
    core = next((i for i in order if team[i] is not None), None)
    if core is None or len(order) < n:
        return out
    used = set()
    rest = [i for i in order if i != core]
    while True:
        s = fill(n, rest, None, (core,), used, None)
        if s is None:
            return out
        out.append(s)
        used |= set(s) - {core}


def build(pools, K, n, structure, comp):
    """-> list of (day, legs). 3-pick Standard: rebound Unders only (app rule used by the driver)."""
    items = []
    reb = structure == "standard" and n == 3
    for day_, order in pools.items():
        o = [i for i in order if prop[i] == "rebounds" and side[i] == "U"] if reb else order
        for s in compose(o[:K], n, comp):
            items.append((day_, s))
    return items


def substitute(items, pools, gone, structure):
    """driver's 'sub' rule: a gone leg is replaced by the next ranked unused leg of the day's whole pool; else shrink."""
    out = []
    byday = {}
    for day_, s in items:
        byday.setdefault(day_, []).append(s)
    for day_, slips in byday.items():
        used = {i for s in slips for i in s}
        for si, s in enumerate(slips):
            if not any(gone[i] for i in s):
                out.append((day_, list(s)))
                continue
            cur = [i for i in s if not gone[i]]
            prior = [{player[i] for i in o} for k, o in enumerate(slips) if k != si]
            for _ in range(len(s) - len(cur)):
                for i in pools[day_]:
                    if (i in used or gone[i] or team[i] is None or player[i] in {player[j] for j in cur}
                            or game[i] in {game[j] for j in cur} or team[i] in {team[j] for j in cur}):
                        continue
                    cand = cur + [i]
                    if len(cand) == len(s) and any(len({player[j] for j in cand} & p) > 1 for p in prior):
                        continue
                    cur = cand
                    used.add(i)
                    break
            if len(cur) >= 2:
                out.append((day_, cur))
    return out


# ====================================================================== own grading
STD_TODAY = {2: 3.5, 3: 6.5, 4: 12.0, 5: 20.0, 6: 35.0}
FLEX_TODAY = {3: (3.25, 1.09), 4: (7.2, 1.4), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25)}
ERAS = [("0000", {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 35.0}, {3: (3.0, 1.0), 4: (6.0, 1.5), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25)}),
        ("2026-02-20", {2: 3.5, 3: 6.5, 4: 10.0, 5: 20.0, 6: 35.0}, {3: (3.25, 1.09), 4: (6.0, 1.5), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25)}),
        ("2026-07-30", STD_TODAY, FLEX_TODAY)]
day_era = np.array([0 if x < "2026-02-20" else 1 if x < "2026-07-30" else 2 for x in dates])


def table(tabs, structure):
    """tabs: per era (std, flex). -> array era x r x misses."""
    T = np.zeros((len(tabs), 7, 7))
    for e, (std, flex) in enumerate(tabs):
        for r in range(2, 7):
            if structure == "flex" and r >= 3:
                for m, v in enumerate(flex[r]):
                    T[e, r, m] = v
            else:
                T[e, r, 0] = std[r]
    return T


TAB = {(era, st): table([(a, b) for _, a, b in ERAS] if era else [(STD_TODAY, FLEX_TODAY)] * 3, st)
       for era in (False, True) for st in ("standard", "flex")}
mult_hc = np.where(ud_def, mult * 0.983, mult)


def grade(items, structure, era=False, haircut=False, yy=None):
    """payout multiple per slip. yy: 1-D or (K x N) outcomes."""
    yy = y if yy is None else yy
    two = yy.ndim == 2
    Y = yy if two else yy[None, :]
    out = np.zeros((len(Y), len(items)))
    m_ = mult_hc if haircut else mult
    days = np.array([it[0] for it in items], np.int64)
    sizes = np.array([len(it[1]) for it in items])
    T = TAB[(era, structure)]
    for n in np.unique(sizes):
        ix = np.flatnonzero(sizes == n)
        L = np.array([items[k][1] for k in ix], np.int64)
        res = Y[:, L]                                   # K x S x n
        hit, miss, void = res == 1, res == 0, res == -1
        r = n - void.sum(2)
        misses = miss.sum(2)
        prodm = np.where(hit, m_[L][None], 1.0).prod(2)
        base = T[day_era[days[ix]][None, :], r, misses]
        v = np.minimum(5000.0, np.floor(base * prodm * 100 + 1e-6) / 100)
        out[:, ix] = np.where(r < 2, 1.0, v)
    return out if two else out[0]


def check_pricing(items, structure):
    bad = 0
    mine = grade(items, structure)
    for k, (day_, s) in enumerate(items):
        legs = [dict(mult=float(mult[i]), side="less" if side[i] == "U" else "more", team=team[i], game_id=game[i],
                     line_type="standard") for i in s]
        v = PR.slip_payout("underdog", structure, legs, [{1: "hit", 0: "miss", -1: "void"}[int(y[i])] for i in s])
        bad += abs(v - mine[k]) > 1e-9
    return int(bad)


# ====================================================================== metrics
def per_roi(items, pay):
    pp = day_per[np.array([it[0] for it in items], np.int64)] if items else np.zeros(0, int)
    pr = pay - 1
    out = {"all": pr.mean() if len(pr) else np.nan, "n": len(pr)}
    for k, name in enumerate(PERIODS):
        m = pp == k
        out[name] = pr[m].mean() if m.any() else np.nan
        out["n" + name] = int(m.sum())
    m = pp >= 2
    out["2627"] = pr[m].mean() if m.any() else np.nan
    return out


def daily_arrays(items, pay):
    days = np.array([it[0] for it in items], np.int64)
    return np.bincount(days, weights=pay - 1, minlength=D), np.bincount(days, minlength=D).astype(float)


def boot(p, s, mask, B=4000, block=7, seed=7):
    idx = np.flatnonzero(mask)
    p, s = p[idx], s[idx]
    n = len(idx)
    if not s.sum():
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    nb = int(math.ceil(n / block))
    starts = rng.integers(0, n, (B, nb))
    ix = (starts[:, :, None] + np.arange(block)).reshape(B, -1)[:, :n] % n
    num, den = p[ix].sum(1), s[ix].sum(1)
    r = num[den > 0] / den[den > 0]
    return (float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975)))


def risk(items, pay, mask):
    p, s = daily_arrays(items, pay)
    idx = np.flatnonzero(mask & (s > 0))
    if not len(idx):
        return {}
    pd_, sd_ = p[idx], s[idx]
    eq = np.cumsum(pd_)
    peak = np.maximum.accumulate(np.r_[0.0, eq])[1:]
    dt = dates[idx].astype("datetime64[D]")
    streak = best = 0
    for v in pd_:
        streak = streak + 1 if v < 0 else 0
        best = max(best, streak)
    top, last, drought = 0.0, dt[0], 0
    for t, e in zip(dt, eq):
        if e > top + 1e-9:
            top, last = e, t
        else:
            drought = max(drought, int((t - last).astype(int)))
    ser = pd.Series(pd_, index=pd.DatetimeIndex(dt))
    wk = ser.groupby([ser.index.isocalendar().year, ser.index.isocalendar().week]).sum()
    mo = ser.groupby(ser.index.strftime("%Y-%m")).sum()
    st = pd.Series(sd_, index=pd.DatetimeIndex(dt)).groupby(pd.DatetimeIndex(dt).strftime("%Y-%m")).sum()
    return dict(slips=int(sd_.sum()), days=len(idx), per_day=sd_.sum() / len(idx), pnl=pd_.sum(), roi=pd_.sum() / sd_.sum(),
                losing_days=int((pd_ < 0).sum()), losing_share=float((pd_ < 0).mean()), streak=best,
                maxdd=float((peak - eq).max()), drought_days=drought, worst_week=float(wk.min()), worst_month=float(mo.min()),
                worst_month_name=str(mo.idxmin()), months={m: [round(float(mo[m] / st[m]), 3), int(st[m])] for m in mo.index})


# ====================================================================== 2. reproduction
CELLS = {
    "A_std2_chunk_k10": ("mix:U", 10, 2, "standard", "chunk"),
    "B_std3reb_wheel_k16": ("mix:U", 16, 3, "standard", "wheel"),
    "C_std3reb_wheel_k10": ("mix:U", 10, 3, "standard", "wheel"),
    "D_edgeU_std2_chunk_k16": ("rank:p_minus_be:U", 16, 2, "standard", "chunk"),
}
STORED_KEY = {"A_std2_chunk_k10": ("mix:under~L0", 10, "chunk", 2), "B_std3reb_wheel_k16": ("mix:under~L0", 16, "wheel", 3),
              "C_std3reb_wheel_k10": ("mix:under~L0", 10, "wheel", 3), "D_edgeU_std2_chunk_k16": ("fixed:edge|unders", 16, "chunk", 2)}
legs_blob = conn.execute("SELECT blob FROM nba_research.x2_slips_legs WHERE tag='p3model' AND app='underdog'").fetchone()[0]
SLEGS = json.loads(zlib.decompress(bytes(legs_blob)))
KEY = {(gdate[i], player[i], prop[i], side[i], round(float(df.line.iat[i]), 1)): i for i in range(N)}
gone = X.gone_mask(tie, d, 0.241, 11)


def stored_items(pool_, k, comp, n):
    row = conn.execute("""SELECT s.blob, t.slips, t.roi, t.roi_nopull, t.roi_2425, t.roi_2526, t."roi_26A", t."roi_26B"
        FROM nba_research.x2_slips_strategies t JOIN nba_research.x2_slips_daily y USING (tag, app, strategy_id)
        JOIN nba_research.x2_slips_sets s ON s.tag=y.tag AND s.app=y.app AND s.set_id=y.set_id
        WHERE t.tag='p3model' AND t.app='underdog' AND t.pool=%s AND t.pool_width=%s AND t.composition=%s AND t.structure='standard'
        AND t.n=%s""", (pool_, k, comp, n)).fetchone()
    z = X.unpack(bytes(row[0]))
    out, off, miss = [], 0, 0
    dd = z["day"].astype("datetime64[D]").astype(str)
    dindex = {x: k_ for k_, x in enumerate(dates)}
    for day_, size in zip(dd, z["size"].tolist()):
        legs = []
        for li in z["legs"][off:off + size]:
            g = SLEGS[li]
            i = KEY.get((day_, g[0], g[2], "U" if g[3] == "less" else "O", round(float(g[4]), 1)))
            legs.append(i)
        off += size
        if None in legs:
            miss += 1
            continue
        out.append((dindex[day_], legs))
    return out, miss, dict(slips=row[1], roi=row[2], roi_nopull=row[3], r2425=row[4], r2526=row[5], r26A=row[6], r26B=row[7])


POOLS = {name: day_pools(pool_score(name)) for name in ("mix:U", "rank:p_minus_be:U")}
ITEMS = {}
for name, (pname, K, n, st, comp) in CELLS.items():
    clean = build(POOLS[pname], K, n, st, comp)
    ITEMS[name] = clean
    stored, miss, meta = stored_items(*STORED_KEY[name])
    mine_pulled = substitute(clean, POOLS[pname], gone, st)
    setm = {(it[0], tuple(sorted(it[1]))) for it in mine_pulled}
    sets_ = {(it[0], tuple(sorted(it[1]))) for it in stored}
    emit("repro", name, dict(
        stored=meta, stored_regraded=per_roi(stored, grade(stored, st)), unmatched_stored_slips=miss,
        mine_pulled=per_roi(mine_pulled, grade(mine_pulled, st)), mine_clean=per_roi(clean, grade(clean, st)),
        identical_slips=len(setm & sets_), stored_n=len(sets_), mine_n=len(setm),
        identical_outside_bovada_window=[len({x for x in setm & sets_ if not ("2026-10-20" <= dates[x[0]] <= "2026-11-04")}),
                                         len({x for x in sets_ if not ("2026-10-20" <= dates[x[0]] <= "2026-11-04")})],
        pricing_mismatches=check_pricing(clean, st),
        viol_game=sum(len({game[i] for i in s}) < len(s) for _, s in clean),
        viol_team=sum(len({team[i] for i in s}) < len(s) for _, s in clean)))

# ====================================================================== 3. honest grading
bad = None
try:
    bad = copy_sql(conn, r"""
 select distinct c.capture_date gd,
  regexp_replace(regexp_replace(translate(lower(regexp_replace(it->>'player','\s*\([A-Za-z]{2,4}\)\s*$','')),
    'àáâãäåçćčèéêëēėęìíîïīįñńņòóôõöōőøùúûüūůűýÿšśşžźżđģķļņŗţ','aaaaaaccceeeeeeeiiiiiinnnoooooooouuuuuuuyysssszzzdgklnrt'),
    '\m(jr|sr|ii|iii|iv|v)\M','','g'),'[^a-z]','','g') nk,
  split_part(it->>'market_key','_',2) prop, (it->>'line')::numeric::float8 line
 from nba_market.parlay_props_captures c,
      jsonb_array_elements(case when jsonb_typeof(c.payload)='array' then c.payload else '[]'::jsonb end) it
 where c.capture_date between '2026-10-19' and '2026-11-04' and c.label='window'
   and it->>'bookmaker'='bovada' and it->>'line' is not null
   and ((it->>'market_key' ~ '^player_rebounds(_alternate)?$' and it->>'market' !~* '^(total rebounds($| - )|rebounds milestones)')
     or (it->>'market_key' ~ '^player_assists(_alternate)?$' and it->>'market' !~* '^(total assists($| - )|assists milestones)'))""")
except Exception as e:
    log(f"bad-match query failed: {e}")
flag = np.zeros(N, bool)
if bad is not None:
    bk = set(zip(pd.to_datetime(bad.gd).dt.strftime("%Y-%m-%d"), bad.nk, bad.prop, bad.line.round(1)))
    flag = np.array([(gdate[i], player[i], prop[i], round(float(df.line.iat[i]), 1)) in bk for i in range(N)])
win = (gdate >= "2026-10-20") & (gdate <= "2026-11-04")
flag_broad = win & np.isin(prop, ["rebounds", "assists"])
emit("mislink", "legs", dict(flagged_superset=int(flag.sum()), all_reb_ast_in_window=int(flag_broad.sum()),
                              note="x2_legs already repaired; flag = legs matching a mislinked Bovada item (superset of 239 UD legs)"))

VARIANTS = [("today", False, False), ("today_hc", False, True), ("era", True, False), ("era_hc", True, True)]
for name, (pname, K, n, st, comp) in CELLS.items():
    items = ITEMS[name]
    for vn, era, hc in VARIANTS:
        pay = grade(items, st, era, hc)
        p, s = daily_arrays(items, pay)
        r = per_roi(items, pay)
        r["boot"] = boot(p, s, test)
        for k, pn in enumerate(PERIODS):
            r["boot" + pn] = boot(p, s, test & (day_per == k))
        r["boot2627"] = boot(p, s, test & (day_per >= 2))
        emit("grade", f"{name}|{vn}", r)
        stored_pulled = substitute(items, POOLS[pname], gone, st)
        emit("grade_pulled", f"{name}|{vn}", per_roi(stored_pulled, grade(stored_pulled, st, era, hc)))
    for label, f_ in (("drop_flagged_slips", flag), ("drop_all_reb_ast_window_slips", flag_broad)):
        sel = [it for it in items if not any(f_[i] for i in it[1])]
        r = per_roi(sel, grade(sel, st, True, True))
        r["removed"] = len(items) - len(sel)
        emit("mislink", f"{name}|{label}|era_hc", r)
    # remove the flagged legs from the universe and re-rank; and additionally blank every model score in the window
    for label, rm in (("rebuild_without_flagged_legs", flag), ("rebuild_without_any_window_leg_ranked_by_model",
                      win & np.isin(rank_of_leg, MODEL_RANKS))):
        sc = np.where(rm, np.nan, pool_score(pname))
        it2 = build(day_pools(sc), K, n, st, comp)
        emit("mislink", f"{name}|{label}|era_hc", per_roi(it2, grade(it2, st, True, True)))

# ====================================================================== 4. leg level
def be_leg(ix, era):
    T2 = np.array([3.0, 3.5, 3.5])[day_era[d[ix]]] if era else np.full(len(ix), 3.5)
    m = mult_hc[ix] if era else mult[ix]
    return 1 / (m * np.sqrt(T2))


def leg_stats(ix, era=True, B=4000):
    ix = ix[y[ix] >= 0]
    if not len(ix):
        return dict(n=0)
    ex = (y[ix] == 1).astype(float) - be_leg(ix, era)
    p = np.bincount(d[ix], weights=ex, minlength=D)
    s = np.bincount(d[ix], minlength=D).astype(float)
    have = s > 0
    lo, hi = boot(p, s, test & have, B=B)
    m = mult_hc[ix] if era else mult[ix]
    dm = np.where(day_era[d[ix]] == 0, 3.0, 3.5) if era else 3.5
    return dict(n=len(ix), hit=(y[ix] == 1).mean(), be=be_leg(ix, era).mean(), excess=ex.mean(), lo=lo, hi=hi,
                flat_roi=((y[ix] == 1) * m * np.sqrt(dm) - 1).mean())


top10 = np.array([i for o in POOLS["mix:U"].values() for i in o[:10]])
used = np.array([i for _, s in ITEMS["A_std2_chunk_k10"] for i in s], np.int64)
for label, ix in (("pool_top10", top10), ("used_in_slips_A", used)):
    for k, pn in enumerate(PERIODS):
        emit("leg", f"{label}|{pn}", leg_stats(ix[per[ix] == k]))
    emit("leg", f"{label}|all_era_hc", leg_stats(ix))
    emit("leg", f"{label}|all_today", leg_stats(ix, era=False))
cuts = dict(prop=prop, line_type=lt,
            p_mkt=pd.cut(df.p_mkt, [0, .48, .52, .55, .58, .65, 1]).astype(str).values,
            books=pd.cut(df.n_books.fillna(0), [-1, 0, 1, 2, 4, 99], labels=["0", "1", "2", "3-4", "5+"]).astype(str),
            rank_family=np.where(np.isin(rank_of_leg, MODEL_RANKS), rank_of_leg,
                                 np.array([str(r).split("_")[0] for r in rank_of_leg], object)))
for cname, col in cuts.items():
    col = np.asarray(col)
    vals = pd.Series(col[used]).value_counts()
    for v in vals.index[:14]:
        emit("leg_cut", f"{cname}={v}", leg_stats(used[col[used] == v]))
for name in ("A_std2_chunk_k10", "B_std3reb_wheel_k16"):
    items = ITEMS[name]
    for vn, era in (("today", False), ("era_hc", True)):
        pay = grade(items, "standard", era, era)
        p, s = daily_arrays(items, pay)
        order = np.argsort(-p)
        tot = p.sum()
        r = dict(pnl=tot, roi=tot / s.sum())
        for k in (3, 5):
            rest = order[k:]
            r[f"best{k}days_pnl"] = p[order[:k]].sum()
            r[f"roi_without_best{k}days"] = p[rest].sum() / s[rest].sum()
        pr = np.sort(pay - 1)[::-1]
        k5 = int(round(0.05 * len(pr)))
        r["top5pct_slips_pnl"] = pr[:k5].sum()
        r["pnl_without_top5pct"] = pr[k5:].sum()
        emit("concentration", f"{name}|{vn}", r)
    share = pd.Series([len({it[0]}) for it in items]).sum()
    emit("mix_of_legs", name, dict(model_rank_share=float(np.isin(rank_of_leg[[i for _, s in items for i in s]], MODEL_RANKS).mean()),
                                   line_type=pd.Series(lt[[i for _, s in items for i in s]]).value_counts(normalize=True).to_dict(),
                                   side=pd.Series(side[[i for _, s in items for i in s]]).value_counts().to_dict(),
                                   default_mult_share_2425_26=float(ud_def[[i for _, s in items for i in s]].mean())))

# ====================================================================== 5. neighbourhood
NPOOLS = ["mix:U", "mix:O", "mix:all"] + [f"rank:{r}:{s}" for r in MODEL_RANKS + ["p_minus_be"] for s in ("U", "O", "all")]
STRUCTS = [("standard", 2), ("standard", 3), ("flex", 3), ("flex", 4), ("standard", 5), ("standard", 6), ("flex", 5), ("flex", 6)]


def neigh(pname):
    pools = day_pools(pool_score(pname))
    rows, daily = [], {}
    for K in range(4, 31):
        cache = {}
        for comp in ("chunk", "wheel"):
            for st, n in STRUCTS:
                key = (comp, n, st == "standard" and n == 3)
                if key not in cache:
                    cache[key] = build(pools, K, n, st, comp)
                items = cache[key]
                if not items:
                    continue
                for vn, era in (("today", False), ("era_hc", True)):
                    pay = grade(items, st, era, era)
                    r = per_roi(items, pay)
                    rows.append(dict(pool=pname, K=K, comp=comp, st=st, n=n, v=vn, slips=r["n"],
                                     **{p: r[p] for p in ("all", "2425", "2526", "26A", "26B")},
                                     **{"n" + p: r["n" + p] for p in ("2526", "26A", "26B")}))
                    if era and n <= 4:
                        a, b = daily_arrays(items, pay)
                        daily[(pname, K, comp, st, n)] = (a.astype(np.float32), b.astype(np.float32))
    return rows, daily


with mp.get_context("fork").Pool(4) as pool:
    res = pool.map(neigh, NPOOLS, chunksize=1)
cells = pd.DataFrame([r for rows, _ in res for r in rows])
daily = {k: v for _, dd in res for k, v in dd.items()}
log(f"neighbourhood cells {len(cells):,}")
cells = cells[(cells.n2526 >= 30) & (cells.n26A >= 10) & (cells.n26B >= 10)].copy()
cells["pos3"] = (cells["2526"] > 0) & (cells["26A"] > 0) & (cells["26B"] > 0)
cells["pos4"] = cells.pos3 & (cells["2425"] > 0)
cells["bar"] = (cells["26A"] > 0.30) & (cells["26B"] > 0.45)
cells["struct"] = cells.st + cells.n.astype(str)
cells["family"] = cells.pool.str.replace("rank:", "", regex=False)


def summ(g):
    return dict(cells=len(g), pos3=g.pos3.mean(), pos4=g.pos4.mean(), bar=int(g.bar.sum()), mean_all=g["all"].mean(),
                m2425=g["2425"].mean(), m2526=g["2526"].mean(), m26A=g["26A"].mean(), m26B=g["26B"].mean())


for vn in ("today", "era_hc"):
    c = cells[cells.v == vn]
    emit("plateau", f"{vn}|total", summ(c))
    for dim in ("struct", "comp", "family"):
        for k, g in c.groupby(dim):
            emit("plateau", f"{vn}|{dim}={k}", summ(g))
    for side_, g in c.groupby(c.pool.str.rsplit(":", n=1).str[-1]):
        emit("plateau", f"{vn}|side={side_}", summ(g))
    for k, g in c[(c.pool == "mix:U")].groupby("struct"):
        emit("plateau", f"{vn}|mixU|{k}", summ(g))
    a = c[(c.pool == "mix:U") & (c.struct == "standard2") & (c.comp == "chunk")].sort_values("K")
    emit("plateau", f"{vn}|mixU_std2_chunk_byK", [[int(r.K), int(r.slips), round(r["all"], 3), round(r["2425"], 3), round(r["2526"], 3),
                                                  round(r["26A"], 3), round(r["26B"], 3)] for _, r in a.iterrows()])
    a = c[(c.pool == "mix:U") & (c.struct == "standard3") & (c.comp == "wheel")].sort_values("K")
    emit("plateau", f"{vn}|mixU_std3reb_wheel_byK", [[int(r.K), int(r.slips), round(r["all"], 3), round(r["2425"], 3), round(r["2526"], 3),
                                                     round(r["26A"], 3), round(r["26B"], 3)] for _, r in a.iterrows()])

# walk-forward choice of the cell itself (owner sizes): each month take the cell with the best ROI on earlier test days
keys = list(daily)
P = np.array([daily[k][0] for k in keys])
Sx = np.array([daily[k][1] for k in keys])
for label, allow in (("all_cells", [True] * len(keys)), ("mixU_only", [k[0] == "mix:U" for k in keys])):
    allow = np.array(allow)
    pnl_t = np.zeros(D)
    stk_t = np.zeros(D)
    chosen = []
    for f in folds[2:]:
        tr = dates < f["test_from"]
        te = (dates >= f["test_from"]) & (dates <= f["test_to"])
        n_ = Sx[:, tr].sum(1)
        roi = np.where((n_ >= 100) & allow, P[:, tr].sum(1) / np.maximum(n_, 1), -1e9)
        best = int(roi.argmax())
        pnl_t[te] = P[best, te]
        stk_t[te] = Sx[best, te]
        chosen.append([f["fold"], "|".join(map(str, keys[best]))])
    out = {p: (pnl_t[day_per == k].sum() / stk_t[day_per == k].sum() if stk_t[day_per == k].sum() else np.nan)
           for k, p in enumerate(PERIODS)}
    out.update(all=pnl_t.sum() / stk_t.sum(), slips=int(stk_t.sum()), boot=boot(pnl_t, stk_t, test & (stk_t > 0)))
    emit("meta_wf", label, out)
    emit("meta_wf_choices", label, chosen[-8:])

# ====================================================================== 6. nulls
rng = np.random.default_rng(11)
strata = pd.DataFrame(dict(d=d, p=prop, t=lt, s=side, m=np.round(np.log(mult) / 0.05).astype(int))).groupby(
    ["d", "p", "t", "s", "m"], sort=False).ngroup().values
base_order = np.argsort(strata, kind="stable")
Ys = np.empty((200, N), np.int8)
for k in range(200):
    perm = np.lexsort((rng.random(N), strata))
    Ys[k, base_order] = y[perm]
universe = (side == "U") & np.isfinite(df.m_blend.values.astype(float)) & test[d]
uni_day = {}
for i in np.flatnonzero(universe):
    uni_day.setdefault(int(d[i]), {}).setdefault(lt[i], []).append(int(i))
for name in ("A_std2_chunk_k10", "B_std3reb_wheel_k16", "C_std3reb_wheel_k10", "D_edgeU_std2_chunk_k16"):
    pname, K, n, st, comp = CELLS[name]
    items = ITEMS[name]
    reb = n == 3
    for vn, era in (("today", False), ("era_hc", True)):
        real = per_roi(items, grade(items, st, era, era))
        sh = []
        for c0 in range(0, 200, 50):
            sh.append(grade(items, st, era, era, Ys[c0:c0 + 50]))
        sh = np.vstack(sh) - 1
        ip = day_per[np.array([it[0] for it in items], np.int64)]
        out = {}
        for lab, m in (("all", ip >= 0), ("2425", ip == 0), ("2526", ip == 1), ("26A", ip == 2), ("26B", ip == 3)):
            v = sh[:, m].mean(1)
            out[lab] = dict(real=real[lab], placebo_mean=v.mean(), p95=np.quantile(v, .95), p=((v >= real[lab]).sum() + 1) / 201)
        emit("placebo", f"{name}|{vn}", out)


def one_seed(seed):
    r = np.random.default_rng(1000 + seed)
    out = {}
    for name in ("A_std2_chunk_k10", "B_std3reb_wheel_k16"):
        pname, K, n, st, comp = CELLS[name]
        reb = n == 3
        items = []
        for day_, order in POOLS[pname].items():
            o = [i for i in order if prop[i] == "rebounds" and side[i] == "U"] if reb else order
            want = {}
            for i in o[:K]:
                want[lt[i]] = want.get(lt[i], 0) + 1
            draw = []
            for t, c in want.items():
                u = uni_day.get(day_, {}).get(t, [])
                if reb:
                    u = [i for i in u if prop[i] == "rebounds"]
                if u:
                    draw += [u[j] for j in r.choice(len(u), min(c, len(u)), replace=False)]
            r.shuffle(draw)
            items += [(day_, s) for s in compose(draw, n, comp)]
        for vn, era in (("today", False), ("era_hc", True)):
            out[(name, vn)] = per_roi(items, grade(items, st, era, era))
    return out


with mp.get_context("fork").Pool(4) as pool:
    seeds = pool.map(one_seed, range(500), chunksize=5)
for name in ("A_std2_chunk_k10", "B_std3reb_wheel_k16"):
    pname, K, n, st, comp = CELLS[name]
    for vn, era in (("today", False), ("era_hc", True)):
        real = per_roi(ITEMS[name], grade(ITEMS[name], st, era, era))
        out = {}
        for lab in ("all", "2425", "2526", "26A", "26B"):
            v = np.array([s[(name, vn)][lab] for s in seeds])
            v = v[np.isfinite(v)]
            if not len(v):
                continue
            out[lab] = dict(real=real[lab], rand_mean=v.mean(), p95=np.quantile(v, .95), p=((v >= real[lab]).sum() + 1) / (len(v) + 1))
        out["rand_slips_mean"] = np.mean([s[(name, vn)]["n"] for s in seeds])
        emit("random", f"{name}|{vn}", out)

# ====================================================================== 7. availability
cl = copy_sql(conn, "SELECT game_date, market_key, player, side, line::float8 AS line, "
                    "extract(epoch FROM (commence_time - snapshot_ts))/60 AS mins FROM nba_market.board_snapshots "
                    "WHERE bookmaker='underdog' AND snapshot_label='close' AND line IS NOT NULL")
cl = cl[~(cl.mins <= 0)]
cl["date"] = pd.to_datetime(cl.game_date).dt.strftime("%Y-%m-%d")
nm = {p: LB.NN.norm_name(p) for p in cl.player.dropna().unique()}
cl["nk"] = cl.player.map(nm)
cl["prop"] = [LB.prop_of(LB.base_market(m)) for m in cl.market_key]
cl["s"] = [LB.side_of(s) for s in cl.side]
have_line = set(zip(cl.date, cl.nk, cl["prop"], cl.s, cl.line.round(1)))
have_prop = set(zip(cl.date, cl.nk, cl["prop"]))
have_date = set(cl.date)
close_min = float(cl.mins.median())


def status(i):
    k = (gdate[i], player[i], prop[i])
    if (gdate[i], player[i], prop[i], side[i], round(float(df.line.iat[i]), 1)) in have_line:
        return "same_line"
    if gdate[i] not in have_date:
        return "no_close_that_date"
    return "line_moved" if k in have_prop else "prop_or_player_gone"


for name in ("A_std2_chunk_k10", "B_std3reb_wheel_k16"):
    items = ITEMS[name]
    legs_ = np.array([i for _, s in items for i in s], np.int64)
    stt = {i: status(i) for i in set(legs_.tolist())}
    v = pd.Series([stt[i] for i in legs_.tolist()])
    st_ = CELLS[name][3]
    for lab, m in (("all", per[legs_] >= 0), ("2425", per[legs_] == 0), ("2526", per[legs_] == 1), ("26A", per[legs_] == 2),
                   ("26B", per[legs_] == 3)):
        sub = legs_[m]
        mt = df.mins_to_tip.values[sub].astype(float)
        emit("avail", f"{name}|legs|{lab}", dict(
            n=int(m.sum()), status=v[m].value_counts(normalize=True).to_dict(),
            mins_to_tip_p10_50_90=[float(np.nanquantile(mt, q)) for q in (.1, .5, .9)],
            late_capture_share=float(np.nanmean(df.late_capture.values[sub].astype(float)))))
    for vn, era in (("today", False), ("era_hc", True)):
        pay = grade(items, st_, era, era)
        full = np.array([all(stt[i] in ("same_line", "no_close_that_date") for i in s) for _, s in items], bool)
        nc = np.array([any(stt[i] == "no_close_that_date" for i in s) for _, s in items], bool)
        for lab, m in (("all_survived", full & ~nc), ("a_leg_gone_or_moved", ~full), ("no_close_date", nc)):
            sel = [it for it, k_ in zip(items, m) if k_]
            if sel:
                emit("avail", f"{name}|slips|{vn}|{lab}", dict(share=float(m.mean()), **per_roi(sel, pay[m])))
emit("avail", "close_snapshot_median_mins_to_tip", close_min)

# ====================================================================== 8. risk and 9. power
for name in ("A_std2_chunk_k10", "B_std3reb_wheel_k16"):
    items = ITEMS[name]
    st_ = CELLS[name][3]
    for vn, era in (("today", False), ("era_hc", True)):
        pay = grade(items, st_, era, era)
        for lab, m in (("all", test), ("2627", test & (day_per >= 2))):
            emit("risk", f"{name}|{vn}|{lab}", risk(items, pay, m))
        p, s = daily_arrays(items, pay)
        roi = p.sum() / s.sum()
        var = ((p - roi * s) ** 2).sum() / s.sum()
        need = {f"slips_for_{int(e * 100)}pct": (1.645 + 0.8416) ** 2 * var / e ** 2 for e in (0.05, 0.10)}
        obs = s[test & (day_per >= 2)].sum()
        emit("power", f"{name}|{vn}", dict(var_per_slip_clustered=var, have_2627=obs, have_all=s.sum(),
                                           spd_2627=obs / max(1, (s[test & (day_per >= 2)] > 0).sum()), **need))

if os.environ.get("WRITE") == "1":
    w = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    w.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_udcheck_out (section text, k text, v jsonb, run_at timestamptz default now())")
    w.execute("DELETE FROM nba_research.x2_udcheck_out")
    with w.cursor() as cur, cur.copy("COPY nba_research.x2_udcheck_out (section, k, v) FROM STDIN") as cp:
        for row in OUT:
            cp.write_row(row)
    log(f"written {len(OUT)} rows")
log("DONE")
