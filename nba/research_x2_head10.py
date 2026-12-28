#!/usr/bin/env python3
"""X2 HEAD10: where is the ROI ceiling and where is ROI lost. Research only, paper only, NBA.
HINDSIGHT ORACLES ARE DIAGNOSTICS, NEVER STRATEGIES. Reads nba_research / nba_market / nba_stats; writes only nba_research.x2_head10_out.
Reuses (imports, does not edit) research_x2_slate8 / slate7 loaders and official settlement.
Run: nba-research-run.yml script=research_x2_head10.py  (env PARTS=ceil,loss,calib,depth,be  G=8)."""
import json, math, os, re, sys, time, unicodedata, itertools
from functools import lru_cache
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate7 as S7  # noqa: E402
import research_x2_slate8 as S8  # noqa: E402

T0 = time.time()
G = int(os.environ.get("G", "8"))
PARTS = os.environ.get("PARTS", "ceil,loss,calib,depth,be").split(",")
APPS = ["prizepicks", "underdog", "sleeper", "fliff", "betr"]
CODE = {"prizepicks": 0, "underdog": 1, "sleeper": 2, "betr": 3, "fliff": 4}
OUT = []
CONN = None


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    OUT.append((section, json.dumps(S7.clean(r))))
    if section not in ("cell_all",):
        print("ROW", section, OUT[-1][1], flush=True)


def save():
    with CONN.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_head10_out")
        cur.execute("CREATE TABLE nba_research.x2_head10_out (id serial, section text, data jsonb)")
        with cur.copy("COPY nba_research.x2_head10_out (section, data) FROM STDIN") as cp:
            for r in OUT:
                cp.write_row(r)


def q(sql):
    for i in range(3):
        try:
            with CONN.cursor() as cur:
                cur.execute(sql)
                return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
        except Exception as ex:
            log("query retry", str(ex)[:200]); time.sleep(120)
    raise RuntimeError("query failed")


def season(d):
    return "24-25" if d < "2025-07-01" else "25-26" if d < "2026-07-01" else "26-27"


def lg(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def il(z):
    return 1 / (1 + np.exp(-z))


def norm(n):
    s = unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", s)


def norm2(n):
    s = unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode().lower().replace(".", "")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)\s*$", "", s.strip())
    return re.sub(r"[^a-z]", "", s)


MK = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "blocks": "blocks", "steals": "steals",
      "turnovers": "turnovers", "blocks_steals": "stocks", "points_rebounds": "pts_reb", "points_assists": "pts_ast",
      "rebounds_assists": "reb_ast", "points_rebounds_assists": "pra"}


# ------------------------------------------------------------------ extracts
def q_legs(a, b, disc):
    apps = ",".join(f"'{n}'" for n in CODE)
    rng_ = f"game_date>='{a}' AND game_date<'{b}'"
    L = q(f"""SELECT game_date::text d, app, name_key nk, player_id pid, prop, line::float8 line, side, mult::float8 m, team, game_id, p_mkt::float8 p_mkt
 FROM nba_research.x2_legs WHERE app IN ({apps}) AND {rng_} AND is_alt IS NOT TRUE AND line_type IN ('regular','lower_payout','higher_payout')
 AND line>0 AND playable IS NOT FALSE AND (game_date<'2026-07-01' OR (side_status=1 AND special=0 AND prediction_market IS NOT TRUE))""")
    if not len(L):
        return L
    S_ = q(f"""SELECT game_date::text d, app, name_key nk, prop, line::float8 line, side, coalesce(combo_status,status) st
 FROM nba_research.x2_settle_legs WHERE app IN ({apps}) AND {rng_}""")
    F = q(f"""SELECT f.game_date::text d, f.app code, n.name_key nk, p.prop, f.line::float8 line, f.side::text side, f.p_win::float8 p_win
 FROM nba_research.x2_final2_scores f JOIN nba_research.x2_final2_names n USING (nk_id) JOIN nba_research.x2_final2_props p USING (prop_id)
 WHERE f.app IN (0,1,2,3,4) AND f.game_date>='{a}' AND f.game_date<'{b}' AND coalesce(f.defect,0)=0 AND f.p_win IS NOT NULL""")
    F["app"] = F.code.map({c: n for n, c in CODE.items()})
    for t in (L, S_, F):
        t["line"] = t.line.round(2)
        t["side"] = t.side.str.strip()
    key = ["d", "app", "nk", "prop", "line", "side"]
    df = L.merge(S_.drop_duplicates(key), on=key).merge(F.drop(columns=["code"]).drop_duplicates(key), on=key)
    if len(df):
        df = df.drop_duplicates(["d", "app", "nk", "prop", "line", "side"])
        bad = (df.app == "prizepicks") & pd.Series([(r.d, r.nk, r.prop, r.line) in disc for r in df.itertuples()], index=df.index)
        df = df[~bad & (df.st != "N")]
    return df


