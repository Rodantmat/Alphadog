#!/usr/bin/env python3
"""X2 LATE11: does late-season behaviour change leg quality? Calibration and log loss of p_win by phase, team status and player role,
void shares by phase. Research only, NBA. Reads nba_research / nba_stats; writes only nba_research.x2_late11_{out,team,role}.
Status and roles use games strictly before the date. Run: nba-research-run.yml script=research_x2_late11.py (DATABASE_URL)."""
import json, math, os, time
import numpy as np
import pandas as pd
import psycopg

T0 = time.time()
NNULL = int(os.environ.get("NNULL", "200"))
EAST = set("ATL BOS BKN CHA CHI CLE DET IND MIA MIL NYK ORL PHI TOR WAS".split())
SEAS = {"24-25": dict(a="2024-10-01", b="2025-08-01", dl="2025-02-06", asb="2025-02-19", rs_end="2025-04-13", po="2025-04-19"),
        "25-26": dict(a="2025-10-01", b="2026-08-01", dl="2026-02-05", asb="2026-02-19", rs_end="2026-04-12", po="2026-04-18")}
OUT = []


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    def c(v):
        if isinstance(v, np.generic):
            v = v.item()
        if isinstance(v, float):
            return round(v, 5) if math.isfinite(v) else None
        return v
    r = {k: c(v) for k, v in r.items()}
    OUT.append((section, json.dumps(r)))
    print("OUT", section, json.dumps(r), flush=True)


def q(conn, sql):
    with conn.cursor() as cur:
        cur.execute(sql)
        return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])


def phase_of(d, s):
    S = SEAS[s]; t = pd.Timestamp(d); dl = pd.Timestamp(S["dl"]); asb = pd.Timestamp(S["asb"]); end = pd.Timestamp(S["rs_end"])
    if t >= pd.Timestamp(S["po"]): return "P8 playoffs"
    if t > end: return "P7 play-in"
    if t > end - pd.Timedelta(days=14): return "P6 last2wk"
    if asb <= t < asb + pd.Timedelta(days=7): return "P4 postASB wk1"
    if dl - pd.Timedelta(days=14) <= t <= dl + pd.Timedelta(days=10): return "P3 deadline"
    if d[5:] <= "12-27" and t.year == int(S["a"][:4]): return "P1 early"
    if t < dl: return "P2 mid"
    return "P5 stretch"


def standings(tg, dates, s):
    """team status on each date from games strictly before it (regular season only)."""
    g = tg[(tg.s == s) & (tg.gid.str.startswith("002"))]
    teams = sorted(g.team.unique())
    res = {}
    for d in dates:
        p = g[g.d < d]
        w = p.groupby("team").win.sum().reindex(teams, fill_value=0).astype(int)
        n = p.groupby("team").win.size().reindex(teams, fill_value=0).astype(int)
        for conf in (True, False):
            T = [t for t in teams if (t in EAST) == conf]
            W = np.array([w[t] for t in T]); N = np.array([n[t] for t in T]); L = N - W; left = 82 - N
            order = np.argsort(-(W - L), kind="stable")
            i6, i10 = order[5], order[9]
            w10 = np.sort(W)[::-1][9]
            for i, t in enumerate(T):
                gb10 = ((W[i10] - W[i]) + (L[i] - L[i10])) / 2
                gb6 = ((W[i6] - W[i]) + (L[i] - L[i6])) / 2
                reach = sum(1 for k in range(len(T)) if k != i and W[k] + left[k] >= W[i])
                if d > SEAS[s]["rs_end"]: st = "NA"
                elif W[i] + left[i] < w10: st = "ELIM"
                elif N[i] >= 50 and gb10 >= 8: st = "TANK"
                elif reach <= 5: st = "CLINCH"
                elif N[i] >= 50 and min(abs(gb6), abs(gb10)) <= 2.5: st = "FIGHT"
                else: st = "OTHER"
                res[(d, t)] = st
    return res


