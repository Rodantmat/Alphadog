#!/usr/bin/env python3
"""
X2 BV23 R1: is any candidate worth a baseline v2.3 rebuild? Research only. Imports x2_bv2_core (unchanged), reads the stored v2.2 monthly bundles,
writes ONLY nba_research.x2_bv23_out (aggregates). env STAGE = dev (loads nothing dated 2026-07-01 or later) | test (the single 2026-27 read) | sample | cut (2024-26 cut-off sensitivity only)

PRE-REGISTRATION (committed before the first run of this script; no number of this study had been seen)
Base = baseline v2.2 DAY (stored bundles). Every arm is a monthly walk-forward refit on earlier months only.
  CTRL  DAY layer refitted with no new column (refit noise)          C2  + teammate with/without block of X2_PROFILE_R1, recomputed, out flags at the DAY cut-off
  C3    + very recent form (half-life 2 games), last 1-2 games' minutes against expected, starter/bench minutes   C4  + absent teammates' shot/FT/creation volume by position and share
  ALL   C2 + C3 + C4                                                 PLAC the C3 columns shuffled across rows (placebo)
  C1    boosted correction of quarter means (lab 3 candidate A) on the DAY means      C7  C1 + period-share features of X2_THIN_R1, first half modelled directly
  C5    late availability minutes (tip-30 minus standard) added vs multiplied onto v2.2 DAY minutes (late-update rule, not a baseline formula term)
  C6    50/50 mean blend with x2_mlpred (size check only; a second code path, cannot be adopted)
C2-C4 enter the DAY correction models only (minutes + pts reb ast fg3m stl blk tov); CORE is not refitted. Dispersion and calibration maps = the stored v2.2 ones.
Periods: dev = 2024-12-01..2026-01-31, val = 2026-02-01..06-30, test = 2026-07-01 on. Differences are paired per player-game, day-clustered 95% intervals.
Main stats M = pts reb ast fg3m pra stl blk tov. Period set P = q1..q4,h1,h2 of pts reb ast fg3m (24).

ADOPTION RULE (fixed)
ADOPT in the next rebuild only if all of:
 a) leak test: 0 differences;
 b) CRPS change with interval below zero on >= 4 of M in dev AND in val, and on >= 3 of M in test (period arms: >= 12 of P in dev and val, >= 8 in test);
 c) no stat of the set (and not minutes MAE) with an interval above zero in dev, val or test;
 d) material: mean relative CRPS change over the set <= -0.5% in dev and val and test, or minutes MAE change <= -0.5% in all three;
 e) fits inside x2_bv2_core (one code path).
NOT WORTH A REBUILD (real but too small): c holds, >= 2 stats (period arms >= 6) have intervals below zero in dev and in val, but b or d fails. Otherwise REJECT.
The posted-line top 10 / top 20 LESS read-out is reported separately and is not part of this rule. 2026-27 has been read by earlier studies on related ideas; it is not pristine.
"""
import json, os, subprocess, sys, time, traceback
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "psycopg[binary]==3.2.3", "numpy==2.1.3", "pandas==2.2.3", "scipy==1.14.1", "lightgbm==4.5.0", "numba==0.61.0"])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from numba import njit
import x2_bv2_core as X
import x2_bv2_run as RUN

STAGE = os.environ.get("STAGE", "dev")
T = RUN.T
OUT = "nba_research.x2_bv23_out"
END = pd.Timestamp("2026-07-01")
c = X.conn()
if STAGE != "sample":
    c.execute(f"CREATE TABLE IF NOT EXISTS {OUT} (stage text, section text, row_no int, data jsonb)")


def emit(section, recs):
    recs = [{k: (None if isinstance(v, float) and not np.isfinite(v) else round(float(v), 6) if isinstance(v, (float, np.floating)) else int(v) if isinstance(v, np.integer) else bool(v) if isinstance(v, np.bool_) else v)
             for k, v in r.items()} for r in recs]
    print(f"\n### {section}")
    if recs:
        print(pd.DataFrame(recs).to_csv(index=False, sep="|"), flush=True)
    if STAGE == "sample":
        return
    with c.transaction(), c.cursor() as cur:
        cur.execute(f"DELETE FROM {OUT} WHERE stage=%s AND section=%s", (STAGE, section))
        with cur.copy(f"COPY {OUT} (stage, section, row_no, data) FROM STDIN") as cp:
            for i, r in enumerate(recs):
                cp.write_row((STAGE, section, i, json.dumps(r, default=str)))


# ------------------------------------------------------------------ data
raw = X.load(c)
if STAGE != "test":
    for k in ("h", "t", "s", "ro"):
        raw[k] = raw[k][raw[k].d < END]
    raw["p"] = raw["p"][raw["p"].gid.isin(set(raw["h"].gid))]
X.log("loaded")
lst, cuts = RUN.get_listings(c, raw, raw["t"].d.max() + pd.Timedelta(days=1), store=False)
if STAGE != "test":
    lst = lst[lst.d < END]
adv = pd.concat([X.q(c, "SELECT replace(player_id::text,'nba_','')::bigint pid, game_id::bigint gid, usg_pct, ast_pct, reb_pct FROM nba_stats.player_game_log_advanced")]).drop_duplicates(["pid", "gid"]).apply(pd.to_numeric)
wd = "" if STAGE == "test" else f" AND game_date < '{END.date()}'"
STO = X.q(c, f"SELECT game_date d, player_id pid, game_id gid, exp_min FROM {T}_rows WHERE layer='C'{wd}")
STO["d"] = pd.to_datetime(STO.d)
X.log("inputs", len(lst), len(adv), len(STO))


def build(before=None):
    h, t, rows, y, played, FX = X.assemble(raw, lst, before=before)
    status = RUN.day_status(rows, played, lst if before is None else lst[lst.d <= before])
    return h, t, rows, y, played, FX, status


# ------------------------------------------------------------------ candidate features (as-of: state after the player's last game strictly before the row)
def win_index(keys, W):
    n = len(keys); first = np.r_[True, keys[1:] != keys[:-1]]; start = np.maximum.accumulate(np.where(first, np.arange(n), 0))
    I = np.arange(n)[:, None] - np.arange(W - 1, -1, -1)[None, :]
    return np.where(I >= start[:, None], I, -1)


def take(v, I):
    v = np.asarray(v, float); r = v[np.maximum(I, 0)]; r[I < 0] = np.nan; return r


def at_ix(a, ix):
    r = np.asarray(a, float)[np.maximum(ix, 0)].copy(); r[ix < 0] = np.nan; return r