def q_px(a, b):
    """baseline v2 (layer D) price with expected minutes (p1) and with ACTUAL minutes (p2, hindsight)."""
    return q(f"""WITH k AS (SELECT DISTINCT l.game_date d, l.player_id pid, l.prop, coalesce(al.prop,l.prop) bp, l.line::float8 line
 FROM nba_research.x2_legs l LEFT JOIN nba_research.x2_baseline_v2_alias al ON al.app_prop=l.prop
 WHERE l.game_date>='{a}' AND l.game_date<'{b}' AND l.is_alt IS NOT TRUE AND l.line>0 AND l.player_id IS NOT NULL AND l.playable IS NOT FALSE
 AND l.app IN ('prizepicks','underdog','sleeper','fliff','betr')),
 j AS (SELECT DISTINCT ON (k.d,k.pid,k.prop,k.line) k.d,k.pid,k.prop,k.line, v.exp_min::float8 exp_min, g.min::float8 am, v.dist, v.mean::float8 mean, v.phi, v.g
 FROM k JOIN nba_research.x2_baseline_v2_v v ON v.game_date=k.d AND v.layer='D' AND v.player_id=k.pid AND v.prop=k.bp
 LEFT JOIN nba_stats.player_game_log g ON g.game_date=k.d AND g.nba_player_id::text=k.pid::text
 WHERE v.game_date>='{a}' AND v.game_date<'{b}' ORDER BY k.d,k.pid,k.prop,k.line,(coalesce(v.status,'')='X'))
 SELECT d::text d, pid, prop, line, exp_min, am, (nba_research.x2_bv2_px(dist,mean,phi,line,g))[1:2] p1,
 CASE WHEN am>0 AND exp_min>0 AND prop NOT IN ('double_double','triple_double','to_record_a_double_double','to_record_a_triple_double','quarters_with_3+_points','quarters_with_5+_points')
 THEN (nba_research.x2_bv2_px(dist,mean*least(greatest(am/exp_min,0.05),2.5),phi,line,g))[1:2] END p2 FROM j""")


def q_close(a, b):
    """sportsbook two-sided de-vig per (day, player, prop, line): 24-25/25-26 the 'close' capture (~34 min to tip);
    26-27 has no close capture -> latest pre-tip capture per book (labelled 'latest')."""
    lab = "snapshot_label='close'" if a < "2026-07-01" else "snapshot_label IN ('window','close','routine')"
    return q(f"""WITH x AS (SELECT DISTINCT ON (game_date,bookmaker,player,mk,line,side) game_date, bookmaker, player,
 regexp_replace(regexp_replace(market_key,'^player_',''),'_alternate$','') mk, line, side, price, snapshot_ts
 FROM nba_market.board_snapshots WHERE game_date>='{a}' AND game_date<'{b}' AND {lab} AND side IN ('Over','Under') AND price IS NOT NULL
 AND (commence_time IS NULL OR snapshot_ts<commence_time)
 AND bookmaker IN ('draftkings','fanduel','betmgm','betrivers','bovada','pinnacle','novig','prophetx','williamhill_us','betonlineag','espnbet','hardrockbet','fanatics','betus','mybookieag')
 ORDER BY game_date,bookmaker,player,mk,line,side,snapshot_ts DESC, (market_key LIKE '%\\_alternate') ),
 y AS (SELECT game_date,bookmaker,player,mk,line, max(price) FILTER (WHERE side='Over') o, max(price) FILTER (WHERE side='Under') u FROM x GROUP BY 1,2,3,4,5),
 z AS (SELECT game_date,player,mk,line,(CASE WHEN o>0 THEN 100.0/(o+100) ELSE -o::float8/(-o+100) END) io,
 (CASE WHEN u>0 THEN 100.0/(u+100) ELSE -u::float8/(-u+100) END) iu FROM y WHERE o IS NOT NULL AND u IS NOT NULL AND o<>0 AND u<>0)
 SELECT game_date::text d, player, mk, line::float8 line, percentile_cont(0.5) WITHIN GROUP (ORDER BY io/(io+iu))::float8 po, count(*) nb
 FROM z WHERE io+iu BETWEEN 1.0 AND 1.25 GROUP BY 1,2,3,4""")


def game_log():
    g = q("""SELECT g.game_date::text d, g.nba_player_id::text pid, g.team_id, g.game_id, g.min::float8 mn, s.is_starter FROM nba_stats.player_game_log g
 LEFT JOIN nba_stats.player_game_starter_status s ON s.player_id=g.player_id AND s.game_id=g.game_id WHERE g.game_date>='2024-10-01'""")
    g["mn"] = g.mn.fillna(0)
    g["start"] = g.is_starter.map(lambda x: 1.0 if x in (True, 1, "1", "true", "t") else 0.0)
    g["season"] = g.d.map(season)
    info = {}
    for (se, team), t in g.groupby(["season", "team_id"]):
        days = sorted(t.d.unique())
        by = {d: x for d, x in t.groupby("d")}
        hist = {}                       # pid -> list of (team game index, minutes, start)
        for i, d in enumerate(days):
            here = by[d][by[d].mn > 0]
            present = set(here.pid)
            vac = 0.0
            for pid, h in hist.items():
                if pid not in present and i - h[-1][0] <= 10:
                    vac += float(np.mean([x[1] for x in h[-10:]]))
            gid = here.game_id.iloc[0] if len(here) else by[d].game_id.iloc[0]
            for r in here.itertuples():
                h = hist.get(r.pid, [])
                miss = i - h[-1][0] - 1 if h else (i if i else 0)
                if h and miss >= 3:
                    ret, k = "first back", 0
                else:
                    k = 1
                    ret = "normal"
                    for j in range(len(h) - 1, max(len(h) - 4, 0), -1):
                        if h[j][0] - h[j - 1][0] - 1 >= 3:
                            ret = "games 2-4 back"
                usual = float(np.mean([x[2] for x in h[-10:]])) if h else r.start
                info[(d, r.pid)] = dict(vac=vac, gid=gid, team=team, start=r.start, dstart=r.start - usual, ret=ret)
                hist.setdefault(r.pid, []).append((i, r.mn, r.start))
    # pre-game return status is also needed for players who then did not play: they are voids, left 'normal'
    vg = {}
    for v in info.values():
        vg.setdefault(v["gid"], {})[v["team"]] = v["vac"]
    for v in info.values():
        v["opp_vac"] = next((x for t, x in vg[v["gid"]].items() if t != v["team"]), 0.0)
    return info


