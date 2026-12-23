#!/usr/bin/env python3
"""SECOND GENERATION: leg probability from PRE-TIP inputs only (game logs before the date, pre-tip market consensus, price); hit_rate_est is NOT used. Filtered pools.
DEEP COMPOSITIONS 2026-12-23: correlation-aware / role / tier / window / stack / optimiser compositions on real boards.
READ-ONLY on production. Writes only nba_research.x_deep_comp_*. As-of only, void-aware (no game-log row = leg removed)."""
import os, math, time, collections, datetime as dt, itertools
import numpy as np, pandas as pd, psycopg

T0 = time.time()
def P(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
D = dt.date.fromisoformat
C = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); C.execute("SET statement_timeout = 0")
def q(sql, p=None):
    cur = C.execute(sql, p); cols = [x.name for x in cur.description]
    return pd.DataFrame(cur.fetchall(), columns=cols)
NPLAC = int(os.environ.get("NPLAC", "40"))
LIMIT = int(os.environ.get("LIMITDAYS", "0"))
def in_eval(d): return (D("2024-10-22") <= d <= D("2025-04-13")) or (D("2025-10-21") <= d <= D("2026-04-12")) or (D("2026-10-20") <= d <= D("2026-12-21"))

# ---------------- game logs: results, teams, games, as-of roles ----------------
G = q("""select replace(player_id,'nba_','') pid, game_date d, game_id::text gid, team_id::text team, matchup, min::float mn, pts::float pts, reb::float reb,
  ast::float ast, fg3m::float fg3m, stl::float stl, blk::float blk, tov::float tov, dd2::float dd2, td3::float td3,
  fga::float fga, fgm::float fgm, fg3a::float fg3a, fta::float fta, ftm::float ftm, oreb::float oreb, dreb::float dreb, pf::float pf
  from nba_stats.player_game_log where game_date>=date '2023-10-01' and game_date<=date '2026-12-21'""")
G = G.drop_duplicates(["pid", "d"]).sort_values(["pid", "d"]).reset_index(drop=True)
XST = ["fga", "fgm", "fg3a", "fta", "ftm", "oreb", "dreb", "pf"]
for c in XST: G[c] = G[c].fillna(0.0)
# quarter / half box scores (quarter props are graded only where the period log exists)
PL = q("""select replace(player_id::text,'nba_','') pid, game_date d, period::text period, pts::float pts, reb::float reb, ast::float ast, fg3m::float fg3m
  from nba_stats.player_period_log where game_date>=date '2024-10-22' and game_date<=date '2026-12-21' and period::text in ('1','2','3','4')""")
PL = PL.drop_duplicates(["pid", "d", "period"]).fillna(0.0)
PMAX = PL.d.max()
def agg(t, suf): 
    g = t.groupby(["pid", "d"])[["pts", "reb", "ast", "fg3m"]].sum(); g.columns = [c + suf for c in g.columns]; return g
QT = agg(PL[PL.period == "1"], "_q1").join(agg(PL[PL.period.isin(["1", "2"])], "_h1"), how="outer")
QT = QT.join(PL.assign(a=(PL.pts >= 3).astype(float), b=(PL.pts >= 5).astype(float)).groupby(["pid", "d"])[["a", "b"]].sum().rename(columns={"a": "nq3", "b": "nq5"}), how="outer").reset_index()
QCOLS = [c for c in QT.columns if c not in ("pid", "d")]
P("period rows", len(PL), "period log to", PMAX)
for c in ["mn", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]:
    G[c] = G[c].fillna(0.0)
    G["a_" + c] = G.groupby("pid")[c].transform(lambda s: s.shift(1).rolling(15, min_periods=3).mean())
P("logs", len(G))
def statval(df):
    m = {"points": df.pts, "rebounds": df.reb, "assists": df.ast, "threes_made": df.fg3m, "steals": df.stl, "blocks": df.blk, "turnovers": df.tov,
         "pra": df.pts + df.reb + df.ast, "pts_reb": df.pts + df.reb, "pts_ast": df.pts + df.ast, "reb_ast": df.reb + df.ast, "stocks": df.stl + df.blk,
         "double_double": df.dd2, "triple_double": df.td3, "oreb": df.oreb, "dreb": df.dreb, "fga": df.fga, "fgm": df.fgm, "fg3a": df.fg3a, "fta": df.fta, "ftm": df.ftm,
         "personal_fouls": df.pf, "two_pointers_made": df.fgm - df.fg3m, "two_pointers_attempted": df.fga - df.fg3a,
         "fantasy_score": df.pts + 1.2 * df.reb + 1.5 * df.ast + 3 * df.stl + 3 * df.blk - df.tov,
         "points_q1": df.pts_q1, "rebounds_q1": df.reb_q1, "assists_q1": df.ast_q1, "threes_made_q1": df.fg3m_q1, "pra_q1": df.pts_q1 + df.reb_q1 + df.ast_q1,
         "points_h1": df.pts_h1, "rebounds_h1": df.reb_h1, "assists_h1": df.ast_h1, "threes_made_h1": df.fg3m_h1, "pra_h1": df.pts_h1 + df.reb_h1 + df.ast_h1,
         "quarters_3p_points": df.nq3, "quarters_5p_points": df.nq5}
    out = np.full(len(df), np.nan)
    for k, v in m.items():
        ix = (df["prop"] == k).values; out[ix] = v.values[ix]
    return out

# ---------------- boards ----------------
L = q("""select distinct on (game_date, app, player_id, prop, line, side, line_type) game_date d, app, replace(player_id,'nba_','') pid, prop, line::float8 line, side, line_type lt,
  hit_rate_est::float8 hre, mult::float8 mult from nba_score.board_roi
  where hit_rate_est is not null and mult is not null and game_date>=date '2024-10-22' and game_date<=date '2026-12-21'
    and prop <> 'dunks'
    and (game_date<=date '2026-04-12' or game_date>=date '2026-10-20')
  order by game_date, app, player_id, prop, line, side, line_type, built_at desc""")
P("board legs", len(L))
# PrizePicks goblin/demon are More-only in the app
L = L[~((L.app == "prizepicks") & (L["lt"] != "regular") & (L.side != "Over"))].reset_index(drop=True)
# Underdog unplaceable (prediction / hidden) 26/27
F = q("""select game_date d, lower(regexp_replace(player,'[^A-Za-z]','','g')) pn, base_market bm, line::float8 line from nba_market.ud_line_flags
  group by 1,2,3,4 having bool_or(coalesce(prediction_market,false) or coalesce(hide,false))""")
MKI = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made",
       "player_points_rebounds_assists": "pra", "player_points_rebounds": "pts_reb", "player_points_assists": "pts_ast", "player_rebounds_assists": "reb_ast",
       "player_steals": "steals", "player_blocks": "blocks", "player_blocks_steals": "stocks", "player_turnovers": "turnovers"}
nm = q("select player_id pid, norm_name pn from nba_ref.player_name_map"); nm["pid"] = nm.pid.astype(str).str.replace("nba_", ""); nm = nm.drop_duplicates("pid")
F["prop"] = F.bm.map(MKI); F = F.dropna(subset=["prop"])[["d", "pn", "prop", "line"]].drop_duplicates(); F["bad"] = True
L = L.merge(nm, on="pid", how="left").merge(F, on=["d", "pn", "prop", "line"], how="left")
L = L[~((L.app == "underdog") & (L.bad == True))].drop(columns=["bad", "pn"]).reset_index(drop=True)
P("after flags", len(L))
# results / voids
quarterp = L["prop"].str.endswith(("_q1", "_h1")) | L["prop"].str.startswith("quarters_")
P("quarter legs dropped after period-log end (ungradable)", int((quarterp & (L.d > PMAX)).sum()))
L = L[~(quarterp & (L.d > PMAX))].reset_index(drop=True)
L = L.merge(G[["pid", "d", "gid", "team", "mn", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "dd2", "td3"] + XST], on=["pid", "d"], how="left")
L = L.merge(QT, on=["pid", "d"], how="left")
val = statval(L)
void = L.gid.isna().values | (L.mn.fillna(0).values <= 0) | np.isnan(val) | (val == L.line.values)
won = np.where(L.side.values == "Over", val > L.line.values, val < L.line.values).astype(np.int8)
L["won"] = won; L["void"] = void
L = L.drop(columns=XST + QCOLS + ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "dd2", "td3"])
# as-of team / role (last log strictly before the date)
asof = G[["pid", "d", "team", "a_mn", "a_pts", "a_reb", "a_ast", "a_fg3m"]].copy()
asof["d2"] = pd.to_datetime(asof.d); L["d2"] = pd.to_datetime(L.d)
prev = pd.merge_asof(L[["pid", "d2"]].drop_duplicates().sort_values("d2"), asof.drop(columns=["d"]).sort_values("d2"), on="d2", by="pid", allow_exact_matches=False)
L = L.merge(prev.rename(columns={"team": "pteam"}), on=["pid", "d2"], how="left")
# the as-of row itself holds averages up to the game BEFORE that row; use it (strictly as-of, one game stale)
L["team"] = L.team.fillna(L.pteam)
gm = G[["d", "team", "gid", "matchup"]].drop_duplicates(["d", "team"])
L = L.drop(columns=["gid"]).merge(gm, on=["d", "team"], how="left")
L = L[L.team.notna() & L.gid.notna()].reset_index(drop=True)
P("graded legs", len(L), "void share", round(float(L["void"].mean()), 4))
# roles inside team-day (players on any board that day)
pl = L[["d", "team", "pid", "a_mn", "a_pts", "a_reb", "a_ast"]].drop_duplicates(["d", "team", "pid"]).copy()
for s in ["a_pts", "a_reb", "a_ast"]:
    pl["r_" + s] = pl.groupby(["d", "team"])[s].rank(ascending=False, method="first")
