#!/usr/bin/env python3
"""Independent check of SEASON_BAR_P3 Underdog 2-pick sets. READ-ONLY on production; writes only nba_research.x_deep_ideas_log (run='p3v')."""
import os, json, datetime as dt, collections
import numpy as np, pandas as pd, psycopg
D = dt.date.fromisoformat
C = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); C.execute("SET statement_timeout = 0")
def q(sql, p=None):
    cur = C.execute(sql, p); return pd.DataFrame(cur.fetchall(), columns=[x.name for x in cur.description])
C.execute("create table if not exists nba_research.x_deep_ideas_log(run text, ts timestamptz default now(), app text, kind text, m jsonb)")
C.execute("delete from nba_research.x_deep_ideas_log where run='p3v'")
def clean(o):
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, float) and not np.isfinite(o): return None
    return o
def log(kind, m):
    m = clean(m)
    C.execute("insert into nba_research.x_deep_ideas_log(run,app,kind,m) values('p3v','underdog',%s,%s)", (kind, json.dumps(m, default=str)))
    print(kind, json.dumps(m, default=str), flush=True)
STD = 1 / 0.56
# ---------- legs ----------
L = q("""select distinct on (game_date,player_id,prop,line,side,line_type) game_date d, replace(player_id,'nba_','') pid, prop, line::float8 line, side, line_type lt,
  hit_rate_est::float8 hre, hit_rate_d::float8 hrd, hit_prob::float8 hp, mult::float8 mult from nba_score.board_roi where app='underdog' and hit_rate_est is not null and mult is not null
  and prop<>'dunks' and ((game_date between '2025-10-21' and '2026-04-12') or (game_date between '2026-10-20' and '2026-12-21'))
  order by game_date,player_id,prop,line,side,line_type,built_at desc""")
G = q("""select replace(player_id,'nba_','') pid, game_date d, game_id::text gid, team_id::text team, min::float8 mn, pts::float8 pts, reb::float8 reb, ast::float8 ast, fg3m::float8 fg3m,
  stl::float8 stl, blk::float8 blk, tov::float8 tov, dd2::float8 dd2, td3::float8 td3, fga::float8 fga, fgm::float8 fgm, fg3a::float8 fg3a, fta::float8 fta, ftm::float8 ftm,
  oreb::float8 oreb, dreb::float8 dreb, pf::float8 pf from nba_stats.player_game_log where game_date between '2025-09-01' and '2026-12-21'""").drop_duplicates(["pid", "d"]).sort_values(["pid", "d"])
G["tm"] = G.groupby("pid").mn.transform(lambda s: s.fillna(0).shift(1).rolling(10, min_periods=3).mean())
PL = q("""select replace(player_id::text,'nba_','') pid, game_date d, period::text period, pts::float8 pts, reb::float8 reb, ast::float8 ast, fg3m::float8 fg3m
  from nba_stats.player_period_log where game_date between '2025-10-21' and '2026-12-21' and period::text in ('1','2','3','4')""").drop_duplicates(["pid", "d", "period"]).fillna(0)
def agg(t, s):
    g = t.groupby(["pid", "d"])[["pts", "reb", "ast", "fg3m"]].sum(); g.columns = [c + s for c in g.columns]; return g
QT = agg(PL[PL.period == "1"], "_q1").join(agg(PL[PL.period.isin(["1", "2"])], "_h1"), how="outer")
QT = QT.join(PL.assign(nq3=(PL.pts >= 3).astype(float), nq5=(PL.pts >= 5).astype(float)).groupby(["pid", "d"])[["nq3", "nq5"]].sum(), how="outer").reset_index()
F = q("""select distinct game_date d, lower(regexp_replace(player,'[^A-Za-z]','','g')) pn, base_market bm, line::float8 line from nba_market.ud_line_flags
  where coalesce(prediction_market,false) or coalesce(hide,false)""")
MKI = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made", "player_points_rebounds_assists": "pra",
       "player_points_rebounds": "pts_reb", "player_points_assists": "pts_ast", "player_rebounds_assists": "reb_ast", "player_steals": "steals", "player_blocks": "blocks",
       "player_blocks_steals": "stocks", "player_turnovers": "turnovers", "player_double_double": "double_double", "player_triple_double": "triple_double",
       "player_fantasy_points": "fantasy_score"}