def roles(logs, tg, keys):
    """keys: DataFrame pid,d,s,team -> role from appearances strictly before d."""
    a = logs.sort_values(["pid", "s", "d"]).reset_index(drop=True)
    gr = a.groupby(["pid", "s"], sort=False)
    a["m10"] = gr["min"].transform(lambda x: x.rolling(10, min_periods=1).mean())
    chg = (a.team != gr.team.shift()) & gr.team.shift().notna()
    a["nchg"] = chg.astype(int).groupby([a.pid, a.s]).cumsum()
    a["stint"] = a.groupby(["pid", "s", "nchg"]).cumcount() + 1
    a = a.rename(columns={"team": "lteam"})
    a["ld"] = a.d
    k = keys.copy()
    k["td"] = pd.to_datetime(k.d); a["td"] = pd.to_datetime(a.d)
    m = pd.merge_asof(k.sort_values("td"), a[["pid", "s", "td", "ld", "lteam", "m10", "nchg", "stint"]].sort_values("td"),
                      on="td", by=["pid", "s"], allow_exact_matches=False)
    sched = {(s, t): np.sort(v.d.unique()) for (s, t), v in tg.groupby(["s", "team"])}
    out = []
    for r in m.itertuples():
        if not isinstance(r.ld, str):
            out.append("NEW"); continue
        if r.team != r.lteam or (r.nchg > 0 and r.stint <= 10):
            out.append("TRADED"); continue
        x = sched.get((r.s, r.team), np.array([]))
        miss = np.searchsorted(x, r.d, "left") - np.searchsorted(x, r.ld, "right")
        if miss >= 5:
            out.append("RETURN"); continue
        out.append("START" if r.m10 >= 28 else "MID" if r.m10 >= 20 else "BENCH")
    m["role"] = out
    return m[["pid", "d", "team", "role"]]


LEG_SQL = """WITH l AS (SELECT game_date,app,name_key,player_id,prop,line,side,team FROM nba_research.x2_legs
 WHERE app IN ('underdog','prizepicks','betr') AND game_date>='{a}' AND game_date<'{b}' AND playable IS NOT FALSE AND is_alt IS NOT TRUE AND line>0
 AND line_type IN ('regular','lower_payout','higher_payout') AND coalesce(special,0)=0 AND (app<>'prizepicks' OR line<>floor(line)))
 SELECT l.game_date::text d, l.app, l.name_key nk, l.player_id::text pid, l.prop, l.line::float8 line, l.side, l.team,
 coalesce(s.combo_status,s.status) st, f.p_win::float8 p
 FROM l JOIN nba_research.x2_settle_legs s ON s.game_date=l.game_date AND s.app=l.app AND s.name_key=l.name_key AND s.prop=l.prop AND s.line=l.line AND s.side=l.side
 LEFT JOIN nba_research.x2_final2_names n ON n.name_key=l.name_key LEFT JOIN nba_research.x2_final2_props pr ON pr.prop=l.prop
 LEFT JOIN nba_research.x2_final2_scores f ON f.app=(CASE WHEN l.app='underdog' THEN 1 ELSE 0 END) AND f.game_date=l.game_date AND f.nk_id=n.nk_id
 AND f.prop_id=pr.prop_id AND f.line=l.line AND f.side=l.side"""


def day_boot(day_id, nd, g, val, B=2000, seed=3):
    """difference of mean(val) group vs rest with day-clustered percentile interval and linearised z."""
    n1 = np.bincount(day_id[g], minlength=nd).astype(float); s1 = np.bincount(day_id[g], val[g], minlength=nd)
    n0 = np.bincount(day_id[~g], minlength=nd).astype(float); s0 = np.bincount(day_id[~g], val[~g], minlength=nd)
    diff = s1.sum() / n1.sum() - s0.sum() / n0.sum()
    ix = np.random.default_rng(seed).integers(0, nd, (B, nd))
    with np.errstate(all="ignore"):
        bs = s1[ix].sum(1) / n1[ix].sum(1) - s0[ix].sum(1) / n0[ix].sum(1)
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    return diff, lo, hi


