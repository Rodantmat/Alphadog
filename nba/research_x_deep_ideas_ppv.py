#!/usr/bin/env python3
"""Independent check of SEASON_BAR P1/P2 PrizePicks passers. READ-ONLY on production; writes only nba_research.x_deep_ideas_log (run='ppv')."""
import os, json, datetime as dt, unicodedata, re
import numpy as np, pandas as pd, psycopg
D = dt.date.fromisoformat
C = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); C.execute("SET statement_timeout = 0")
def q(sql, p=None):
    cur = C.execute(sql, p); return pd.DataFrame(cur.fetchall(), columns=[x.name for x in cur.description])
C.execute("create table if not exists nba_research.x_deep_ideas_log(run text, ts timestamptz default now(), app text, kind text, m jsonb)")
C.execute("delete from nba_research.x_deep_ideas_log where run='ppv'")
def clean(o):
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (float, np.floating)): return float(o) if np.isfinite(o) else None
    if isinstance(o, np.integer): return int(o)
    return o
def log(app, kind, m):
    s = json.dumps(clean(m), default=str)
    C.execute("insert into nba_research.x_deep_ideas_log(run,app,kind,m) values('ppv',%s,%s,%s)", (app, kind, s)); print(app, kind, s, flush=True)
def nn(s): return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower())
S25, E25, S26, AE, E26 = D("2025-10-21"), D("2026-04-12"), D("2026-10-20"), D("2026-11-08"), D("2026-12-21")
MKI = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made", "player_points_rebounds_assists": "pra",
       "player_points_rebounds": "pts_reb", "player_points_assists": "pts_ast", "player_rebounds_assists": "reb_ast", "player_steals": "steals", "player_blocks": "blocks",
       "player_blocks_steals": "stocks", "player_turnovers": "turnovers", "player_double_double": "double_double", "player_triple_double": "triple_double",
       "player_field_goals": "fgm", "player_frees_made": "ftm", "player_frees_attempts": "fta", "player_fantasy_points": "fantasy_score"}
# ---------- game log ----------
G = q("""select replace(player_id,'nba_','') pid, game_date d, game_id::text gid, team_id::text team, matchup, min::float8 mn, pts::float8 pts, reb::float8 reb, ast::float8 ast, fg3m::float8 fg3m,
  stl::float8 stl, blk::float8 blk, tov::float8 tov, fga::float8 fga, fgm::float8 fgm, fg3a::float8 fg3a, fta::float8 fta, ftm::float8 ftm, oreb::float8 oreb, dreb::float8 dreb, pf::float8 pf
  from nba_stats.player_game_log where game_date between '2024-10-22' and '2026-12-21'""").drop_duplicates(["pid", "d"]).sort_values(["pid", "d"]).reset_index(drop=True)
x = G
ST = {"points": x.pts, "rebounds": x.reb, "assists": x.ast, "threes_made": x.fg3m, "pra": x.pts + x.reb + x.ast, "pts_reb": x.pts + x.reb, "pts_ast": x.pts + x.ast, "reb_ast": x.reb + x.ast,
      "steals": x.stl, "blocks": x.blk, "stocks": x.stl + x.blk, "turnovers": x.tov, "fga": x.fga, "fgm": x.fgm, "fg3a": x.fg3a, "fta": x.fta, "ftm": x.ftm, "oreb": x.oreb, "dreb": x.dreb,
      "personal_fouls": x.pf, "two_pointers_made": x.fgm - x.fg3m, "two_pointers_attempted": x.fga - x.fg3a, "fantasy_score": x.pts + 1.2 * x.reb + 1.5 * x.ast + 3 * x.stl + 3 * x.blk - x.tov}
