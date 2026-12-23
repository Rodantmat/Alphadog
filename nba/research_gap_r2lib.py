#!/usr/bin/env python3
"""GAP round-2 shared library: as-of leg features + nested tilt harness (G1) + slip stage hook. READ-ONLY on production; writes nba_research.x_gap_* only.
All features use rows strictly before the leg's slate date (game-log based), morning market snapshot, injury snapshot <= 21:30Z of the slate date."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *
from scipy.special import expit, logit

STAT = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "threes_made": ["fg3m"], "pra": ["pts", "reb", "ast"], "pts_reb": ["pts", "reb"], "pts_ast": ["pts", "ast"],
        "reb_ast": ["reb", "ast"], "steals": ["stl"], "blocks": ["blk"], "stocks": ["stl", "blk"], "turnovers": ["tov"]}
NAMES = {"Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN", "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE", "Dallas Mavericks": "DAL",
         "Denver Nuggets": "DEN", "Detroit Pistons": "DET", "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND", "Los Angeles Clippers": "LAC", "LA Clippers": "LAC",
         "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM", "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NOP", "New York Knicks": "NYK",
         "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SAS",
         "Toronto Raptors": "TOR", "Utah Jazz": "UTA", "Washington Wizards": "WAS"}
POUT = {"Out": 1.0, "Doubtful": 0.9, "Questionable": 0.45, "Probable": 0.1}
CH = {"points": "def_pts", "pra": "def_pts", "pts_reb": "def_pts", "pts_ast": "def_pts", "threes_made": "def_3p", "turnovers": "def_tov"}
O = lambda d: d.toordinal()

def norm_inj(n):
    if not isinstance(n, str): return ""
    if "," in n: a, b = n.split(",", 1); n = b.strip() + " " + a.strip()
    return re.sub(r"[^a-z]", "", n.lower())

class Ctx:
    """loads all as-of sources once"""
    def __init__(self, c):
        g = q(c, "select replace(player_id,'nba_','') pid, game_date d, game_id, team_id tid, matchup, min::float mn, pts::float pts, reb::float reb, ast::float ast, fg3m::float fg3m, stl::float stl, blk::float blk, tov::float tov from nba_stats.player_game_log where game_date>=date '2024-10-01' and coalesce(min,0)>0")
        g["d"] = pd.to_datetime(g["d"]).dt.date; g["do"] = g.d.map(O); g = g.sort_values(["pid", "do"]).reset_index(drop=True)
        g["home"] = g.matchup.str.contains("vs.", regex=False).astype(float); g["abbr"] = g.matchup.str.split().str[0]; g["opp"] = g.matchup.str.split().str[-1]
        self.P = {}
        for pid, x in g.groupby("pid"):
            self.P[pid] = dict(do=x.do.values, mn=x.mn.values, home=x.home.values, tid=x.tid.values, opp=x.opp.values, abbr=x.abbr.values, gid=x.game_id.values,
                               st={p: x[cols].sum(axis=1).values for p, cols in STAT.items()})
        self.first = {}
        for (pid, tid), x in g.groupby(["pid", "tid"]): self.first[(pid, tid)] = int(x.do.min())
        self.abbr2tid = dict(zip(g.abbr, g.tid)); self.tid2abbr = {v: k for k, v in self.abbr2tid.items()}
        # team tables
        t = q(c, "select a.team_id tid, a.game_id, a.game_date d, a.matchup, a.pts::float pts, a.pf::float pf, a.fta::float fta, b.pace::float pace, b.def_rating::float defr, b.off_rating::float offr from nba_team.team_game_log a left join nba_team.team_game_log_advanced b using (team_id, game_id) where a.game_date>='2024-10-01'")
        t["d"] = pd.to_datetime(t["d"]).dt.date; t["do"] = t.d.map(O); t = t.sort_values(["tid", "do"]).reset_index(drop=True); self.T = {}
        for tid, x in t.groupby("tid"): self.T[tid] = dict(do=x.do.values, pace=x.pace.values, defr=x.defr.values, offr=x.offr.values, pts=x.pts.values, gid=x.game_id.values)
        ts = t.sort_values("do"); self.L_do = ts.do.values
        self.L_cum = {k: np.nancumsum(ts[k].values) for k in ["pace", "defr", "pts"]}; self.L_cnt = {k: np.cumsum(~np.isnan(ts[k].values)) for k in ["pace", "defr", "pts"]}
        self.gamepf = t.groupby("game_id").agg(pf=("pf", "sum"), pts=("pts", "sum"), fta=("fta", "sum"), do=("do", "min"), n=("pf", "size")).reset_index(); self.gamepf = self.gamepf[self.gamepf.n == 2]
        # game lines (morning)
        gl = q(c, "select game_date d, home_team ht, away_team at_, market, outcome, avg(point)::float pt from nba_market.game_lines_snapshots where snapshot_label='morning' and market in ('spreads','totals') and game_date>=date '2025-10-01' group by 1,2,3,4,5")
        gl["d"] = pd.to_datetime(gl["d"]).dt.date; self.GL = {}
        for (d, ht, at_), x in gl.groupby(["d", "ht", "at_"]):
            tot = x[(x.market == "totals") & (x.outcome == "Over")].pt; sp = x[(x.market == "spreads") & (x.outcome == ht)].pt
            if len(tot) and len(sp) and ht in NAMES and at_ in NAMES:
                self.GL[(d, NAMES[ht])] = (float(tot.iloc[0]), float(sp.iloc[0])); self.GL[(d, NAMES[at_])] = (float(tot.iloc[0]), -float(sp.iloc[0]))
        # injuries (last snapshot <= 21:30Z of slate date)
        inj = q(c, "select distinct on (game_date, team, player_name) game_date d, team, player_name pn0, status from nba_daily.injury_report_snapshots where game_date>=date '2025-11-01' and snapshot_ts <= ((game_date + time '21:30') at time zone 'UTC') order by game_date, team, player_name, snapshot_ts desc")
        inj["d"] = pd.to_datetime(inj["d"]).dt.date; inj["ab"] = inj.team.map(NAMES); inj["pn"] = inj.pn0.map(norm_inj); inj["po"] = inj.status.map(POUT).fillna(0.0)
        self.INJ = {}
        for (d, ab), x in inj[inj.ab.notna() & (inj.po > 0)].groupby(["d", "ab"]): self.INJ[(d, ab)] = dict(zip(x.pn, x.po))
        nm = q(c, "select replace(player_id,'nba_','') pid, norm_name pn from nba_ref.player_name_map"); self.pn2pid = dict(zip(nm.pn, nm.pid))
        # team rosters by date for rotation (top minutes)
        self.rot_cache = {}; self.g = g
        self.tg_rows = {tid: x[["do", "pid", "mn"]] for tid, x in g.groupby("tid")}
        # defender ratings
        dr = q(c, "select replace(player_id,'nba_','') pid, as_of_date d, channel ch, shrunk_rating::float r from nba_ref.defender_ratings where shrunk_rating is not null")
        dr["d"] = pd.to_datetime(dr["d"]).dt.date; dr["do"] = dr.d.map(O); self.DR = {}
        for (pid, ch), x in dr.sort_values("do").groupby(["pid", "ch"]): self.DR[(pid, ch)] = (x.do.values, x.r.values)
        # period log q4
        pl = q(c, "select replace(player_id,'nba_','') pid, game_date d, team_id tid, min::float mn, period from nba_stats.player_period_log where game_date>=date '2025-10-01' and period in (1,2,3,4)")
        pl["d"] = pd.to_datetime(pl["d"]).dt.date
        q4 = pl[pl.period == 4].groupby(["pid", "d"]).mn.sum().rename("q4"); tot = pl.groupby(["pid", "d"]).mn.sum().rename("tot")
        qq = pd.concat([q4, tot], axis=1).fillna(0.0).reset_index(); qq["do"] = qq.d.map(O); self.Q4 = {}
        for pid, x in qq.sort_values("do").groupby("pid"): self.Q4[pid] = (x.do.values, x.q4.values, x.tot.values, x.d.values)
        # referees
        try:
            ra = q(c, "select game_date d, game_id, official_name from nba_ref.referee_assignments where game_date>=date '2024-10-01' and game_id is not null")
            ra["d"] = pd.to_datetime(ra["d"]).dt.date; self.REF = ra
        except Exception as e:
            P("ref load fail", e); self.REF = pd.DataFrame(columns=["d", "game_id", "official_name"])
        P("ctx loaded: players", len(self.P), "teams", len(self.T), "GL keys", len(self.GL), "INJ keys", len(self.INJ), "DR keys", len(self.DR), "Q4 players", len(self.Q4), "REF rows", len(self.REF))

    def league(self, k, do, n_back=2500):
        i = np.searchsorted(self.L_do, do, side="left")
        return self.L_cum[k][i - 1] / max(self.L_cnt[k][i - 1], 1) if i > 0 else np.nan
    def team_mean(self, tid, key, do, n=15):
        t = self.T.get(tid)
        if t is None: return np.nan
        k = int(np.searchsorted(t["do"], do, side="left")); a = t[key][max(0, k - n):k]; a = a[~np.isnan(a)]
        return float(a.mean()) if len(a) >= 8 else np.nan
    def rotation(self, tid, do):
        key = (tid, do)
        if key in self.rot_cache: return self.rot_cache[key]
        x = self.tg_rows.get(tid)
        if x is None: return []
        ds = np.sort(x.do.unique()); ds = ds[ds < do][-12:]
        if len(ds) < 6: self.rot_cache[key] = []; return []
        r = x[x.do.isin(ds)].groupby("pid").mn.mean().sort_values(ascending=False).head(8); self.rot_cache[key] = list(zip(r.index, r.values)); return self.rot_cache[key]
    def dr_get(self, pid, ch, do):
        v = self.DR.get((pid, ch))
        if v is None: return np.nan
        i = int(np.searchsorted(v[0], do, side="left")) - 1
        return float(v[1][i]) if i >= 0 else np.nan

def crew_table(ctx):
    """as-of per-official total-fouls delta (shrunk), by game"""
    ra = ctx.REF
    if not len(ra): return {}
    gp = ctx.gamepf.set_index("game_id"); ra = ra[ra.game_id.isin(gp.index)].copy()
    if not len(ra): return {}
    ra["pf"] = ra.game_id.map(gp.pf); ra["pts"] = ra.game_id.map(gp.pts); ra["do"] = ra.game_id.map(gp["do"]); ra = ra.sort_values("do")
    lg_pf = gp.pf.mean(); lg_pts = gp.pts.mean(); st = {}; out = {}   # name -> [n, sum pf dev, sum pts dev]
    for gid, x in ra.groupby("game_id", sort=False):
        devs = []
        for nm in x.official_name:
            s = st.get(nm, [0, 0.0, 0.0]); devs.append((s[1] / (s[0] + 20.0), s[2] / (s[0] + 20.0), s[0]))
        out[gid] = (float(np.mean([d[0] for d in devs])), float(np.mean([d[1] for d in devs])), int(np.mean([d[2] for d in devs])))
        for nm in x.official_name:
            s = st.setdefault(nm, [0, 0.0, 0.0]); s[0] += 1; s[1] += float(x.pf.iloc[0] - lg_pf); s[2] += float(x.pts.iloc[0] - lg_pts)
    return out   # note: in-sample mean of league avg (small), ordering by game date keeps official stats as-of

def build_features(ctx, L, mkt=None):
    """L has d,pid,prop,line,side,pn. returns DataFrame of features aligned to L.index (side-aligned where marked _sa)."""
    crew = crew_table(ctx); n = len(L); F = {k: np.full(n, np.nan) for k in
        ["min_sd", "min_tr", "rest", "b2b", "g3in4", "ret", "home", "homesp_sa", "form_sa", "emp_sa", "pace", "oppdef", "td_sa", "tdteam_sa", "spr", "bl_sa", "bl_st_sa", "q4_sa", "wowy_sa", "nkey", "def_sa", "crew_pf_sa", "crew_pts_sa", "avgmin"]}
    cache = {}
    for j, (pid, prop, d, line, side) in enumerate(zip(L.pid.values, L.prop.values, L.d.values, L.line.values, L.side.values)):
        p = ctx.P.get(pid)
        if p is None or prop not in STAT: continue
        do = O(d); k = int(np.searchsorted(p["do"], do, side="left"))
        if k < 8: continue
        sg = 1.0 if str(side).lower().startswith("o") else -1.0
        s = p["st"][prop]; s20 = s[max(0, k - 20):k]; m10 = p["mn"][max(0, k - 10):k]; m20 = p["mn"][max(0, k - 20):k]; mu = float(s20.mean()); sd = max(float(s20.std()), 0.75)
        F["avgmin"][j] = float(m20.mean()); F["min_sd"][j] = float(m10.std()); F["min_tr"][j] = float((p["mn"][max(0, k - 3):k].mean() - m10.mean()) / max(m10.mean(), 1.0))
        rest = do - int(p["do"][k - 1]); F["rest"][j] = min(rest, 10); F["b2b"][j] = float(rest == 1); F["ret"][j] = float(rest >= 8)
        F["g3in4"][j] = float(k >= 2 and (do - int(p["do"][k - 2])) <= 3)
        F["form_sa"][j] = sg * float((s[max(0, k - 5):k].mean() - mu) / sd)
        hit = (s20 > line) if sg > 0 else (s20 < line); F["emp_sa"][j] = float(hit.mean() - 0.5)
        # today's game row
        today = k < len(p["do"]) and int(p["do"][k]) == do
        if today:
            hm = float(p["home"][k]); tid = p["tid"][k]; opp = p["opp"][k]; ab = p["abbr"][k]; F["home"][j] = hm
            s40 = s[max(0, k - 60):k]; hh = p["home"][max(0, k - 60):k]; a_ = s40[hh == hm]
            if len(a_) >= 5: F["homesp_sa"][j] = sg * float((a_.mean() - s40.mean()) * len(a_) / (len(a_) + 10) / sd)
            otid = ctx.abbr2tid.get(opp)
            if otid is not None:
                pace_o = ctx.team_mean(otid, "pace", do); pace_s = ctx.team_mean(tid, "pace", do); lgp = ctx.league("pace", do)
                if not np.isnan(pace_o + pace_s + lgp): F["pace"][j] = (pace_o + pace_s) / 2 - lgp
                dfo = ctx.team_mean(otid, "defr", do); lgd = ctx.league("defr", do)
                if not np.isnan(dfo + lgd): F["oppdef"][j] = dfo - lgd
                # defenders
                ch = CH.get(prop, "def_fg"); rot = ctx.rotation(otid, do)
                if rot:
                    vals = [(ctx.dr_get(pp_, ch, do), mm) for pp_, mm in rot]; vals = [(a, b) for a, b in vals if not np.isnan(a)]
                    if len(vals) >= 4: F["def_sa"][j] = sg * float(sum(a * b for a, b in vals) / sum(b for a, b in vals))
                # top-down vs bottom-up
                gl = ctx.GL.get((d, ab))
                if gl is not None:
                    tot, spr = gl; F["spr"][j] = spr; own = ctx.team_mean(tid, "pts", do); opp_pts = ctx.team_mean(otid, "pts", do)
                    if not np.isnan(own + opp_pts):
                        F["td_sa"][j] = sg * float(np.log(tot / (own + opp_pts)))
                        F["tdteam_sa"][j] = sg * float(np.log(max(tot / 2 - spr / 2, 100) / own))
                    a = abs(spr); F["bl_sa"][j] = -sg * max(a - 6.0, 0.0) / 10.0; F["bl_st_sa"][j] = F["bl_sa"][j] * min(float(m20.mean()), 36.0) / 30.0
                    qq = ctx.Q4.get(pid)
                    if qq is not None:
                        kq = int(np.searchsorted(qq[0], do, side="left"))
                        if kq >= 10:
                            dd_ = qq[3][max(0, kq - 40):kq]; q4 = qq[1][max(0, kq - 40):kq]; sa = []
                            for dq in dd_:
                                gg = ctx.GL.get((dq, ab))
                                sa.append(abs(gg[1]) if gg else np.nan)
                            sa = np.array(sa); ok = ~np.isnan(sa)
                            if ok.sum() >= 10 and sa[ok].std() > 1.0:
                                slope = float(np.polyfit(sa[ok], q4[ok], 1)[0]); F["q4_sa"][j] = sg * slope * a * ok.sum() / (ok.sum() + 15.0)
                # referees
                gid = p["gid"][k]; cr = crew.get(gid)
                if cr is not None and cr[2] >= 10: F["crew_pf_sa"][j] = sg * cr[0]; F["crew_pts_sa"][j] = sg * cr[1] / 5.0
                # wowy
                inj = ctx.INJ.get((d, ab))
                if inj:
                    cands = []
                    for pn_, po in inj.items():
                        kp = ctx.pn2pid.get(pn_)
                        if kp is None or kp == pid or kp not in ctx.P or po < 0.3: continue
                        pk = ctx.P[kp]; kk = int(np.searchsorted(pk["do"], do, side="left")); mk_ = float(pk["mn"][max(0, kk - 10):kk].mean()) if kk >= 5 else 0.0
                        if mk_ >= 18: cands.append((mk_, po, kp))
                    cands.sort(reverse=True); tot_l = 0.0; nk = 0
                    for mk_, po, kp in cands[:3]:
                        nk += 1; key = (pid, kp, prop, do)
                        fi = ctx.first.get((pid, tid)); fk = ctx.first.get((kp, tid)); td = ctx.T.get(tid)
                        if fi is None or fk is None or td is None: continue
                        tdo = td["do"]; tdo = tdo[(tdo >= max(fi, fk)) & (tdo < do)]
                        if len(tdo) < 8: continue
                        di = p["do"]; pos = np.searchsorted(di, tdo); pos = np.minimum(pos, len(di) - 1); pi = di[pos] == tdo
                        dk = ctx.P[kp]["do"]; pk_ = np.minimum(np.searchsorted(dk, tdo), len(dk) - 1); pkk = dk[pk_] == tdo
                        am = pi & ~pkk; pm = pi & pkk
                        if am.sum() >= 3 and pm.sum() >= 5:
                            lift = float(s[pos[am]].mean() - s[pos[pm]].mean()); tot_l += po * lift * am.sum() / (am.sum() + 8.0)
                    F["nkey"][j] = nk; F["wowy_sa"][j] = sg * tot_l / sd if nk else np.nan
    return pd.DataFrame(F, index=L.index)

# ---------------- market features
def market_feats(c, L):
    """exact-line market p (window), main-line gap, as-of; from nba_market.market_consensus (window)."""
    CS = q(c, f"select game_date d, {SQL_NORM} pn, market_key mk, line::float line, p_over_mean::float po from nba_market.market_consensus where snapshot_label='window' and game_date>=date '2025-11-01' and p_over_mean is not null")
    CS["d"] = pd.to_datetime(CS["d"]).dt.date; ex = CS.drop_duplicates(["d", "pn", "mk", "line"]).rename(columns={"po": "po_ex"})
    CS["dist"] = (CS.po - 0.5).abs(); main = CS.sort_values("dist").drop_duplicates(["d", "pn", "mk"])[["d", "pn", "mk", "line", "po"]].rename(columns={"line": "main_line", "po": "po_main"})
    X = L[["d", "pn", "prop", "line", "side"]].copy(); X["mk"] = X.prop.map(MK); X["_i"] = X.index
    X = X.merge(ex[["d", "pn", "mk", "line", "po_ex"]], on=["d", "pn", "mk", "line"], how="left").merge(main, on=["d", "pn", "mk"], how="left").set_index("_i").reindex(L.index)
    sg = np.where(L.side.str.lower().str.startswith("o"), 1.0, -1.0)
    po = X.po_ex.values; pside = np.where(sg > 0, po, 1 - po)
    return pd.DataFrame({"pmk": np.clip(pside, 0.03, 0.97), "gap_sa": sg * (X.main_line.values - L.line.values), "mdis_sa": np.nan}, index=L.index)

def board_move(c, L):
    """26/27 only: sportsbook consensus line move morning->window (side aligned). board_snapshots morning exists for 26/27."""
    sql = f"""with b as (select game_date d, {SQL_NORM.replace('player','player')} pn, market_key mk, snapshot_label lab, avg(line)::float ln from nba_market.board_snapshots
        where snapshot_label in ('morning','window') and bookmaker in ('draftkings','fanduel','betmgm','betrivers','williamhill_us','fanatics','bovada','betonlineag') and game_date>=date '2026-10-01' and side='Over' group by 1,2,3,4)
        select d, pn, mk, max(ln) filter (where lab='window') lw, max(ln) filter (where lab='morning') lm from b group by 1,2,3"""
    B = q(c, sql); B["d"] = pd.to_datetime(B["d"]).dt.date
    X = L[["d", "pn", "prop", "side"]].copy(); X["mk"] = X.prop.map(MK); X["_i"] = X.index
    X = X.merge(B, on=["d", "pn", "mk"], how="left").set_index("_i").reindex(L.index); sg = np.where(L.side.str.lower().str.startswith("o"), 1.0, -1.0)
    return pd.Series(-sg * (pd.to_numeric(X.lw, errors='coerce').values.astype(float) - pd.to_numeric(X.lm, errors='coerce').values.astype(float)), index=L.index)    # line up => Over harder; sign: positive = move favours the leg side? (line up hurts Over): -sg*(up)

# ---------------- nested tilt harness
def irls(X, y, pen, iters=30):
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = expit(X @ b); W = p * (1 - p) + 1e-9; g = X.T @ (y - p) - pen * b; H = (X * W[:, None]).T @ X + np.diag(pen) + 1e-8 * np.eye(len(b))
        st = np.linalg.solve(H, g); b += st
        if np.abs(st).max() < 1e-7: break
    return b

def nested_tilt(L, Z, base_col="hdc", l2=8.0, min_train=2500, scope_train=12, cell_cols=None, cell_l2=40.0):
    """L: legs (d, won, rk, hdc); Z: DataFrame of feature columns (NaN allowed -> row dropped). Returns arrays p_base, p_tilt, and mean coefs per month.
    Z columns are standardised with training mean/sd. cell_cols: optional per-(prop,side) interaction of the FIRST z column with ridge toward global (A20)."""
    n = len(L); pb = np.full(n, np.nan); pt = np.full(n, np.nan); mo = L.d.map(lambda d: d.strftime("%Y-%m")).values
    lh = logit(np.clip(L[base_col].values, 0.02, 0.98)); ok = Z.notna().all(axis=1).values & (L.rk.values <= scope_train) & np.isfinite(lh); y = L.won.values; coefs = {}
    cells = None
    if cell_cols is not None: cells = (L.prop + "|" + L.side.str.lower().str[0]).values; ucell = sorted(set(cells))
    for m in sorted(set(mo)):
        tr = ok & (mo < m); te = ok & (mo == m)
        if tr.sum() < min_train or te.sum() == 0: continue
        Zt = Z.values[tr]; mu = Zt.mean(0); sdv = Zt.std(0); sdv[sdv < 1e-9] = 1.0
        def design(ix, with_z):
            cols = [np.ones(ix.sum()), lh[ix]]
            if with_z:
                zz = (Z.values[ix] - mu) / sdv; cols += [zz[:, i] for i in range(zz.shape[1])]
                if cells is not None:
                    for cc in ucell: cols.append(zz[:, 0] * (cells[ix] == cc))
            return np.column_stack(cols)
        Xb = design(tr, False); bb = irls(Xb, y[tr], np.array([0.0, 0.0]))
        Xz = design(tr, True); pen = np.array([0.0, 0.0] + [l2] * Z.shape[1] + ([cell_l2] * len(ucell) if cells is not None else [])); bz = irls(Xz, y[tr], pen)
        pb[te] = expit(design(te, False) @ bb); pt[te] = expit(design(te, True) @ bz); coefs[m] = np.round(bz[2:2 + Z.shape[1]], 3).tolist()
    return pb, pt, coefs

def g1_report(L, pb, pt, name, app, extra=None):
    rows = []
    for scope, sel in [("rk<=12", np.ones(len(L), bool)), ("rk<=5", (L.rk.values <= 5))]:
        for seas in ["25/26", "26/27"]:
            m = sel & (L.season.values == seas) & ~np.isnan(pt); S = L[m]
            if len(S) < 400: rows.append(dict(app=app, feat=name, scope=scope, season=seas, n=int(len(S)))); continue
            yy = S.won.values; d1 = logloss(pb[m], yy) - logloss(pt[m], yy); b = day_boot(S.d.values, d1); d2 = brier(pb[m], yy) - brier(pt[m], yy); b2 = day_boot(S.d.values, d2)
            rows.append(dict(app=app, feat=name, scope=scope, season=seas, n=int(len(S)), dLL_x1e4=1e4 * b["mean"], p5=1e4 * b["p5"], p95=1e4 * b["p95"], dBrier_x1e4=1e4 * b2["mean"], bp5=1e4 * b2["p5"]))
    return rows

def placebo_gain(L, Z, reps=6, **kw):
    out = []
    for it in range(reps):
        Zp = Z.copy()
        for col in Zp.columns: Zp[col] = permute_within(pd.concat([L[["d", "prop"]], Zp[[col]]], axis=1), col, by=("d", "prop"), seed=it * 7 + 1)
        pb, pt, _ = nested_tilt(L, Zp, **kw); m = ~np.isnan(pt) & (L.rk.values <= 12)
        out.append(float((logloss(pb[m], L.won.values[m]) - logloss(pt[m], L.won.values[m])).mean()) if m.sum() else np.nan)
    return out