nm = q("select player_id::text pid, norm_name pn from nba_ref.player_name_map"); nm["pid"] = nm.pid.str.replace("nba_", ""); nm["pn"] = nm.pn.str.replace(r"[^a-z]", "", regex=True)
F["prop"] = F.bm.map(MKI); F = F.dropna(subset=["prop"])[["d", "pn", "prop", "line"]].drop_duplicates(); F["bad"] = True
L = L.merge(nm.drop_duplicates("pid"), on="pid", how="left").merge(F, on=["d", "pn", "prop", "line"], how="left")
L = L[L.bad != True].drop(columns=["bad"])
L = L.merge(G[["pid", "d", "gid", "team", "mn", "tm", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "dd2", "td3", "fga", "fgm", "fg3a", "fta", "ftm", "oreb", "dreb", "pf"]], on=["pid", "d"], how="left").merge(QT, on=["pid", "d"], how="left").reset_index(drop=True)
x = L
m = {"points": x.pts, "rebounds": x.reb, "assists": x.ast, "threes_made": x.fg3m, "steals": x.stl, "blocks": x.blk, "turnovers": x.tov, "pra": x.pts + x.reb + x.ast,
     "pts_reb": x.pts + x.reb, "pts_ast": x.pts + x.ast, "reb_ast": x.reb + x.ast, "stocks": x.stl + x.blk, "double_double": x.dd2, "triple_double": x.td3, "oreb": x.oreb,
     "dreb": x.dreb, "fga": x.fga, "fgm": x.fgm, "fg3a": x.fg3a, "fta": x.fta, "ftm": x.ftm, "personal_fouls": x.pf, "two_pointers_made": x.fgm - x.fg3m,
     "two_pointers_attempted": x.fga - x.fg3a, "fantasy_score": x.pts + 1.2 * x.reb + 1.5 * x.ast + 3 * x.stl + 3 * x.blk - x.tov, "points_q1": x.pts_q1,
     "rebounds_q1": x.reb_q1, "assists_q1": x.ast_q1, "threes_made_q1": x.fg3m_q1, "pra_q1": x.pts_q1 + x.reb_q1 + x.ast_q1, "points_h1": x.pts_h1,
     "rebounds_h1": x.reb_h1, "assists_h1": x.ast_h1, "threes_made_h1": x.fg3m_h1, "pra_h1": x.pts_h1 + x.reb_h1 + x.ast_h1, "quarters_3p_points": x.nq3, "quarters_5p_points": x.nq5}
val = np.full(len(L), np.nan)
for k, v in m.items():
    ix = (L["prop"] == k).values; val[ix] = v.values[ix]
L["void"] = L.gid.isna().values | (L.mn.fillna(0).values <= 0) | np.isnan(val) | (val == L.line.values)
L["won"] = np.where(L.side == "Over", val > L.line, val < L.line).astype(int)
# team/game as-of for voided players: last known team
last = G.drop_duplicates("pid", keep="last").set_index("pid").team
asof = G[["pid", "d", "team"]].assign(d2=pd.to_datetime(G.d)).drop(columns="d").sort_values("d2")
L["d2"] = pd.to_datetime(L.d)
prev = pd.merge_asof(L[["pid", "d2"]].drop_duplicates().sort_values("d2"), asof, on="d2", by="pid", allow_exact_matches=False)
L = L.merge(prev.rename(columns={"team": "pteam"}), on=["pid", "d2"], how="left")
L["team"] = L.team.fillna(L.pteam)
gm = G[["d", "team", "gid"]].drop_duplicates(["d", "team"]).rename(columns={"gid": "gid2"})
L = L.merge(gm, on=["d", "team"], how="left"); L["gid"] = L.gid.fillna(L.gid2)
L = L[L.team.notna() & L.gid.notna()].drop(columns=["d2", "gid2", "pteam"]).reset_index(drop=True)
L["per"] = np.where(L.d < D("2026-10-20"), "s25", np.where(L.d <= D("2026-11-08"), "A", np.where(L.d <= D("2026-12-16"), "B", "pretip")))
log("legs", {"n": len(L), "void": int(L.void.sum())})
# ---------- audit 1: discounted lines priced at the standard multiplier ----------
L["lowstd"] = (L["lt"] == "lower_payout") & ((L.mult - STD).abs() < 0.01)
log("audit_lower_at_std", {p: {"lower": int(((g["lt"] == "lower_payout")).sum()), "at_std": int(g.lowstd.sum())} for p, g in L.groupby("per")})
# ---------- audit 2: snapshot multipliers ----------
S = q("""select distinct on (game_date, snapshot_label, player, market_key, line, side) game_date d, snapshot_label lab, player, market_key mk, line::float8 line, side,
  multiplier::float8 raw, (commence_time::timestamptz > fetched_at) pre from nba_market.board_snapshots where bookmaker='underdog' and game_date between '2026-10-20' and '2026-12-21'
  order by game_date, snapshot_label, player, market_key, line, side, fetched_at desc""")