def role(r):
    if not (r.a_mn >= 22): return "bench"
    if r.r_a_ast <= 1 and r.a_ast >= 4: return "creator"
    if r.r_a_pts <= 2 and r.a_pts >= 14: return "scorer"
    if r.r_a_reb <= 2 and r.a_reb >= 5.5: return "big"
    return "starter"
pl["role"] = [role(r) for r in pl.itertuples(index=False)]
L = L.merge(pl[["d", "team", "pid", "role"]], on=["d", "team", "pid"], how="left")
# ---------------- market spreads / totals (earliest snapshot = as-of) ----------------
TN = {"Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN", "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
      "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET", "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
      "Los Angeles Clippers": "LAC", "LA Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM", "Miami Heat": "MIA", "Milwaukee Bucks": "MIL",
      "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NOP", "New York Knicks": "NYK", "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL",
      "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SAS",
      "Toronto Raptors": "TOR", "Utah Jazz": "UTA", "Washington Wizards": "WAS"}
S = q("""with f as (select game_date, home_team, away_team, min(snapshot_ts) ts from nba_market.game_lines_snapshots where market in ('spreads','totals') and snapshot_ts<commence_time group by 1,2,3)
  select s.game_date d, s.home_team h, s.away_team a, s.market, s.outcome, avg(s.point)::float8 pt from nba_market.game_lines_snapshots s
  join f on f.game_date=s.game_date and f.home_team=s.home_team and f.away_team=s.away_team and f.ts=s.snapshot_ts where s.market in ('spreads','totals') group by 1,2,3,4,5""")
spread, total = {}, {}
for r in S.itertuples(index=False):
    h, a = TN.get(r.h, r.h), TN.get(r.a, r.a)
    if r.market == "totals": total[(r.d, h)] = r.pt; total[(r.d, a)] = r.pt
    elif r.outcome in (r.h, r.a): spread[(r.d, h if r.outcome == r.h else a)] = r.pt
def abbr(m): return str(m).split()[0]
L["abbr"] = [abbr(m) for m in L.matchup]
L["spread"] = [spread.get((d, t), np.nan) for d, t in zip(L.d, L.abbr)]
L["total"] = [total.get((d, t), np.nan) for d, t in zip(L.d, L.abbr)]
P("spread coverage", round(float(L.spread.notna().mean()), 3), "total", round(float(L.total.notna().mean()), 3))

# ---------------- PRE-TIP features ----------------
GS = G[["pid", "d", "mn", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "dd2", "td3"] + XST].merge(QT, on=["pid", "d"], how="left")
GS = GS[GS.mn > 0].sort_values(["pid", "d"]).reset_index(drop=True)
GS["o"] = [d.toordinal() for d in GS.d]; gix = GS.groupby("pid").indices
STAT = {p_: statval(GS.assign(prop=p_)) for p_ in L["prop"].unique()}
LO = np.array([d.toordinal() for d in L.d]); LN = L.line.values.astype(float); OV = (L.side == "Over").values
tr20 = np.full(len(L), np.nan); tr10 = np.full(len(L), np.nan); zz_ = np.zeros(len(L))
for (pid_, prop_), ix in L.groupby(["pid", "prop"]).indices.items():
    r = gix.get(pid_)
    if r is None: continue
    v = STAT[prop_][r]; ok = ~np.isnan(v); v = v[ok]; o = GS.o.values[r][ok]
    if not len(v): continue
    k = np.searchsorted(o, LO[ix], side="left")          # games strictly before the slate date
    for ln in np.unique(LN[ix]):
        sel = LN[ix] == ln; ii = ix[sel]; kk = k[sel]; ov = OV[ii]
        co = np.r_[0, np.cumsum(v > ln)]; cu = np.r_[0, np.cumsum(v < ln)]
        for N, out in ((20, tr20), (10, tr10)):
            a = np.maximum(kk - N, 0); n = kk - a
            h = np.where(ov, co[kk] - co[a], cu[kk] - cu[a]); out[ii] = (h + 0.25 * N) / (n + 0.5 * N)
    c1 = np.r_[0, np.cumsum(v)]; c2 = np.r_[0, np.cumsum(v * v)]; a = np.maximum(k - 20, 0); n = k - a; good = n >= 5
    mu = np.where(good, (c1[k] - c1[a]) / np.maximum(n, 1), 0); sd = np.sqrt(np.maximum(np.where(good, (c2[k] - c2[a]) / np.maximum(n, 1) - mu * mu, 1), 0.25))
    zz_[ix] = np.where(good, np.clip(np.where(OV[ix], mu - LN[ix], LN[ix] - mu) / sd, -3, 3), 0)
L["tr20"] = tr20; L["tr10"] = tr10; L["zl"] = zz_
P("trailing features", round(float(np.isfinite(tr20).mean()), 3))
MK = q("""select game_date d, lower(regexp_replace(player,'[^A-Za-z]','','g')) pn, replace(market_key,'_alternate','') mk, line::float8 line, avg(p_over_mean)::float8 po, max(books)::float8 bk
  from nba_market.market_consensus where snapshot_label='window' and game_date>=date '2024-10-22' group by 1,2,3,4""")
P("consensus rows", len(MK))
LATE = q("""select distinct game_date d, lower(regexp_replace(player,'[^A-Za-z]','','g')) pn from nba_market.board_snapshots where snapshot_label='window' and snapshot_ts>=commence_time and game_date>=date '2024-10-22'""")
P("window rows taken after tip: player-days removed", len(LATE))
if len(LATE):
    LATE["late"] = True; MK = MK.merge(LATE, on=["d", "pn"], how="left"); MK = MK[MK.late != True].drop(columns=["late"])
MK["prop"] = MK.mk.map(MKI); MK = MK.dropna(subset=["prop"])[["d", "pn", "prop", "line", "po", "bk"]]
j_ = L[["d", "pid", "prop", "line"]].merge(nm, on="pid", how="left").merge(MK.drop_duplicates(["d", "pn", "prop", "line"]), on=["d", "pn", "prop", "line"], how="left")
assert len(j_) == len(L)
L["mkt"] = np.where(L.side.values == "Over", j_.po.values, 1 - j_.po.values); L["books"] = j_.bk.values
P("market coverage", L.groupby("app").mkt.apply(lambda x: round(float(x.notna().mean()), 3)).to_dict())

# ---------------- calibrated leg probability, expanding by month ----------------
L["ym"] = [d.year * 100 + d.month for d in L.d]
def logit(p): p = np.clip(p, 0.01, 0.99); return np.log(p / (1 - p))
has = L.mkt.notna().values
base = np.where(has, L.mkt.fillna(0.5).values, L.tr20.fillna(0.5).values)
X = np.column_stack([np.ones(len(L)), np.where(has, logit(L.mkt.fillna(0.5).values), 0), has.astype(float), logit(L.tr20.fillna(0.5).values), L.tr10.fillna(0.5).values - 0.5, L.zl.values, logit(1 / np.maximum(L["mult"].values, 1.02))])
L["p"] = np.clip(base, 0.02, 0.98)
PRI = np.array([0.0, 0.8, 0.0, 0.2, 0.0, 0.0, 0.2])
def fit(Xf, y, lam=5.0):
    b = PRI.copy()
    for _ in range(15):
        p = 1 / (1 + np.exp(-Xf @ b)); g = Xf.T @ (y - p) - lam * (b - PRI); H = (Xf * (p * (1 - p))[:, None]).T @ Xf + lam * np.eye(len(b))
        st = np.linalg.solve(H, g); b = b + np.clip(st, -1, 1)
        if np.abs(st).max() < 1e-6: break
    return b
months = sorted(L.ym.unique())
Y = L.won.values.astype(float); V = L["void"].values; YM = L.ym.values
P("props", sorted(L["prop"].unique()))
grp = L.groupby(["app", "lt", "side"]).indices
for key, ix in grp.items():
    don = None
    if key[0] in ("sleeper", "fliff"): don = grp.get(("underdog", "regular", key[2]))
    for m in months:
        tg = ix[YM[ix] == m]
        if not len(tg): continue
        tr = ix[(YM[ix] < m) & ~V[ix]]
        if len(tr) < 1500 and don is not None:
            tr = don[(YM[don] < m) & ~V[don]]
        if len(tr) < 500: continue
        if len(tr) > 120000: tr = tr[-120000:]
        b = fit(X[tr], Y[tr]); L.iloc[tg, L.columns.get_loc("p")] = 1 / (1 + np.exp(-X[tg] @ b))