def feats_c2(h, rows, FX, status):
    """the teammate block of research_x2_profile (same key-player and with/without definitions), out flags from the DAY cut-off statuses"""
    G = h[["pid", "tid", "gid", "d", "season", "min", "reb", "ast", "pts"]].merge(adv, on=["pid", "gid"], how="left")
    assert (G.pid.values == h.pid.values).all() and (G.gid.values == h.gid.values).all()
    pres, after = [], []
    for (tid, season), g in G.groupby(["tid", "season"], sort=False):
        acc = {}
        g = g.sort_values(["d", "gid"], kind="stable")
        gids = g.gid.values; vals = g[["pid", "min", "reb_pct", "ast_pct", "usg_pct"]].values.astype(float); dd = g.d.values
        br = np.flatnonzero(np.r_[True, gids[1:] != gids[:-1], True])
        for a0, a1 in zip(br[:-1], br[1:]):
            def keys_now():
                el = [(p, a) for p, a in acc.items() if a[0] >= 5 and a[1] / a[0] >= 18]
                return [max(el, key=lambda z: (z[1][j] / z[1][0], z[0]))[0] if el else -1 for j in (2, 3, 4)]
            k = keys_now(); here = set(int(v) for v in vals[a0:a1, 0])
            pres.append((tid, gids[a0], k[0], int(k[0] in here), k[1], int(k[1] in here), k[2], int(k[2] in here)))
            for p, m, r, a_, u in vals[a0:a1]:
                a = acc.setdefault(int(p), [0, 0., 0., 0., 0.]); a[0] += 1; a[1] += m
                a[2] += 0 if r != r else r; a[3] += 0 if a_ != a_ else a_; a[4] += 0 if u != u else u
            after.append((tid, dd[a0], *keys_now()))
    P = pd.DataFrame(pres, columns=["tid", "gid", "big", "big_in", "cre", "cre_in", "sco", "sco_in"])
    A = pd.DataFrame(after, columns=["tid", "d_t", "kbig", "kcre", "ksco"]).sort_values("d_t", kind="stable")
    G = G.merge(P, on=["tid", "gid"], how="left")
    keys = G.pid.values; I = win_index(keys, 60); F = {}
    mi = take(G["min"], I)
    for lab in ("big", "cre", "sco"):
        self_ = (G[lab].values == keys) | (G[lab].values < 0)
        Z = take(np.where(self_, np.nan, G[lab + "_in"].values.astype(float)), I)
        a = Z == 1; o = Z == 0; no = o.sum(1); na = a.sum(1); w = np.minimum(na, no); w = w / (w + 10)
        for s in ("reb", "ast", "pts"):
            x = take(G[s], I)
            d_ = 36 * (np.nansum(np.where(o, x, 0), 1) / np.maximum(np.nansum(np.where(o, mi, 0), 1), 1e-9) * (no > 0) - np.nansum(np.where(a, x, 0), 1) / np.maximum(np.nansum(np.where(a, mi, 0), 1), 1e-9) * (na > 0))
            F[f"wo_{lab}_{s}36"] = np.nan_to_num(d_) * w
        mo = np.nansum(np.where(o, mi, 0), 1) / np.maximum(no, 1); ma = np.nansum(np.where(a, mi, 0), 1) / np.maximum(na, 1)
        F[f"wo_{lab}_min"] = np.where((no > 0) & (na > 0), mo - ma, 0.) * w
        F[f"wo_{lab}_n"] = no.astype(float)
    ix = FX["ix"]
    R = {k: at_ix(v, ix) for k, v in F.items()}
    left = pd.DataFrame(dict(d=rows.d.values, tid=rows.tid.values, i=np.arange(len(rows)))).sort_values("d", kind="stable")
    m = pd.merge_asof(left, A, left_on="d", right_on="d_t", by="tid", allow_exact_matches=False).sort_values("i")
    st = {(g, p): s for g, p, s in zip(rows.gid.values, rows.pid.values, status)}
    for lab, col in (("big", "kbig"), ("cre", "kcre"), ("sco", "ksco")):
        k = m[col].fillna(-1).astype(np.int64).values
        out = np.array([st.get((g, p), "") in ("O", "D", "X") for g, p in zip(rows.gid.values, k)]) & (k != rows.pid.values)
        R[f"tm_{lab}_out"] = out * 1.
        for s in ("reb", "ast", "pts"):
            R[f"tm_{lab}_out_x_{s}"] = out * np.nan_to_num(R[f"wo_{lab}_{s}36"])
        R[f"tm_{lab}_out_x_min"] = out * np.nan_to_num(R[f"wo_{lab}_min"])
    return pd.DataFrame(R)


C3S = ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "fga", "fta"]


def feats_c3(h, rows, FX, sto):
    ix = FX["ix"]; R = {}
    S, W = X.ew(h, C3S, [2])
    for j, s in enumerate(C3S):
        short = at_ix(np.where(W[:, 0, j] > 0, S[:, 0, j] / np.maximum(W[:, 0, j], 1e-9), np.nan), ix)
        base = FX["rs"][:, X.FULL.index(s)]
        R[f"f2_{s}_diff"] = (short - base) * 36
        R[f"f2_{s}_rat"] = short / np.maximum(base, 1e-4)
    ex = h[["pid", "gid"]].merge(sto[["pid", "gid", "exp_min"]].drop_duplicates(["pid", "gid"]), on=["pid", "gid"], how="left").exp_min.values.astype(float)
    mn = h["min"].values.astype(float); e = mn - ex; pid = h.pid.values
    prev = np.where(np.r_[False, pid[1:] == pid[:-1]], np.r_[np.nan, e[:-1]], np.nan)
    R["res_min_l1"] = at_ix(e, ix)
    R["res_min_l2"] = at_ix(np.where(np.isfinite(prev), .5 * (e + prev), e), ix)
    R["res_min_prev"] = at_ix(prev, ix)
    st = h.starter.fillna(0).values.astype(float)
    z = pd.DataFrame(dict(pid=pid, sm=np.where(st == 1, mn, np.nan), bm=np.where(st == 0, mn, np.nan), se=np.where(st == 1, e, np.nan), be=np.where(st == 0, e, np.nan)))
    for k in ("sm", "bm", "se", "be"):
        v = z.groupby("pid", sort=False)[k].transform(lambda s: s.ewm(halflife=3, ignore_na=True).mean()).values
        R["role_" + k] = at_ix(v, ix)
    last_st = at_ix(st, ix)
    R["res_min_same_role"] = np.where(last_st == 1, R["role_se"], R["role_be"])
    return pd.DataFrame(R)


C4S = ["fga", "fg3a", "fta", "ast", "tov", "reb"]


def feats_c4(rows, FX, status, sto):
    """absentees' normal volume per game (same presence weights as core day_features), by position group, and the player's own share among the active"""
    F = FX["F"]; miss = np.nan_to_num(F.missed.values); gone = rows.src.values == 9; s1 = np.isin(rows.src.values, [1, 9]); pc = F.posc.values.astype(int) - 1; i = np.arange(len(rows))
    w = np.select([np.isin(status, ["O", "D", "X"]) | gone, (status == "N") & (miss >= 1), (status == "") & (miss >= 5)], [1., .7, .7], 0.) * s1
    wabs = w * X.fade(miss); act = (1 - w) * s1 * np.maximum(0, 1 - .1 * miss)
    code = pd.factorize(rows.gid.values.astype(np.int64) * 100 + rows.tid.values % 100)[0]; ng = code.max() + 1

    def tot(x, by=None):
        k = code if by is None else code * 4 + by
        return np.bincount(k, x, ng * (1 if by is None else 4))[k] - x
    m10 = np.nan_to_num(F.min_ew10.values); mbig = np.where(m10 >= 10, m10, 0.)
    mp = np.nan_to_num(rows[["pid", "gid"]].merge(sto[["pid", "gid", "exp_min"]].drop_duplicates(["pid", "gid"]), on=["pid", "gid"], how="left").exp_min.values.astype(float))
    R = {}
    for s in C4S:
        rate = FX["rs"][:, X.FULL.index(s)]
        V = mbig * rate * wabs
        same = tot(V, pc); all_ = tot(V)
        mine = mp * rate * act
        share = mine / np.maximum(tot(mine) + mine, 1e-6)
        R[f"c4_{s}_same"] = same; R[f"c4_{s}_oth"] = all_ - same; R[f"c4_{s}_share"] = share; R[f"c4_{s}_mine"] = share * all_
        R[f"c4_{s}_st"] = tot(V * (np.nan_to_num(F.st_l1.values) == 1))
    return pd.DataFrame(R)