base = S.mk.str.replace("_alternate", "", regex=False)
S["prop"] = base.map(MKI)
for suf in ("_q1", "_h1"):
    ix = base.str.endswith(suf)
    S.loc[ix, "prop"] = base[ix].str[:-3].map(MKI).astype(object) + suf
S["pn"] = S.player.str.replace(r"[^A-Za-z]", "", regex=True).str.lower()
S = S.dropna(subset=["prop"])
key = ["d", "pn", "prop", "line", "side"]
def snap(lab): return S[S.lab == lab].drop_duplicates(key)[key + ["raw"]].rename(columns={"raw": "raw_" + lab}).assign(**{"in_" + lab: True})
for lab in ("morning", "window", "close"):
    L = L.merge(snap(lab), on=key, how="left"); L["in_" + lab] = L["in_" + lab].fillna(False).astype(bool)
log("snapshot_labels", S.lab.value_counts().to_dict())
cur = L[L.per != "s25"]
for name, t in (("lower_at_std", cur[cur.lowstd]), ("lower_discounted", cur[(cur["lt"] == "lower_payout") & ~cur.lowstd]), ("regular", cur[cur["lt"] == "regular"]), ("higher", cur[cur["lt"] == "higher_payout"])):
    log("audit_snapshot_" + name, {"n": len(t), "in_window": round(float(t.in_window.mean()), 3), "in_morning": round(float(t.in_morning.mean()), 3), "in_close": round(float(t.in_close.mean()), 3),
        "med_raw_window": float(t.raw_window.median()), "med_raw_close": float(t.raw_close.median()), "med_stored_over_std": float((t.mult / STD).median()),
        "stored_matches_window": round(float(((t.mult / STD - t.raw_window).abs() < 0.02)[t.raw_window.notna()].mean()), 3)})
# ---------- audit 3: estimate recomputed from as-of coefficients ----------
co = q("select asof, app, lt, side, a, b, c from nba_score.roi_coef where app='underdog'")
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def layer_d(T, mult):
    out = np.array(T.hp, float); be = 1 / np.asarray(mult, float)
    asofs = sorted(co["asof"].unique())
    A = np.array([max([a for a in asofs if a <= d], default=None) or D("1900-01-01") for d in T.d])
    for r in co.itertuples(index=False):
        ix = (A == r.asof) & (T["lt"] == r.lt).values & (T.side == r.side).values
        if ix.any(): out[ix] = 1 / (1 + np.exp(-(r.a + r.b * logit(T.hp.values[ix]) + r.c * logit(be[ix]))))
    return np.clip(out, .005, .995)
rec = layer_d(L, L.mult)
log("audit_recompute", {p: {"match_hrd": round(float(np.mean(np.abs(rec[ix] - L.hrd.values[ix]) < 2e-3)), 3), "match_hre": round(float(np.mean(np.abs(rec[ix] - L.hre.values[ix]) < 2e-3)), 3),
    "mean_abs_hre_minus_rec": round(float(np.mean(np.abs(rec[ix] - L.hre.values[ix]))), 4)} for p, ix in L.groupby("per").indices.items()})
# audit 4: does the model probability know tonight's minutes? (regular legs, played)
for p, g in L[(L["lt"] == "regular") & ~L.void & L.tm.notna() & (L.prop.isin(["points", "rebounds", "assists", "pra"]))].groupby("per"):
    sgn = np.where(g.side == "Over", 1.0, -1.0)
    log("audit_minutes_leak", {"per": p, "n": len(g), "corr_hp_vs_minutes_surprise": round(float(np.corrcoef((g.hp - 0.5) * sgn, g.mn - g.tm)[0, 1]), 4)})