P("calibrated (pre-tip inputs only)")
# DERIVED Sleeper / Fliff legs for 24/25 and 25/26 (no own boards): Underdog regular legs priced at the median 26/27 price of the same prop x side x hit-estimate decile. PROXY PRICING.
L["derived"] = False
dec = (L.p.clip(0, 0.999) * 10).astype(int)
extra = []
for a_ in ("sleeper", "fliff"):
    own = L[L.app == a_].assign(dc=dec[L.app == a_])
    t1 = own.groupby(["prop", "side", "dc"])["mult"].median().rename("px").reset_index()
    t2 = own.groupby(["side", "dc"])["mult"].median().rename("px2").reset_index()
    src = L[(L.app == "underdog") & (L["lt"] == "regular") & (L.d < D("2026-10-20"))].assign(dc=dec)
    src = src.dropna(subset=["dc"]).merge(t1, on=["prop", "side", "dc"], how="left").merge(t2, on=["side", "dc"], how="left")
    src["mult"] = src.px.fillna(src.px2); src = src.dropna(subset=["mult"])
    src["app"] = a_; src["derived"] = True
    extra.append(src.drop(columns=["dc", "px", "px2"]))
    P("derived", a_, "legs", len(src))
L = pd.concat([L] + extra, ignore_index=True)
# relative multiplier (UD/PP: regular leg = 1.0; SL/FL: decimal price)
isdfs = L.app.isin(["underdog", "prizepicks"]).values
L["m"] = np.where(isdfs, L["mult"].values / 1.7857, L["mult"].values)
L.loc[(L.app == "prizepicks") & (L["lt"] == "regular"), "m"] = 1.0
L["ev"] = L.p * L.m

# ---------------- empirical correlations (over-direction residuals) ----------------
FAM = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "tpm", "pra": "pra", "pts_reb": "pr", "pts_ast": "pa", "reb_ast": "ra",
       "steals": "stl", "blocks": "blk", "stocks": "stk", "turnovers": "tov", "double_double": "dd", "triple_double": "td"}
for p_ in L["prop"].unique(): FAM.setdefault(p_, p_)
FAMS = sorted(set(FAM.values())); FI = {f: i for i, f in enumerate(FAMS)}
ROLES = ["creator", "scorer", "big", "starter", "bench"]; RI = {r: i for i, r in enumerate(ROLES)}
L["fi"] = L["prop"].map(FAM).map(FI).astype(int); L["ri"] = L.role.map(RI).fillna(3).astype(int)
cn = L[~L["void"] & (L["lt"] == "regular") & L.app.isin(["prizepicks", "underdog"])].sort_values(["app"]).drop_duplicates(["d", "pid", "prop"])
pov = np.where(cn.side == "Over", cn.p, 1 - cn.p); yov = np.where(cn.side == "Over", cn.won, 1 - cn.won)
cn = cn.assign(z=(yov - pov) / np.sqrt(pov * (1 - pov)))
nF, nR = len(FAMS), len(ROLES); NREL = 4   # 0 same player, 1 teammate, 2 opponent, 3 cross-game control
size = NREL * nF * nF * nR * nR
SUM = collections.defaultdict(lambda: np.zeros(size)); CNT = collections.defaultdict(lambda: np.zeros(size))
rng = np.random.default_rng(7)
for d, g in cn.groupby("d", sort=True):
    m = d.year * 100 + d.month
    pid = g.pid.values; team = g.team.values; gid = g.gid.values; fi = g.fi.values; ri = g.ri.values; z = g.z.values
    for gg in np.unique(gid):
        ix = np.where(gid == gg)[0]
        i, j = np.triu_indices(len(ix), 1); i, j = ix[i], ix[j]
        rel = np.where(pid[i] == pid[j], 0, np.where(team[i] == team[j], 1, 2))
        for a, b in ((i, j), (j, i)):
            code = (((rel * nF + fi[a]) * nF + fi[b]) * nR + ri[a]) * nR + ri[b]
            SUM[m] += np.bincount(code, z[a] * z[b], size); CNT[m] += np.bincount(code, None, size)
    k = min(20000, len(g) * 20); a = rng.integers(0, len(g), k); b = rng.integers(0, len(g), k); ok = gid[a] != gid[b]; a, b = a[ok], b[ok]
    code = (((3 * nF + fi[a]) * nF + fi[b]) * nR + ri[a]) * nR + ri[b]
    SUM[m] += np.bincount(code, z[a] * z[b], size); CNT[m] += np.bincount(code, None, size)
P("correlation pairs", int(sum(c.sum() for c in CNT.values()) / 2))
RHO = {}
def shr(s, c):
    s5 = s.reshape(NREL, nF, nF, nR, nR); c5 = c.reshape(NREL, nF, nF, nR, nR)
    s3 = s5.sum((3, 4)); c3 = c5.sum((3, 4)); r3 = s3 / (c3 + 800)
    return (s5 + 1500 * r3[..., None, None]) / (c5 + 1500)
acc_s = np.zeros(size); acc_c = np.zeros(size)
for m in months:
    RHO[m] = np.clip(shr(acc_s, acc_c), -0.6, 0.9)
    acc_s += SUM.get(m, 0); acc_c += CNT.get(m, 0)
# published correlation table (all history)
s5 = acc_s.reshape(NREL, nF, nF, nR, nR); c5 = acc_c.reshape(NREL, nF, nF, nR, nR)
def season_tbl(mask):
    s = np.zeros(size); c = np.zeros(size)
    for m in months:
        if mask(m): s += SUM.get(m, 0); c += CNT.get(m, 0)
    return s.reshape(NREL, nF, nF, nR, nR), c.reshape(NREL, nF, nF, nR, nR)
seas = {"24/25": season_tbl(lambda m: m < 202507), "25/26": season_tbl(lambda m: 202507 < m < 202607), "26/27": season_tbl(lambda m: m > 202607)}
RELN = ["same_player", "teammate", "opponent", "cross_game"]
crow = []
for rel in range(NREL):
    for a in range(nF):
        for b in range(a, nF):
            for lv, ra, rb in [("all", None, None)] + [("role", x, y) for x in range(nR) for y in range(nR)]:
                sl = (rel, a, b) if ra is None else (rel, a, b, ra, rb)
                n = c5[sl].sum()
                if n < (1500 if rel else 800): continue
                row = dict(rel=RELN[rel], a=FAMS[a], b=FAMS[b], role_a="any" if ra is None else ROLES[ra], role_b="any" if rb is None else ROLES[rb], n=float(n), rho=float(s5[sl].sum() / n))
                for k, (ss, cc) in seas.items():
                    nn = cc[sl].sum(); row["rho_" + k.replace("/", "")] = float(ss[sl].sum() / nn) if nn > 200 else float("nan")
                crow.append(row)
CT = pd.DataFrame(crow)
def save(name, df):
    t = f"nba_research.x_deep_comp_v2_{name}"; C.execute(f"drop table if exists {t}")
    cols = ", ".join(f'"{k}" ' + ("double precision" if pd.api.types.is_float_dtype(df[k]) else ("bigint" if (pd.api.types.is_integer_dtype(df[k]) or pd.api.types.is_bool_dtype(df[k])) else "text")) for k in df.columns)
    C.execute(f"create table {t} ({cols})")
    with C.cursor() as cur:
        with cur.copy(f"copy {t} from stdin") as cp:
            for row in df.itertuples(index=False):
                cp.write_row([None if (isinstance(v, float) and math.isnan(v)) else (int(v) if isinstance(v, (bool, np.bool_)) else (v.item() if isinstance(v, np.generic) else v)) for v in row])
    P("SAVED", t, len(df))