QS = ["pts", "reb", "ast", "fg3m"]
SHK = {"pts": 100., "reb": 50., "ast": 40., "fg3m": 20.}


def feats_c7(h, rows, FX):
    """period shares (X2_THIN_R1): decayed (half-life 60 games) period production over full-game production, shrunk to the league share of earlier days"""
    ix = FX["ix"]; R = {}; ok = h.min_q1.notna().values; hd = X.dn(h.d); rd = X.dn(rows.d)
    base = {}
    for s in QS + ["min"]:
        for p in ("q1", "q2", "q3", "q4"):
            base[f"{s}_{p}"] = np.where(ok, h[f"{s}_{p}"].values.astype(float), np.nan)
        base[f"{s}_h1"] = base[f"{s}_q1"] + base[f"{s}_q2"]
        base[f"{s}_full"] = np.where(ok, h[s].values.astype(float), np.nan)
    z = pd.DataFrame(base); z["pid"] = h.pid.values; z["season"] = h.season.values
    cols = list(base)
    S, _ = X.ew(z, cols, [60], True); S = S[:, 0]
    Sm, _ = X.ew(z, cols, [15], True); Sm = Sm[:, 0]
    day = pd.DataFrame(np.nan_to_num(z[cols].values)); day["d"] = hd; day = day.groupby("d").sum().sort_index(); cum = np.cumsum(day.values, axis=0); ld = day.index.values
    li = np.searchsorted(ld, rd, side="left") - 1; L = cum[np.maximum(li, 0)]
    cj = {k: j for j, k in enumerate(cols)}
    for s in QS + ["min"]:
        K = 200. if s == "min" else SHK[s]
        tot = at_ix(S[:, cj[f"{s}_full"]], ix); tot = np.nan_to_num(tot)
        for p in ("q1", "q2", "q3", "q4", "h1"):
            lg = np.where(li >= 0, L[:, cj[f"{s}_{p}"]] / np.maximum(L[:, cj[f"{s}_full"]], 1e-9), np.nan)
            v = np.nan_to_num(at_ix(S[:, cj[f"{s}_{p}"]], ix))
            R[f"sh_{s}_{p}"] = (v + K * lg) / (tot + K)
            if s == "min":
                t15 = np.nan_to_num(at_ix(Sm[:, cj["min_full"]], ix)); v15 = np.nan_to_num(at_ix(Sm[:, cj[f"min_{p}"]], ix))
                R[f"sh15_min_{p}"] = (v15 + K * lg) / (t15 + K)
    return pd.DataFrame(R)


def all_feats(h, rows, FX, status, sto):
    return {"C2": feats_c2(h, rows, FX, status), "C3": feats_c3(h, rows, FX, sto), "C4": feats_c4(rows, FX, status, sto), "C7": feats_c7(h, rows, FX)}


h, t, rows, y, played, FX, status = build()
D = rows.d; ym = D.dt.to_period("M"); N = len(rows)
X.log("assembled", N)
NF = all_feats(h, rows, FX, status, STO)
X.log("features", {k: v.shape[1] for k, v in NF.items()})

# ------------------------------------------------------------------ leak test: features rebuilt from inputs with every result of the date and later removed
LEAK_DATES = ["2026-11-10", "2026-12-18"] if STAGE == "test" else ["2024-12-10", "2025-03-12", "2025-11-20", "2026-01-15", "2026-04-01"]
if STAGE == "sample":
    LEAK_DATES = ["2026-01-15"]


def leak():
    key = pd.MultiIndex.from_arrays([rows.pid.values, rows.gid.values]); o = []
    for d in LEAK_DATES:
        d = pd.Timestamp(d)
        h2, t2, r2, y2, pl2, fx2, st2 = build(before=d)
        sto2 = STO[STO.d <= d]
        adv_full = adv.copy()
        globals()["adv"] = adv_full[adv_full.gid.isin(set(h2.gid))]
        try:
            nf2 = all_feats(h2, r2, fx2, st2, sto2)
        finally:
            globals()["adv"] = adv_full
        sel = np.flatnonzero((r2.d == d).values)
        j = key.get_indexer(pd.MultiIndex.from_arrays([r2.pid.values[sel], r2.gid.values[sel]]))
        only_live = int((j < 0).sum()); only_full = int((D == d).sum() - (j >= 0).sum())
        for k, v in nf2.items():
            a = v.values[sel][j >= 0]; b = NF[k].values[j[j >= 0]]
            diff = ~((np.isnan(a) & np.isnan(b)) | (np.abs(a - b) <= 1e-7 * np.maximum(1, np.abs(b))))
            o.append(dict(date=str(d.date()), block=k, rows=int((j >= 0).sum()), values=int(a.size), differences=int(diff.sum()), max_abs=float(np.nanmax(np.abs(a - b))) if a.size else 0.,
                          worst=(v.columns[int(diff.sum(0).argmax())] if diff.any() else ""), rows_only_one_side=only_live + only_full))
        X.log("leak", str(d.date()), sum(r["differences"] for r in o if r["date"] == str(d.date())))
    return o


if STAGE != "cut":
    try:
        emit("leak", leak())
    except Exception:
        emit("leak_error", [dict(error=traceback.format_exc()[-1500:])])

# ------------------------------------------------------------------ baseline v2.2 from the stored bundles
bun = RUN.bundles(c)
months = [m for m in sorted(ym.unique()) if m >= pd.Period("2023-12", "M") and m in bun]
C = X.blank(N); Y = X.blank(N); AX = None
for mth in months:
    te = (ym == mth).values
    if not te.any():
        continue
    fx = X.sub(FX, te); rs_ = rows[te].reset_index(drop=True)
    o, ph, od, phd, ax = X.month_predict(bun[mth], rs_, fx, status[te])
    X.put(C, te, o, ph); X.put(Y, te, od, phd); C["oof"] |= te
    if AX is None:
        AX = pd.DataFrame(np.full((N, ax.shape[1]), np.nan), columns=ax.columns)
    AX.loc[te, :] = ax.values
X.log("baseline predicted", len(months), "months")
# identity with the stored DAY rows
chk = X.q(c, f"SELECT player_id pid, game_id gid, exp_min, mean[{X.PID['pts']+1}] pts, mean[{X.PID['pra']+1}] pra FROM {T}_rows WHERE layer='D' AND game_date >= '2024-12-01'{wd}")
j = rows[["pid", "gid"]].assign(i=np.arange(N)).merge(chk, on=["pid", "gid"])
emit("identity", [dict(rows=len(j), max_diff_min=float(np.nanmax(np.abs(Y["mp"][j.i.values] - j.exp_min.values))), max_diff_pts=float(np.nanmax(np.abs(Y["MU"]["pts"][j.i.values] - j.pts.values))),
                       max_diff_pra=float(np.nanmax(np.abs(Y["MU"]["pra"][j.i.values] - j.pra.values))), share_pts_within_1e3=float(np.mean(np.abs(Y["MU"]["pts"][j.i.values] - j.pts.values) < 1e-3)))])