tens = sum((x[c] >= 10).astype(int) for c in ["pts", "reb", "ast", "stl", "blk"]); ST["double_double"] = (tens >= 2).astype(float); ST["triple_double"] = (tens >= 3).astype(float)
ST = pd.DataFrame(ST); SI = {s: i for i, s in enumerate(ST.columns)}; SV = ST.values.astype(float)
G["home"] = G.matchup.str.contains("vs.", regex=False); G["opp"] = G.matchup.str.split().str[-1]
pos = q("select replace(player_id,'nba_','') pid, position from nba_ref.players").drop_duplicates("pid"); posmap = {p: (str(v)[0] if v else "F") for p, v in zip(pos.pid, pos.position)}
nm = q("select replace(player_id::text,'nba_','') pid, norm_name from nba_ref.player_name_map"); n2p = {}
have = set(G.pid)
for p, n in zip(nm.pid, nm.norm_name): n2p.setdefault(nn(n), p)
for p, n in zip(nm.pid, nm.norm_name):
    if p in have: n2p[nn(n)] = p
def legs(app):
    L = q("""select distinct on (game_date,player_id,prop,line,side,line_type) game_date d, replace(player_id,'nba_','') pid, prop, line::float8 line, side, line_type lt, mult::float8 mult,
      hit_rate_d::float8 hrd, hit_prob::float8 hp from nba_score.board_roi where app=%s and mult is not null and ((game_date between %s and %s) or (game_date between %s and %s))
      order by game_date,player_id,prop,line,side,line_type,built_at desc""", (app, S25, E25, S26, E26))
    return L.reset_index(drop=True)
def windows(app):
    W = q("""select game_date d, player, market_key mk, side, line::float8 line, max(multiplier::float8) wm, bool_or(snapshot_ts::timestamptz >= nullif(commence_time::text,'')::timestamptz) late
      from nba_market.board_snapshots where bookmaker=%s and snapshot_label='window' and game_date between %s and %s group by 1,2,3,4,5""", (app, S25, E26))
    base = W.mk.str.replace("_alternate", "", regex=False); W["prop"] = base.map(MKI)
    for suf in ("_q1", "_h1"):
        ix = base.str.endswith(suf); m_ = base[ix].str[:-3].map(MKI); W.loc[ix, "prop"] = [v + suf if isinstance(v, str) else None for v in m_]
    um = {p: n2p.get(nn(p)) for p in W.player.unique()}; W["pid"] = W.player.map(um)
    W = W.dropna(subset=["prop", "pid"])
    return W.groupby(["d", "pid", "prop", "side", "line"], as_index=False).agg(wm=("wm", "max"), late=("late", "max"))
def grade(L):
    j = L[["pid", "d"]].merge(G[["pid", "d"]].assign(r=np.arange(len(G))), on=["pid", "d"], how="left").r.values
    ok = np.isfinite(j.astype(float)); r = np.where(ok, np.nan_to_num(j.astype(float)), 0).astype(int)
    k = L["prop"].map(SI).values.astype(float); okk = ok & np.isfinite(k)
    val = np.where(okk, SV[r, np.nan_to_num(k).astype(int)], np.nan)
    void = ~okk | (np.nan_to_num(G.mn.values[r]) <= 0) | np.isnan(val) | (val == L.line.values)
    L["won"] = np.where(L.side == "Over", val > L.line, val < L.line).astype(float); L["void"] = void
    last = G.drop_duplicates("pid", keep="last")
    asof = G[["pid", "d", "team"]].assign(d2=pd.to_datetime(G.d)).drop(columns="d").sort_values("d2"); L["d2"] = pd.to_datetime(L.d); L["_i"] = np.arange(len(L))
    pv = pd.merge_asof(L[["_i", "pid", "d2"]].sort_values("d2"), asof, on="d2", by="pid", allow_exact_matches=False).sort_values("_i")
    team = np.where(okk, G.team.values[r], pv.team.values)
    L["team"] = team; gm = G[["d", "team", "gid", "opp", "home"]].drop_duplicates(["d", "team"])
    L = L.drop(columns=["d2", "_i"]).merge(gm, on=["d", "team"], how="left")
    return L[L.gid.notna()].reset_index(drop=True)
