#!/usr/bin/env python3
"""X2 DEFENSE FAMILY TEST (research only). One pre-declared test of 'low-count defense props picked by recent hit rate'.
Reads nba_research.x2_legs / x2_signals_player, nba_stats game logs, nba_market.board_snapshots ('close').
Writes ONLY nba_research.x2_defense_legfacts and nba_research.x2_defense_out. No simulated pulls.

RULES FIXED BEFORE THE RUN
  universe : steals, blocks, stocks; won not null; playable; line_type not promo / PrizePicks 'alternate'; regular season; a price
             exists (PrizePicks goblin/demon use mult_model); Betr regular lines only (no leg prices). Apps PP, UD, Sleeper, Fliff, Betr.
  gate     : at least 10 games logged strictly before the date (logs from 2023-10-01).
  rank     : hr10 desc, then hr_season desc, then price desc, then name. Both sides.
  slips    : top 6, one leg per game, 2-pick all-or-nothing, chunks (1,2)(3,4)(5,6), an incomplete chunk is dropped.
  periods  : 2024-25, 2025-26, 26A (to Nov 8), 26B (Nov 9-30), 26C (December).
  pricing  : research_x2_pricing conservative (Sleeper/Betr also central); Underdog scaled to the table in force on the date.
The 2026-27 Sleeper / Fliff windows are where the pattern was found: they are NOT untouched data.
"""
import os
import time

import numpy as np
import pandas as pd

import nba_names as NN
import research_x2_pricing as PR

T0 = time.time()
DEF = ("steals", "blocks", "stocks")
NEIGH = ("turnovers", "oreb")
APPS = ("prizepicks", "underdog", "sleeper", "fliff", "betr")
REG = {"2024-25": ("2024-10-22", "2025-04-13"), "2025-26": ("2025-10-21", "2026-04-12"), "2026-27": ("2026-10-20", "2027-04-11")}
PERIODS = ("2425", "2526", "26A", "26B", "26C")
GROUPS = {"2425": ["2425"], "2526": ["2526"], "26A": ["26A"], "26B": ["26B"], "26C": ["26C"], "26BC": ["26B", "26C"],
          "2627": ["26A", "26B", "26C"], "ALL": list(PERIODS)}
STRUCT = {"prizepicks": (("power", 2), ("power", 3), ("flex", 3), ("flex", 4)),
          "underdog": (("standard", 2), ("standard", 3), ("flex", 3), ("flex", 4)),
          "sleeper": (("max", 2), ("max", 3), ("flex", 3), ("flex", 4)),
          "fliff": (("max", 2), ("max", 3)),
          "betr": (("perfect", 2), ("perfect", 3), ("dynamic", 3), ("dynamic", 4))}
OUT = []


def log(m):
    print(f"[{time.time() - T0:5.0f}s] {m}", flush=True)


def emit(section, line):
    OUT.append((section, len(OUT), line))
    print(f"{section}| {line}", flush=True)


def f(x, d=1, pct=True):
    if x is None or not np.isfinite(x):
        return "-"
    return f"{100 * x:.{d}f}" if pct else f"{x:.{d}f}"


def period_of(date, season):
    if season == "2024-25":
        return "2425"
    if season == "2025-26":
        return "2526"
    return "26A" if date <= "2026-11-08" else "26B" if date <= "2026-11-30" else "26C"


def ud_scale(date, structure, n):
    """payout table in force on the date / today's table, per hit tier {misses: factor}."""
    old = date < "2026-02-20"
    if structure == "standard":
        return {0: (3 / 3.5 if n == 2 and old else 6 / 6.5 if n == 3 and old else 1.0)}
    if n == 3:
        return {0: 3 / 3.25 if old else 1.0, 1: 1 / 1.09 if old else 1.0}
    if n == 4 and date < "2026-07-30":
        return {0: 6 / 7.2, 1: 1.5 / 1.4}
    return {}