def zstat(day_id, nd, g, val):
    n1 = g.sum(); n0 = len(g) - n1
    if n1 < 500 or n0 < 500:
        return 0.0
    m1 = val[g].mean(); m0 = val[~g].mean()
    e = np.where(g, (val - m1) / n1, -(val - m0) / n0)
    u = np.bincount(day_id, e, minlength=nd)
    v = (u * u).sum()
    return (m1 - m0) / math.sqrt(v) if v > 0 else 0.0


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    conn.execute("SET max_parallel_workers_per_gather = 0")
    cols = "nba_player_id::text pid, game_id::text gid, game_date::text d, matchup, wl, min::float8 AS min"
    logs = q(conn, f"SELECT {cols} FROM nba_stats.player_game_log WHERE game_date>='2024-10-01' UNION ALL "
                   f"SELECT {cols} FROM nba_stats.player_game_log_postseason WHERE game_date>='2024-10-01'")
    logs["d"] = logs.d.str[:10]
    logs["team"] = logs.matchup.str[:3]; logs["opp"] = logs.matchup.str[-3:]
    logs["s"] = np.where(logs.d < "2025-08-01", "24-25", np.where(logs.d < "2026-08-01", "25-26", "26-27"))
    logs = logs.drop_duplicates(["pid", "d"])
    tg = logs.dropna(subset=["wl"]).drop_duplicates(["gid", "team"])[["gid", "d", "s", "team", "opp", "wl"]].copy()
    tg["win"] = (tg.wl == "W").astype(int)
    log("logs", len(logs), "team games", len(tg))

    frames = []
    for s, S in SEAS.items():
        for a, b in zip(*(lambda m: (m[:-1], m[1:]))([str(x)[:10] for x in pd.date_range(S["a"], S["b"], freq="MS")])):
            x = q(conn, LEG_SQL.format(a=a, b=b))
            if len(x):
                x["s"] = s; frames.append(x)
            log("legs", a, len(x))
    L = pd.concat(frames, ignore_index=True)
    L = L.drop_duplicates(["d", "app", "nk", "prop", "line", "side"])
    log("legs total", len(L))

    dates = {s: sorted(L[L.s == s].d.unique()) for s in SEAS}
    ST, PH = {}, {}
    for s in SEAS:
        ST.update(standings(tg, dates[s], s))
        PH.update({d: phase_of(d, s) for d in dates[s]})
    opp = {(r.d, r.team): r.opp for r in tg.itertuples()}
    L["opp"] = [opp.get((d, t), "") for d, t in zip(L.d, L.team)]
    emit("meta", legs=len(L), no_opp=float((L.opp == "").mean()), no_p=float(L.p.isna().mean()),
         by_app=json.dumps({f"{a}|{s}": int(v) for (a, s), v in L.groupby(["app", "s"]).size().items()}))
    L["phase"] = L.d.map(PH)
    L["stat"] = [ST.get((d, t), "NA") for d, t in zip(L.d, L.team)]
    L["ostat"] = [ST.get((d, t), "NA") for d, t in zip(L.d, L.opp)]
    keys = L[["pid", "d", "s", "team"]].drop_duplicates(["pid", "d"])
    R = roles(logs[["pid", "d", "s", "team", "min"]], tg, keys)
    L = L.merge(R[["pid", "d", "role"]], on=["pid", "d"], how="left")
    log("roles", R.role.value_counts().to_dict())

    for (s, stat), v in pd.Series(ST).reset_index().groupby([np.where(pd.Series(ST).reset_index().level_0 < "2025-08-01", "24-25", "25-26"), 0]):
        emit("status_days", s=s, status=stat, team_dates=len(v), first=v.level_0.min())

    # ---- voids (every graded leg, N dropped)
    V = L[L.st.isin(["W", "L", "V", "T"])].copy()
    V["void"] = (V.st == "V").astype(float)
    for dim in ("phase", "stat", "role"):
        for (app, s, g), v in V.groupby(["app", "s", dim]):
            per = v.groupby("d").void.agg(["sum", "size"])
            ix = np.random.default_rng(5).integers(0, len(per), (1000, len(per)))
            bs = per["sum"].values[ix].sum(1) / per["size"].values[ix].sum(1)
            emit("void", dim=dim, app=app, s=s, g=g, n=len(v), void=v.void.mean(), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5),
                 tie=(v.st == "T").mean())

    # ---- calibration
    C = L[L.st.isin(["W", "L"]) & L.p.notna()].copy().reset_index(drop=True)
    p = C.p.clip(1e-4, 1 - 1e-4).values
    y = (C.st == "W").astype(float).values
    C["res"] = y - p
    C["ll"] = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    C["y"] = y

    def fit(pp, yy):
        x = np.log(pp / (1 - pp)); X = np.c_[np.ones_like(x), x]; b = np.array([0.0, 1.0])
        for _ in range(25):
            mu = 1 / (1 + np.exp(-X @ b)); W = mu * (1 - mu)
            st = np.linalg.solve(X.T @ (X * W[:, None]), X.T @ (yy - mu)); b += st
            if np.abs(st).max() < 1e-8:
                break
        return b
    for (app, s, side, ph), v in C.groupby(["app", "s", "side", "phase"]):
        a, b = fit(v.p.clip(1e-4, 1 - 1e-4).values, v.y.values)
        emit("cal", app=app, s=s, side=side, phase=ph, n=len(v), days=v.d.nunique(), hit=v.y.mean(), pw=v.p.mean(), res=v.res.mean(),
             ll=v.ll.mean(), icpt=a, slope=b)

    C["team_day"] = C.d + "|" + C.team.astype(str)
    C["player_day"] = C.d + "|" + C.pid.astype(str)
    C["x_sr"] = C.stat + "*" + C.role
    C["x_ps"] = C.phase + "*" + C.stat
    fams = {"status": ("stat", ["ELIM", "TANK", "DEAD", "CLINCH", "FIGHT"]), "opp": ("ostat", ["ELIM", "TANK", "DEAD", "CLINCH", "FIGHT"]),
            "role": ("role", ["START", "MID", "BENCH", "TRADED", "RETURN"]), "phase": ("phase", sorted(set(PH.values()))),
            "status_role": ("x_sr", [f"{a}*{b}" for a in ("DEAD", "CLINCH", "FIGHT") for b in ("START", "MID", "BENCH")])}

    def members(col, g):
        if g.startswith("DEAD"):
            if "*" in g:
                r = g.split("*")[1]
                return (col.str.startswith("ELIM*") | col.str.startswith("TANK*")) & col.str.endswith("*" + r)
            return col.isin(["ELIM", "TANK"])
        return col == g

    cells = [(app, s, side, gi) for (app, s, side), gi in C.groupby(["app", "s", "side"]).indices.items()]
    cells += [(app, s, "both", gi) for (app, s), gi in C.groupby(["app", "s"]).indices.items()]
    res = C.res.values; ll = C.ll.values
    DAY = {}
    for app, s, side, gi in cells:
        u, inv = np.unique(C.d.values[gi], return_inverse=True)
        DAY[(app, s, side)] = (gi, inv, u)
    obs = {}
    for fam, (colname, groups) in fams.items():
        col = C[colname]
        M = {g: np.asarray(members(col, g), dtype=bool) for g in groups}
        for app, s, side, gi in cells:
            gi, inv, u = DAY[(app, s, side)]
            for g in groups:
                m = M[g][gi]
                if m.sum() < 500 or (~m).sum() < 500 or len(np.unique(inv[m])) < 10:
                    continue
                d1, lo, hi = day_boot(inv, len(u), m, res[gi])
                d2, lo2, hi2 = day_boot(inv, len(u), m, ll[gi])
                z = zstat(inv, len(u), m, res[gi])
                obs[(fam, g, app, s, side)] = z
                emit("leg", fam=fam, g=g, app=app, s=s, side=side, n=int(m.sum()), days=len(np.unique(inv[m])),
                     res_g=res[gi][m].mean(), res_rest=res[gi][~m].mean(), diff=d1, lo=lo, hi=hi, z=z, ll_diff=d2, ll_lo=lo2, ll_hi=hi2,
                     pw=C.p.values[gi][m].mean())
    log("observed", len(obs))

    # ---- shuffle null of the max |z| per family (split cells, the two seasons)
    rng = np.random.default_rng(12)
    season_days = {s: dates[s] for s in SEAS}
    for fam, (colname, groups) in fams.items():
        unit = {"status": "team_day", "opp": "team_day", "role": "player_day", "status_role": "player_day"}.get(fam)
        base_col = C[colname].values.copy()
        if unit:
            codes, uni = pd.factorize(C[unit])
            first = np.zeros(len(uni), int); first[codes[::-1]] = np.arange(len(C))[::-1]
            lab = base_col[first]; uday = C.d.values[first]
            order_day = pd.factorize(uday)[0]
        keys_ = [k for k in obs if k[0] == fam and k[4] != "both"]
        mx = []
        if unit:
            lc, cats = pd.factorize(lab); cats = np.asarray(cats, dtype=object)
            if fam == "status_role":      # permute roles within (date, status): status effect stays, role link is broken
                stat_u = np.array([x.split("*")[0] for x in lab]); role_u = np.array([x.split("*")[1] for x in lab])
                sc, scats = pd.factorize(stat_u); rc, rcats = pd.factorize(role_u)
                grp = pd.factorize(order_day * 100 + sc)[0]
                cats = np.array([f"{x}*{r}" for x in scats for r in rcats], dtype=object)
            else:
                grp = order_day
            a_ix = np.argsort(grp, kind="stable")
        else:
            dcode, dlist = pd.factorize(C.d); cats = np.array(sorted(set(PH.values())), dtype=object)
            cix = {c: i for i, c in enumerate(cats)}
        for it in range(NNULL):
            if unit:
                b_ix = np.lexsort((rng.random(len(lab)), grp))
                if fam == "status_role":
                    new = rc.copy(); new[a_ix] = rc[b_ix]
                    codes_new = (sc * len(rcats) + new)[codes]
                else:
                    new = lc.copy(); new[a_ix] = lc[b_ix]
                    codes_new = new[codes]
            else:
                mp = {}
                for s, dd in season_days.items():
                    k = int(rng.integers(10, len(dd) - 10))
                    lbl = [PH[d] for d in dd]
                    mp.update(dict(zip(dd, lbl[k:] + lbl[:k])))
                codes_new = np.array([cix[mp[d]] for d in dlist])[dcode]
            sim = pd.Series(pd.Categorical.from_codes(codes_new, categories=cats))
            M = {g: np.asarray(members(sim, g), dtype=bool) for g in groups}
            best = 0.0
            for _, g, app, s, side in keys_:
                gi, inv, u = DAY[(app, s, side)]
                best = max(best, abs(zstat(inv, len(u), M[g][gi], res[gi])))
            mx.append(best)
        mx = np.array(mx)
        emit("null", fam=fam, cells=len(keys_), p50=np.median(mx), p95=np.percentile(mx, 95),
             obs_max=max(abs(obs[k]) for k in keys_))
        for k in keys_:
            pv = (1 + (mx >= abs(obs[k])).sum()) / (1 + len(mx))
            if pv < .2:
                emit("null_cell", fam=fam, g=k[1], app=k[2], s=k[3], side=k[4], z=obs[k], p_family=pv)
        log("null done", fam)

    # ---- store
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_late11_out; CREATE TABLE nba_research.x2_late11_out (section text, j jsonb)")
        cur.executemany("INSERT INTO nba_research.x2_late11_out VALUES (%s,%s)", OUT)
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_late11_team; CREATE TABLE nba_research.x2_late11_team (game_date date, team text, opp text, status text, phase text)")
        rows = [(d, t, opp.get((d, t), ""), st, PH[d]) for (d, t), st in ST.items() if (d, t) in opp]
        cur.executemany("INSERT INTO nba_research.x2_late11_team VALUES (%s,%s,%s,%s,%s)", rows)
        U = L[L.app == "underdog"][["d", "nk", "role"]].drop_duplicates(["d", "nk"])
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_late11_role; CREATE TABLE nba_research.x2_late11_role (game_date date, name_key text, role text)")
        cur.executemany("INSERT INTO nba_research.x2_late11_role VALUES (%s,%s,%s)", list(U.itertuples(index=False, name=None)))
    log("stored", len(OUT), len(rows), len(U))


if __name__ == "__main__":
    main()