# ---------- sets ----------
def calibrate(T):
    ym = np.array([d.year * 100 + d.month for d in T.d]); X = np.column_stack([np.ones(len(T)), logit(T.hre.values), logit(1 / np.maximum(T.mult.values, 1.02))])
    p = np.clip(T.hre.values.astype(float), .02, .98); Y = T.won.values.astype(float); V = T.void.values
    for _, ix in T.groupby(["lt", "side"]).indices.items():
        for mo in np.unique(ym[ix]):
            tg = ix[ym[ix] == mo]; tr = ix[(ym[ix] < mo) & ~V[ix]]
            if len(tr) < 500: continue
            tr = tr[-120000:]; pri = np.array([0., 1., 0.]); b = pri.copy()
            for _i in range(12):
                z = 1 / (1 + np.exp(-X[tr] @ b)); g = X[tr].T @ (Y[tr] - z) - 3 * (b - pri); H = (X[tr] * (z * (1 - z))[:, None]).T @ X[tr] + 3 * np.eye(3)
                st = np.linalg.solve(H, g); b = b + st
                if np.abs(st).max() < 1e-6: break
            p[tg] = 1 / (1 + np.exp(-X[tg] @ b))
    return p
def build(T, K=3, skip=0, pfloor=0.0, wheel_n=6, raw=False):
    """returns {set: list of (day, i, j)}; 2-leg slips, distinct players, two teams, no two slips share both players, player cap 2"""
    p = np.clip(T.hre.values, .02, .98) if raw else calibrate(T)
    mm = T.mult.values / STD; ev = p * mm
    pid = T.pid.values; team = T.team.values; over = (T.side == "Over").values; prop = T["prop"].values
    days = sorted(T.d.unique()); by = T.groupby("d").indices
    under, rich = {}, {}
    for d in days:
        ids = by[d]; top = ids[np.argsort(-ev[ids], kind="stable")[:30]]
        under[d] = float(np.mean(~over[top])); rich[d] = float((ev[ids] >= 0.55).sum())
    rv = [rich[d] for d in days]
    richday = {d: (i > 5 and rich[d] >= np.median(rv[max(0, i - 30):i])) for i, d in enumerate(days)}
    out = collections.defaultdict(list)
    def take(c):
        used = collections.Counter(); sets = []; res = []
        for _ in range(K):
            cur = []
            for slot in range(2):
                for i in c:
                    if used[pid[i]] >= 2 or (cur and (pid[i] == pid[cur[0]] or team[i] == team[cur[0]])): continue
                    if cur and {pid[cur[0]], pid[i]} in sets: continue
                    cur.append(i); break
                else: break
            if len(cur) < 2: break
            res.append(cur); sets.append({pid[cur[0]], pid[cur[1]]})
            for i in cur: used[pid[i]] += 1
        return res
    for d in days:
        ids = by[d]; ids = ids[np.argsort(-ev[ids], kind="stable")]
        best, seen, perpl, seenp = [], set(), [], set()
        for i in ids:
            if p[i] < pfloor: continue
            k = (pid[i], prop[i], over[i])
            if k not in seen: seen.add(k); best.append(i)
        best = best[skip:]
        for i in best:
            if pid[i] not in seenp: seenp.add(pid[i]); perpl.append(i)
        top = [(d, a, b) for a, b in take(best)]
        out["TopEV"] += top
        if under[d] >= .6: out["TopEV_underboard"] += top
        ov = [(d, a, b) for a, b in take([i for i in best if over[i]])]
        if richday[d]: out["AllOver_richboard"] += ov
        if best:
            core = best[0]
            rest = [i for i in perpl if pid[i] != pid[core]][:wheel_n]
            wh = [(d, core, j) for j in rest if team[j] != team[core]]
            out["Wheel"] += wh
            if under[d] >= .6: out["Wheel_underboard"] += wh
    return out
WIN = [("s25", D("2025-10-21"), D("2026-04-12")), ("A", D("2026-10-20"), D("2026-11-08")), ("B", D("2026-11-09"), D("2026-12-21")), ("B1", D("2026-11-09"), D("2026-11-30")),
       ("B2", D("2026-12-01"), D("2026-12-21")), ("pretip", D("2026-12-17"), D("2026-12-21")), ("cur", D("2026-10-20"), D("2026-12-21"))]
def pnl(T, slips, won):
    if not slips: return np.zeros(0)
    a = np.array([s[1] for s in slips]); b = np.array([s[2] for s in slips]); mm = T.mult.values / STD; v = T.void.values; g = T.gid.values
    pay = 3.5 * mm[a] * mm[b] * np.where(g[a] == g[b], .95, 1.0)
    return np.where(v[a] | v[b], 0.0, np.where((won[a] > 0) & (won[b] > 0), pay - 1, -1.0))