# ------------------------------------------------------------------ data
def load():
    import psycopg
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)

    def q(sql, p=None):
        with conn.cursor() as cur:
            cur.execute(sql, p)
            return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])

    legs = q("""SELECT game_date::text d, season, app, player_id, name_key, prop, line::float8 line, side, line_type, mult::float8 mult,
                  mult_model::float8 mult_model, team, game_id, mins_to_tip::float8 mtt, won, void, void_reason, p_mkt::float8 p_mkt,
                  hr10::float8 hr10, hr20::float8 hr20, hr_season::float8 hr_season, min10::float8 min10, gp
                FROM nba_research.x2_legs WHERE prop = ANY(%s) AND app = ANY(%s) AND playable AND line_type <> 'promo'""",
             (list(DEF + NEIGH), list(APPS)))
    logs = q("""SELECT replace(player_id, 'nba_', '') player_id, game_date::text d FROM nba_stats.player_game_log WHERE game_date >= '2023-10-01'
                UNION SELECT replace(player_id, 'nba_', ''), game_date::text FROM nba_stats.player_game_log_postseason WHERE game_date >= '2023-10-01'""")
    sig = q("""SELECT game_date::text d, player_id::text pid, starter_share_l10::float8 st, opp_pace_l10::float8 pace
               FROM nba_research.x2_signals_player""")
    close = q("""SELECT game_date::text d, bookmaker book, market_key, player, side, line::float8 line, multiplier::float8 multiplier,
                   snapshot_ts, fetched_at, commence_time, event_id FROM nba_market.board_snapshots
                 WHERE snapshot_label='close' AND bookmaker = ANY(%s) AND market_key = ANY(%s) AND line IS NOT NULL""",
              (["prizepicks", "underdog", "sleeper", "betr", "betr_us_dfs", "fliff"],
               [f"player_{m}{s}" for m in ("steals", "blocks", "blocks_steals") for s in ("", "_alternate")]))
    conn.close()
    return legs, logs, sig, close


def prepare(legs, logs, sig):
    a = legs
    for c in ("line", "mult", "mult_model", "mtt", "won", "p_mkt", "hr10", "hr20", "hr_season", "min10", "gp"):
        a[c] = pd.to_numeric(a[c], errors="coerce").astype(float)
    a = a[[REG[s][0] <= d <= REG[s][1] for d, s in zip(a.d, a.season)]].copy()
    a["per"] = [period_of(d, s) for d, s in zip(a.d, a.season)]
    a["line"] = a.line.round(2)
    m = a.mult.copy()
    pp = (a.app == "prizepicks") & a.line_type.isin(["goblin", "demon"])
    m[pp & m.isna()] = a.mult_model[pp & m.isna()]
    m[(a.app == "betr") & (a.line_type == "regular")] = 1.0
    m[(a.app == "betr") & (a.line_type != "regular")] = np.nan
    m[(a.app == "prizepicks") & (a.line_type == "alternate")] = np.nan
    a["m"] = m
    # decimal price per leg (reporting convention) and per-leg break-even of the 2-pick
    fac = a.app.isin(["prizepicks", "underdog", "betr"])
    a["dec"] = np.where(fac, a.m * 1.7857, a.m)
    ud_old = (a.app == "underdog") & (a.d < "2026-02-20")
    table = np.select([a.app.isin(["prizepicks", "betr"]), ud_old, a.app == "underdog"], [3.0, 3.0, 3.5], 1.0)
    a["be"] = 1.0 / (np.sqrt(table) * a.m)
    days = {p: np.sort(pd.to_datetime(g.d).values) for p, g in logs.groupby("player_id")}
    dd = pd.to_datetime(a.d).values
    a["pid"] = a.player_id.map(lambda v: "" if pd.isna(v) else str(int(v)))
    a["n_prior"] = [int(np.searchsorted(days[p], x)) if p in days else 0 for p, x in zip(a.pid, dd)]     # log ids are text
    a = a.merge(sig.drop_duplicates(["d", "pid"]), on=["d", "pid"], how="left")
    a["gkey"] = a.game_id.fillna(a.team).fillna(a.name_key)
    return a.reset_index(drop=True)


# ------------------------------------------------------------------ statistics
def boot(day, num, den=None, B=2000, seed=7):
    """day-block bootstrap of sum(num)/sum(den). -> (lo, hi)."""
    if not len(num):
        return np.nan, np.nan
    _, i = np.unique(day, return_inverse=True)
    N = np.bincount(i, weights=num)
    D = np.bincount(i, weights=np.ones(len(num)) if den is None else den)
    s = np.random.default_rng(seed).integers(0, len(N), (B, len(N)))
    r = N[s].sum(1) / D[s].sum(1)
    return float(np.quantile(r, .025)), float(np.quantile(r, .975))


def risk(day, ret):
    """metrics of one slip list. day: date strings, ret: payout multiples (stake 1)."""
    if not len(ret):
        return None
    pnl = ret - 1
    u, i = np.unique(day, return_inverse=True)
    dp = np.bincount(i, weights=pnl)
    cum = np.concatenate([[0.0], np.cumsum(dp)])
    peak = np.maximum.accumulate(cum)
    streak = best_s = drought = best_d = 0
    top = 0.0
    for k, x in enumerate(dp):
        streak = streak + 1 if x < -1e-9 else 0
        best_s = max(best_s, streak)
        if cum[k + 1] > top + 1e-9:
            top, drought = cum[k + 1], 0
        else:
            drought += 1
        best_d = max(best_d, drought)
    keep = ~np.isin(i, np.argsort(dp)[::-1][:3])
    lo, hi = boot(day, pnl)
    return dict(slips=len(ret), days=len(u), roi=float(pnl.mean()), lo=lo, hi=hi, profit=float(pnl.sum()),
                ld=int((dp < -1e-9).sum()), lds=float((dp < -1e-9).mean()), streak=best_s, dd=float((peak - cum).max()),
                drought=best_d, ex3=float(pnl[keep].mean()) if keep.any() else np.nan)