def build_universe():
    disc_rows = S7.extract("disc", CONN)
    disc = {(r[0], r[1], r[2], float(r[3])) for r in disc_rows}
    log("disc", len(disc))
    info = game_log(); log("game log", len(info))
    parts = []
    for a, b in S8.month_starts():
        if a >= "2027-01-01":
            continue
        df = q_legs(a, b, disc)
        if not len(df):
            continue
        px = q_px(a, b)
        cl = q_close(a, b)
        df = df.merge(px, on=["d", "pid", "prop", "line"], how="left")
        c1, c2 = {}, {}
        for r in cl.itertuples():
            p = MK.get(r.mk)
            if p:
                c1[(r.d, norm(r.player), p, round(r.line, 2))] = r.po
                c2[(r.d, norm2(r.player), p, round(r.line, 2))] = r.po
        def close(r):
            k = (r.d, r.nk, r.prop, round(r.line, 2))
            v = c1.get(k, c2.get(k))
            return np.nan if v is None else (v if r.side == "O" else 1 - v)
        df["p_close"] = [close(r) for r in df.itertuples()]
        for col, src in (("pb", "p1"), ("ph", "p2")):
            df[col] = [np.nan if not isinstance(v, list) else float(v[0] if s == "O" else v[1]) for v, s in zip(df[src], df.side)]
        df = df.drop(columns=["p1", "p2"])
        inf = [info.get((d, str(int(p)) if p == p else ""), None) for d, p in zip(df.d, df.pid)]
        unknown = df.pid.isna()
        for k in ("vac", "opp_vac", "start", "dstart"):
            df[k] = [np.nan if v is None else v[k] for v in inf]
        df["ret"] = ["did not play" if v is None else v["ret"] for v in inf]
        df.loc[(df.ret == "did not play") & (unknown | df.st.isin(["W", "L"])), "ret"] = "unknown"
        parts.append(df)
        log("month", a, len(df), "close cover", round(float(df.p_close.notna().mean()), 3), "px", round(float(df.pb.notna().mean()), 3))
    U = pd.concat(parts, ignore_index=True)
    U["season"] = U.d.map(season)
    U["m"] = U.m.where(U.app.isin(["underdog", "sleeper", "fliff"]), 1.0).fillna(1.0)
    U["team"] = U.team.fillna("solo~" + U.nk)
    U["game"] = [S8.norm_game(S7.gid(x) or "solo~" + t) if isinstance(x, str) else "solo~" + t for x, t in zip(U.game_id, U.team)]
    U["played"] = U.ret != "did not play"
    U["y"] = np.where(U.st == "W", 1.0, np.where(U.st == "L", 0.0, np.nan))
    return U


# ------------------------------------------------------------------ oracle probabilities (diagnostics)
def cellrate(U, keys, prior):
    g = U.groupby(keys, observed=True).y
    w, n = g.transform("sum"), g.transform("count")
    return (w + 30 * prior) / (n + 30)


def add_oracles(U):
    U["dec"] = U.groupby(["app", "side", "season"]).p_win.transform(lambda s: pd.qcut(s.rank(method="first"), 10, labels=False))
    U["ltier"] = U.groupby(["app", "prop"]).line.transform(lambda s: pd.qcut(s.rank(method="first"), 3, labels=False) if len(s) >= 3 else 0)
    base = U.groupby(["app", "side", "season"]).y.transform("mean")
    U["o_dec"] = cellrate(U, ["app", "side", "season", "dec"], base)
    U["o_cell"] = cellrate(U, ["app", "side", "season", "prop", "ltier", "dec"], U.o_dec)
    U["o_min"] = il(lg(U.p_win) + lg(U.ph) - lg(U.pb))
    # hindsight lineup: logistic on who actually sat / started, offset = our score; fitted IN SAMPLE (ceiling)
    U["o_line"] = np.nan
    stat = np.where(U["prop"].str.contains("points|pra|pts"), "scoring", np.where(U["prop"].str.contains("reb"), "reb", np.where(U["prop"].str.contains("ast|assist"), "ast", "other")))
    U["_sg"] = stat
    for key, t in U[U.played & U.y.notna()].groupby(["season", "side", "_sg"]):
        allrows = U[U.played & (U.season == key[0]) & (U.side == key[1]) & (U._sg == key[2])]
        def X(z):
            sp = z.start.fillna(0).values
            v, o, ds = z.vac.fillna(0).values / 48, z.opp_vac.fillna(0).values / 48, z.dstart.fillna(0).values
            return np.column_stack([np.ones(len(z)), v, o, ds, sp, v * sp, v * v])
        A, y, off = X(t), t.y.values, lg(t.p_win.values)
        beta = np.zeros(A.shape[1])
        for _ in range(25):
            p = il(off + A @ beta)
            H = (A * (p * (1 - p))[:, None]).T @ A + np.eye(len(beta))
            step = np.linalg.solve(H, A.T @ (y - p) - beta)
            beta += step
            if np.abs(step).max() < 1e-6:
                break
        U.loc[allrows.index, "o_line"] = il(lg(allrows.p_win.values) + X(allrows) @ beta)
        emit("lineup_coef", season=key[0], side=key[1], stat=key[2], n=len(t), beta=[float(x) for x in beta])
    U["o_both"] = il(lg(U.o_line) + lg(U.ph) - lg(U.pb))
    return U