save("corr", CT)
stable = CT.dropna(subset=["rho_2425", "rho_2526", "rho_2627"])
stable = stable[(np.sign(stable.rho_2425) == np.sign(stable.rho_2526)) & (np.sign(stable.rho_2526) == np.sign(stable.rho_2627))]
for rel in RELN:
    t = stable[stable.rel == rel]
    P("== CORR", rel, "(sign stable in 3 seasons), top positive / negative")
    cols = ["a", "b", "role_a", "role_b", "n", "rho", "rho_2425", "rho_2526", "rho_2627"]
    P("\n" + t.sort_values("rho", ascending=False)[cols].head(14).to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    P("\n" + t.sort_values("rho")[cols].head(10).to_string(index=False, float_format=lambda v: f"{v:.3f}"))

# ---------------- Underdog same-game price factor from real quotes ----------------
try:
    Q = q("select n, same_game, standard_mult::float8 s, flex_mult::float8 f, picks from nba_market.ud_payout_quotes")
    base = {("s", 2): 3.5, ("s", 3): 6.5, ("s", 4): 10, ("s", 5): 20, ("s", 6): 35, ("f", 3): 3.25, ("f", 4): 6, ("f", 5): 10, ("f", 6): 25}
    rr = []
    for r in Q.itertuples(index=False):
        pm = np.prod([float(x.get("m") or 1) for x in r.picks])
        for k, v in (("s", r.s), ("f", r.f)):
            if v and not math.isnan(v) and (k, r.n) in base: rr.append((k, r.n, bool(r.same_game), v / (base[(k, r.n)] * pm)))
    R = pd.DataFrame(rr, columns=["k", "n", "sg", "ratio"]); t = R.groupby(["k", "n", "sg"]).ratio.agg(["median", "count"]).reset_index(); P("== UD quote / (table x leg mults)\n" + t.to_string(index=False))
    w = t.pivot_table(index=["k", "n"], columns="sg", values="median").dropna()
    UDSG = float(min(1.0, np.median(w[True] / w[False]))) if len(w) else 0.9
except Exception as e:
    P("quote analysis failed", e); UDSG = 0.9
UDSG = min(UDSG, 0.95)
P("UD same-game factor applied", round(UDSG, 3))

# ---------------- slip building ----------------
NL = len(L)
A = {k: L[k].values for k in ["d", "app", "pid", "prop", "side", "lt", "line", "p", "m", "ev", "team", "gid", "role", "fi", "ri", "spread", "total", "ym"]}
pidc = pd.factorize(L.pid)[0]; teamc = pd.factorize(L.team)[0]; gidc = pd.factorize(L.gid)[0]
overs = (L.side == "Over").values; altf = (L["lt"] != "regular").values
APPS = ["underdog", "prizepicks", "sleeper", "fliff", "betr"]
STRUCTS = {"underdog": [(2, 0), (3, 1), (4, 1), (5, 1), (6, 1)],
           "prizepicks": [(2, 0), (3, 0), (4, 0), (5, 0), (6, 0), (2, 1), (3, 1), (4, 1), (5, 1), (6, 1)],
           "sleeper": [(2, 0), (3, 0), (4, 0), (5, 0), (6, 0), (3, 1), (4, 1), (5, 1), (6, 1)],
           "fliff": [(2, 0), (3, 0), (4, 0), (5, 0), (6, 0)], "betr": [(2, 0), (3, 0), (4, 0)]}

def rho_pair(i, j):
    rel = 0 if pidc[i] == pidc[j] else (1 if teamc[i] == teamc[j] else 2)
    if gidc[i] != gidc[j]: return 0.0
    r = RHO[A["ym"][i]][rel, A["fi"][i], A["fi"][j], A["ri"][i], A["ri"][j]]
    return r if overs[i] == overs[j] else -r

def take(cands, n, K, ok=None, K_cap=2):
    """greedy fill from an ordered list of leg ids; ok(slot_index, leg) filter; team>=2, distinct player, <=1 shared player with earlier slips"""
    slips = []; used = collections.Counter(); sets = []; start = 0
    for _ in range(K):
        cur = []; ps = set()
        for slot in range(n):
            for c in cands:
                pc = pidc[c]
                if pc in ps or used[pc] >= K_cap: continue
                if ok and not ok(slot, c): continue
                if any(len((ps | {pc}) & u) > 1 for u in sets): continue
                if slot == n - 1 and n > 1 and len({teamc[x] for x in cur} | {teamc[c]}) < 2: continue
                cur.append(c); ps.add(pc); break
            else:
                break
        if len(cur) < n: break
        slips.append(cur); sets.append(ps)
        for x in cur: used[pidc[x]] += 1
    return slips

def pairs_to_slips(pairs, filler, n, K):
    """pairs: list of (score,i,j) sorted desc; slip = n//2 pairs from different games + 1 filler if n odd"""
    slips = []; used = collections.Counter(); sets = []
    for _ in range(K):
        cur = []; ps = set(); gs = set()
        for _, i, j in pairs:
            if len(cur) + 2 > n: break
            a, b = pidc[i], pidc[j]
            if a in ps or b in ps or gidc[i] in gs or used[a] >= 2 or used[b] >= 2: continue
            if any(len((ps | {a, b}) & u) > 1 for u in sets): continue
            cur += [i, j]; ps |= {a, b}; gs.add(gidc[i])
        if len(cur) < n - (n % 2): break
        if n % 2:
            for c in filler:
                a = pidc[c]
                if a in ps or gidc[c] in gs or used[a] >= 2 or any(len((ps | {a}) & u) > 1 for u in sets): continue
                cur.append(c); ps.add(a); break
        if len(cur) < n or len({teamc[x] for x in cur}) < 2: break
        slips.append(cur); sets.append(ps)
        for x in cur: used[pidc[x]] += 1
    return slips

PAIRS = {  # name: (relation, propA, roleA, sideA, propB, roleB, sideB); relation 1 teammate 2 opponent
    "ST_astO_scorerPtsO": (1, {"assists"}, {"creator"}, "Over", {"points"}, {"scorer"}, "Over"),
    "ST_astU_scorerPtsU": (1, {"assists"}, {"creator"}, "Under", {"points"}, {"scorer"}, "Under"),
    "ST_paO_scorerPraO": (1, {"pts_ast", "assists"}, {"creator"}, "Over", {"pra", "pts_reb"}, {"scorer", "big"}, "Over"),
    "ST_astO_tpmO": (1, {"assists"}, {"creator"}, "Over", {"threes_made"}, {"scorer", "starter", "bench"}, "Over"),
    "AN_matesPtsOU": (1, {"points"}, {"scorer", "creator"}, "Over", {"points"}, {"scorer", "creator"}, "Under"),
    "AN_matesRebOU": (1, {"rebounds"}, {"big", "starter"}, "Over", {"rebounds"}, {"big", "starter"}, "Under"),
    "AN_oppBigRebOU": (2, {"rebounds"}, {"big"}, "Over", {"rebounds"}, {"big"}, "Under"),
    "AN_starUbenchO": (1, {"points", "pra"}, {"scorer", "creator"}, "Under", {"points", "pra"}, {"starter", "bench"}, "Over"),
    "ST_oppPtsOO": (2, {"points", "pra"}, {"scorer", "creator"}, "Over", {"points", "pra"}, {"scorer", "creator"}, "Over"),
    "ST_bigRebU_oppScorerU": (2, {"rebounds"}, {"big"}, "Over", {"points"}, {"scorer"}, "Under"),
    "AN_creatorAstO_ownBigU": (1, {"assists"}, {"creator"}, "Over", {"rebounds", "reb_ast"}, {"big", "starter"}, "Under"),
}

KEEP = {"CTRL_top", "OPT_indep", "OPT_rho", "PORT_wheel1core", "SIDE_allOver", "SIDE_allUnder_diffgame", "TIER_low_high_under", "WIN_rank13_24", "WIN_rank5_12", "PBAND_50_55", "PBAND_55_60", "SMALL_only"}
def day_slips(app, ids, K=3):
    """returns dict composition -> {n: [slips]} for one app-day; ids = leg ids of the app-day"""
    ids = ids[np.argsort(-A["ev"][ids], kind="stable")]
    best = []; seen = set()
    for i in ids:                       # best leg per (player, prop, side)
        k = (pidc[i], A["prop"][i], A["side"][i])
        if k not in seen: seen.add(k); best.append(i)
    perpl = []; seen = set()
    for i in best:
        if pidc[i] not in seen: seen.add(pidc[i]); perpl.append(i)
    rank = {i: r + 1 for r, i in enumerate(perpl)}
    out = {}; sizes = sorted({n for n, _ in STRUCTS[app]})
    def add(name, fn):
        if name not in KEEP: return
        d = {}
        for n in sizes:
            s = fn(n)
            if s: d[n] = s
        if d: out[name] = d
    add("CTRL_top", lambda n: take(best, n, K))
    for a, b in [(3, 8), (5, 12), (9, 16), (13, 24), (21, 40)]:
        w = [i for i in perpl if a <= rank[i] <= b]
        add(f"WIN_rank{a}_{b}", lambda n: take(w, n, K) if len(w) >= n else [])
    for lo, hi in [(0.50, 0.55), (0.55, 0.60), (0.60, 0.70), (0.70, 1.0)]:
        w = [i for i in best if lo <= A["p"][i] < hi]
        add(f"PBAND_{int(lo*100)}_{int(hi*100)}", lambda n: take(w, n, K))
    CYC = [{"points"}, {"rebounds"}, {"assists"}, {"pra", "pts_reb", "pts_ast", "reb_ast"}, {"threes_made"}, {"points"}]
    add("SLOT_propfam", lambda n: take(best, n, K, lambda s, c: A["prop"][c] in CYC[s]))
    add("SLOT_propfam_lead_reb", lambda n: take(best, n, K, lambda s, c: A["prop"][c] in CYC[(s + 1) % 6]))
    add("SLOT_role", lambda n: take(best, n, K, lambda s, c: A["role"][c] == ["creator", "scorer", "big", "starter", "bench", "scorer"][s]))
    BANDS = [(1, 3), (4, 8), (9, 15), (16, 25), (26, 40), (1, 40)]
    add("SLOT_rankband", lambda n: take(perpl, n, K, lambda s, c: BANDS[s][0] <= rank[c] <= BANDS[s][1]))
    add("SLOT_OU_alt", lambda n: take(best, n, K, lambda s, c: A["side"][c] == ("Under" if s % 2 == 0 else "Over")))
    add("SIDE_allUnder_diffgame", lambda n: take([i for i in best if not overs[i]], n, K))
    add("SIDE_allOver", lambda n: take([i for i in best if overs[i]], n, K))
    add("COMBO_only", lambda n: take([i for i in best if A["prop"][i] in ("pra", "pts_reb", "pts_ast", "reb_ast")], n, K))
    add("SMALL_only", lambda n: take([i for i in best if A["prop"][i] in ("rebounds", "assists", "threes_made", "steals", "blocks", "stocks", "turnovers", "oreb", "dreb", "fgm", "ftm", "personal_fouls")], n, K))
    add("VOLUME_only", lambda n: take([i for i in best if A["prop"][i] in ("fga", "fg3a", "fta", "two_pointers_attempted", "two_pointers_made", "fgm")], n, K))
    add("FANTASY_only", lambda n: take([i for i in best if A["prop"][i] == "fantasy_score"], n, K))
    add("QUARTER_HALF_only", lambda n: take([i for i in best if A["prop"][i].endswith(("_q1", "_h1")) or A["prop"][i].startswith("quarters_")], n, K))
    # tiers
    if app in ("underdog", "prizepicks"):
        lo_n, hi_n = ("goblin", "demon") if app == "prizepicks" else ("lower_payout", "higher_payout")
        byt = {}
        for t in (lo_n, "regular", hi_n):
            s = set(); lst = []
            for i in ids:
                if A["lt"][i] == t and (pidc[i], A["prop"][i]) not in s: s.add((pidc[i], A["prop"][i])); lst.append(i)
            byt[t] = lst
        hiq = {}
        for t in byt: hiq[t] = sorted(byt[t], key=lambda i: -A["p"][i])
        G_, R_, H_ = "G", "R", "D"; src = {"G": byt[lo_n], "R": byt["regular"], "D": byt[hi_n]}
        def tier(pat, order=None):
            def fn(n):
                pt = pat(n); lst = list(itertools.chain(*src.values()))
                pos = {c: k for k, v in src.items() for c in v}
                lst.sort(key=lambda i: -A["ev"][i])
                return take(lst, n, K, lambda s, c: pos[c] == pt[s])
            return fn
        add("TIER_allLow", lambda n: take(byt[lo_n], n, K))
        add("TIER_allLow_byP", lambda n: take(hiq[lo_n], n, K))
        add("TIER_allHigh", lambda n: take(byt[hi_n], n, K))
        add("TIER_allHigh_byP", lambda n: take(hiq[hi_n], n, K))
        add("TIER_GRD_cycle", tier(lambda n: ("GRDGRD")[:n]))
        add("TIER_low_plus1high", tier(lambda n: "G" * (n - 1) + "D"))
        add("TIER_reg_plus1high", tier(lambda n: "R" * (n - 1) + "D"))
        add("TIER_reg_plus1low", tier(lambda n: "R" * (n - 1) + "G"))
        add("TIER_halfLow_halfHigh", tier(lambda n: "G" * ((n + 1) // 2) + "D" * (n // 2)))
        add("TIER_low_high_under", lambda n: take([i for i in ids if (A["lt"][i] != "regular" or not overs[i])], n, K))
    # pair stacks
    bygame = collections.defaultdict(list)
    for i in best:
        if A["ev"][i] > 0: bygame[gidc[i]].append(i)
    def pscore(i, j):
        pi, pj = A["p"][i], A["p"][j]
        return pi * pj * (1 + rho_pair(i, j) * math.sqrt((1 - pi) * (1 - pj) / (pi * pj))) * A["m"][i] * A["m"][j]
    for name, (rel, pa, ra, sa, pb, rb, sb) in PAIRS.items():
        pr = []
        for g, lst in bygame.items():
            aa = [i for i in lst if A["prop"][i] in pa and A["role"][i] in ra and A["side"][i] == sa][:6]
            bb = [i for i in lst if A["prop"][i] in pb and A["role"][i] in rb and A["side"][i] == sb][:8]
            bst = []
            for i in aa:
                for j in bb:
                    if pidc[i] != pidc[j] and ((teamc[i] == teamc[j]) == (rel == 1)): bst.append((pscore(i, j), i, j))
            pr += sorted(bst, reverse=True)[:4]
        pr.sort(reverse=True)
        add(name, lambda n: pairs_to_slips(pr, perpl, n, K))
    # auto pairs by estimated correlation
    pr = []; prn = []
    for g, lst in bygame.items():
        top = lst[:24]; cand = []
        for a_, i in enumerate(top):
            for j in top[a_ + 1:]:
                if pidc[i] != pidc[j]: cand.append((rho_pair(i, j), i, j))
        pr += sorted([(pscore(i, j), i, j) for r, i, j in cand if r >= 0.05], reverse=True)[:4]
        prn += sorted([(pscore(i, j), i, j) for r, i, j in cand if r <= -0.05], reverse=True)[:4]
    pr.sort(reverse=True); prn.sort(reverse=True)
    add("ST_autoPosRho", lambda n: pairs_to_slips(pr, perpl, n, K))
    add("AN_autoNegRho", lambda n: pairs_to_slips(prn, perpl, n, K))
    # whole-game scripts
    sp = {g: (np.nanmax(np.abs(A["spread"][lst])) if np.isfinite(A["spread"][lst]).any() else np.nan) for g, lst in bygame.items()}
    tot = {g: (np.nanmean(A["total"][lst]) if np.isfinite(A["total"][lst]).any() else np.nan) for g, lst in bygame.items()}
    tv = sorted(v for v in tot.values() if np.isfinite(v))
    hi_t = tv[int(len(tv) * 2 / 3)] if tv else 1e9; lo_t = tv[int(len(tv) / 3)] if tv else -1e9
    def script(filt_game, filt_leg):
        def fn(n):
            opts = []
            for g, lst in bygame.items():
                if not filt_game(g): continue
                sl = take([i for i in lst if filt_leg(i)], n, 1)
                if sl: opts.append((float(np.prod(A["ev"][sl[0]])), sl[0]))
            return [s for _, s in sorted(opts, key=lambda x: -x[0])[:K]]
        return fn
    star = lambda i: A["role"][i] in ("creator", "scorer")
    starter = lambda i: A["role"][i] != "bench"
    add("GAME_blowout_startersUnder", script(lambda g: sp[g] >= 9, lambda i: starter(i) and not overs[i]))
    add("GAME_blowout_favU_benchO", script(lambda g: sp[g] >= 9, lambda i: (starter(i) and not overs[i] and A["spread"][i] < 0) or (A["role"][i] == "bench" and overs[i])))
    add("GAME_shootout_starOvers", script(lambda g: tot[g] >= hi_t and sp[g] <= 5.5, lambda i: star(i) and overs[i]))
    add("GAME_grind_Unders", script(lambda g: tot[g] <= lo_t, lambda i: not overs[i]))
    add("GAME_close_starOversBenchUnders", script(lambda g: sp[g] <= 4, lambda i: (star(i) and overs[i]) or (A["role"][i] == "bench" and not overs[i])))
    add("GAME_any_top", script(lambda g: True, lambda i: True))
    add("XG_blowoutStarterUnders", lambda n: take([i for i in best if not overs[i] and starter(i) and abs(A["spread"][i]) >= 8], n, K, lambda s, c: True))
    add("XG_closeStarOvers", lambda n: take([i for i in best if overs[i] and star(i) and abs(A["spread"][i]) <= 4.5], n, K))
    # optimiser (beam over sizes), with and without correlation
    pool = best[:36]
    for nmx, use in (("OPT_rho", 1.0), ("OPT_indep", 0.0)):
        R = np.zeros((len(pool), len(pool)))
        for a_, i in enumerate(pool):
            for b_, j in enumerate(pool):
                if a_ < b_ and use:
                    pi, pj = A["p"][i], A["p"][j]; R[a_, b_] = R[b_, a_] = rho_pair(i, j) * math.sqrt((1 - pi) * (1 - pj) / (pi * pj))
        lp = np.log(np.clip([A["p"][i] * A["m"][i] for i in pool], 1e-6, None)) if pool else []
        beam = [((), 0.0, 0.0)]; levels = {}
        for n in range(1, max(sizes) + 1):
            nxt = {}
            for s, l, c in beam:
                ps = {pidc[pool[k]] for k in s}
                for k in range(len(pool)):
                    if pidc[pool[k]] in ps: continue
                    key = tuple(sorted(s + (k,)))
                    if key in nxt: continue
                    l2 = l + lp[k]; c2 = c + sum(R[k, x] for x in s)
                    nxt[key] = (key, l2, c2)
            beam = sorted(nxt.values(), key=lambda t: -(t[1] + math.log(max(1 + t[2], 0.3))))[:40 if n < 2 else 60]
            levels[n] = beam
        def fn(n):
            res = []; sets = []; used = collections.Counter()
            for s, l, c in levels.get(n, []):
                legs = [pool[k] for k in s]; ps = {pidc[x] for x in legs}
                if len({teamc[x] for x in legs}) < 2 or any(len(ps & u) > 1 for u in sets) or any(used[x] >= 2 for x in ps): continue
                res.append(legs); sets.append(ps)
                for x in ps: used[x] += 1
                if len(res) == K: break
            return res
        add(nmx, fn)
    # wheel: one core player, many different fillers
    if best:
        core = best[0]
        def wheel(n):
            res = []; rest = [i for i in perpl if pidc[i] != pidc[core]]
            for k in range(6):
                chunk = rest[k * (n - 1):(k + 1) * (n - 1)]
                if len(chunk) < n - 1 or len({teamc[x] for x in chunk + [core]}) < 2: break
                res.append([core] + chunk)
            return res
        add("PORT_wheel1core", wheel)
    add("PORT_disjoint8_midfill", lambda n: take(perpl[1:], n, 8, K_cap=1))
    return out

# ---------------- enumerate all slips ----------------
slip_idx = []; slip_meta = []   # meta: (combo_id, day_id)
combos = {}
def cid(app, comp, n, fl):
    k = (app, comp, n, fl)
    if k not in combos: combos[k] = len(combos)
    return combos[k]
days = sorted(d for d in set(L.d) if in_eval(d) and not (os.environ.get("NOOLD") == "1" and d < D("2025-07-01")))
if LIMIT: days = days[-LIMIT:]
DI = {d: i for i, d in enumerate(days)}
byad = L.groupby(["app", "d"]).indices
ppkey = {}
# as-of leg band: flat-leg ROI of app x prop x line type x side over earlier months > 0 (n >= 200)
band = np.zeros(len(L), bool)
ret = np.where(L["void"].values, np.nan, L.won.values * L["mult"].values - 1)
for key, ix in L.groupby(["app", "prop", "lt", "side"]).indices.items():
    if key[0] in ("sleeper", "fliff"): ix_ = ix[~L.derived.values[ix]]
    else: ix_ = ix
    ym_ = L.ym.values[ix_]; r_ = ret[ix_]
    for m in months:
        tr = r_[ym_ < m]; tr = tr[~np.isnan(tr)]
        if len(tr) >= 200 and tr.mean() > 0: band[ix[L.ym.values[ix] == m]] = True
mk_ = np.nan_to_num(L.mkt.values, nan=-1.0); t2_ = np.nan_to_num(L.tr20.values, nan=0.0); asp = np.abs(L.spread.values.astype(float))
FILT = {"none": np.ones(len(L), bool), "mktHas": mk_ >= 0, "mkt55": mk_ >= 0.55, "books4": np.nan_to_num(L.books.values) >= 4, "trail60": t2_ >= 0.6,
        "mktTrail": (mk_ >= 0.52) & (t2_ >= 0.55), "zline": L.zl.values >= 0.25, "bandPos": band, "close6": asp <= 6, "blow9": asp >= 9, "min28": np.nan_to_num(L.a_mn.values.astype(float)) >= 28}
FAPP = {"underdog": list(FILT), "prizepicks": list(FILT), "sleeper": list(FILT), "fliff": list(FILT), "betr": list(FILT)}
def emit(app, d, ids):
    for f, mask in FILT.items():
        sub = ids[mask[ids]]
        if len(sub) < 6: continue
        for comp, bysize in day_slips(app, sub).items():
            for n, fl in STRUCTS[app]:
                for s in bysize.get(n, []):
                    slip_idx.append(s + [-1] * (6 - len(s))); slip_meta.append((cid(app, comp + "|" + f, n, fl), DI[d]))
for app in ["underdog", "prizepicks", "sleeper", "fliff"]:
    for d in days:
        ids = byad.get((app, d))
        if ids is None or len(ids) < 8: continue
        emit(app, d, ids)
        if app == "prizepicks":
            reg = ids[~altf[ids]]
            if len(reg) >= 8: emit("betr", d, reg)
    P(app, "slips so far", len(slip_idx))
# cross-app placement: identical legs, pay where the model EV is higher
keyix = {}
for app in ["prizepicks", "underdog", "sleeper", "fliff"]:
    for (a, d), ids in byad.items():
        if a != app or d not in DI: continue
        for i in ids: keyix[(a, DI[d], pidc[i], A["prop"][i], A["side"][i], A["line"][i])] = i
def ev_of(app, legs, fl):
    n = len(legs); ps = np.array([A["p"][i] for i in legs]); ms = np.array([A["m"][i] for i in legs])
    tot_ = 0.0
    for x in itertools.product((1, 0), repeat=n):
        pr = float(np.prod(np.where(x, ps, 1 - ps))); tot_ += pr * scalar_pay(app, fl, legs, x)
    return tot_
UDT = {2: {2: 3.5}, 3: {3: 3.25, 2: 1.09}, 4: {4: 7.2, 3: 1.5}, 5: {5: 10.0, 4: 2.5}, 6: {6: 25.0, 5: 2.6, 4: 0.25}}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}
PPF = {2: {2: 2.0, 1: 0.5}, 3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
SLB = {2: 1.0, 3: 1.0797, 4: 1.10, 5: 1.17, 6: 1.2755}
SLF = {3: (1.0012, [0.3287]), 4: (1.08, [0.2474]), 5: (1.10, [0.235, 0.049]), 6: (1.12, [0.096, 0.0193])}
AM = L.m.values.astype(float); AALT = altf; AOV = overs
HITS = {n: np.array([[(c >> k) & 1 for k in range(n)] for c in range(1 << n)], float) for n in range(2, 7)}
def tabvec(tab, h): 
    v = np.zeros(len(h))
    for k, x in tab.items(): v[h == k] = x
    return v
def pay_batch(app, fl, S):
    """S = (K, n) leg ids, all live; returns (K, 2^n) gross return per 1u; column code bit k = leg k hit"""
    K_, n = S.shape; H = HITS[n]; h = H.sum(1).astype(int)
    ms = AM[S]; mall = ms.prod(1)[:, None]
    mwin = np.exp(np.log(np.clip(ms, 1e-9, None)) @ H.T)
    g = gidc[S]; gs = np.sort(g, 1); sg = (gs[:, 1:] == gs[:, :-1]).any(1)[:, None]
    full = (h == n)[None, :]
    if app == "underdog":
        if not fl and n > 2: return np.zeros((K_, 1 << n))
        f = np.where(sg, UDSG, 1.0)
        return np.where(full, UDT[n][n] * mall, tabvec(UDT[n], h)[None, :] * np.where(full, 0, 1) * mwin) * f
    if app == "prizepicks":
        nalt = AALT[S].sum(1)[:, None]; comp = np.where((nalt >= 2) & (n >= 4), 0.93, 1.0)
        if not fl:
            v = np.where(full, PPP[n] * mall * comp, 0.0)
            red = {2: 2.8 / 3, 3: 5.75 / 6}.get(n, 1.0)
            return v * np.where(sg & (nalt == 0), red, 1.0)
        f_full = np.where(sg, {4: 5.0 / 6}.get(n, 1.0), 1.0)
        f_part = np.where(sg, {3: 0.75, 4: 1.25 / 1.5}.get(n, 1.0), 1.0)
        return np.where(full, PPF[n][n] * mall * comp * f_full, tabvec(PPF[n], h)[None, :] * np.minimum(1.0, mall) * f_part)
    if app == "betr":
        return np.where(full, PPP[n], 0.0) * np.ones((K_, 1))
    ov = AOV[S]
    key = g * 2 + ov; ks = np.sort(key, 1); sameside = (ks[:, 1:] == ks[:, :-1]).any(1)[:, None]
    f = np.where(sameside, 0.85, np.where(sg, 0.95 if app == "fliff" else 1.0, 1.0))
    if app == "fliff": return np.where(full, mall, 0.0) * f
    if not fl or n == 2: return np.where(full, mall * SLB[n], 0.0) * f
    ev_t, ratios = SLF[n]
    qs = np.minimum(0.97, 1 / ms)
    pr = np.exp(np.log(qs) @ H.T + np.log(1 - qs) @ (1 - H).T)      # (K, 2^n)
    miss = n - h
    p0 = pr[:, miss == 0].sum(1); p1 = pr[:, miss == 1].sum(1); p2 = pr[:, miss == 2].sum(1)
    t0 = (ev_t / (p0 + ratios[0] * p1 + (ratios[1] * p2 if len(ratios) > 1 else 0)))[:, None]
    rv = np.zeros(1 << n); rv[miss == 0] = 1.0
    for k, x in enumerate(ratios): rv[miss == k + 1] = x
    return t0 * rv[None, :] * f
def ev_of(app, legs, fl):
    n = len(legs); ps = np.array([A["p"][i] for i in legs]); H = HITS[n]
    pr = np.prod(np.where(H > 0, ps, 1 - ps), 1)
    return float(pr @ pay_batch(app, fl, np.array([legs]))[0])
XSRC = {"CTRL_top", "OPT_rho", "OPT_indep", "ST_autoPosRho", "WIN_rank3_8", "SIDE_allUnder_diffgame", "SLOT_rankband"}
inv = {v: k for k, v in combos.items()}
base_n = len(slip_idx); slip_app = [inv[c][0] for c, _ in slip_meta]; XN = collections.Counter()
for s in range(base_n):
    c, di = slip_meta[s]; app, comp, n, fl = inv[c]
    if comp not in XSRC or app != "underdog": continue
    legs = [i for i in slip_idx[s] if i >= 0]
    bev, bapp, blegs = ev_of(app, legs, fl), app, legs
    for oa in ("prizepicks", "sleeper", "fliff"):
        if (n, fl) not in STRUCTS[oa]: continue
        alt = [keyix.get((oa, di, pidc[i], A["prop"][i], A["side"][i], A["line"][i])) for i in legs]
        if any(a is None for a in alt): continue
        e = ev_of(oa, alt, fl)
        if e > bev: bev, bapp, blegs = e, oa, alt
    XN[bapp] += 1
    slip_idx.append(blegs + [-1] * (6 - len(blegs))); slip_meta.append((cid("crossapp", comp, n, fl), di)); slip_app.append(bapp)
P("cross-app placements", dict(XN))
SI = np.array(slip_idx, np.int64); SM = np.array(slip_meta, np.int64); NS = len(SI)
P("slips", NS, "combos", len(combos))

# ---------------- payout table per slip per hit pattern (voids fixed), so re-grading outcomes is cheap ----------------
inv = {v: k for k, v in combos.items()}
PT = np.zeros((NS, 64), np.float32); LIVE = np.zeros((NS, 6), bool)
VOID = L["void"].values
SIZE = np.array([inv[c][2] for c in SM[:, 0]]); FL = np.array([inv[c][3] for c in SM[:, 0]]); SAPP = np.array(slip_app)
valid = SI >= 0
LIVE = valid & ~VOID[np.where(valid, SI, 0)]
m_live = LIVE.sum(1)
g_ = np.where(valid, gidc[np.where(valid, SI, 0)], -1 - np.arange(6)[None, :]); g_ = np.sort(g_, 1)
SG = (g_[:, 1:] == g_[:, :-1]).any(1)
PT[m_live < 2] = 1.0
pos_order = np.argsort(~LIVE, axis=1, kind="stable")          # live positions first
FL2 = np.where((m_live > 2) | (SIZE == 2), FL, 0)
for app in APPS:
    for m in range(2, 7):
        for fl in (0, 1):
            ix = np.where((SAPP == app) & (m_live == m) & (FL2 == fl))[0]
            if not len(ix): continue
            for c0 in range(0, len(ix), 50000):
                sub = ix[c0:c0 + 50000]; pos = pos_order[sub, :m]
                S_ = SI[sub[:, None], pos]
                V_ = pay_batch(app, fl, S_)                       # (K, 2^m)
                # expand the m-leg live code to the 6-slot code
                codes = np.zeros((len(sub), 1 << m), np.int64)
                for k in range(m): codes += ((np.arange(1 << m) >> k) & 1)[None, :] << pos[:, k][:, None]
                PT[sub[:, None], codes] = V_
P("pay tables built")
WON = L.won.values.astype(np.int64)
BIT = (1 << np.arange(6))
SIx = np.where(SI >= 0, SI, 0)
def grade(w):
    code = ((w[SIx] * LIVE) * BIT).sum(1)
    return PT[np.arange(NS), code] - 1.0
nc, nd = len(combos), len(days)
flat = SM[:, 0] * nd + SM[:, 1]
NB = np.bincount(flat, None, nc * nd).reshape(nc, nd).astype(float)
darr = np.array(days)
M24 = np.array([d < D("2025-07-01") for d in days]); M25 = np.array([D("2025-07-01") < d < D("2026-07-01") for d in days]); M27 = np.array([d > D("2026-07-01") for d in days])
PRE = np.array([(d.month >= 10 and d.month < 11) or (d.month == 11 and d.day <= 8) for d in days]); POST = ~PRE
MA = M27 & PRE; MB = M27 & POST
MB1 = MB & (darr <= D("2026-11-30")); MB2 = MB & (darr >= D("2026-12-01"))
WINS = {"2425": M24, "2526": M25, "2627": M27, "A": MA, "B": MB, "B1": MB1, "B2": MB2, "2425pre": M24 & PRE, "2425post": M24 & POST, "2526pre": M25 & PRE, "2526post": M25 & POST}
def pnl_matrix(w): return np.bincount(flat, grade(w), nc * nd).reshape(nc, nd)
# day gates (as-of: known before tip)
ng = {}; spmax = {}; under = {}; rich = {}
for d in days:
    ids = byad.get(("underdog", d))
    if ids is None: ng[d] = spmax[d] = under[d] = rich[d] = np.nan; continue
    ng[d] = len(set(gidc[ids])); sp_ = np.abs(A["spread"][ids]); spmax[d] = np.nanmax(sp_) if np.isfinite(sp_).any() else np.nan
    top = ids[np.argsort(-A["ev"][ids])[:30]]; under[d] = float(np.mean(~overs[top])); rich[d] = float((A["ev"][ids] >= 0.55).sum())
ngv = np.array([ng[d] for d in days]); spv = np.array([spmax[d] for d in days]); uv = np.array([under[d] for d in days]); rv = np.array([rich[d] for d in days])
rmed = np.array([np.nanmedian(rv[max(0, i - 30):i]) if i > 5 else np.nan for i in range(nd)])
GATES = {"all": np.ones(nd, bool), "slate_le5": ngv <= 5, "slate_6_9": (ngv >= 6) & (ngv <= 9), "slate_ge10": ngv >= 10, "bigspread_day": spv >= 11,
         "under_board": uv >= 0.6, "over_board": uv <= 0.4, "rich_board": rv >= rmed, "thin_board": rv < rmed}
def rois(PM, gate, keys=("2425", "2526", "2627", "A", "B", "B1", "B2")):
    out = {}
    for k in keys:
        m = WINS[k] & gate
        st = NB[:, m].sum(1); out[k] = np.where(st > 0, 100 * PM[:, m].sum(1) / np.maximum(st, 1), np.nan); out["n" + k] = st
    return out
def passmask(r):
    return (r["nA"] >= 20) & (r["nB"] >= 60) & (r["A"] > 30) & (r["B"] > 45)
def passmask_full(r):
    return passmask(r) & ~(r["2526"] <= 0)    # NaN 25/26 = no history (only possible if derived legs missing)

def path(x):
    """losing days, longest losing run, max drawdown, longest drought (betting days without a new equity high)"""
    if not len(x): return 0, float("nan"), 0, float("nan"), 0
    cs = np.cumsum(x); hi = np.maximum.accumulate(np.maximum(cs, 0)); mdd = float(np.max(hi - cs))
    neg = x < 0; run = bst = dr = dbst = 0; top = 0.0
    for v, c_ in zip(neg, cs):
        run = run + 1 if v else 0; bst = max(bst, run)
        if c_ > top + 1e-9: top = c_; dr = 0
        else: dr += 1; dbst = max(dbst, dr)
    return int(neg.sum()), 100 * float(neg.mean()), bst, mdd, dbst

PM = pnl_matrix(WON)
sgm = np.bincount(SM[:, 0], SG.astype(float), nc) / np.maximum(np.bincount(SM[:, 0], None, nc), 1)
rows = []
for gname, gate in GATES.items():
    r = rois(PM, gate, tuple(WINS))
    keep = (r["n2627"] + r["n2526"]) >= 30
    for c in np.where(keep)[0]:
        app, comp, n, fl = inv[c]
        row = dict(app=app, comp=comp, struct=f"{n}{'F' if fl else 'P'}", gate=gname)
        for k in WINS: row["roi_" + k] = float(r[k][c]); row["n_" + k] = float(r["n" + k][c])
        for sn, sm_ in (("2425", M24), ("2526", M25), ("2627", M27)):
            m = sm_ & gate & (NB[c] > 0); x = PM[c, m]; w_ = NB[c, m]
            ld, ldp, run, mdd, dr = path(x)
            row.update({f"days_{sn}": float(len(x)), f"losing_days_{sn}": float(ld), f"losing_pct_{sn}": float(ldp), f"run_{sn}": float(run), f"maxdd_{sn}": float(mdd), f"drought_{sn}": float(dr),
                        f"slips_day_{sn}": float(w_.sum() / len(w_)) if len(w_) else float("nan")})
            if len(x) > 3:
                o = np.argsort(-x)[3:]; row[f"no_best3_{sn}"] = float(100 * x[o].sum() / max(w_[o].sum(), 1))
            else: row[f"no_best3_{sn}"] = float("nan")
        row["same_game_share"] = float(sgm[c]); row["cid"] = float(c)
        rows.append(row)
RT = pd.DataFrame(rows)
RT["pos_2526_2627"] = (RT.roi_2526 > 0) & (RT.roi_2627 > 0) & (RT.n_2627 >= 60)
RT["pass_bar"] = (RT.n_A >= 20) & (RT.n_B >= 60) & (RT.roi_A > 30) & (RT.roi_B > 45)
RT["pass_full"] = RT.pass_bar & ~(RT.roi_2526 <= 0)
RT["pass_strict"] = RT.pass_full & (RT.roi_2526 > 0) & (RT.roi_B1 > 0) & (RT.roi_B2 > 0) & (RT.no_best3_2627 > 0)
save("results", RT.drop(columns=["cid"]))
P("combos", nc, "combos x gates", len(RT), "positive 25/26 AND 26/27:", int(RT.pos_2526_2627.sum()), "pass A>30 & B>45:", int(RT.pass_bar.sum()), "with 25/26 ok:", int(RT.pass_full.sum()), "strict (25/26>0, B halves>0, w/o best3>0):", int(RT.pass_strict.sum()))

def count_pass(w):
    PMx = pnl_matrix(w); tot_ = full = strict = both = best = 0
    for gname, gate in GATES.items():
        r = rois(PMx, gate); enough = (r["n2627"] + r["n2526"]) >= 30
        pb = passmask(r) & enough; pf = pb & ~(r["2526"] <= 0); tot_ += int(pb.sum()); full += int(pf.sum())
        both += int(((r["2526"] > 0) & (r["2627"] > 0) & (r["n2627"] >= 60) & enough).sum())
        cand = np.where(pf & (r["2526"] > 0) & (r["B1"] > 0) & (r["B2"] > 0))[0]
        for c in cand:
            m = M27 & gate & (NB[c] > 0); x = PMx[c, m]; keep = np.argsort(-x)[3:]
            strict += int(x[keep].sum() > 0)
    return tot_, full, strict, both
# (1) shuffle outcomes inside day x app x prop x line type x side (voids fixed): destroys selection skill and pair correlation
strata = [ix[~VOID[ix]] for ix in L.groupby(["d", "app", "prop", "lt", "side"]).indices.values()]
strata = [s for s in strata if len(s) > 1]
ST_i = np.concatenate(strata); ST_k = np.repeat(np.arange(len(strata)), [len(s) for s in strata])
def shuffled(rng):
    w = WON.copy(); w[ST_i] = WON[ST_i[np.lexsort((rng.random(len(ST_i)), ST_k))]]; return w
rng = np.random.default_rng(11); res1 = []
for it in range(NPLAC):
    res1.append(count_pass(shuffled(rng)))
    if it % 10 == 0: P("shuffle placebo", it, res1[-1])
# (2) model null keeping correlation: Gaussian copula draws at calibrated p with estimated within-game rho
used = np.unique(SI[SI >= 0]); P("legs used in slips", len(used))
blocks = []
ub = pd.DataFrame(dict(i=used, d=A["d"][used], g=gidc[used]))
from scipy.special import ndtri
for _, g in ub.groupby(["d", "g"]):
    ix = g.i.values
    u, inv_ = np.unique(np.array([f"{pidc[i]}|{A['prop'][i]}" for i in ix]), return_inverse=True)
    rep = [ix[np.where(inv_ == k)[0][0]] for k in range(len(u))]
    n = len(u); R = np.eye(n)
    ym = A["ym"][ix[0]]
    ra = np.array(rep); rel = np.where(pidc[ra][:, None] == pidc[ra][None, :], 0, np.where(teamc[ra][:, None] == teamc[ra][None, :], 1, 2))
    R = RHO[ym][rel, A["fi"][ra][:, None], A["fi"][ra][None, :], A["ri"][ra][:, None], A["ri"][ra][None, :]].astype(float)
    R = np.clip(1.55 * (R + R.T) / 2, -0.95, 0.95); np.fill_diagonal(R, 1.0)
    w_, v_ = np.linalg.eigh(R); Lc = v_ * np.sqrt(np.clip(w_, 1e-6, None)); Lc /= np.linalg.norm(Lc, axis=1, keepdims=True)
    thr = ndtri(np.clip(np.where(overs[ix], A["p"][ix], 1 - A["p"][ix]), 1e-4, 1 - 1e-4))   # P(over outcome) threshold
    blocks.append((ix, inv_, Lc, thr, overs[ix]))
res2 = []
rng = np.random.default_rng(12)
for it in range(NPLAC):
    w = WON.copy()
    for ix, inv_, Lc, thr, ov in blocks:
        z = Lc @ rng.standard_normal(len(Lc)); zz = z[inv_]
        # over event: zz < thr for Over legs (thr = ndtri(p_over)); under legs win when the same latent is not below their p_over
        ev_over = zz < thr
        w[ix] = np.where(ov, ev_over, ~ev_over)
    res2.append(count_pass(w))
    if it % 10 == 0: P("model-null placebo", it, res2[-1])
obs = (int(RT.pass_bar.sum()), int(RT.pass_full.sum()), int(RT.pass_strict.sum()), int(RT.pos_2526_2627.sum()))
for nmx, res in (("shuffle_within_day_stratum", res1), ("model_null_correlated", res2)):
    a = np.array(res)
    for k, lab in enumerate(["pass_bar", "pass_bar_2526ok", "pass_strict", "pos_2526_and_2627"]):
        P("PLACEBO", nmx, lab, "observed", obs[k], "placebo mean", round(float(a[:, k].mean()), 1), "p95", float(np.percentile(a[:, k], 95)), "max", int(a[:, k].max()), "p", round(float((a[:, k] >= obs[k]).mean()), 3))
save("placebo", pd.DataFrame([(n_, i, *r) for n_, res in (("shuffle", res1), ("modelnull", res2)) for i, r in enumerate(res)], columns=["kind", "it", "pass_bar", "pass_full", "pass_strict", "pos_both"]))

# ---------------- per-survivor checks: random-selection / cross-game pairing controls via ROI percentile under shuffle ----------------
surv = RT[RT.pass_strict].copy()
if len(surv):
    cs_ = surv.cid.astype(int).values; rng = np.random.default_rng(13); hits = np.zeros(len(surv))
    obs_ = np.array([PM[c, M27 & GATES[g]].sum() for c, g in zip(cs_, surv.gate)])
    for it in range(200):
        PMx = pnl_matrix(shuffled(rng))
        hits += np.array([PMx[c, M27 & GATES[g]].sum() for c, g in zip(cs_, surv.gate)]) >= obs_
    surv["p_shuffle_2627"] = hits / 200
    save("survivors", surv.drop(columns=["cid"]))

# ---------------- printing ----------------
cols = ["app", "comp", "struct", "gate", "roi_A", "roi_B", "roi_2425", "roi_2526", "roi_2627", "roi_B1", "roi_B2", "no_best3_2627", "n_2627", "n_2526", "slips_day_2627", "losing_days_2627", "days_2627", "run_2627", "maxdd_2627", "drought_2627", "same_game_share"]
pcols = ["app", "comp", "struct", "gate"] + ["roi_%s%s" % (s_, h_) for s_ in ("2425", "2526") for h_ in ("pre", "post")] + ["losing_days_2526", "days_2526", "run_2526", "maxdd_2526", "drought_2526"]
def show(t, title, cc=cols):
    P("==", title)
    if len(t): print(t[cc].to_string(index=False, float_format=lambda v: f"{v:.1f}"), flush=True)
for app in APPS + ["crossapp"]:
    t = RT[RT.app == app]
    if not len(t): continue
    s = surv[surv.app == app] if len(surv) else surv
    if len(s):
        s = s.assign(score=np.minimum(s.roi_A - 30, s.roi_B - 45)).sort_values("score", ascending=False).drop_duplicates(["comp", "struct"]).head(10)
        show(s, f"{app} STRICT survivors", cols + ["p_shuffle_2627"]); show(s, f"{app} STRICT survivors, prior seasons", pcols)
    f = t[t.pass_full]
    show(f.assign(score=np.minimum(f.roi_A - 30, f.roi_B - 45)).sort_values("score", ascending=False).drop_duplicates("comp").head(8), f"{app} pass_full ({len(f)}) of {len(t)}")
    b = t[t.pos_2526_2627]
    b = b.assign(worst=np.fmin(b.roi_2526, b.roi_2627)).sort_values("worst", ascending=False).drop_duplicates(["comp"]).head(8)
    show(b, f"{app} positive 25/26 and 26/27 ({int(t.pos_2526_2627.sum())}), best by worst season")
    show(b, f"{app} same, prior seasons split", pcols)
    a = t[(t.gate == "all") & (t.n_2627 >= 60)]
    a = a.assign(worst=np.fmin(np.fmin(a.roi_A, a.roi_B), a.roi_2526.fillna(a.roi_A)))
    show(a.sort_values("worst", ascending=False).drop_duplicates("comp").head(10), f"{app} ungated best-by-worst-window")
# nested checks: choose on earlier data only
for pick in (["2526"], ["2425", "2526"]):
    P("== NESTED: compositions chosen on", pick, "only (gate all), 26/27 read out")
    for app in APPS + ["crossapp"]:
        t = RT[(RT.app == app) & (RT.gate == "all") & (RT.n_2627 >= 60)]
        t = t[np.logical_and.reduce([t["n_" + k] >= 150 for k in pick])]
        if not len(t): continue
        t = t.assign(sel=t[["roi_" + k for k in pick]].min(axis=1)); top = t.sort_values("sel", ascending=False).head(10)
        P(app, "top10: mean", {k: round(float(top["roi_" + k].mean()), 1) for k in ("2425", "2526", "A", "B", "2627")}, "| all combos", {k: round(float(t["roi_" + k].mean()), 1) for k in ("2425", "2526", "A", "B", "2627")})
        show(top.head(5), app + " top5")
P("== composition family medians (gate all)")
fam = RT[RT.gate == "all"].groupby(["app", "comp"])[["roi_2425", "roi_2526", "roi_A", "roi_B"]].median().reset_index()
print(fam.to_string(index=False, float_format=lambda v: f"{v:.1f}"), flush=True)
P("== structure medians (gate all)")
print(RT[RT.gate == "all"].groupby(["app", "struct"])[["roi_2425", "roi_2526", "roi_A", "roi_B"]].median().to_string(float_format=lambda v: f"{v:.1f}"), flush=True)
P("DONE")