# ------------------------------------------------------------------ slips
def ordered(a, rank, mirror=False):
    """universe sorted by date then the fixed rank."""
    s = a[a[rank].notna()].copy()
    s["_r"] = -s[rank] if mirror else s[rank]
    s["_h"] = -s.hr_season.fillna(.5) if mirror else s.hr_season.fillna(.5)
    return s.sort_values(["d", "_r", "_h", "dec", "name_key", "prop", "line", "side"],
                         ascending=[True, False, False, False, True, True, True, True], kind="stable")


def top_per_day(dates, games, order, K):
    """first K rows of each day in `order`, one per game. -> {date: [row positions]}"""
    out, used = {}, {}
    for i in order:
        d = dates[i]
        lst = out.setdefault(d, [])
        if len(lst) >= K:
            continue
        u = used.setdefault(d, set())
        if games[i] in u:
            continue
        u.add(games[i])
        lst.append(i)
    return out


def chunks(picks, n):
    return [(d, l[j:j + n]) for d, l in sorted(picks.items()) for j in range(0, len(l) - n + 1, n)]


class Pricer:
    def __init__(self, s, app):
        self.app = app
        self.d = s.d.values
        self.legs = [dict(line_type=("standard" if lt not in ("goblin", "demon") else lt), mult=float(m),
                          side="more" if sd == "O" else "less", game_id=g, team=t, player=p, kind="fantasy")
                     for lt, m, sd, g, t, p in zip(s.line_type, s.m, s.side, s.gkey, s.team, s.name_key)]
        self.void = s.void.fillna(False).astype(bool).values
        self.cache = {}

    def pay(self, idx, won, structure, mode="conservative"):
        res = tuple("void" if self.void[i] else ("hit" if won[i] == 1 else "miss") for i in idx)
        key = (tuple(idx), res, structure, mode)
        v = self.cache.get(key)
        if v is None:
            v = PR.slip_payout(self.app, structure, [self.legs[i] for i in idx], list(res), mode)
            if self.app == "underdog" and v > 1:
                v *= ud_scale(self.d[idx[0]], structure, len(idx)).get(res.count("miss"), 1.0)
            self.cache[key] = v
        return v

    def run(self, slips, won, structure, mode="conservative"):
        day = np.array([d for d, _ in slips])
        ret = np.array([self.pay(l, won, structure, mode) for _, l in slips], float)
        return day, ret


def build(a, app, rank="hr10", gate="prior", lines="all", mirror=False, voids=False):
    u = a[(a.app == app) & a.prop.isin(DEF) & a.m.notna()]
    if not voids:
        u = u[u.won.notna()]
    else:
        u = u[u.won.notna() | (u.void == True)]
    if gate == "prior":
        u = u[u.n_prior >= 10]
    elif gate == "season":
        u = u[u.gp >= 10]
    if lines == "regular":
        u = u[u.line_type == "regular"]
    return ordered(u, rank, mirror).reset_index(drop=True)


def row_metrics(name, day, ret, perof):
    """one line per period group."""
    per = np.array([perof[d] for d in day])
    res = {}
    for g, ps in GROUPS.items():
        m = np.isin(per, ps)
        res[g] = risk(day[m], ret[m])
    return res


def mline(r, slate):
    return (f"slips={r['slips']} spd={f(r['slips'] / max(slate, 1), 2, False)} roi={f(r['roi'])} ci=[{f(r['lo'])},{f(r['hi'])}] "
            f"profit={f(r['profit'], 1, False)} losedays={r['ld']}/{r['days']}({f(r['lds'], 0)}%) streak={r['streak']} "
            f"maxdd={f(r['dd'], 1, False)} drought={r['drought']} ex3={f(r['ex3'])}")