# ------------------------------------------------------------------ slips
STRUCTS = {"prizepicks": [("power", 2), ("power", 3), ("flex", 4)], "underdog": [("standard", 2), ("flex", 4)], "sleeper": [("max", 2)],
           "fliff": [("max", 2)], "betr": [("perfect", 2), ("flex", 4)]}


@lru_cache(maxsize=2_000_000)
def settle_sig(app, stru, sig):
    return S7.settle_c(app, stru, sig)


def settle_rows(app, stru, legs, d):
    """legs: tuples (st, team, game, mult, side)."""
    tm, gm = {}, {}
    sig = tuple((l[0], tm.setdefault(l[1], "t%d" % len(tm)), gm.setdefault(l[2], "g%d" % len(gm)), round(l[3], 3),
                 "more" if l[4] == "O" else "less") for l in legs)
    return settle_sig(app, stru, sig)


def day_slips(app, stru, k, legs, d, rng):
    """legs best first. every leg at most once, different games and teams; random pairing inside the top N."""
    left = [legs[i] for i in rng.permutation(len(legs))]
    n = ret = 0.0
    while len(left) >= k:
        slip = [left.pop(0)]
        for c in list(left):
            if len(slip) == k:
                break
            if all(c[2] != x[2] and c[1] != x[1] for x in slip):
                slip.append(c); left.remove(c)
        if len(slip) < k:
            continue
        try:
            v = settle_rows(app, stru, slip, d)
        except Exception:
            continue
        n += 1; ret += v - 1
    return n, ret


def boot(S, N, S2=None, N2=None, B=2000):
    """day-clustered bootstrap: ROI, or ROI difference against (S2,N2) on the same days."""
    rng = np.random.default_rng(3)
    ix = rng.integers(0, len(S), (B, len(S)))
    a = N[ix].sum(1) / np.maximum(S[ix].sum(1), 1e-9)
    r = N.sum() / max(S.sum(), 1e-9)
    if S2 is not None:
        a = a - N2[ix].sum(1) / np.maximum(S2[ix].sum(1), 1e-9)
        r = r - N2.sum() / max(S2.sum(), 1e-9)
    return float(r), float(np.quantile(a, .025)), float(np.quantile(a, .975))


def top_by_day(t, col, N, needplayed=False):
    """-> {day: list of leg tuples}: best value = p x mult, one leg per player."""
    v = t[col] * t.m
    if needplayed:
        t = t[t.played]; v = v[t.index]
    t = t.assign(v=v).dropna(subset=["v"]).sort_values(["d", "v", "nk", "prop", "line"], ascending=[True, False, True, True, True])
    t = t.drop_duplicates(["d", "nk"]).groupby("d").head(N)
    out = {}
    for d, st, team, game, m, side, y, pw in zip(t.d, t.st, t.team, t.game, t.m, t.side, t.y, t.p_win):
        out.setdefault(d, []).append((st, team, game, float(m), side, y, pw))
    return out


RANKERS = [  # name, column, universe filter, drop DNP
    ("ours f2.1", "p_win", None, False), ("market at build", "p_mkt", "mkt", False), ("ours (close universe)", "p_win", "close", False),
    ("market at build (close universe)", "p_mkt", "close", False), ("A book close", "p_close", "close", False),
    ("B1 perfect decile calib", "o_dec", None, False), ("B2 perfect cell calib", "o_cell", None, False),
    ("ours, DNP known", "p_win", "min", True), ("baseline, expected min", "pb", "min", True), ("C baseline, actual min", "ph", "min", True),
    ("C2 ours + actual min", "o_min", "min", True), ("D ours + actual lineup", "o_line", "min", True), ("CD ours + min + lineup", "o_both", "min", True),
]
PAIR = {"A book close": "ours (close universe)", "market at build (close universe)": "ours (close universe)",
        "C baseline, actual min": "ours, DNP known", "C2 ours + actual min": "ours, DNP known", "CD ours + min + lineup": "ours, DNP known",
        "D ours + actual lineup": "ours, DNP known", "baseline, expected min": "ours, DNP known"}