# ------------------------------------------------------------------ posted regular lines, Under side (shared)
PMAP = dict(points="pts", rebounds="reb", assists="ast", threes_made="fg3m", steals="stl", blocks="blk", turnovers="tov", pra="pra", pts_reb="pr", pts_ast="pa", reb_ast="ra", stocks="stocks",
            points_q1="pts_q1", rebounds_q1="reb_q1", assists_q1="ast_q1", points_h1="pts_h1")
K5 = ["d", "app", "name_key", "prop", "line"]


def legs_where(lo_d, hi_d):
    props_sql = ",".join(f"'{k}'" for k in PMAP)
    return f"side='U' AND app IN ('prizepicks','underdog','betr','sleeper','fliff','pick6') AND game_date>='{lo_d}' AND game_date<'{hi_d}' AND prop IN ({props_sql})"


def load_legs(lo_d, hi_d, months_ok):
    """settled playable regular Under legs, those shown not selectable (S, N) removed, one row per player-prop-app-day; open = the availability view shows status P"""
    base_w = legs_where(lo_d, hi_d)
    L = X.q(c, f"""SELECT l.game_date d, l.app, l.player_id pid, l.name_key, l.prop, l.line, l.mult, l.snapshot_ts, s.status FROM nba_research.x2_legs l
        JOIN nba_research.x2_settle_legs s USING (game_date, app, name_key, prop, line, side)
        WHERE l.{base_w.replace(' AND ', ' AND l.')} AND l.line_type='regular' AND NOT l.is_alt AND l.playable AND l.player_id IS NOT NULL AND s.status IN ('W','L','V','T')""")
    X.log("legs", len(L))
    ev = X.q(c, f"SELECT game_date d, app, name_key, prop, line, status::text st FROM nba_research.x2_play_v WHERE {base_w} AND status::text IN ('S','N','P')")
    n0 = len(L)
    for f in (L, ev):
        f["d"] = pd.to_datetime(f["d"]); f["line"] = pd.to_numeric(f.line).round(2)
    bad = ev[ev.st.isin(["S", "N"])].drop_duplicates(K5)
    L = L.merge(bad[K5].assign(bad=1), on=K5, how="left"); L = L[L.bad.isna()].drop(columns="bad")
    L = L.merge(ev[ev.st == "P"].drop_duplicates(K5)[K5].assign(open=1), on=K5, how="left"); L["open"] = L.open.notna()
    ri = pd.DataFrame(dict(d=D.values, pid=rows.pid.values, i=np.arange(N), x=(status == "X").astype(int)))
    ri = ri[months_ok & np.isin(rows.src.values, [1, 2, 4, 5])].sort_values(["d", "pid", "x"]).drop_duplicates(["d", "pid"])
    L = L.merge(ri[["d", "pid", "i"]], on=["d", "pid"], how="inner")
    L["prop"] = L["prop"].map(PMAP)
    L = L.sort_values(["d", "pid", "prop", "app", "line"], kind="stable").drop_duplicates(["d", "pid", "prop", "app"]).reset_index(drop=True)
    L["whole"] = np.abs(L.line - np.round(L.line)) < 1e-6
    L["won"] = np.where(L.status == "W", 1., np.where(L.status == "L", 0., np.nan))
    L["mult"] = pd.to_numeric(L.mult)
    pay = np.where(L.app.isin(["sleeper", "fliff"]), L.mult, L.mult.fillna(1.) * 1.7857)
    L["ret"] = np.where(L.won.isna(), 0., L.won.fillna(0) * pay - 1)
    dt = pd.to_datetime(L.d)
    L["period"] = np.where(dt >= END, "test", np.where(dt > pd.Timestamp("2026-01-31"), "val", "dev"))
    return L, dict(legs=len(L), loaded=n0, excluded_rows=len(bad), open_legs=int(L.open.sum()))


def p_under(s, i, ln, mu, ph, maps):
    ov, un, _ = X.price(s, X.f32(mu[i]), X.q3(ph[i]), ln, X.calrows(maps, s, mu[i]))
    return un / np.maximum(ov + un, 1e-9)