# ------------------------------------------------------------------ 1. leg facts
def leg_facts(a):
    u = a[a.won.notna()].copy()
    u["ret"] = u.won * u.dec - 1
    rows = []
    keys = ["app", "season", "prop", "side", "line", "line_type"]
    for k, g in u.groupby(keys):
        pr = g[g.ret.notna()]
        lo, hi = boot(pr.d.values, pr.ret.values, B=600) if len(pr) >= 100 else (np.nan, np.nan)
        pm = g[g.p_mkt.notna()]
        rows.append(k + (len(g), g.won.mean(), pr.dec.mean(), (1 / pr.dec).mean(), pr.ret.mean(), lo, hi, len(pr),
                         pm.p_mkt.mean(), pm.won.mean(), 1 - len(pm) / len(g)))
    F = pd.DataFrame(rows, columns=keys + ["legs", "hit", "price", "be_single", "roi", "lo", "hi", "priced", "p_mkt", "hit_priced",
                                          "unpriced"])
    # summary: app x season x prop x side over all lines
    for (app, se, prop, side), g in u.groupby(["app", "season", "prop", "side"]):
        pr = g[g.ret.notna()]
        pm = g[g.p_mkt.notna() & g.dec.notna()]
        lo, hi = boot(pr.d.values, pr.ret.values, B=600)
        emit("LEGSUM", f"{app} {se} {prop} {side} n={len(g)} hit={f(g.won.mean())} price={f(pr.dec.mean(), 2, False)} "
             f"roi={f(pr.ret.mean())} [{f(lo)},{f(hi)}] p_mkt={f(pm.p_mkt.mean())} be_at_priced={f((1 / pm.dec).mean())} "
             f"hit_priced={f(pm.won.mean())} unpriced={f(g.p_mkt.isna().mean(), 0)}")
    for (app, side), g in u[u.prop.isin(DEF)].groupby(["app", "side"]):
        pr = g[g.ret.notna()]
        lo, hi = boot(pr.d.values, pr.ret.values, B=600)
        emit("LEGSIDE", f"{app} DEF {side} n={len(pr)} hit={f(pr.won.mean())} roi={f(pr.ret.mean())} [{f(lo)},{f(hi)}]")
    big = F[(F.priced >= 300) & (F.line_type == "regular")]
    for r in big.sort_values(["app", "prop", "side", "line", "season"]).itertuples():
        emit("LEGLINE", f"{r.app} {r.season} {r.prop} {r.side} {r.line} n={r.legs} hit={f(r.hit)} price={f(r.price, 2, False)} "
             f"roi={f(r.roi)} [{f(r.lo)},{f(r.hi)}] p_mkt={f(r.p_mkt)} unpriced={f(r.unpriced, 0)}")
    return F


# ------------------------------------------------------------------ 2. selection by hit rate (leg level)
def selection(a, rng):
    for app in APPS:
        u = build(a, app)
        if not len(u):
            continue
        base = u.copy()
        base["ret"] = base.won * base.dec - 1
        grp = base.groupby(["d", "prop", "side", "line_type", base.dec.round(1)]).indices
        W = base.won.values.astype(float)
        sh = np.tile(W, (200, 1))
        for idx in grp.values():
            if len(idx) > 1:
                for s in range(200):
                    sh[s, idx] = W[rng.permutation(idx)]
        dates, names = base.d.values, base.name_key.values
        for rank, mirror in (("hr10", False), ("hr20", False), ("hr10", True), ("hr20", True)):
            o = ordered(u, rank, mirror).index.values
            for K in (2, 4, 6, 8, 10, 12):
                picks = top_per_day(dates, names, o, K)          # one row per player per day at leg level
                sel = np.array([i for l in picks.values() for i in l], int)
                for g, ps in GROUPS.items():
                    s = sel[np.isin(base.per.values[sel], ps)]
                    if not len(s):
                        continue
                    ret = base.ret.values[s]
                    lo, hi = boot(dates[s], ret, B=600)
                    pl = (sh[:, s] * base.dec.values[s] - 1).mean(1)
                    allm = np.isin(base.per.values, ps)
                    emit("SEL", f"{app} {'mirror_' if mirror else ''}{rank} K={K} {g} n={len(s)} hit={f(base.won.values[s].mean())} "
                         f"roi={f(ret.mean())} [{f(lo)},{f(hi)}] alldef_roi={f(base.ret.values[allm].mean())} "
                         f"placebo_mean={f(pl.mean())} p={f((1 + (pl >= ret.mean()).sum()) / 201, 3, False)}")
                    if K == 6 and not mirror:
                        for sd in ("O", "U"):
                            t = s[base.side.values[s] == sd]
                            if len(t):
                                emit("SELSIDE", f"{app} {rank} K=6 {g} side={sd} n={len(t)} hit={f(base.won.values[t].mean())} "
                                     f"roi={f(base.ret.values[t].mean())}")