def ceilings(U):
    for app in APPS:
        A = U[U.app == app]
        for se in ("24-25", "25-26", "26-27"):
            T = A[A.season == se]
            if T.d.nunique() < 10:
                continue
            filt = {None: T, "mkt": T[T.p_mkt.notna()], "close": T[T.p_close.notna()], "min": T[T.ph.notna() | ~T.played]}
            days = sorted(T.d.unique())
            emit("cover", app=app, season=se, days=len(days), legs=len(T), close=float(T.p_close.notna().mean()), px=float(T.pb.notna().mean()),
                 dnp=float((~T.played).mean()))
            for N in (5, 10, 20):
                res = {}
                for name, col, f, dn in RANKERS:
                    D = top_by_day(filt[f], col, N, dn)
                    hit = np.array([[sum(x[5] == 1 for x in D.get(d, [])), sum(x[5] == x[5] for x in D.get(d, []))] for d in days], float)
                    res[name] = dict(hit=hit)
                    for stru, k in STRUCTS[app]:
                        S, R = np.zeros(len(days)), np.zeros(len(days))
                        for j, d in enumerate(days):
                            legs = D.get(d, [])
                            if len(legs) < k:
                                continue
                            for g in range(G):
                                n, r = day_slips(app, stru, k, legs, d, np.random.default_rng([g, j, k]))
                                S[j] += n / G; R[j] += r / G
                        res[name][(stru, k)] = (S, R)
                for name, *_ in RANKERS:
                    r0 = res[name]; h = r0["hit"]
                    base = PAIR.get(name, "ours f2.1")
                    hr = boot(h[:, 1], h[:, 0])
                    hd = boot(h[:, 1], h[:, 0], res[base]["hit"][:, 1], res[base]["hit"][:, 0])
                    for stru, k in STRUCTS[app]:
                        S, R = r0[(stru, k)]
                        if S.sum() == 0:
                            continue
                        roi, lo, hi = boot(S, R)
                        S2, R2 = res[base][(stru, k)]
                        on = (S > 0) & (S2 > 0)
                        dr, dlo, dhi = boot(S[on], R[on], S2[on], R2[on]) if on.sum() > 5 else (None, None, None)
                        emit("ceil", app=app, season=se, N=N, structure=f"{k}{stru}", ranker=name, hit=hr[0], hit_lo=hr[1], hit_hi=hr[2],
                             dhit=hd[0], dhit_lo=hd[1], dhit_hi=hd[2], roi=roi, lo=lo, hi=hi, vs=base, diff=dr, dlo=dlo, dhi=dhi,
                             slips_day=float(S[S > 0].mean()), days=int((S > 0).sum()))
                log("ceil", app, se, N)
            save()


# ------------------------------------------------------------------ loss decomposition of the elected sets
@lru_cache(maxsize=1_000_000)
def expect(app, stru, sig):
    """sig: tuple of (status or '?', team, game, mult, side, p). Expected payout multiple with independent '?' legs."""
    free = [i for i, l in enumerate(sig) if l[0] == "?"]
    tot = 0.0
    for o in itertools.product((1, 0), repeat=len(free)):
        w = 1.0; legs = [list(l[:5]) for l in sig]
        for i, x in zip(free, o):
            w *= sig[i][5] if x else 1 - sig[i][5]
            legs[i][0] = "W" if x else "L"
        tot += w * settle_rows(app, stru, legs, "")
    return tot


def ev(app, stru, legs, probs, keep_void):
    sig = tuple(((l.st if (keep_void and l.st not in ("W", "L")) else "?"), l.team, l.game, round(l.m, 3), l.side, round(float(p), 3))
                for l, p in zip(legs, probs))
    return expect(app, stru, sig)