# ------------------------------------------------------------------ cut-off sensitivity, 2024-26 (independent check X2_F2CHK_R1)
def cut_sensitivity():
    """In 2024-26 the DAY cut-off is often later than the leg's board capture. STORED = as built; EARLY = those legs re-scored with the DAY layer on the report in force at that app's
    earliest such capture of the date; CORE = those legs re-scored with no injury report at all; RECOMP = control, listings rebuilt at the stored cut-off."""
    L, cover = load_legs("2024-12-01", str(END.date()), (ym >= pd.Period("2024-12", "M")).values & ym.isin(months).values)
    cu = X.q(c, f"SELECT game_date d, max(cut_at) cut FROM {T}_rows WHERE layer='D' AND game_date<'{END.date()}' GROUP BY 1")
    cuts0 = {pd.Timestamp(a): pd.Timestamp(b).tz_convert("UTC") for a, b in zip(cu.d, pd.to_datetime(cu.cut, utc=True))}
    L["snap"] = pd.to_datetime(L.snapshot_ts, utc=True)
    L["cut"] = pd.to_datetime(L.d.map(cuts0), utc=True)
    L["late"] = (L.snap < L.cut).values
    L["gap"] = (L.cut - L.snap).dt.total_seconds() / 60
    rep = X.load_reports(c, L.d.min(), L.d.max()); names = X.load_names(c)
    lm = ym.iloc[L.i.values].values
    q_all = list(L.groupby([L["prop"], pd.Series(lm)]))
    P = {a: np.full(len(L), np.nan) for a in ("STORED", "CORE")}
    for (s, mth), g in q_all:
        q = g.index.values; i = g.i.values; ln = g.line.values.astype(float)
        P["STORED"][q] = p_under(s, i, ln, Y["MU"][s], Y["PH"][s], bun[mth]["Dd"])
        P["CORE"][q] = p_under(s, i, ln, C["MU"][s], C["PH"][s], bun[mth]["Cd"])
    P["CORE"] = np.where(L.late, P["CORE"], P["STORED"])
    for a in ("EARLY", "RECOMP"):
        P[a] = P["STORED"].copy()
        changed = 0; n_st = 0
        for app, ga in L[L.late].groupby("app"):
            first = ga.groupby("d").snap.min()
            cuts_a = {d: (first[d] if a == "EARLY" else cuts0[d]) for d in first.index}
            l2 = X.listings(rep[rep.d.isin(list(cuts_a))], cuts_a, names).astype({"tid": "int64", "pid": "int64"})
            on = D.isin(list(cuts_a)).values
            for mth in sorted(set(ym[on])):
                te = on & (ym == mth).values
                rs_ = rows[te].reset_index(drop=True); fx = X.sub(FX, te)
                st2 = X.statuses(rs_, l2)
                _, _, od, phd, _ = X.month_predict(bun[mth], rs_, fx, st2)
                pos = np.full(N, -1); pos[np.flatnonzero(te)] = np.arange(te.sum())
                for s, g in ga[lm[ga.index.values] == mth].groupby("prop"):
                    q = g.index.values; i = pos[g.i.values]
                    P[a][q] = p_under(s, i, g.line.values.astype(float), od["MU"][s], phd[s], bun[mth]["Dd"])
                changed += int((st2 != status[te]).sum()); n_st += int(te.sum())
                X._BC.clear()
        cover[f"status_changed_{a.lower()}"] = changed; cover[f"status_rows_{a.lower()}"] = n_st
        X.log("cut arm", a, changed, n_st)
    cover["late_legs"] = int(L.late.sum()); cover["recomp_max_abs_p"] = float(np.nanmax(np.abs(P["RECOMP"] - P["STORED"]))); cover["recomp_share_p_diff_1e4"] = float(np.nanmean(np.abs(P["RECOMP"] - P["STORED"]) > 1e-4))
    cover["early_share_late_p_diff_01"] = float(np.nanmean(np.abs(P["EARLY"] - P["STORED"])[L.late.values] > .01))
    emit("cut_cover", [cover])
    L["season"] = np.where(L.d < pd.Timestamp("2025-07-01"), "2024-25", "2025-26")
    emit("cut_share", [dict(app=a, season=sn, legs=len(g), late=int(g.late.sum()), late_pct=float(g.late.mean() * 100), median_gap_min=float(g.gap[g.late].median()) if g.late.any() else None)
                       for (a, sn), g in L.groupby(["app", "season"])])
    brng = np.random.default_rng(5); o = []; ll_rows = []
    ARM = ("STORED", "EARLY", "CORE", "RECOMP")
    y_ = L.won.values
    LL = {a: -(y_ * np.log(np.clip(P[a], 1e-6, 1)) + (1 - y_) * np.log(np.clip(1 - P[a], 1e-6, 1))) for a in ARM}

    def boot_mean(v, d):
        z = pd.DataFrame(dict(d=d, v=v, n=1.)).groupby("d")[["v", "n"]].sum().values
        ii = brng.integers(0, len(z), (2000, len(z))); s_ = z[ii].sum(1)
        return float(v.mean()), float(np.quantile(s_[:, 0] / s_[:, 1], .025)), float(np.quantile(s_[:, 0] / s_[:, 1], .975))

    def top(x, a, n):
        z = x.assign(sc=P[a][x.index.values]).dropna(subset=["sc"]).sort_values(["d", "sc"], ascending=[True, False], kind="stable").drop_duplicates(["d", "pid"])
        return z[z.groupby("d").cumcount() < n]
    groups = list(L.groupby(["app", "season"])) + [(("all apps", sn), g) for sn, g in L.groupby("season")]
    for (app, sn), x0 in groups:
        for pool, x in (("all", x0), ("half", x0[~x0.whole]), ("whole", x0[x0.whole])):
            if len(x) < 500 or x.d.nunique() < 15:
                continue
            q = x.index.values
            ok = np.isfinite(y_[q]) & np.all([np.isfinite(P[a][q]) for a in ARM], axis=0)
            for sub, m in (("all legs", ok), ("late legs", ok & x.late.values)):
                if m.sum() < 500:
                    continue
                r = dict(app=app, season=sn, pool=pool, subset=sub, n=int(m.sum()), avail="side availability unverified")
                for a in ARM:
                    r["ll_" + a.lower()] = float(LL[a][q][m].mean())
                for a in ("EARLY", "CORE"):
                    v, lo, hi = boot_mean(LL["STORED"][q][m] - LL[a][q][m], x.d.values[m])
                    r.update({"stored_minus_" + a.lower(): v, a.lower() + "_lo": lo, a.lower() + "_hi": hi})
                ll_rows.append(r)
            if app == "all apps":
                continue
            days = np.sort(x.d.unique())
            for n in (10, 20):
                Tn = {a: top(x, a, n) for a in ARM}
                agg = {a: z.assign(g=z.won.notna() * 1., w=z.won.fillna(0), c_=1.).groupby("d")[["w", "g", "ret", "c_"]].sum().reindex(days).fillna(0).values for a, z in Tn.items()}
                ii = brng.integers(0, len(days), (2000, len(days)))
                sb = agg["STORED"][ii].sum(1); b0 = agg["STORED"].sum(0)
                for a, z in Tn.items():
                    v = agg[a].sum(0); s_ = agg[a][ii].sum(1)
                    dh = sb[:, 0] / np.maximum(sb[:, 1], 1) - s_[:, 0] / np.maximum(s_[:, 1], 1); dr = sb[:, 2] / np.maximum(sb[:, 3], 1) - s_[:, 2] / np.maximum(s_[:, 3], 1)
                    hit = v[0] / max(v[1], 1); roi = v[2] / max(v[3], 1)
                    o.append(dict(app=app, season=sn, pool=pool, top=n, arm=a, legs=len(z), days=len(days), late_share=float(z.late.mean()), hit=hit, roi=roi,
                                  stored_minus_hit=b0[0] / max(b0[1], 1) - hit, hit_lo=np.quantile(dh, .025), hit_hi=np.quantile(dh, .975),
                                  stored_minus_roi=b0[2] / max(b0[3], 1) - roi, roi_lo=np.quantile(dr, .025), roi_hi=np.quantile(dr, .975), avail="side availability unverified"))
    emit("cut_ll", ll_rows)
    emit("cut_top", o)


if STAGE in ("cut", "test"):
    try:
        cut_sensitivity()
    except Exception:
        emit("cut_error", [dict(error=traceback.format_exc()[-1800:])])
    if STAGE == "cut":
        X.log("DONE"); sys.exit(0)

# ------------------------------------------------------------------ DAY refits
RS = ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]
COMB = {"pra": ("pts", "reb", "ast"), "pr": ("pts", "reb"), "pa": ("pts", "ast"), "ra": ("reb", "ast"), "stocks": ("stl", "blk")}
MAINP = RS + list(COMB)
M8 = ["pts", "reb", "ast", "fg3m", "pra", "stl", "blk", "tov"]
PP = [f"{s}_{q}" for s in QS for q in X.PERIODS]
SCORE_FROM = pd.Period("2026-10" if STAGE == "test" else "2024-12", "M")
if STAGE == "sample":
    SCORE_FROM = pd.Period("2026-01", "M")
SM = [m for m in months if m >= SCORE_FROM and (STAGE != "sample" or m <= pd.Period("2026-02", "M"))]
SM_mask = ym.isin(SM).values
rng = np.random.default_rng(11)
perm = rng.permutation(N)
ARMS = {"CTRL": [], "C2": ["C2"], "C3": ["C3"], "C4": ["C4"], "ALL": ["C2", "C3", "C4"], "PLAC": ["PLAC"]}
NEW = {a: dict(mp=Y["mp"].copy(), MU={s: Y["MU"][s].copy() for s in MAINP}, PH={s: Y["PH"][s].copy() for s in MAINP}) for a in ARMS}
mp = C["mp"]; ok_status = ~np.isin(status, ["O", "X"]); ymin = y["min"].values
XM = X.xmin(FX)


def phis_for(B, fx, mu, mpv, props):
    PH = {}
    for s in props:
        z = B["phi"][s]; lo = 1.02 if X.DIST[s] == "nb" else .2
        PH[s] = np.clip(np.full(len(mpv), z[1]) if z[0] == "c" else X.pred(z[1], X.xphi(fx, s, mu[s], mpv)) if z[0] == "g" else np.array(z[2])[X.binof(mu[s], z[1])], lo, 30)
    return PH