# ------------------------------------------------------------------ 3. pre-registered slips
def prereg(a, rng):
    keep = {}
    for app in APPS:
        u = build(a, app)
        if not len(u):
            continue
        st = STRUCT[app][0]
        picks = top_per_day(u.d.values, u.gkey.values, range(len(u)), 6)
        slips = chunks(picks, 2)
        P = Pricer(u, app)
        won = u.won.values
        perof = dict(zip(u.d, u.per))
        day, ret = P.run(slips, won, st[0])
        sel = np.array([i for l in picks.values() for i in l], int)
        keep[app] = dict(u=u, sel=sel, day=day, ret=ret, slips=slips, perof=perof)
        real = row_metrics(app, day, ret, perof)
        # placebo: outcomes shuffled within day x prop x side x line_type x price bucket
        grp = u.groupby(["d", "prop", "side", "line_type", u.dec.round(1)]).indices
        groups = [v for v in grp.values() if len(v) > 1]
        pl = []
        for s in range(200):
            w = won.copy()
            for idx in groups:
                w[idx] = won[rng.permutation(idx)]
            pl.append(P.run(slips, w, st[0])[1])
        pl = np.array(pl)
        # random-leg control: same universe, same construction, random order
        by_day = list(u.groupby("d").indices.values())
        games = u.gkey.values
        dates = u.d.values
        rnd = []
        for seed in range(500):
            g2 = np.random.default_rng(1000 + seed)
            order = np.concatenate([v[g2.permutation(len(v))][:80] for v in by_day])
            rnd.append(P.run(chunks(top_per_day(dates, games, order, 6), 2), won, st[0]))
        per = np.array([perof[d] for d in day])
        for g, ps in GROUPS.items():
            r = real[g]
            if r is None:
                continue
            m = np.isin(per, ps)
            x = (pl[:, m] - 1).mean(1)
            rr = []
            for rd, rv in rnd:
                mm = np.isin(np.array([perof[d] for d in rd]), ps)
                if mm.any():
                    rr.append((rv[mm] - 1).mean())
            rr = np.array(rr)
            slate = len({d for d in u.d if perof[d] in ps})
            emit("PREREG", f"{app} {st[0]}{st[1]} {g} {mline(r, slate)} placebo_mean={f(x.mean())} "
                 f"placebo_p={f((1 + (x >= r['roi']).sum()) / 201, 3, False)} rand_mean={f(rr.mean())} rand_p95={f(np.quantile(rr, .95))} "
                 f"rand_p={f((1 + (rr >= r['roi']).sum()) / (len(rr) + 1), 3, False)} legs_hit={f(u.won.values[sel[np.isin(u.per.values[sel], ps)]].mean())}")
        if app in ("sleeper", "betr"):
            dc, rc = P.run(slips, won, st[0], "central")
            for g, r in row_metrics(app, dc, rc, perof).items():
                if r:
                    emit("CENTRAL", f"{app} {st[0]}{st[1]} {g} roi={f(r['roi'])} [{f(r['lo'])},{f(r['hi'])}]")
        # sensitivities
        for label, kw in (("gate_season_gp10", dict(gate="season")), ("gate_none", dict(gate="none")),
                          ("regular_only", dict(lines="regular")), ("voids_in_pool", dict(voids=True)),
                          ("mirror_low_hr", dict(mirror=True))):
            v = build(a, app, **kw)
            if not len(v):
                continue
            sl = chunks(top_per_day(v.d.values, v.gkey.values, range(len(v)), 6), 2)
            d2, r2 = Pricer(v, app).run(sl, v.won.values, st[0])
            for g, r in row_metrics(app, d2, r2, dict(zip(v.d, v.per))).items():
                if r:
                    emit("SENS", f"{app} {label} {g} slips={r['slips']} roi={f(r['roi'])} [{f(r['lo'])},{f(r['hi'])}] maxdd={f(r['dd'], 1, False)} streak={r['streak']}")
        # neighbourhood
        cells = []
        for lines in ("all", "regular"):
            for rank in ("hr10", "hr20"):
                v = build(a, app, rank=rank, lines=lines)
                pv = Pricer(v, app)
                po = dict(zip(v.d, v.per))
                top = {K: top_per_day(v.d.values, v.gkey.values, range(len(v)), K) for K in (4, 6, 8, 10, 12)}
                for K, pk in top.items():
                    for structure, n in STRUCT[app]:
                        sl = chunks(pk, n)
                        if not sl:
                            continue
                        d2, r2 = pv.run(sl, v.won.values, structure)
                        per2 = np.array([po[d] for d in d2])
                        roi = {g: (float((r2[np.isin(per2, ps)] - 1).mean()) if np.isin(per2, ps).any() else np.nan) for g, ps in GROUPS.items()}
                        cells.append(dict(lines=lines, rank=rank, K=K, s=f"{structure}{n}", slips=len(sl), **roi))
        C = pd.DataFrame(cells)
        pers = [p for p in PERIODS if C[p].notna().any()]
        for s, g in list(C.groupby("s")) + [("ALLSTRUCT", C)]:
            allpos = (g[pers] > 0).all(axis=1)
            emit("NEIGH", f"{app} {s} cells={len(g)} pos_all_periods={f(allpos.mean(), 0)}% "
                 + " ".join(f"{p}:pos={f((g[p] > 0).mean(), 0)}%,med={f(g[p].median())}" for p in pers + ["2627", "ALL"])
                 + f" bar26={f(((g['26A'] > .30) & (g['26BC'] > .45)).mean(), 0)}%")
        for r in C[(C.lines == "all") & (C.s == f"{st[0]}{st[1]}")].itertuples(index=False):
            d = r._asdict()
            emit("CELL", f"{app} {r.rank} K={r.K} slips={r.slips} " + " ".join(f"{p}={f(C.loc[(C.lines == 'all') & (C['rank'] == r.rank) & (C.K == r.K) & (C.s == r.s), p].iloc[0])}" for p in pers + ["2627", "ALL"]))
    return keep