def elected(U):
    udv = S8.raw_udv(CONN)
    S8.GR.update(S8.raw_grades(CONN))
    pools, slate = S8.load("drop", CONN, udv)
    days = S7.season_days(slate)
    D = S8.sets()
    look = {}
    for r in U[["app", "d", "nk", "prop", "line", "side", "p_win", "p_mkt", "p_close"]].itertuples(index=False):
        look[(r.app, r.d, r.nk, r.prop, round(r.line, 2), r.side)] = (r.p_win, r.p_mkt, r.p_close)
    for name, label in (("UV2", "UV 2-pick"), ("UVF4r", "UV Flex-4"), ("F2", "Fliff top-10"), ("F3", "Fliff favourites"),
                        ("P5a", "PP anchor 3-Power"), ("P5b", "PP anchor 4-Flex"), ("S1", "Sleeper S1")):
        sd = D[name]
        _, _, slips = S8.run([(name, sd)], pools, slate, 20, days, keep=True)
        rows = []
        for g, d, _n, app, legs, _net in slips:
            L = [look.get((app, d, l.nk, l.prop, round(l.line, 2), l.side), (np.nan, np.nan, np.nan)) for l in legs]
            rows.append((g, d, app, legs, L))
        if not rows:
            continue
        app = rows[0][2]
        for se in ("24-25", "25-26", "26-27", "pooled"):
            R = [r for r in rows if se == "pooled" or season(r[1]) == se]
            if len({r[1] for r in R}) < 10:
                continue
            uniq = {}
            for g, d, _, legs, L in R:
                if g == 0:
                    for l, x in zip(legs, L):
                        uniq[(d, l.key)] = (l, x)
            live = [(l, x) for l, x in uniq.values() if l.st in ("W", "L")]
            found = [x for l, x in uniq.values() if x[0] == x[0]]
            pw = np.array([x[0] if x[0] == x[0] else np.nan for l, x in live], float)
            mm = np.array([l.m for l, x in live])
            hitr = float(np.mean([l.st == "W" for l, x in live]))
            fill = float(np.nanmean(pw)) if np.isfinite(pw).any() else hitr
            pm = np.array([x[1] if x[1] == x[1] else (x[0] if x[0] == x[0] else fill) for l, x in live], float)
            pc = np.array([x[2] if x[2] == x[2] else np.nan for l, x in live], float)
            has_c = np.isfinite(pc)
            pwf = np.where(np.isfinite(pw), pw, fill)
            lo_, hi_ = -4.0, 4.0
            for _ in range(50):
                mid = (lo_ + hi_) / 2
                lo_, hi_ = (mid, hi_) if il(lg(pwf) + mid).mean() < hitr else (lo_, mid)
            delta = (lo_ + hi_) / 2
            dayset = sorted({r[1] for r in R})
            di = {d: i for i, d in enumerate(dayset)}
            Z = np.zeros((6, len(dayset)))            # stake, E_mkt, A claimed, B realised hit, C +voids, D actual
            for g, d, _, legs, L in R:
                i = di[d]
                p_c = [x[0] if x[0] == x[0] else fill for x in L]
                p_m = [x[1] if x[1] == x[1] else c for x, c in zip(L, p_c)]
                p_r = [float(il(lg(c) + delta)) for c in p_c]
                Z[0, i] += 1
                Z[1, i] += ev(app, sd.structure, legs, p_m, False) - 1
                Z[2, i] += ev(app, sd.structure, legs, p_c, False) - 1
                Z[3, i] += ev(app, sd.structure, legs, p_r, False) - 1
                Z[4, i] += ev(app, sd.structure, legs, p_r, True) - 1
                Z[5, i] += S8.settle(app, sd.structure, legs, d, "today", sd.std) - 1
            S = Z[0]
            full = {r[1] for r in R}
            npos = {d: 0 for d in full}
            for d in full:
                for l in pools[sd.pool].get(d, [])[:sd.n]:
                    x = look.get((app, d, l.nk, l.prop, round(l.line, 2), l.side))
                    be = {"prizepicks": .5503 if sd.structure == "power" else .5503, "underdog": .5345 if sd.k == 2 else .5503, "fliff": 1.0, "sleeper": 1.0}
                    thr = be.get(app, .55)
                    if x and x[0] == x[0] and (x[0] * l.m > (thr if app in ("prizepicks", "underdog") else 1.0)):
                        npos[d] += 1
            thin = np.array([npos[d] < sd.n // 2 for d in dayset])
            roi = lambda k, mk=None: float(Z[k][mk].sum() / S[mk].sum()) if mk is not None else float(Z[k].sum() / S.sum())
            vals = {}
            for nm, a_, b_ in (("market drag (ROI at market prob)", 1, None), ("claimed selection edge", 2, 1), ("hit-rate shortfall", 3, 2),
                               ("void/DNP", 4, 3), ("pairing/correlation+luck", 5, 4), ("realised ROI", 5, None), ("claimed ROI", 2, None)):
                num_ = Z[a_] - (Z[b_] if b_ is not None else 0)
                r, lo, hi = boot(S, num_)
                vals[nm] = [r, lo, hi]
            voids = float(np.mean([l.st not in ("W", "L") for l, x in uniq.values()]))
            sg = float(np.mean([len({l.game for l in legs}) < len(legs) for g, d, _, legs, L in R]))
            emit("loss", set=label, app=app, season=se, days=len(dayset), legs=len(uniq), slips_day=float(S.mean() / 20),
                 p_claim=float(np.nanmean(pw)), p_mkt=float(pm.mean()), p_close=float(np.nanmean(pc)) if has_c.any() else None,
                 hit=hitr, hit_minus_close=float(np.mean([(l.st == "W") - c for (l, x), c in zip(live, pc) if c == c])) if has_c.any() else None,
                 mult=float(mm.mean()), void_rate=voids, lookup=len(found) / len(uniq), same_game=sg, parts=vals,
                 thin_day_share=float(thin.mean()), thin_stake_share=float(S[thin].sum() / S.sum()),
                 roi_thin=roi(5, thin) if thin.any() else None, roi_full=roi(5, ~thin) if (~thin).any() else None,
                 slate_days_without_slip=float(1 - len(dayset) / max(1, len([d for d in days if (se == "pooled" or season(d) == se) and d >= dayset[0] and d <= dayset[-1]]))))
        log("loss", name)
        ELECT[label] = (app, sd, [(d, legs) for g, d, _, legs, L in rows if g == 0])
    save()


ELECT = {}


# ------------------------------------------------------------------ break-even map
def payout_ev(app, stru, mults, h):
    legs = tuple(("?", f"t{i}", f"g{i}", round(m, 3), "U", round(h, 5)) for i, m in enumerate(mults))
    return expect(app, stru, legs) - 1


def solve(app, stru, mults, roi):
    lo, hi = .2, .995
    if payout_ev(app, stru, mults, hi) < roi:
        return None
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if payout_ev(app, stru, mults, mid) < roi else (lo, mid)
    return (lo + hi) / 2


def breakeven(U):
    grid = {"prizepicks": [("power", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (3, 4, 5, 6)],
            "underdog": [("standard", 2)] + [("flex", k) for k in (3, 4, 5, 6)],
            "sleeper": [("max", k) for k in (2, 3, 4, 5, 6)], "fliff": [("max", k) for k in (2, 3, 4, 5, 6)],
            "betr": [("perfect", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (3, 4, 5, 6)]}
    for app in APPS:
        T = U[(U.app == app) & (U.season == "26-27")]
        D = top_by_day(T, "p_win", 10)
        legs = [x for v in D.values() for x in v if x[5] == x[5]]
        if not legs:
            continue
        m = float(np.median([x[3] for x in legs]))
        hit = float(np.mean([x[5] for x in legs])); cl = float(np.mean([x[6] for x in legs]))
        hist = {}
        for se in ("24-25", "25-26"):
            v = [x[5] for y in top_by_day(U[(U.app == app) & (U.season == se)], "p_win", 10).values() for x in y if x[5] == x[5]]
            hist[se] = float(np.mean(v)) if v else None
        for stru, k in grid[app]:
            try:
                r = dict(app=app, structure=f"{k}{stru}", mult=m, be=solve(app, stru, [m] * k, 0.0), h30=solve(app, stru, [m] * k, .30),
                         h45=solve(app, stru, [m] * k, .45), hit_top10_2627=hit, claimed=cl, hit_2425=hist["24-25"], hit_2526=hist["25-26"])
            except Exception as ex:
                r = dict(app=app, structure=f"{k}{stru}", na=str(ex)[:80])
            emit("be", **r)
    for label, (app, sd, slips) in ELECT.items():
        for se in ("24-25", "25-26", "26-27"):
            S = [(d, l) for d, l in slips if season(d) == se]
            if len(S) < 20:
                continue
            mults = list(np.median([[x.m for x in l] for d, l in S], axis=0))
            live = [x for d, l in S for x in l if x.st in ("W", "L")]
            emit("be_set", set=label, season=se, structure=f"{sd.k}{sd.structure}", mult=float(np.median([x.m for x in live])),
                 be=solve(app, sd.structure, mults, 0.0), h30=solve(app, sd.structure, mults, .30), h45=solve(app, sd.structure, mults, .45),
                 hit=float(np.mean([x.st == "W" for x in live])), slips=len(S))


# ------------------------------------------------------------------ calibration cells
def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def calibration(U):
    T = U[U.y.notna()].copy()
    for (app, se), t in T.groupby(["app", "season"]):
        u = t[t.p_mkt.notna()]
        emit("calib_app", app=app, season=se, n=len(t), p=float(t.p_win.mean()), hit=float(t.y.mean()), ll=ll(t.p_win, t.y),
             ll_mkt_same=ll(u.p_mkt, u.y), ll_ours_same=ll(u.p_win, u.y), ll_close=ll(t[t.p_close.notna()].p_close, t[t.p_close.notna()].y) if t.p_close.notna().any() else None,
             ll_ours_close_u=ll(t[t.p_close.notna()].p_win, t[t.p_close.notna()].y) if t.p_close.notna().any() else None)
    # "played" = the legs our ranker would actually use: top 20 by value per app-day, one per player
    v = T.assign(v=T.p_win * T.m).sort_values(["app", "d", "v"], ascending=[True, True, False]).drop_duplicates(["app", "d", "nk"]).groupby(["app", "d"]).head(20)
    T["pl"] = T.index.isin(v.index)
    T["mtier"] = pd.cut(T.exp_min, [-1, 20, 28, 32, 99], labels=["<20 min", "20-28", "28-32", "32+"]).astype(str)
    T["lt"] = T.ltier.map({0: "low line", 1: "mid line", 2: "high line"})
    T["ret2"] = np.where(T.ret == "did not play", "normal", T.ret)
    dims = ["app", "prop", "side", "lt", "mtier", "ret2"]
    # cells at several depths so that cells with real volume can surface
    specs = [dims, ["app", "prop", "side", "lt", "mtier"], ["app", "prop", "side", "mtier"], ["app", "side", "lt", "mtier", "ret2"], ["app", "prop", "side", "ret2"]]
    rows = []
    T["res"] = T.y - T.p_win
    for spec in specs:
        g = T.groupby(spec, observed=True)
        a = g.agg(n=("y", "size"), played=("pl", "sum"), p=("p_win", "mean"), hit=("y", "mean"), res=("res", "sum"))
        dev = T[T.season != "26-27"].groupby(spec, observed=True).res.mean()
        new = T[T.season == "26-27"].groupby(spec, observed=True).res.mean()
        nn = T[T.season == "26-27"].groupby(spec, observed=True).res.size()
        dayc = T.groupby(spec + ["d"], observed=True).res.sum().groupby(level=list(range(len(spec)))).apply(lambda s: float(np.sqrt((s ** 2).sum())))
        for key, r in a.iterrows():
            if r.played < 80 or r.n < 300:
                continue
            key = key if isinstance(key, tuple) else (key,)
            name = " | ".join(f"{k}={x}" for k, x in zip(spec, key))
            se = float(dayc.loc[key]) / r.n
            rows.append(dict(cell=name, n=int(r.n), played=int(r.played), p=float(r.p), hit=float(r.hit), gap=float(r.res / r.n), se=se, z=float(r.res / r.n / max(se, 1e-9)),
                             gap_dev=float(dev.get(key, np.nan)), gap_2627=float(new.get(key, np.nan)), n_2627=int(nn.get(key, 0))))
        log("calib spec", spec, len(a))
    C = pd.DataFrame(rows)
    pls = {}
    for spec in specs:
        pt = T[T.pl].groupby(spec, observed=True).agg(h=("y", "mean"), p=("p_win", "mean"))
        for key, r in pt.iterrows():
            key = key if isinstance(key, tuple) else (key,)
            pls[" | ".join(f"{k}={x}" for k, x in zip(spec, key))] = (float(r.p), float(r.h))
    C["played_p"] = [pls.get(c, (None, None))[0] for c in C.cell]
    C["played_hit"] = [pls.get(c, (None, None))[1] for c in C.cell]
    C["stable"] = (np.sign(C.gap_dev) == np.sign(C.gap_2627)) | C.gap_dev.isna()
    emit("calib_meta", cells=len(C), z_gt3=int((C.z.abs() > 3).sum()), expected_z_gt3=float(len(C) * .0027),
         dev_to_2627_corr=float(C[["gap_dev", "gap_2627"]].dropna().corr().iloc[0, 1]))
    for r in C.reindex(C.gap.abs().sort_values(ascending=False).index).head(15).to_dict("records"):
        emit("cell_top", **r)
    S = C[C.stable & (C.gap_dev.abs() >= .02) & (C.gap_2627.abs() >= .02) & (C.n_2627 >= 150)]
    for r in S.reindex((S.gap.abs() * np.sqrt(S.played)).sort_values(ascending=False).index).head(15).to_dict("records"):
        emit("cell_stable", **r)
    for r in C.to_dict("records"):
        emit("cell_all", **r)
    # one-way margins
    for app, t in T.groupby("app"):
        for dim in ("prop", "side", "lt", "mtier", "ret2"):
            for key, x in t[t.season == "26-27"].groupby(dim, observed=True):
                if len(x) >= 300:
                    u = x[x.p_mkt.notna()]
                    emit("margin", app=app, dim=dim, key=str(key), n=len(x), played=int(x.pl.sum()), p=float(x.p_win.mean()), hit=float(x.y.mean()),
                         ll=ll(x.p_win, x.y), ll_mkt=ll(u.p_mkt, u.y) if len(u) else None, ll_ours_same=ll(u.p_win, u.y) if len(u) else None)
    save()


# ------------------------------------------------------------------ leg-pool depth
def depth(U):
    for app in APPS:
        for se in ("24-25", "25-26", "26-27"):
            T = U[(U.app == app) & (U.season == se)]
            if T.d.nunique() < 10:
                continue
            days = sorted(T.d.unique())
            for stru, k in STRUCTS[app]:
                mm = 1.0
                if app in ("fliff", "sleeper"):
                    mm = float(np.median(T.m))
                try:
                    hs = {t: solve(app, stru, [mm] * k, t) for t in (0.0, .30, .45)}
                except Exception:
                    continue
                for col, lab in (("o_cell", "ex-post calibrated (hindsight)"), ("p_win", "our claimed p"), ("p_close", "book close (hindsight timing)")):
                    for tgt, h in hs.items():
                        if h is None:
                            continue
                        thr = h * mm                        # leg value needed: p x mult
                        x = T[(T[col] * T.m) >= thr]
                        c = x.drop_duplicates(["d", "nk"]).groupby("d").size().reindex(days, fill_value=0)
                        gm = x.drop_duplicates(["d", "game", "nk"]).groupby("d").game.nunique().reindex(days, fill_value=0)
                        hitv = x.drop_duplicates(["d", "nk"]).y.mean() if len(x) else np.nan
                        slips = (c // k).where(gm >= k, 0)
                        emit("depth", app=app, season=se, structure=f"{k}{stru}", by=lab, roi_target=tgt, legs_day_med=float(c.median()), legs_day_p25=float(c.quantile(.25)),
                             slips_day_med=float(slips.median()), slips_day_mean=float(slips.mean()), days_zero=float((slips == 0).mean()), realised_hit=float(hitv), needed=h)
            # realised ROI curve of OUR ranking: cumulative and marginal by number of 2-pick slips per day
            stru, k = STRUCTS[app][0]
            D = top_by_day(T, "p_win", 80)
            bands = [(1, 2), (3, 5), (6, 10), (11, 15), (16, 20), (21, 30), (31, 40)]
            for a_, b_ in bands:
                S, R, hit = np.zeros(len(days)), np.zeros(len(days)), np.zeros((len(days), 2))
                for j, d in enumerate(days):
                    legs = D.get(d, [])[(a_ - 1) * k: b_ * k]
                    hit[j] = [sum(x[5] == 1 for x in legs), sum(x[5] == x[5] for x in legs)]
                    for g in range(G):
                        n, r = day_slips(app, stru, k, legs, d, np.random.default_rng([g, j, a_]))
                        S[j] += n / G; R[j] += r / G
                if S.sum() == 0:
                    continue
                roi, lo, hi = boot(S, R)
                emit("curve", app=app, season=se, structure=f"{k}{stru}", band=f"{a_}-{b_}", a=a_, slips_day=float(S.mean()), stake=float(S.sum()), net=float(R.sum()),
                     roi=roi, lo=lo, hi=hi, hit=float(hit[:, 0].sum() / max(1, hit[:, 1].sum())), days_with=float((S > 0).mean()))
            log("depth", app, se)
    save()


def main():
    global CONN
    import psycopg
    CONN = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    CONN.execute("SET statement_timeout = '900s'")
    CONN.execute("SET max_parallel_workers_per_gather = 0")
    U = build_universe()
    log("universe", len(U), U.groupby(["app", "season"]).size().to_dict())
    U = add_oracles(U)
    log("oracles done")
    steps = [("ceil", ceilings), ("loss", elected), ("calib", calibration), ("be", breakeven), ("depth", depth)]
    for name, fn in steps:
        if name in PARTS:
            try:
                fn(U)
            except Exception:
                import traceback
                traceback.print_exc(); emit("error", part=name, why=traceback.format_exc()[-1500:])
            save()
            log("DONE part", name)
    log("DONE rows", len(OUT))


if __name__ == "__main__":
    main()