for a, blocks in ARMS.items():
    extra = []
    for b in blocks:
        extra.append(NF["C3"].values[perm] if b == "PLAC" else NF[b].values)
    AXv = pd.concat([AX.reset_index(drop=True)] + [pd.DataFrame(z, columns=[f"x{n}_{k}" for k in range(z.shape[1])]) for n, z in enumerate(extra)], axis=1)
    Xa = np.column_stack([mp, XM, AXv.values])
    oof = C["oof"] & (D >= "2024-10-01").values
    for mth in SM:
        m0 = mth.start_time; te = (ym == mth).values; tr = played & oof & (D < m0).values & ok_status
        if tr.sum() < 1500 or bun[mth]["D"] is None:
            continue
        w = X.age(D, m0)
        bm = X.fit(Xa[tr], ymin[tr] - mp[tr], {"objective": "regression"}, 250, w[tr])
        mb = np.clip(mp[te] + X.pred(bm, Xa[te]), 1, 43)
        mbtr = mp.copy(); mbtr[tr] = np.clip(mp[tr] + X.pred(bm, Xa[tr]), 1, 43); mbtr[te] = mb
        fxa = X.sub(FX, tr | te); idx = np.flatnonzero(tr | te); tr_ = tr[idx]; te_ = te[idx]
        axs = AXv.iloc[idx].reset_index(drop=True)
        MU = {}
        for s in RS:
            b0 = np.maximum(C["MU"][s][idx] * mbtr[idx] / mp[idx], .003)
            Z = X.xday(fxa, axs, s, b0, mbtr[idx], mp[idx])
            ys = y[s].values[idx]; g = tr_ & ~np.isnan(ys) & np.isfinite(C["MU"][s][idx])
            m = X.fit(Z[g], ys[g], {"objective": "poisson"}, 80, w[idx][g], np.log(b0[g]))
            MU[s] = np.maximum(b0[te_] * np.exp(X.pred(m, Z[te_], True)), .003)
        for k, parts in COMB.items():
            MU[k] = np.maximum(sum(MU[p] for p in parts), .05)
        PH = phis_for(bun[mth]["Dd"], X.sub(FX, te), MU, mb, MAINP)
        NEW[a]["mp"][te] = mb
        for s in MAINP:
            NEW[a]["MU"][s][te] = MU[s]; NEW[a]["PH"][s][te] = PH[s]
        X._BC.clear()
    X.log("refit", a)

# C6 blend with the gradient-boosted engine (means and minutes; our dispersion and maps)
try:
    mlp = dict(X.q(c, "SELECT prop, prop_id FROM nba_research.x2_mlpred_props").values.tolist())
    cols = ",".join(f"abs_mean[{int(mlp[s])+1}] m_{s}" for s in RS + ["pra", "pr", "pa", "ra"])
    ml = X.q(c, f"SELECT player_id pid, game_id gid, abs_exp_min mm, {cols} FROM nba_research.x2_mlpred_proj WHERE abs_exp_min IS NOT NULL{wd}")
    ml = rows[["pid", "gid"]].merge(ml.drop_duplicates(["pid", "gid"]), on=["pid", "gid"], how="left")
    hasml = ml.mm.notna().values
    NEW["BLEND"] = dict(mp=np.where(hasml, .5 * (Y["mp"] + ml.mm.values), Y["mp"]), MU={s: Y["MU"][s].copy() for s in MAINP}, PH={s: Y["PH"][s].copy() for s in MAINP})
    for s in RS + ["pra", "pr", "pa", "ra"]:
        NEW["BLEND"]["MU"][s] = np.where(hasml, .5 * (Y["MU"][s] + ml["m_" + s].values), Y["MU"][s])
    NEW["BLEND"]["MU"]["stocks"] = NEW["BLEND"]["MU"]["stl"] + NEW["BLEND"]["MU"]["blk"]
    for mth in SM:
        te = (ym == mth).values
        PH = phis_for(bun[mth]["Dd"], X.sub(FX, te), {s: NEW["BLEND"]["MU"][s][te] for s in MAINP}, NEW["BLEND"]["mp"][te], MAINP)
        for s in MAINP:
            NEW["BLEND"]["PH"][s][te] = PH[s]
    emit("blend_cover", [dict(rows=int(SM_mask.sum()), with_mlpred=int((hasml & SM_mask).sum()))])
except Exception:
    emit("blend_error", [dict(error=traceback.format_exc()[-1500:])])

# ------------------------------------------------------------------ period arms C1 / C7
NEWP = {a: {p: Y["MU"][p].copy() for p in PP} for a in ("C1", "C7")}
F = FX["F"]; dmp = Y["mp"]
base = F[X.CTX + ["v_tot", "v_same_d", "min_ew2"]].values; sm = np.column_stack([FX["SH"][f"min_q{i}"] for i in "1234"])
lab = played & ~np.isnan(y.min_q1.values) & np.isfinite(dmp) & C["oof"] & (D >= "2024-10-01").values
S7 = NF["C7"]
for s in QS:
    j = X.FULL.index(s); sh = np.column_stack([FX["SH"][f"{s}_q{i}"] for i in "1234"]); full = Y["MU"][s]
    share = S7[[k for k in S7.columns if k.startswith((f"sh_{s}_", "sh_min_", "sh15_min_"))]].values
    Zs = {}; mu0s = {}
    for i in "1234":
        p = f"{s}_q{i}"; mu0 = np.maximum(Y["MU"][p], .003); mu0s[p] = mu0
        Zs[p] = np.column_stack([np.log(mu0), dmp, np.log(np.maximum(full, .003)), sh, sm, sh[:, int(i) - 1] / np.maximum(FX["LS"][p], 1e-3), np.log(X.qref(FX, s, i, np.nan_to_num(dmp, nan=12.))), FX["R"][:, :, j], FX["of"][:, j], base])
    p = f"{s}_h1"; mu0 = np.maximum(Y["MU"][p], .003); mu0s[p] = mu0
    Zs[p] = np.column_stack([np.log(mu0), dmp, np.log(np.maximum(full, .003)), sh, sm, FX["R"][:, :, j], FX["of"][:, j], base])
    for a in ("C1", "C7"):
        props = [f"{s}_q{i}" for i in "1234"] + ([f"{s}_h1"] if a == "C7" else [])
        for p in props:
            Z = np.column_stack([Zs[p], share]) if a == "C7" else Zs[p]
            ys = y[p].values
            for mth in SM:
                m0 = mth.start_time; te = (ym == mth).values; tr = lab & (D < m0).values
                if tr.sum() < 3000:
                    continue
                m = X.fit(Z[tr], ys[tr], {"objective": "poisson"}, 120, X.age(D, m0)[tr], np.log(mu0s[p][tr]))
                NEWP[a][p][te] = np.maximum(mu0s[p][te] * np.exp(X.pred(m, Z[te], True)), .003)
                X._BC.clear()
        r = sum(NEWP[a][f"{s}_q{i}"] for i in "1234"); sc = np.where(r > full, full / r, 1.)
        for i in "1234":
            NEWP[a][f"{s}_q{i}"] = NEWP[a][f"{s}_q{i}"] * sc
        if a == "C1":
            NEWP[a][f"{s}_h1"] = NEWP[a][f"{s}_q1"] + NEWP[a][f"{s}_q2"]
        else:
            NEWP[a][f"{s}_h1"] = np.minimum(NEWP[a][f"{s}_h1"], full * .98)
        NEWP[a][f"{s}_h2"] = np.maximum(full - NEWP[a][f"{s}_h1"], .003)
    X.log("periods", s)