# ------------------------------------------------------------------ 4. pooled, overlap ; 5. mechanism
def pooled(keep):
    legs, slips = [], []
    for app, k in keep.items():
        u, sel = k["u"], k["sel"]
        s = u.iloc[sel].copy()
        base = (u.won - u.be).groupby(u.d).mean()
        s["ex"] = s.won - s.be
        s["lift"] = s.ex - s.d.map(base)
        legs.append(s)
        slips.append(pd.DataFrame(dict(app=app, d=k["day"], pnl=k["ret"] - 1, per=[k["perof"][d] for d in k["day"]])))
    L, S = pd.concat(legs, ignore_index=True), pd.concat(slips, ignore_index=True)

    def one(tag, L2, S2):
        for g, ps in GROUPS.items():
            l, s = L2[L2.per.isin(ps)], S2[S2.per.isin(ps)]
            if not len(l) or not len(s):
                continue
            for name, col in (("excess_over_be", "ex"), ("lift_vs_same_day_alldef", "lift")):
                lo, hi = boot(l.d.values, l[col].values)
                eq = l.groupby("app")[col].mean().mean()
                emit("POOL", f"{tag} {g} legs={len(l)} apps={l.app.nunique()} {name}={f(l[col].mean(), 2)} [{f(lo, 2)},{f(hi, 2)}] equal_app_wt={f(eq, 2)}")
            lo, hi = boot(s.d.values, s.pnl.values)
            emit("POOL", f"{tag} {g} slips={len(s)} slip_roi={f(s.pnl.mean())} [{f(lo)},{f(hi)}] equal_app_wt={f(s.groupby('app').pnl.mean().mean())}")

    one("ALLAPPS", L, S)
    for app in keep:
        one(f"without_{app}", L[L.app != app], S[S.app != app])
        l = L[L.app == app]
        for g, ps in GROUPS.items():
            x = l[l.per.isin(ps)]
            if len(x):
                lo, hi = boot(x.d.values, x.ex.values)
                lo2, hi2 = boot(x.d.values, x.lift.values)
                emit("APPLEG", f"{app} {g} legs={len(x)} hit={f(x.won.mean())} be={f(x.be.mean())} excess={f(x.ex.mean(), 2)} [{f(lo, 2)},{f(hi, 2)}] lift={f(x.lift.mean(), 2)} [{f(lo2, 2)},{f(hi2, 2)}]")
    # overlap
    apps = list(keep)
    for i, x in enumerate(apps):
        for y in apps[i + 1:]:
            A, B = L[L.app == x], L[L.app == y]
            common = set(keep[x]["u"].d) & set(keep[y]["u"].d)
            A, B = A[A.d.isin(common)], B[B.d.isin(common)]
            if not len(A) or not len(B):
                continue
            bp = set(zip(B.d, B.name_key))
            be = set(zip(B.d, B.name_key, B.prop, B.side, B.line))
            bs = set(zip(B.d, B.name_key, B.prop, B.side))
            da = keep[x]
            db = keep[y]
            pa = pd.Series(da["ret"] - 1).groupby(da["day"]).sum()
            pb = pd.Series(db["ret"] - 1).groupby(db["day"]).sum()
            J = pd.concat([pa, pb], axis=1, join="inner")
            ea, eb = A.groupby("d").ex.mean(), B.groupby("d").ex.mean()
            E = pd.concat([ea, eb], axis=1, join="inner")
            emit("OVERLAP", f"{x}~{y} common_days={len(common)} {x}_legs={len(A)} same_playerday={f(np.mean([(a, b) in bp for a, b in zip(A.d, A.name_key)]))}% "
                 f"same_prop_side={f(np.mean([k in bs for k in zip(A.d, A.name_key, A.prop, A.side)]))}% same_exact_leg={f(np.mean([k in be for k in zip(A.d, A.name_key, A.prop, A.side, A.line)]))}% "
                 f"corr_daily_slip_pnl={f(J.iloc[:, 0].corr(J.iloc[:, 1]), 2, False)} corr_daily_leg_excess={f(E.iloc[:, 0].corr(E.iloc[:, 1]), 2, False)}")
    for g, ps in (("2627", ["26A", "26B", "26C"]), ("ALL", list(PERIODS))):
        l = L[L.per.isin(ps)]
        uniq = len(set(zip(l.d, l.name_key, l.prop, l.side)))
        upd = len(set(zip(l.d, l.name_key)))
        W = l.groupby(["d", "app"]).ex.mean().unstack()
        C = W.corr(min_periods=20).values
        off = C[~np.eye(len(C), dtype=bool)]
        rho = float(np.nanmean(off)) if np.isfinite(off).any() else np.nan
        k = l.app.nunique()
        emit("OVERLAP", f"{g} selected_legs={len(l)} unique_player_day_prop_side={uniq} unique_player_days={upd} mean_corr_daily_excess={f(rho, 2, False)} "
             f"effective_apps={f(k / (1 + (k - 1) * max(rho, 0)), 2, False)}of{k}")
    return L