def stats(T, slips, won, full=True):
    pr = pnl(T, slips, won); days = np.array([s[0] for s in slips], dtype=object); o = {}
    for n, lo, hi in WIN:
        m_ = np.array([lo <= d <= hi for d in days], bool); o["roi_" + n] = round(float(100 * pr[m_].mean()), 1) if m_.any() else None; o["n_" + n] = int(m_.sum())
    if full:
        for n, lo, hi in (("cur", D("2026-10-20"), D("2026-12-21")), ("s25", D("2025-10-21"), D("2026-04-12"))):
            m_ = np.array([lo <= d <= hi for d in days], bool)
            if not m_.any(): continue
            s = pd.Series(pr[m_], index=days[m_]); dp = s.groupby(level=0).sum().sort_index(); nn = s.groupby(level=0).size()
            best3 = dp.sort_values(ascending=False).index[:3]; keep = ~s.index.isin(best3)
            cs = np.cumsum(dp.values); hi_ = np.maximum.accumulate(np.maximum(cs, 0)); run = mx = 0
            for v_ in dp.values:
                run = run + 1 if v_ < 0 else 0; mx = max(mx, run)
            o[n + "_no_best3"] = round(float(100 * s[keep].mean()), 1) if keep.any() else None
            o[n + "_days"] = int(len(dp)); o[n + "_losing_days"] = int((dp < 0).sum()); o[n + "_run"] = int(mx); o[n + "_maxdd"] = round(float((hi_ - cs).max()), 1); o[n + "_slips_per_day"] = round(float(nn.mean()), 2)
    return o
VAR = {}
VAR["1_as_stored"] = L
VAR["2_drop_lower_at_std"] = L[~L.lowstd].reset_index(drop=True)
# as offered at the decision window: 26/27 leg must exist in the window snapshot; price and estimate from that multiplier. 25/26 kept as stored.
W = L.copy(); c = (W.per != "s25")
W = W[~c | W.in_window].reset_index(drop=True); c = (W.per != "s25") & W.raw_window.notna()
W.loc[c, "mult"] = STD * W.raw_window[c]
new = layer_d(W, W.mult); W.loc[c, "hre"] = new[c.values]
VAR["3_window_board_window_price"] = W[W.mult > 0].reset_index(drop=True)
# regular lines only (price is certain)
VAR["4_regular_only"] = L[L["lt"] == "regular"].reset_index(drop=True)
rng = np.random.default_rng(5)
for vn, T in VAR.items():
    B = build(T)
    grp = T.groupby(["d", "lt", "prop", "side"]).indices
    won = T.won.values.copy(); void = T.void.values
    shuf = []
    for it in range(20):
        w2 = won.copy()
        for ix in grp.values():
            a = ix[~void[ix]]
            if len(a) > 1: w2[a] = won[rng.permutation(a)]
        shuf.append(w2)
    for sn, slips in B.items():
        o = stats(T, slips, won)
        pl = [stats(T, slips, w2, full=False) for w2 in shuf]
        for k in ("A", "B", "cur"):
            v = np.array([x_["roi_" + k] for x_ in pl if x_["roi_" + k] is not None])
            if len(v) and o["roi_" + k] is not None:
                o["plc_" + k + "_mean"] = round(float(v.mean()), 1); o["plc_" + k + "_p"] = round(float((np.sum(v >= o["roi_" + k]) + 1) / (len(v) + 1)), 3)
        o.update(variant=vn, set=sn); log("set", o)
    for nn_, kw in (("K1", dict(K=1)), ("K2", dict(K=2)), ("K5", dict(K=5)), ("skip1", dict(skip=1)), ("skip3", dict(skip=3)), ("p55", dict(pfloor=.55)), ("wheel4", dict(wheel_n=4)), ("wheel8", dict(wheel_n=8)), ("uncalibrated", dict(raw=True))):
        for sn, slips in build(T, **kw).items():
            if nn_.startswith("wheel") and not sn.startswith("Wheel"): continue
            o = stats(T, slips, won, full=False); log("neigh", {"variant": vn, "set": sn, "setting": nn_, **{k: o[k] for k in ("roi_A", "n_A", "roi_B", "n_B", "roi_s25")}})
log("done", {})