def gl_rate(L, N, same_home):
    """hit rate of the player's last N games strictly before d (optionally same home/away) against this line"""
    w = np.zeros(len(L)); n = np.zeros(len(L))
    gk = {}
    for i, (p, h) in enumerate(zip(G.pid.values, G.home.values)): gk.setdefault((p, bool(h)) if same_home else (p,), []).append(i)
    gk = {k: (np.array(v), G.d.values[v]) for k, v in gk.items()}
    keys = list(zip(L.pid.values, L.home.values.astype(bool))) if same_home else [(p,) for p in L.pid.values]
    groups = {}
    for i, (k, d, pr) in enumerate(zip(keys, L.d.values, L["prop"].values)): groups.setdefault((k, d, pr), []).append(i)
    line = L.line.values; over = (L.side == "Over").values
    for (k, d, pr), ix in groups.items():
        if k not in gk or pr not in SI: continue
        rows, ds = gk[k]; e = np.searchsorted(ds, d, "left")
        v = SV[rows[max(0, e - N):e], SI[pr]]; v = v[np.isfinite(v)]
        if not len(v): continue
        ix = np.array(ix); hit = np.where(over[ix][:, None], v[None, :] > line[ix][:, None], v[None, :] < line[ix][:, None])
        w[ix] = hit.sum(1); n[ix] = len(v)
    return w, n
def hist_rate(L, H, cols, N):
    """trailing hit record over graded legs strictly before d, keyed by cols (same for every leg of the key)"""
    h = H.sort_values("d", kind="stable"); hg = {}
    for k, d, w in zip(zip(*[h[c].values for c in cols]), h.d.values, h.won.values): a = hg.setdefault(k, ([], [])); a[0].append(d); a[1].append(w)
    hg = {k: (np.array(v[0]), np.concatenate([[0], np.cumsum(v[1])])) for k, v in hg.items()}
    w = np.zeros(len(L)); n = np.zeros(len(L))
    for i, (k, d) in enumerate(zip(zip(*[L[c].values for c in cols]), L.d.values)):
        g = hg.get(k)
        if g is None: continue
        e = np.searchsorted(g[0], d, "left"); a = 0 if N is None else max(0, e - N); w[i] = g[1][e] - g[1][a]; n[i] = e - a
    return w, n