def mechanism(L, keep):
    def cut(tag, s, key):
        for k, x in s.groupby(key, observed=True):
            lo, hi = boot(x.d.values, x.ex.values, B=600)
            emit("MECH", f"{tag} {k} legs={len(x)} hit={f(x.won.mean())} be={f(x.be.mean())} excess={f(x.ex.mean(), 1)} [{f(lo)},{f(hi)}]")

    L = L.copy()
    L["ln"] = np.where(L.line <= 0.5, "0.5", np.where(L.line <= 1.5, "1.5", "2.5+"))
    L["mins"] = pd.cut(L.min10, [-1, 20, 28, 99], labels=["<20", "20-28", "28+"]).astype(str)
    L["starter"] = np.where(L.st.isna(), "na", np.where(L.st >= .5, "starter", "bench"))
    L["pace3"] = pd.qcut(L.pace, 3, labels=["slow", "mid", "fast"]).astype(str) if L.pace.notna().sum() > 30 else "na"
    L["mkt"] = np.where(L.p_mkt.notna(), "priced", "unpriced")
    L["hr"] = np.where(L.hr10 >= .999, "hr10=100", np.where(L.hr10 >= .899, "hr10=90", "hr10<90"))
    for app, s in [("ALLAPPS", L)] + [(a, L[L.app == a]) for a in keep]:
        n = len(s)
        emit("MIX", f"{app} legs={n} under={f((s.side == 'U').mean(), 0)}% line0.5={f((s.ln == '0.5').mean(), 0)}% line1.5={f((s.ln == '1.5').mean(), 0)}% "
             f"under_min<20={f(((s.side == 'U') & (s.min10 < 20)).mean(), 0)}% over_min28={f(((s.side == 'O') & (s.min10 >= 28)).mean(), 0)}% "
             f"steals={f((s['prop'] == 'steals').mean(), 0)}% blocks={f((s['prop'] == 'blocks').mean(), 0)}% stocks={f((s['prop'] == 'stocks').mean(), 0)}% "
             f"regular={f((s.line_type == 'regular').mean(), 0)}% med_price={f(s.dec.median(), 2, False)} hr10_mean={f(s.hr10.mean())} "
             f"priced={f(s.p_mkt.notna().mean(), 0)}% p_mkt={f(s[s.p_mkt.notna()].p_mkt.mean())} hit_priced={f(s[s.p_mkt.notna()].won.mean())} be_priced={f(s[s.p_mkt.notna()].be.mean())}")
        keys = ("side", "ln", "mins", "starter", "pace3", "mkt", "hr", "prop") if app == "ALLAPPS" else ("side", "mkt", "mins")
        for key in keys:
            cut(f"{app} {key}", s, key)