PHP = {a: {p: Y["PH"][p].copy() for p in PP} for a in NEWP}
for mth in SM:
    te = (ym == mth).values; fx = X.sub(FX, te)
    for a in NEWP:
        PH = phis_for(bun[mth]["Dd"], fx, {p: NEWP[a][p][te] for p in PP}, dmp[te], PP)
        for p in PP:
            PHP[a][p][te] = PH[p]


# ------------------------------------------------------------------ scoring on box scores
@njit(cache=False)
def _ladder(mu, phi, G, K):
    """calibrated CDF at k = 0..K for negative binomial rows"""
    n = len(mu); out = np.zeros((n, K + 1))
    for i in range(n):
        m = max(mu[i], .003); ph = max(phi[i], 1.02); r = m / (ph - 1); p = 1 - 1 / ph; t = np.exp(-r * np.log(ph)); f = 0.
        for k in range(K + 1):
            f += t; t *= (k + r) / (k + 1) * p
            x = min(max(f, 0.), 1.) * 50; j = min(int(x), 49); a = x - j
            out[i, k] = G[i, j] * (1 - a) + G[i, j + 1] * a
    return out


def kmax(s):
    base_ = {"pts": 80, "reb": 36, "ast": 30, "fg3m": 18, "stl": 12, "blk": 12, "tov": 16, "pra": 115, "pr": 100, "pa": 100, "ra": 50, "stocks": 18}
    if s in base_:
        return base_[s]
    return {"pts": 55, "reb": 24, "ast": 20, "fg3m": 12}[s.split("_")[0]]


keep_rows = played & np.isin(rows.src.values, [1, 2, 4, 5]) & SM_mask & np.isfinite(Y["mp"])
SEL = np.flatnonzero(keep_rows)
dsel = D.values[SEL]; SE = rows.season.values[SEL]; daycode = pd.factorize(dsel)[0]
dts = pd.to_datetime(dsel)
PER = {"2024-25": SE == "2024-25", "2025-26 dev": (SE == "2025-26") & (dts <= pd.Timestamp("2026-01-31")), "dev": dts <= pd.Timestamp("2026-01-31"),
       "val": (dts > pd.Timestamp("2026-01-31")) & (dts < END), "test": dts >= END}


def ci(diff, mask):
    d = diff[mask]; k = daycode[mask]
    if len(d) < 200:
        return np.nan, np.nan, np.nan
    u, inv = np.unique(k, return_inverse=True)
    s = np.bincount(inv, d - d.mean()); G = len(u)
    se = np.sqrt((s ** 2).sum() * G / max(G - 1, 1)) / len(d)
    return d.mean(), d.mean() - 1.96 * se, d.mean() + 1.96 * se


def metrics(s, mu, ph, month_key, lines):
    n = len(SEL); K = kmax(s); ys = y[s].values[SEL]; ys_ = np.nan_to_num(ys)
    ae = np.full(n, np.nan); cr = ae.copy(); ll = ae.copy(); P = np.full((n, lines.shape[1]), np.nan)
    good = np.isfinite(mu) & np.isfinite(ph) & ~np.isnan(ys)
    for mth in SM:
        g = np.flatnonzero(good & (month_key == mth))
        if not len(g):
            continue
        for a in range(0, len(g), 8000):
            q = g[a:a + 8000]
            Gm = X.calrows(bun[mth]["Dd"], s, mu[q])
            Fk = _ladder(X.f32(mu[q]), X.q3(ph[q]), np.ascontiguousarray(Gm, float), K)
            med = np.argmax(Fk >= .5, axis=1); med[Fk[:, -1] < .5] = K
            ae[q] = np.abs(med - ys_[q])
            cr[q] = ((Fk[:, :-1] - (np.arange(K)[None, :] >= ys_[q][:, None])) ** 2).sum(1)
            L = lines[q]
            pr = 1 - np.take_along_axis(Fk, np.minimum(np.floor(L).astype(int), K), 1)
            P[q] = pr
            v = ys_[q][:, None] > L; p = np.clip(pr, .003, .997)
            ll[q] = -np.where(v, np.log(p), np.log(1 - p)).mean(1)
    return ae, cr, ll, P, ys


def slope(P, ys, L, mask):
    m = mask & np.isfinite(P[:, 0])
    if m.sum() < 500:
        return np.nan
    v = (ys[m][:, None] > L[m]).ravel() * 1.
    return X.logit_fit(X.lgt(P[m].ravel()), v, 1e-6)[1]


mk = np.array(list(ym.iloc[SEL]), dtype=object)


def lines_for(s, mu):
    off = (-3, -1, 0, 1, 3) if s in ("pts", "pra", "pr", "pa") else (-1, 0, 1)
    return np.maximum(np.floor(np.nan_to_num(mu))[:, None] + np.array(off), 0) + .5


res = []
# minutes
ym_ = ymin[SEL]
e0 = np.abs(Y["mp"][SEL] - ym_)
for a in NEW:
    e1 = np.abs(NEW[a]["mp"][SEL] - ym_)
    for pn, m in PER.items():
        if m.sum() < 200:
            continue
        d, lo, hi = ci(e1 - e0, m)
        res.append(dict(arm=a, stat="min", period=pn, n=int(m.sum()), mae_base=e0[m].mean(), mae_new=e1[m].mean(), d_mae=d, mae_lo=lo, mae_hi=hi))


def score(s, base_mu, base_ph, arms):
    L = lines_for(s, base_mu)
    b = metrics(s, base_mu, base_ph, mk, L)
    for a, (mu, ph) in arms.items():
        z = metrics(s, mu, ph, mk, L)
        ok = np.isfinite(b[0]) & np.isfinite(z[0])
        for pn, m in PER.items():
            m = m & ok
            if m.sum() < 200:
                continue
            r = dict(arm=a, stat=s, period=pn, n=int(m.sum()))
            for nm, i in (("mae", 0), ("crps", 1), ("ll", 2)):
                d, lo, hi = ci(z[i] - b[i], m)
                r.update({nm + "_base": b[i][m].mean(), nm + "_new": z[i][m].mean(), "d_" + nm: d, nm + "_lo": lo, nm + "_hi": hi})
            r.update(slope_base=slope(b[3], b[4], L, m), slope_new=slope(z[3], z[4], L, m))
            res.append(r)


for s in M8 + ["pr", "pa", "ra"]:
    score(s, Y["MU"][s][SEL], Y["PH"][s][SEL], {a: (NEW[a]["MU"][s][SEL], NEW[a]["PH"][s][SEL]) for a in NEW})
    X.log("scored", s)
emit("box_main", res)
res_main = res; res = []
for p in PP:
    score(p, Y["MU"][p][SEL], Y["PH"][p][SEL], {a: (NEWP[a][p][SEL], PHP[a][p][SEL]) for a in NEWP})
X.log("scored periods")
emit("box_period", res)
res_per = res