DEPTH = np.array([1, 2, 3, 5, 8, 10, 15, 20, 30, 50]); ND = len(DEPTH)
def fam_score(L, raws):
    """walk-forward value of the leg's depth on each day (only earlier months), as in the phase-2 script"""
    mm = L.mm.values; months = np.array([d.year * 12 + d.month for d in L.d]); um = np.unique(months); mi = np.searchsorted(um, months); NY = len(um)
    seas = np.array([((y - 1) // 12) if ((y - 1) % 12 + 1) >= 7 else ((y - 1) // 12 - 1) for y in um])
    WT = np.zeros((NY, NY))
    for i in range(NY):
        for j in range(i): WT[i, j] = {0: 1.0, 1: 0.5}.get(int(seas[i] - seas[j]), 0.25)
    day = pd.factorize(L.d, sort=True)[0]; valid = ~L["void"].values; val = valid * L.won.values * mm
    groups = [pd.factorize(pd.MultiIndex.from_arrays([L["prop"], L["lt"], L.side]))[0], pd.factorize(pd.MultiIndex.from_arrays([L["lt"], L.side]))[0]]
    out = np.full(len(L), np.nan)
    rng = np.random.default_rng(5); noise = rng.random(len(L)) * 1e-5
    for r in raws:
        score = r * mm + noise
        for gc in groups:
            s = np.where(np.isfinite(score))[0]; s = s[np.lexsort((-score[s], day[s], gc[s]))]
            key = gc[s].astype(np.int64) * 100000 + day[s]; st = np.r_[0, np.where(np.diff(key))[0] + 1]
            rk = np.arange(len(s)) - np.repeat(st, np.diff(np.r_[st, len(s)]))
            b = np.searchsorted(DEPTH, rk + 1); s = s[b < ND]; b = b[b < ND]
            ng = int(gc.max()) + 1; idx = (gc[s] * ND + b) * NY + mi[s]
            nmo = np.bincount(idx, valid[s].astype(float), ng * ND * NY).reshape(ng, ND, NY).cumsum(1)
            vmo = np.bincount(idx, val[s], ng * ND * NY).reshape(ng, ND, NY).cumsum(1)
            wn = nmo @ WT.T; wv = vmo @ WT.T
            prior = (wv + 50) / (wn + 100); prior[wn < 60] = np.nan
            pm = np.fmax.accumulate(prior[:, ::-1, :], axis=1)[:, ::-1, :]
            out[s] = np.fmax(out[s], pm[gc[s], b, mi[s]])
    return out
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}
PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
WIN = [("s25", S25, E25), ("A", S26, AE), ("B", D("2026-11-09"), E26), ("B1", D("2026-11-09"), D("2026-11-30")), ("B2", D("2026-12-01"), E26), ("pretip", D("2026-12-17"), E26)]
def build(L, score, thr, mask, size, nmax, cap, games=False, band=None):
    sc = np.where(mask & np.isfinite(score) & (score >= thr), score, np.nan)
    ix = np.where(np.isfinite(sc))[0]
    day = L.d.values; dc = pd.factorize(L.d, sort=True)[0]
    ix = ix[np.lexsort((-sc[ix], dc[ix]))]
    pid = L.pid.values; team = (L.gid if games else L.team).values
    out, meta = [], []
    st = np.r_[0, np.where(np.diff(dc[ix]))[0] + 1, len(ix)] if len(ix) else [0]
    for a, b in zip(st[:-1], st[1:]):
        cand = ix[a:b][:(band or 220)]
        if len(cand) < size: continue
        used, sets = {}, []
        for k in range(nmax):
            cur, cp, ct = [], set(), set()
            for i in cand:
                p = pid[i]
                if used.get(p, 0) >= cap or p in cp or team[i] in ct: continue
                if any(p in u and len(cp & u) >= 1 for u in sets): continue
                cur.append(i); cp.add(p); ct.add(team[i])
                if len(cur) == size: break
            if len(cur) < size: break
            sets.append(cp)
            for p in cp: used[p] = used.get(p, 0) + 1
            out.append(cur); meta.append(day[cur[0]])
    return np.array(out, int).reshape(-1, size), np.array(meta, dtype=object)
def pay(L, sl, won, flex):
    if not len(sl): return np.zeros(0)
    V = L["void"].values[sl]; W = (won[sl] > 0) & ~V; n2 = (~V).sum(1); h = W.sum(1); size = sl.shape[1]
    F = np.where(V, 1.0, L.mm.values[sl]).prod(1); out = np.ones(len(sl))
    for n in range(2, size + 1):
        m = n2 == n
        if not m.any(): continue
        if not flex or n == 2: v = np.where(h == n, PPP[n] * F, 0.0)
        else:
            tab = np.zeros(7)
            for k_, v_ in PPF[n].items(): tab[k_] = v_
            fh = np.where(W, L.mm.values[sl], 1.0).prod(1)
            v = tab[h] * np.where(h == n, F, np.minimum(F, fh))
        out = np.where(m, v, out)
    return out - 1
def stats(L, sl, days, won, flex, full=True):
    pr = pay(L, sl, won, flex); o = {}
    for n, lo, hi in WIN:
        m = np.array([lo <= d <= hi for d in days], bool); o["roi_" + n] = round(float(100 * pr[m].mean()), 1) if m.any() else None; o["n_" + n] = int(m.sum())
    if full:
        for tag, lo, hi in (("cur", S26, E26), ("s25", S25, E25)):
            m = np.array([lo <= d <= hi for d in days], bool)
            if not m.any(): continue
            s = pd.Series(pr[m], index=days[m]); dp = s.groupby(level=0).sum().sort_index(); nnn = s.groupby(level=0).size()
            keep = ~s.index.isin(dp.sort_values(ascending=False).index[:3])
            cs = np.cumsum(dp.values); hi_ = np.maximum.accumulate(np.maximum(cs, 0)); run = mx = 0
            for v in dp.values:
                run = run + 1 if v < 0 else 0; mx = max(mx, run)
            o[tag + "_no_best3"] = round(float(100 * s[keep].mean()), 1) if keep.any() else None
            o[tag + "_betting_days"] = int(len(dp)); o[tag + "_losing_days"] = int((dp < 0).sum()); o[tag + "_run"] = int(mx); o[tag + "_maxdd"] = round(float((hi_ - cs).max()), 1)
            o[tag + "_slips_per_day"] = round(float(nnn.mean()), 2)
    return o
# ---------- PrizePicks ----------
L = legs("prizepicks")
L = L[~((L["lt"] != "regular") & (L.side == "Under"))].reset_index(drop=True)
bad = ((L["lt"] == "goblin") & (L.mult > 1.80)) | ((L["lt"] == "demon") & (L.mult < 1.77)) | ((L["lt"] != "regular") & ((L.mult - 1.7857).abs() < 0.006))
L["bad"] = bad
L = grade(L)
L["per"] = np.where(L.d < S26, "s25", np.where(L.d <= AE, "A", np.where(L.d <= D("2026-12-16"), "B", "pretip")))
W = windows("prizepicks")
L = L.merge(W, on=["d", "pid", "prop", "side", "line"], how="left")
L["inw"] = L.wm.notna() | L.late.notna()
log("prizepicks", "audit_window", {f"{p}|{lt}": {"n": len(g), "in_window": round(float(g.inw.mean()), 3), "default_or_contradictory": int(g.bad.sum()),
    "window_mult_median": float(g.wm.median()), "stored_mult_median": float(g.mult.median()), "late": round(float((g.late == True).mean()), 3)} for (p, lt), g in L.groupby(["per", "lt"])})
log("prizepicks", "audit_hit_by_window", {f"{p}|{lt}|{'in' if w else 'out'}": {"n": len(g), "hit": round(float(g.won.mean()), 3), "flat_roi_std": round(float((g.won * g.mult).mean() - 1), 3)}
    for (p, lt, w), g in L[~L["void"]].groupby(["per", "lt", "inw"])})
L = L[~L.bad].reset_index(drop=True)
LOW = ["regular", "goblin"]
def run_variant(vn, T):
    T = T.copy(); T["mm"] = T.mult / 1.786
    T["home"] = T.home.fillna(False).astype(bool); T["pos"] = T.pid.map(posmap).fillna("F")
    H = T[~T["void"]].drop_duplicates(["d", "pid", "prop", "side", "line", "lt"])
    def shr(w, n, mn=3): return np.where(n >= mn, (w + 1.5) / (n + 3), np.nan)
    sig = {}
    sig["gl10"] = fam_score(T, [shr(*gl_rate(T, 10, False))])
    sig["glha"] = fam_score(T, [shr(*gl_rate(T, 15, True))])
    sig["pps"] = fam_score(T, [shr(*hist_rate(T, H, ["pid", "prop", "side"], N)) for N in (10, 20, None)])
    sig["posopp"] = fam_score(T, [shr(*hist_rate(T, H, ["pos", "opp", "prop", "side"], None))])
    over = (T.side == "Over").values; lt = T["lt"].values; allm = np.ones(len(T), bool); low = np.isin(lt, LOW)
    w10, n10 = gl_rate(T, 10, False)
    steal = (lt == "regular") & (T.side == "Under").values & (T["prop"] == "steals").values
    trz = np.where(n10 >= 8, w10 / np.maximum(n10, 1), np.nan)
    rng = np.random.default_rng(3); noise = rng.random(len(T)) * 1e-5
    SETS = {  # name: (score, thr, mask, size, flex, per_day, games, band)
        "P2_glha_6P": (sig["glha"], .55, low, 6, 0, 3, False, None),
        "P2_glha_6F": (sig["glha"], .55, low, 6, 1, 3, False, None),
        "P2_gl10_over_5P": (sig["gl10"], .55, over, 5, 0, 6, False, None),
        "P2_pps_4P": (sig["pps"], .575, allm, 4, 0, 6, False, None),
        "P2_posopp_over_5P": (sig["posopp"], .55, over, 5, 0, 30, False, None),
        "P1_underSteals_5P": (np.nan_to_num(T.hrd.values, nan=-1) + noise, 0, steal, 5, 0, 3, True, 15),
        "P1_underSteals_5F": (np.nan_to_num(T.hrd.values, nan=-1) + noise, 0, steal, 5, 1, 3, True, 15),
        "P1_trail10ge80_5P": (np.where(trz >= .8, 1 / T.mult.values + noise, np.nan), 0, lt == "regular", 5, 0, 1, False, 15),
    }
    grp = T.groupby(["d", "prop", "lt", "side", np.digitize(T.mult, [1.2, 1.4, 1.6, 1.75, 1.82, 2.1, 2.6, 3.6])]).indices
    won = T.won.values.copy(); void = T["void"].values
    shuf = []
    for _ in range(30):
        w2 = won.copy()
        for ix in grp.values():
            a = ix[~void[ix]]
            if len(a) > 1: w2[a] = won[rng.permutation(a)]
        shuf.append(w2)
    for name, (sc, thr, mask, size, flex, pdm, games, band) in SETS.items():
        for cap in (2, 3):
            sl, days = build(T, sc, thr, mask, size, pdm, cap, games, band)
            o = stats(T, sl, days, won, flex)
            if cap == 2:
                pl = [stats(T, sl, days, w2, flex, False) for w2 in shuf]
                for k in ("A", "B", "B2", "s25"):
                    v = np.array([p_["roi_" + k] for p_ in pl if p_["roi_" + k] is not None])
                    if len(v) and o["roi_" + k] is not None: o["plc_" + k + "_mean"] = round(float(v.mean()), 1); o["plc_" + k + "_p"] = round(float((np.sum(v >= o["roi_" + k]) + 1) / (len(v) + 1)), 3)
            o.update(variant=vn, set=name, cap=cap); log("prizepicks", "set", o)
        for tag, t2, sz, pd_ in (("thr-", thr - .01, size, pdm), ("thr+", thr + .01, size, pdm), ("size-1", thr, size - 1, pdm), ("size+1", thr, size + 1, pdm), ("per_day1", thr, size, 1), ("per_day3", thr, size, 3), ("per_day10", thr, size, 10)):
            if thr == 0 and tag.startswith("thr"): continue
            if sz < 2 or sz > 6 or (flex and sz < 3): continue
            sl, days = build(T, sc, t2, mask, sz, pd_, 2, games, band)
            o = stats(T, sl, days, won, flex, False)
            log("prizepicks", "neigh", {"variant": vn, "set": name, "setting": tag, **{k: o[k] for k in ("roi_A", "n_A", "roi_B", "n_B", "roi_B2", "roi_s25")}})
run_variant("1_as_stored", L)
# as offered: the 26/27 and 25/26 leg must be in the PrizePicks decision-window snapshot (same player, prop, side, line) and not captured after tip
run_variant("2_window_only", L[L.inw & (L.late != True)].reset_index(drop=True))
log("prizepicks", "done", {})
# ---------- price-defect audit, Fliff / Sleeper / Betr ----------
for app in ("fliff", "sleeper"):
    X = legs(app); X = grade(X); X = X[X.d >= S26]
    w = windows(app); X = X.merge(w, on=["d", "pid", "prop", "side", "line"], how="left")
    X["per"] = np.where(X.d <= AE, "A", np.where(X.d <= D("2026-12-16"), "B", "pretip")); X["inw"] = X.wm.notna()
    out = {}
    for p, g in X.groupby("per"):
        v = g[~g["void"]]; m = v.wm.between(1.01, 20)
        out[p] = {"n": len(g), "in_window": round(float(g.inw.mean()), 3), "at_1.7857": round(float(((g.mult - 1.7857).abs() < .006).mean()), 4),
                  "stored_eq_window_price": round(float(((v.mult - v.wm).abs() < .03)[m].mean()), 3) if m.any() else None,
                  "flat_roi_in": round(float((v.won * v.mult)[v.inw].mean() - 1), 3), "flat_roi_out": round(float((v.won * v.mult)[~v.inw].mean() - 1), 3) if (~v.inw).any() else None,
                  "flat_roi_top_price_in": round(float((v.won * v.mult)[v.inw & (v.mult >= 2.5)].mean() - 1), 3)}
    log(app, "audit_price", out)
log("all", "done", {})