# ------------------------------------------------------------------ 6. availability
def availability(keep, close):
    c = close.copy()
    for col in ("snapshot_ts", "fetched_at", "commence_time"):
        c[col] = pd.to_datetime(c[col], utc=True)
    c["app"] = c.book.replace({"betr_us_dfs": "betr"})
    live = c.event_id.fillna("").str.startswith("live-")
    stamp = c.fetched_at.where(live, c.snapshot_ts)
    ev = c.event_id.where(~live, "live")
    latest = stamp.groupby([c.d, c.app, ev]).transform("max")
    c = c[stamp == latest].copy()
    c["name_key"] = c.player.map({p: NN.norm_name(p) for p in c.player.unique()})
    c["prop"] = c.market_key.str.replace("_alternate", "").str.slice(7).replace({"blocks_steals": "stocks"})
    c["sd"] = np.where(c.side.str.lower().str[:1].isin(["o", "m", "h", "y"]), "O", "U")
    c["ln"] = c.line.astype(float).round(2)
    c["mtc"] = (c.commence_time - c.snapshot_ts).dt.total_seconds() / 60
    idx = {}
    for r in c[["d", "app", "name_key", "prop", "sd", "ln", "multiplier", "mtc"]].itertuples(index=False):
        idx.setdefault((r.d, r.app, r.name_key, r.prop, r.sd), []).append((r.ln, r.multiplier, r.mtc))
    days = c.groupby("app").d.apply(set).to_dict()
    for app, k in keep.items():
        s = k["u"].iloc[k["sel"]]
        for g, ps in GROUPS.items():
            x = s[s.per.isin(ps)]
            x2 = x[x.d.isin(days.get(app, set()))]
            if not len(x):
                continue
            listed = line = same = 0
            mtc = []
            for r in x2.itertuples():
                got = idx.get((r.d, app, r.name_key, r.prop, r.side), [])
                listed += bool(got)
                hit = [v for v in got if abs(v[0] - r.line) < 1e-6]
                line += bool(hit)
                if hit:
                    mtc += [v[2] for v in hit if v[2] == v[2]][:1]
                    priced = app in ("underdog", "sleeper")
                    same += any((not priced) or (v[1] != v[1] and r.m == 1.0) or abs(v[1] - r.m) < 0.006 for v in hit)
            n = max(len(x2), 1)
            emit("AVAIL", f"{app}{'(sportsbook proxy)' if app == 'fliff' else ''} {g} selected={len(x)} on_close_days={len(x2)} player_listed={f(listed / n, 0)}% "
                 f"same_line={f(line / n, 0)}% same_line_and_price={f(same / n, 0)}% window_mins_to_tip_med={f(x.mtt.median(), 0, False)} "
                 f"close_mins_to_tip_med={f(np.median(mtc) if mtc else np.nan, 0, False)}")


# ------------------------------------------------------------------ 7. sample size
def power(keep):
    for app, k in keep.items():
        m = [(np.prod(k["u"].m.values[l]) * 3.0 if app in ("prizepicks", "betr") else np.prod(k["u"].m.values[l]) * 3.5 if app == "underdog"
              else np.prod(k["u"].m.values[l])) for _, l in k["slips"]]
        mm = float(np.median(m))
        cur = sum(1 for d, _ in k["slips"] if k["perof"][d].startswith("26"))
        for r in (0.05, 0.10):
            p = (1 + r) / mm
            need = (1.645 + 0.842) ** 2 * mm ** 2 * p * (1 - p) / r ** 2
            emit("POWER", f"{app} median_slip_mult={f(mm, 2, False)} roi={f(r, 0)}% slips_needed={need:.0f} have_all={len(k['slips'])} have_2627={cur} "
                 f"additional_vs_all={max(need - len(k['slips']), 0):.0f} additional_vs_2627={max(need - cur, 0):.0f}")


def save(F):
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn, conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_defense_out")
        cur.execute("CREATE TABLE nba_research.x2_defense_out (section text, ord int, line text)")
        cur.executemany("INSERT INTO nba_research.x2_defense_out VALUES (%s,%s,%s)", OUT)
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_defense_legfacts")
        cur.execute("""CREATE TABLE nba_research.x2_defense_legfacts (app text, season text, prop text, side text, line real, line_type text,
            legs int, hit real, price real, be_single real, roi real, lo real, hi real, priced int, p_mkt real, hit_priced real, unpriced real)""")
        rows = [tuple(None if isinstance(v, float) and not np.isfinite(v) else (v.item() if hasattr(v, "item") else v) for v in r)
                for r in F.itertuples(index=False, name=None)]
        cur.executemany("INSERT INTO nba_research.x2_defense_legfacts VALUES (" + ",".join(["%s"] * 17) + ")", rows)


def analyse(legs, logs, sig, close):
    a = prepare(legs, logs, sig)
    log(f"rows {len(a)}")
    for app in APPS:
        x = a[(a.app == app) & a.prop.isin(DEF)]
        emit("DATA", f"{app} def_rows={len(x)} graded={int(x.won.notna().sum())} priced_graded={int((x.won.notna() & x.m.notna()).sum())} "
             f"gated={int((x.won.notna() & x.m.notna() & (x.n_prior >= 10)).sum())} days={x.d.nunique()} voids={int((x.void == True).sum())}")
    rng = np.random.default_rng(12345)
    F = leg_facts(a)
    log("legfacts done")
    keep = prereg(a, rng)
    log("prereg done")
    L = pooled(keep)
    mechanism(L, keep)
    availability(keep, close)
    power(keep)
    log("pooled / mechanism / availability done")
    selection(a, rng)
    log("selection done")
    return F


if __name__ == "__main__":
    F = analyse(*load())
    save(F)
    log("saved")