# summary against the rule
summ = []
R = pd.DataFrame(res_main + res_per)
for a in list(NEW) + list(NEWP):
    per = a in NEWP; setn = PP if per else M8
    for pn in PER:
        z = R[(R.arm == a) & (R.period == pn) & R.stat.isin(setn)]
        if not len(z):
            continue
        mm = R[(R.arm == a) & (R.period == pn) & (R.stat == "min")]
        summ.append(dict(arm=a, period=pn, stats=len(z), crps_better=int((z.crps_hi < 0).sum()), crps_worse=int((z.crps_lo > 0).sum()), mean_rel_crps_pct=float((z.d_crps / z.crps_base).mean() * 100),
                         mean_rel_mae_pct=float((z.d_mae / z.mae_base).mean() * 100), mean_d_ll=float(z.d_ll.mean()), ll_better=int((z.ll_hi < 0).sum()), ll_worse=int((z.ll_lo > 0).sum()),
                         min_d_mae=float(mm.d_mae.iloc[0]) if len(mm) else None, min_rel_pct=float((mm.d_mae / mm.mae_base).iloc[0] * 100) if len(mm) else None,
                         min_lo=float(mm.mae_lo.iloc[0]) if len(mm) else None, min_hi=float(mm.mae_hi.iloc[0]) if len(mm) else None))
emit("summary", summ)

# ------------------------------------------------------------------ C5: late availability minutes, added against multiplied
try:
    lm = X.q(c, f"SELECT game_date d, player_id pid, cut, e_min FROM nba_research.x2_late_minutes WHERE cut IN ('std','t30'){wd}")
    lm["d"] = pd.to_datetime(lm.d); lm = lm.drop_duplicates(["d", "pid", "cut"]).pivot(index=["d", "pid"], columns="cut", values="e_min").reset_index()
    z = pd.DataFrame(dict(d=D.values[SEL], pid=rows.pid.values[SEL])).merge(lm, on=["d", "pid"], how="left")
    have = z["std"].notna().values & z["t30"].notna().values
    m0_ = Y["mp"][SEL]
    add = np.clip(m0_ + (z.t30.values - z["std"].values), 0, 48); rat = m0_ * np.clip(z.t30.values / np.maximum(z["std"].values, 1), .5, 1.8)
    E = {"v22": np.abs(m0_ - ym_), "additive": np.abs(add - ym_), "ratio": np.abs(rat - ym_)}
    o = []
    for pn, m in PER.items():
        m = m & have
        if m.sum() < 200:
            continue
        for a, b in (("additive", "v22"), ("ratio", "v22"), ("additive", "ratio")):
            d, lo, hi = ci(E[a] - E[b], m)
            o.append(dict(period=pn, first=a, second=b, n=int(m.sum()), mae_first=E[a][m].mean(), mae_second=E[b][m].mean(), d=d, lo=lo, hi=hi))
    emit("c5_late_minutes", o)
except Exception:
    emit("c5_error", [dict(error=traceback.format_exc()[-1500:])])

# ------------------------------------------------------------------ second step: posted regular lines, Under side
try:
    lo_d = "2026-07-01" if STAGE == "test" else ("2026-01-01" if STAGE == "sample" else "2024-12-01")
    hi_d = "2030-01-01" if STAGE == "test" else str(END.date())
    L, cover = load_legs(lo_d, hi_d, SM_mask)
    emit("legs_cover", [cover])
    lmonth = np.array(list(ym.iloc[L.i.values]), dtype=object)
    arms = ["BASE"] + list(NEW) + list(NEWP)
    PU = {a: np.full(len(L), np.nan) for a in arms}
    for (s, mth), g in L.groupby([L["prop"], pd.Series(lmonth)]):
        if mth not in SM:
            continue
        q = g.index.values; i = g.i.values; ln = g.line.values.astype(float)
        for a in arms:
            if s in PP:
                if a in NEWP:
                    mu, ph = NEWP[a][s][i], PHP[a][s][i]
                else:
                    mu, ph = Y["MU"][s][i], Y["PH"][s][i]
            else:
                if a in NEW:
                    mu, ph = NEW[a]["MU"][s][i], NEW[a]["PH"][s][i]
                else:
                    mu, ph = Y["MU"][s][i], Y["PH"][s][i]
            ov, un, pu_ = X.price(s, X.f32(mu), X.q3(ph), ln, X.calrows(bun[mth]["Dd"], s, mu))
            PU[a][q] = un / np.maximum(ov + un, 1e-9)
    o = []
    brng = np.random.default_rng(9)

    def top(x, a, n):
        z = x.assign(sc=PU[a][x.index.values]).dropna(subset=["sc"]).sort_values(["d", "sc"], ascending=[True, False], kind="stable").drop_duplicates(["d", "pid"])
        return z[z.groupby("d").cumcount() < n]
    for (app, per), x0 in L.groupby(["app", "period"]):
        pools = [("all", x0), ("half", x0[~x0.whole]), ("whole", x0[x0.whole])]
        if per == "test":
            pools += [("open", x0[x0.open]), ("open_half", x0[x0.open & ~x0.whole]), ("open_whole", x0[x0.open & x0.whole])]
        for pool, x in pools:
            if len(x) < (200 if pool.startswith("open") else 500) or x.d.nunique() < 15:
                continue
            days = np.sort(x.d.unique())
            for n in (10, 20):
                Tn = {a: top(x, a, n) for a in arms}
                agg = {}
                for a, z in Tn.items():
                    g = z.assign(g=z.won.notna() * 1., w=z.won.fillna(0), c=1.).groupby("d")[["w", "g", "ret", "c"]].sum().reindex(days).fillna(0)
                    agg[a] = g.values
                ii = brng.integers(0, len(days), (2000, len(days)))
                sb = agg["BASE"][ii].sum(1)
                hb = sb[:, 0] / np.maximum(sb[:, 1], 1); rb = sb[:, 2] / np.maximum(sb[:, 3], 1)
                for a, z in Tn.items():
                    v = agg[a].sum(0); s_ = agg[a][ii].sum(1)
                    dh = s_[:, 0] / np.maximum(s_[:, 1], 1) - hb; dr = s_[:, 2] / np.maximum(s_[:, 3], 1) - rb
                    hit = v[0] / max(v[1], 1); roi = v[2] / max(v[3], 1)
                    bb = agg["BASE"].sum(0)
                    o.append(dict(app=app, period=per, pool=pool, avail=("side availability unverified" if per != "test" else "open (status P)" if pool.startswith("open") else "open or unknown (P, U)"), top=n, arm=a, legs=len(z), days=len(days), hit=hit, roi=roi, d_hit=hit - bb[0] / max(bb[1], 1), hit_lo=np.quantile(dh, .025), hit_hi=np.quantile(dh, .975),
                                  d_roi=roi - bb[2] / max(bb[3], 1), roi_lo=np.quantile(dr, .025), roi_hi=np.quantile(dr, .975),
                                  same_legs=len(z.merge(Tn["BASE"][["d", "pid", "prop"]], on=["d", "pid", "prop"])) / max(len(z), 1)))
    for pool in ("all", "half", "whole") + (("open", "open_half", "open_whole") if STAGE == "test" else ()):
        emit("lines_" + pool, [r for r in o if r["pool"] == pool])
except Exception:
    emit("lines_error", [dict(error=traceback.format_exc()[-1800:])])
X.log("DONE")
