#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 10 (front: trailings & rankings), engine nba/research_rank_r10.py, on top of research_rank_r9 -> r8 -> r7 -> r6 -> r5 -> r3 -> rank_pool.
Writes only nba_research.x_rank_lines (tee), nba_research.x_rank_r10_pool (plateau daily arrays) and nba_research.x_rank_r10_bands (task 4). Nothing production is touched.
Pre-registration (frozen before any R10 number): nba/research/AGENT_RANKING_LOG_ENTRY10_PREREG.md.

NEW INFORMATION SOURCES (instead of more trailing windows), all as-of / strictly pre-game:
  mkt   market_consensus (window snapshot, main markets) -> vig-free consensus P(side) at the leg's line (ladder interpolation, per-market logit slope from 2024-25), books>=1
  game  game_lines_snapshots (morning) total / |spread| of the player's game (pace x blowout), per family, side-signed
  min   minutes: as-of trailing minutes (last 5/10/20) + teammate-out minutes from injury_report_snapshots (latest snapshot before 21:30 UTC of game day) + own Questionable
  opp   opponent-specific matchup table by prop: as-of EB mean of the standardized production the opponent allowed (z of stat vs the player's trailing 15-game baseline), per prop
  xapp  cross-app disagreement: same (date, player, prop, side) listed on other apps with a different line / payout (side-signed gap, payout ratio)
  all   stack of all five (used only if the independence checks pass; reported either way)
Every p_X is an as-of monthly ridge-logistic stack won ~ logit(hd) + X (fit on legs strictly before the month, K-rank<=12 legs), so the coefficient on hd is re-estimated and nothing is fitted on the eval month.
MODES (env MODE10): feat  leg-level diagnostics (coverage, AUC, incremental log-loss, sign checks vs the pre-registered directions, residual correlations, CLV check)
                    run   GRP=g1|g2|g3|g4 APP=UD|PP   slip-level candidate list (q=K qualification, r=tilted key / fill / mask), plateau of 9 cells, stored in x_rank_r10_pool
                    agg   APP=UD|PP                  paired CIs vs builder-base and builder-rav, reality check over the WHOLE candidate family, hold-out, verdict
                    bands                              task 4: rank-band tables per app on extended data, bands positive/near-breakeven in BOTH seasons with N and CI
Env: MODE10 GRP APP SETS ONLY TAG TS RKS"""
import os, re, sys, math, json, collections, datetime as dt
os.environ.setdefault("MODE", "r10")
import numpy as np, pandas as pd, psycopg
import research_rank_r9 as R9
R8 = R9.R8; R7 = R8.R7; R6 = R8.R6; R5 = R8.R5; RP = R8.RP; tee = R8.tee; D = dt.date
TAG10 = os.environ.get("TAG", "r10"); RP.TAG = TAG10
MODE10 = os.environ.get("MODE10", "feat"); GRP = os.environ.get("GRP", "g1"); APP = os.environ.get("APP", "UD")
HO0, HO1 = R8.HO0, R8.HO1
_pw10 = None


def store10(key, days, XV, C):
    global _pw10
    if _pw10 is None:
        _pw10 = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        _pw10.execute("create table if not exists nba_research.x_rank_r10_pool(tag text, key text, ts timestamptz default now(), days text, xv text, c text)")
    _pw10.execute("delete from nba_research.x_rank_r10_pool where key=%s", (key,))
    _pw10.execute("insert into nba_research.x_rank_r10_pool(tag,key,days,xv,c) values (%s,%s,%s,%s,%s)",
                  (TAG10, key, json.dumps([int(d) for d in days]), json.dumps([round(float(v), 5) for v in XV]), json.dumps([round(float(v), 3) for v in C])))


def logit(p): p = np.clip(p, .02, .98); return np.log(p / (1 - p))
def sigm(z): return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


# ====================================================================================== team names / aliases
TEAMS = {"ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets", "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers", "DAL": "Dallas Mavericks",
         "DEN": "Denver Nuggets", "DET": "Detroit Pistons", "GSW": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers", "LAC": "LA Clippers", "LAL": "Los Angeles Lakers",
         "MEM": "Memphis Grizzlies", "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves", "NOP": "New Orleans Pelicans", "NYK": "New York Knicks",
         "OKC": "Oklahoma City Thunder", "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns", "POR": "Portland Trail Blazers", "SAC": "Sacramento Kings",
         "SAS": "San Antonio Spurs", "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards"}
NAME2CODE = {v.lower(): k for k, v in TEAMS.items()}; NAME2CODE["los angeles clippers"] = "LAC"
ALIAS = {"BRK": "BKN", "PHO": "PHX", "CHO": "CHA", "NOH": "NOP", "NJN": "BKN", "SA": "SAS", "NY": "NYK", "GS": "GSW", "NO": "NOP", "UTH": "UTA", "WSH": "WAS"}
def code(c): c = (c or "").strip().upper(); return ALIAS.get(c, c)


def asof_merge(left, right, by, lkey, rkey, cols, strict=True):
    """for each left row, the latest right row (same `by`) with rkey < lkey (strict) ; returns right[cols] aligned to left (NaN if none)."""
    L = pd.DataFrame({"by": left[by].values, "k": left[lkey].values, "i": np.arange(len(left))}).sort_values("k", kind="stable")
    R = right[[by, rkey] + cols].rename(columns={by: "by", rkey: "k"}).sort_values("k", kind="stable")
    m = pd.merge_asof(L, R, on="k", by="by", allow_exact_matches=not strict, direction="backward").sort_values("i")
    return m[cols].reset_index(drop=True)


# ====================================================================================== data loaders
def load_gl(conn):
    rows = conn.execute("""select replace(player_id,'nba_',''), game_date, matchup, "min", pts, reb, ast, fg3m, stl, blk, tov from nba_stats.player_game_log
        where game_date>=date '2023-10-01' and coalesce("min",0)>0 order by 1,2""").fetchall()
    g = pd.DataFrame(rows, columns=["pid", "d", "matchup", "min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov"])
    for c in ("min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov"): g[c] = g[c].astype(float)
    g["dn"] = [x.toordinal() for x in g.d]
    tm = []; op = []; hm = []
    for m in g.matchup.values:
        m = str(m)
        if "@" in m: a, b = [x.strip() for x in m.split("@")[:2]]; tm.append(code(a)); op.append(code(b)); hm.append(0)
        else:
            parts = re.split(r"\s+vs\.?\s+", m); a, b = (parts + [""])[:2]; tm.append(code(a)); op.append(code(b)); hm.append(1)
    g["team"] = tm; g["opp"] = op; g["home"] = hm
    g = g.sort_values(["pid", "dn"]).reset_index(drop=True)
    return g


def minutes_feats(df, g):
    """as-of (strictly earlier game) trailing minutes of the leg's player: m5, m10, m20, ratio m5/m20, last team code"""
    gg = g.copy(); gb = gg.groupby("pid", sort=False)["min"]
    gg["m5"] = gb.transform(lambda s: s.rolling(5, min_periods=3).mean()); gg["m10"] = gb.transform(lambda s: s.rolling(10, min_periods=5).mean()); gg["m20"] = gb.transform(lambda s: s.rolling(20, min_periods=8).mean())
    A = asof_merge(df, gg, "pid", "dn", "dn", ["m5", "m10", "m20", "team"])
    return A, gg


def game_table(conn):
    rows = conn.execute("""select game_date, event_id, home_team, away_team, market, avg(point::float) from nba_market.game_lines_snapshots
        where snapshot_label='morning' and game_date>=date '2025-09-01' and ((market='totals' and outcome='Over') or (market='spreads' and outcome=home_team)) group by 1,2,3,4,5""").fetchall()
    G = collections.defaultdict(dict)
    for d, ev, h, a, mk, pt in rows:
        hc = NAME2CODE.get(str(h).lower()); ac = NAME2CODE.get(str(a).lower())
        if hc is None or ac is None: continue
        G[(d.toordinal(), hc, ac)]["tot" if mk == "totals" else "spr"] = pt
    T = {}
    for (dn, hc, ac), v in G.items():
        if "tot" in v and "spr" in v:
            T[(dn, hc)] = (v["tot"], v["spr"], 1); T[(dn, ac)] = (v["tot"], -v["spr"], 0)       # spread from the team's view (negative = favourite)
    return T


def game_feats(df, A, gg):
    """total, |spread|, team-view spread for the player's game of the day; team = team of the player's last game before the date (asof)"""
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); T = game_table(conn)
    n = len(df); tot = np.full(n, np.nan); spr = np.full(n, np.nan); opp = np.empty(n, object); home = np.full(n, np.nan)
    # team-day -> opp, home from every player row (schedule fact, includes DNP-independent coverage)
    td = {}
    for tcode, ocode, hm, dn in zip(gg.team.values, gg.opp.values, gg.home.values, gg.dn.values): td[(dn, tcode)] = (ocode, hm)
    teams = A["team"].values; dn_ = df.dn.values
    for i in range(n):
        t = teams[i]
        if not isinstance(t, str): continue
        gm = T.get((dn_[i], t))
        if gm is not None: tot[i], spr[i] = gm[0], gm[1]
        o = td.get((dn_[i], t))
        if o is not None: opp[i], home[i] = o
    return tot, spr, opp, home


def injury_feats(conn, df, A, gg, nm2pid):
    """teammate-out minutes: sum of as-of m10 of teammates listed Out in the latest injury snapshot taken before 21:30 UTC of the game day; own Questionable/Doubtful flag."""
    rows = conn.execute("select game_date, snapshot_ts, team, player_name, status from nba_daily.injury_report_snapshots where game_date>=date '2025-10-01'").fetchall()
    I = pd.DataFrame(rows, columns=["d", "ts", "team", "name", "status"])
    I["dn"] = [x.toordinal() for x in I.d]; I["ts"] = pd.to_datetime(I.ts, utc=True)
    cut = pd.to_datetime(I.d.astype(str) + " 21:30:00", utc=True); I = I[I.ts <= cut].copy()
    I["tc"] = [NAME2CODE.get(str(t).lower()) for t in I.team.values]; I = I[I.tc.notna()]
    mx = I.groupby(["dn", "tc"]).ts.transform("max"); I = I[I.ts == mx]
    def flip(nm):
        s = str(nm)
        if "," in s: a, b = s.split(",", 1); s = b.strip() + " " + a.strip()
        return R5.norm(s)
    I["pid"] = [nm2pid.get(flip(x)) for x in I.name.values]
    tee(f"R10INJ|snapshot rows used={len(I)}|mapped to pid={I.pid.notna().mean():.3f}|statuses=" + ",".join(f"{k}:{v}" for k, v in I.status.value_counts().items()))
    out = I[(I.status == "Out") & I.pid.notna()].drop_duplicates(["dn", "tc", "pid"])
    mo = asof_merge(out.rename(columns={"dn": "dnx"}).assign(dn=lambda x: x.dnx), gg[["pid", "dn", "m10"]], "pid", "dn", "dn", ["m10"])
    out = out.assign(m10=mo.m10.values)
    sm = out[out.m10.fillna(0) >= 15].groupby(["dn", "tc"]).m10.sum()                    # starters/rotation (>=15 mpg) out
    cnt = out[out.m10.fillna(0) >= 15].groupby(["dn", "tc"]).size()
    q = I[I.status.isin(["Questionable", "Doubtful"]) & I.pid.notna()]; qset = set(zip(q.dn.values, q.pid.values))
    n = len(df); tmo = np.zeros(n); tmn = np.zeros(n); ownq = np.zeros(n); has = np.zeros(n, bool)
    avail = set(zip(I.dn.values, I.tc.values))
    teams = A["team"].values; dn_ = df.dn.values; pid_ = df.pid.values; smd = sm.to_dict(); cnd = cnt.to_dict()
    for i in range(n):
        t = teams[i]
        if not isinstance(t, str) or (dn_[i], t) not in avail: continue
        has[i] = True; tmo[i] = smd.get((dn_[i], t), 0.0); tmn[i] = cnd.get((dn_[i], t), 0)
        if (dn_[i], pid_[i]) in qset: ownq[i] = 1.0
        # own-player m10 already in the minute features; teammate-out excludes the player himself (he is a leg so he is not listed Out)
    return np.where(has, tmo, np.nan), np.where(has, tmn, np.nan), np.where(has, ownq, np.nan)


PROP_STAT = {"points": lambda r: r.pts, "rebounds": lambda r: r.reb, "assists": lambda r: r.ast, "threes_made": lambda r: r.fg3m, "steals": lambda r: r.stl, "blocks": lambda r: r.blk,
             "stocks": lambda r: r.stl + r.blk, "pra": lambda r: r.pts + r.reb + r.ast, "pts_reb": lambda r: r.pts + r.reb, "pts_ast": lambda r: r.pts + r.ast, "reb_ast": lambda r: r.reb + r.ast,
             "turnovers": lambda r: r.tov}


def opp_feats(df, gg, opp_arr, K0=200.0):
    """opponent-specific matchup index per prop: as-of EB mean (within the season, strictly earlier days) of z = (stat - player's trailing-15 mean)/max(sd,.5) produced against that opponent"""
    gb = gg.groupby("pid", sort=False); base = {}
    long = []
    sea = np.array([0 if d < D(2024, 7, 1) else (1 if d < D(2025, 7, 1) else (2 if d < D(2026, 7, 1) else 3)) for d in gg.d.values])
    for p, f in PROP_STAT.items():
        s = f(gg).astype(float); gs = s.groupby(gg.pid.values)
        mu = gs.transform(lambda x: x.rolling(15, min_periods=8).mean().shift(1)); sd = gs.transform(lambda x: x.rolling(15, min_periods=8).std().shift(1))
        z = ((s - mu) / np.maximum(sd, .5)).values; ok = np.isfinite(z) & (gg["min"].values >= 12)
        long.append(pd.DataFrame({"opp": gg.opp.values[ok], "prop": p, "sea": sea[ok], "dn": gg.dn.values[ok], "z": np.clip(z[ok], -4, 4)}))
    L = pd.concat(long, ignore_index=True); L["key"] = L.opp + "|" + L.prop + "|" + L.sea.astype(str)
    dly = L.groupby(["key", "dn"]).z.agg(["sum", "count"]).reset_index().sort_values(["key", "dn"])
    dly["cs"] = dly.groupby("key")["sum"].cumsum(); dly["cn"] = dly.groupby("key")["count"].cumsum()
    seal = np.array([0 if d < D(2024, 7, 1) else (1 if d < D(2025, 7, 1) else (2 if d < D(2026, 7, 1) else 3)) for d in df.d.values])
    lk = pd.DataFrame({"key": [(o if isinstance(o, str) else "NA") + "|" + p + "|" + str(s) for o, p, s in zip(opp_arr, df.prop.values, seal)], "dn": df.dn.values})
    R_ = dly.rename(columns={"key": "by"}); Lk = lk.rename(columns={"key": "by"})
    Lk["i"] = np.arange(len(Lk)); Ls = Lk.sort_values("dn", kind="stable"); Rs = R_[["by", "dn", "cs", "cn"]].sort_values("dn", kind="stable")
    m = pd.merge_asof(Ls, Rs, on="dn", by="by", allow_exact_matches=False, direction="backward").sort_values("i")
    cs = m.cs.values; cn = m.cn.values
    idx = np.where(np.isfinite(cn), cs / (cn + K0), np.nan)
    idx = np.where(np.isfinite(idx), idx, np.nan)
    return idx


def xapp_feats(conn, df, app_name, mult):
    rows = conn.execute("""select game_date, app, replace(player_id,'nba_',''), prop, side, line::float, mult::float from nba_research.x_rank_r8_legs
        where game_date>=date '2025-07-01' and line_type='regular' and line is not null and mult is not null""").fetchall()
    X = collections.defaultdict(list)
    for d, ap, pid, prop, side, ln, mu in rows: X[(d, pid, prop, side)].append((ap, ln, mu))
    n = len(df); gap = np.full(n, np.nan); dmu = np.full(n, np.nan); nap = np.zeros(n)
    own = {"UD": "underdog", "PP": "prizepicks", "SL": "sleeper", "FL": "fliff"}[app_name]
    for i, (d, pid, prop, side, ln, mu) in enumerate(zip(df.d.values, df.pid.values, df.prop.values, df.side.values, df.line.values, mult)):
        o = [(l, m) for ap, l, m in X.get((d, pid, prop, side), ()) if ap != own]
        if not o: continue
        ol = float(np.mean([l for l, m in o])); om = float(np.mean([m for l, m in o]))
        gap[i] = (ol - ln) * (1.0 if side == "Over" else -1.0)       # >0: own line EASIER than the other apps' (Over: lower line; Under: higher line)
        dmu[i] = mu / om - 1.0; nap[i] = len(o)
    tee(f"R10XAPP|{app_name}|legs with >=1 other-app listing: {np.isfinite(gap).mean():.3f}|share with a different line: {np.nanmean(np.abs(gap[np.isfinite(gap)]) > 1e-9):.3f}")
    return gap, dmu, nap


def slopes_from_alt(conn):
    rows = conn.execute("""select game_date, player, market_key, line::float, p_over_mean::float from nba_market.market_consensus where snapshot_label='window' and market_key like '%\\_alternate'
        and game_date between date '2024-12-01' and date '2025-02-28' and p_over_mean between .05 and .95""").fetchall()
    d = pd.DataFrame(rows, columns=["d", "pl", "mk", "ln", "p"]); d["mk"] = d.mk.str.replace("_alternate", "", regex=False)
    out = {}
    for mk, g in d.groupby("mk"):
        sl = []
        for _, h in g.groupby(["d", "pl"]):
            if len(h) >= 3 and h.ln.nunique() >= 3:
                x = h.ln.values; y = np.log(h.p.values / (1 - h.p.values)); xc = x - x.mean()
                if (xc ** 2).sum() > 0: sl.append(float((xc * (y - y.mean())).sum() / (xc ** 2).sum()))
        if len(sl) >= 30: out[mk] = float(np.median(sl))
    tee("R10SLOPE|logit P(over) per +1 line unit by market (2024-25 alt ladders): " + ", ".join(f"{k}={v:+.3f}" for k, v in sorted(out.items())))
    return out


def mkt_feats(conn, df, nm_of, label="window"):
    """vig-free consensus P(Over) at the leg line via ladder interpolation in logit; leg-side prob; also gap to nearest quoted line"""
    slopes = slopes_from_alt(conn); sl_def = float(np.median(list(slopes.values()))) if slopes else -0.5
    rows = conn.execute("""select game_date, player, market_key, line::float, p_over_mean::float, books from nba_market.market_consensus where snapshot_label=%s
        and game_date>=date '2025-09-01' and market_key not like '%%\\_alternate' and p_over_mean is not null""", (label,)).fetchall()
    C = pd.DataFrame(rows, columns=["d", "pl", "mk", "ln", "p", "bk"]); C["nm"] = [R5.norm(x) for x in C.pl.values]
    C = C[C.d.isin(set(df.d.unique())) & C.mk.isin(set(R5.PROP2MKT.values())) & C.nm.isin(set(nm_of.get(p) for p in df.pid.unique()))]
    tee(f"R10MKT|consensus rows ({label}, main markets, filtered to leg dates/players/markets)={len(C)}|days={C.d.nunique()}|mean books={C.bk.mean():.2f}")
    grp = {}
    for (d, nm, mk), h in C.groupby(["d", "nm", "mk"]):
        h = h.sort_values("ln"); grp[(d, nm, mk)] = (h.ln.values, np.clip(h.p.values, .02, .98), float(h.bk.max()))
    n = len(df); pm = np.full(n, np.nan); bk = np.full(n, np.nan); dist = np.full(n, np.nan)
    for i, (d, pid, prop, ln, side) in enumerate(zip(df.d.values, df.pid.values, df.prop.values, df.line.values, df.side.values)):
        mk = R5.PROP2MKT.get(prop)
        if mk is None: continue
        g = grp.get((d, nm_of.get(pid), mk))
        if g is None: continue
        L, P, b = g; lp = np.log(P / (1 - P)); sl = slopes.get(mk, sl_def)
        j = np.searchsorted(L, ln)
        if len(L) >= 2 and 0 < j < len(L) and L[j] != L[j - 1]: z = lp[j - 1] + (lp[j] - lp[j - 1]) * (ln - L[j - 1]) / (L[j] - L[j - 1])
        else:
            k = int(np.argmin(np.abs(L - ln))); z = lp[k] + sl * (ln - L[k])
        po = 1 / (1 + math.exp(-z)); pm[i] = po if side == "Over" else 1 - po; bk[i] = b; dist[i] = float(np.min(np.abs(L - ln)))
    tee(f"R10MKT|leg coverage {np.isfinite(pm).mean():.3f}|25/26 {np.isfinite(pm[df.d.values < D(2026, 7, 1)]).mean():.3f}|26/27 {np.isfinite(pm[df.d.values >= D(2026, 7, 1)]).mean():.3f}|mean |line - nearest quoted| {np.nanmean(dist):.2f}")
    return pm, bk, dist


def build_features(conn, b, app):
    """returns dict of leg arrays aligned to b.df"""
    df = b.df.reset_index(drop=True); F = {}
    names = {pid: nm for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
    nm_of = {pid: R5.norm(nm) for pid, nm in names.items()}; nm2pid = {}
    for pid, nm in nm_of.items(): nm2pid.setdefault(nm, pid)
    g = load_gl(conn); tee(f"R10GL|game-log rows={len(g)}|players={g.pid.nunique()}")
    A, gg = minutes_feats(df, g); F["m5"], F["m10"], F["m20"] = A.m5.values, A.m10.values, A.m20.values
    F["mratio"] = np.where(np.isfinite(F["m5"]) & np.isfinite(F["m20"]) & (F["m20"] > 5), F["m5"] / F["m20"], np.nan)
    for step, fn in (("mkt", lambda: mkt_feats(conn, df, nm_of)), ("game", lambda: game_feats(df, A, gg)), ("inj", lambda: injury_feats(conn, df, A, gg, nm2pid)), ("xapp", lambda: xapp_feats(conn, df, app[:2], np.asarray(b.mult, float)))):
        try:
            r = fn()
            if step == "mkt": F["pm"], F["bk"], F["pmdist"] = r
            elif step == "game": F["tot"], F["spr"], opp, F["home"] = r; F["_opp"] = opp
            elif step == "inj": F["tmo"], F["tmn"], F["ownq"] = r
            else: F["xgap"], F["xdmu"], F["xnap"] = r
        except Exception as e:
            tee(f"R10ERR|feature block {step} failed: {type(e).__name__} {e}")
    if "_opp" in F:
        try: F["oppidx"] = opp_feats(df, gg, F["_opp"])
        except Exception as e: tee(f"R10ERR|opp block failed: {type(e).__name__} {e}")
    for k, v in F.items():
        if k != "_opp": tee(f"R10COV|{app}|{k}|finite share={np.isfinite(np.asarray(v, float)).mean():.3f}")
    return F


# ====================================================================================== as-of stacker
FAMG = ["big3", "small", "combo", "exotic", "period", "other"]


def fam_codes(df):
    fam = np.array([R7.fam_of(p) for p in df.prop.values]); out = np.full(len(df), 5)
    for j, f in enumerate(FAMG[:-1]):
        out[fam == f] = j
    return out


def zs(x, lo=-3, hi=3): return np.clip(x, lo, hi)


def designs(b, F):
    """design blocks (without intercept / lh) per information source; side-signed where the pre-registered direction is Over+/Under-"""
    df = b.df; n = len(df); sg = np.where(df.side.values == "Over", 1.0, -1.0); fc = fam_codes(df); hd = b.hd; lh = logit(hd)
    def fam_inter(x, groups=(0, 1, 2, 3)):
        return [np.where(fc == g, x, 0.0) for g in groups] + [np.where(~np.isin(fc, groups), x, 0.0)]
    S = {}
    pm = F.get("pm")
    if pm is not None:
        hp = np.isfinite(pm); dm = np.where(hp, logit(np.where(hp, pm, .5)) - lh, 0.0)
        S["mkt"] = [zs(dm), zs(dm) * (sg < 0), hp.astype(float) - hp.mean()]
    if "tot" in F:
        tz = np.where(np.isfinite(F["tot"]), (F["tot"] - 228.0) / 12.0, 0.0); bz = np.where(np.isfinite(F["spr"]), (np.abs(F["spr"]) - 7.0) / 5.0, 0.0)
        S["game"] = [x * sg for x in fam_inter(zs(tz))] + [x * sg for x in fam_inter(zs(bz))]
    if "tmo" in F:
        tm = np.where(np.isfinite(F["tmo"]), F["tmo"] / 30.0, 0.0); mr = np.where(np.isfinite(F["mratio"]), F["mratio"] - 1.0, 0.0) * 5.0; oq = np.where(np.isfinite(F["ownq"]), F["ownq"], 0.0)
        S["min"] = [x * sg for x in fam_inter(zs(tm))] + [zs(mr) * sg, oq, oq * sg]
    if "oppidx" in F:
        oi = np.where(np.isfinite(F["oppidx"]), F["oppidx"] * 10.0, 0.0)
        S["opp"] = [x * sg for x in fam_inter(zs(oi))]
    if "xgap" in F:
        hx = np.isfinite(F["xgap"]); gp = np.where(hx, F["xgap"], 0.0); sc = np.maximum(np.nanmedian(np.abs(gp[hx & (gp != 0)])) if (hx & (gp != 0)).any() else 1.0, 1e-3)
        dmu = np.where(hx, F["xdmu"], 0.0)
        S["xapp"] = [zs(gp / sc), zs(dmu * 3.0), hx.astype(float) - hx.mean()]
    S["all"] = [c for k in ("mkt", "game", "min", "opp", "xapp") if k in S for c in S[k]]
    return S, lh


def ridge_irls(X, y, lam, it=25):
    w = np.zeros(X.shape[1])
    for _ in range(it):
        z = np.clip(X @ w, -30, 30); p = 1 / (1 + np.exp(-z)); g = X.T @ (y - p) - lam * w
        H = (X * (p * (1 - p))[:, None]).T @ X + np.diag(lam) + 1e-8 * np.eye(len(w)); st = np.linalg.solve(H, g); w += st
        if np.abs(st).max() < 1e-5: break
    return w


def asof_stack(b, S, lh, won, rkK, lam=40.0, trk=12):
    """as-of monthly ridge logistic: won ~ b0 + b1*lh + sum(c_j * x_j); legs strictly before the month with K-rank<=trk.  returns dict name->p (and 'p0' lh-only), plus last fitted coefficients"""
    df = b.df; dn = df.dn.values; d = df.d.values; mo = np.array([x.year * 12 + x.month for x in d]); keep = b.keep & (rkK <= trk)
    out = {k: np.clip(b.hd, .02, .98).copy() for k in ["p0"] + list(S)}; coefs = {}
    XS = {nm: np.column_stack([np.ones(len(dn)), lh] + (S[nm] if nm != "p0" else [])) for nm in ["p0"] + list(S)}
    for m in sorted(set(mo)):
        ms = D((m - 1) // 12, (m - 1) % 12 + 1, 1).toordinal(); tr = (dn < ms) & keep; li = np.where(mo == m)[0]
        if tr.sum() < 4000: continue
        for nm in ["p0"] + list(S):
            X = XS[nm]; lamv = np.r_[0.0, 0.0, np.full(X.shape[1] - 2, lam)]
            w = ridge_irls(X[tr], won[tr], lamv); out[nm][li] = np.clip(sigm(X[li] @ w), .02, .98); coefs[(nm, m)] = w
    return out, coefs


def ll(y, p): p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def logistic_se(X, y, lam):
    w = ridge_irls(X, y, lam); p = sigm(X @ w); H = (X * (p * (1 - p))[:, None]).T @ X + np.diag(lam) + 1e-8 * np.eye(X.shape[1]); return w, np.sqrt(np.diag(np.linalg.inv(H)))


# ====================================================================================== bundles
def build10(app):
    if app == "UD":
        conn, df, b, won, K, plx = R9.build_base(set())
    else:
        conn, df = R6.prep_df("prizepicks", "ps"); df = df.reset_index(drop=True)
        b = R6.Bundle(df, True, None); b.XK = {}; b.MASK = {}; K = b.hd * b.mm; b.RANKK["K"] = K; won = b.E.won.astype(float)
        for s in (1, 2): b.RANKK[f"Krand{s}"] = np.random.RandomState(900 + s).rand(len(K))
    c = Ctx10(b); rkK = c.pst("K")[0]["rk"]
    return conn, df, b, c, rkK, won


class Ctx10(R9.Ctx9):
    def resolve9(self, fill, r, Pq, rk_sel, qb, pr):
        if fill.startswith("rav3x_"):
            b = self.b; R9.X3[0] = None; shr = R7.resolve7(b, "rav_hand_shr", r, Pq, rk_sel, qb, None, pr); R9.X3[0] = b.XK["sx_" + fill[6:]]; return shr
        if fill.startswith("sx_"):
            b = self.b; R9.X3[0] = None; return b.XK[fill] + 1e-9 * b.RANKK[r]
        return super().resolve9(fill, r, Pq, rk_sel, qb, pr)


def prepare10(app, need_run=True):
    conn, df, b, c, rkK, won = build10(app)
    F = build_features(conn, b, app); S, lh = designs(b, F)
    P, coefs = asof_stack(b, S, lh, won, rkK); mm = b.mm; hd = b.hd
    b.F = F; b.P = P; b.coefs = coefs
    for nm, p in P.items():
        b.XK["sx_" + nm] = p * mm; b.RANKK["Ks_" + nm] = p * mm
    # placebos: the increment logit(p_X)-logit(p0) permuted within day x prop
    grp = pd.DataFrame({"d": b.df.d.values, "p": b.df.prop.values}).groupby(["d", "p"]).indices
    for nm in S:
        inc = logit(P[nm]) - logit(P["p0"]); sh = inc.copy(); rng = np.random.RandomState(1000 + len(nm))
        for ix in grp.values():
            if len(ix) > 1: sh[ix] = inc[rng.permutation(ix)]
        b.RANKK["Ksp_" + nm] = sigm(logit(P["p0"]) + sh) * mm
    # masks
    pm = F.get("pm")
    if pm is not None:
        hp = np.isfinite(pm); b.MASK["mveto3"] = ~(hp & (pm < hd - .03)); b.MASK["mveto6"] = ~(hp & (pm < hd - .06)); b.MASK["mreq"] = hp & (pm >= hd - .03)
        for thr, nmk in ((.03, "3"), (.06, "6")):                 # size-matched random vetoes (placebo): same share of consensus-covered legs vetoed per season, at random
            for sd_ in (1, 2, 3):
                rng = np.random.RandomState(70 + sd_); veto = np.zeros(len(hd), bool); real = hp & (pm < hd - thr); sea_ = b.df.d.values >= D(2026, 7, 1)
                for sm in (False, True):
                    cov = hp & (sea_ == sm); sh = real[cov].mean() if cov.any() else 0.0; veto |= cov & (rng.rand(len(hd)) < sh)
                b.MASK[f"mvrand{nmk}_s{sd_}"] = ~veto
    conf = conf_mask(b, P["all"] if "all" in P else P["p0"], won, rkK); b.MASK["conf50"] = conf[0]; b.MASK["conf48"] = conf[1]
    return conn, df, b, c, rkK, won, S


def wilson_lb(k, n, z=1.2816):
    n = np.maximum(n, 1); p = k / n; den = 1 + z * z / n
    return (p + z * z / (2 * n) - z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / den


def conf_mask(b, p, won, rkK, trk=12):
    """confidence-based qualification (conformal-flavoured, Mondrian by family x side): as-of per month, leg's bin = decile of p within (family,side) fitted on earlier legs; LB = Wilson 80% lower bound of the bin's empirical hit rate.
    mask50: LB>=.50 ; mask48: LB>=.48 (bins with n<40 fail)."""
    df = b.df; dn = df.dn.values; d = df.d.values; mo = np.array([x.year * 12 + x.month for x in d]); fc = fam_codes(df); sd = (df.side.values == "Over").astype(int)
    cell = fc * 2 + sd; keep = b.keep & (rkK <= trk); LB = np.full(len(df), np.nan)
    for m in sorted(set(mo)):
        ms = D((m - 1) // 12, (m - 1) % 12 + 1, 1).toordinal(); tr = (dn < ms) & keep; li = np.where(mo == m)[0]
        if tr.sum() < 4000: continue
        for c in np.unique(cell[li]):
            t = tr & (cell == c)
            if t.sum() < 300: continue
            ed = np.quantile(p[t], np.linspace(0, 1, 11)[1:-1]); bt = np.searchsorted(ed, p[t]); k = np.bincount(bt, weights=won[t], minlength=10); n = np.bincount(bt, minlength=10).astype(float)
            lb = np.where(n >= 40, wilson_lb(k, n), 0.0); lc = li[cell[li] == c]; LB[lc] = lb[np.searchsorted(ed, p[lc])]
    f = np.isfinite(LB)
    return (~f) | (LB >= .50), (~f) | (LB >= .48)


# ====================================================================================== leg-level diagnostics
def mode_feat():
    conn, df, b, c, rkK, won = build10(APP); F = build_features(conn, b, APP); S, lh = designs(b, F); P, coefs = asof_stack(b, S, lh, won, rkK)
    E = b.E; hd = b.hd; sea = b.df.d.values >= D(2026, 7, 1); top = (rkK <= 5) & b.keep & (b.df.dn.values >= R5.EVD0); mm = b.mm
    tee(f"R10FEAT|{APP}|K-top5 eval legs: 25/26 {int((top & ~sea).sum())} 26/27 {int((top & sea).sum())}|hit 25/26 {won[top & ~sea].mean():.4f} 26/27 {won[top & sea].mean():.4f}|mean hd {hd[top & ~sea].mean():.4f} / {hd[top & sea].mean():.4f}")
    days = np.unique(b.df.dn.values[top]); di = np.searchsorted(days, b.df.dn.values)
    def boot_mean(v, m, nb=2000):
        s = np.bincount(di[m], weights=v[m], minlength=len(days)); n = np.bincount(di[m], minlength=len(days)).astype(float); ib = R7.boot_idx(len(days), nb); r = s[ib].sum(1) / np.maximum(n[ib].sum(1), 1e-9)
        return r.mean(), np.percentile(r, 5), np.percentile(r, 95)
    if "pm" in F:
        pmv = F["pm"]
        for lbl, mk in (("25/26", ~sea), ("26/27", sea)):
            m = top & mk & np.isfinite(pmv)
            if m.sum() > 200:
                tee(f"R10MKTCAL|{APP}|{lbl}|K-top5 eval legs with consensus n={int(m.sum())}|mean won={won[m].mean():.4f} mean hd={hd[m].mean():.4f} mean pm={pmv[m].mean():.4f}|AUC hd={R5.legauc(won[m], hd[m]):.4f} AUC pm={R5.legauc(won[m], pmv[m]):.4f} AUC avg={R5.legauc(won[m], .5 * (pmv[m] + hd[m])):.4f}|corr(pm,hd)={np.corrcoef(pmv[m], hd[m])[0, 1]:.3f}|books>=2 share={np.mean(F['bk'][m] >= 2):.2f}")
                m2 = m & (F["bk"] >= 2)
                if m2.sum() > 200: tee(f"R10MKTCAL|{APP}|{lbl}|books>=2 only n={int(m2.sum())}|mean won={won[m2].mean():.4f} mean hd={hd[m2].mean():.4f} mean pm={pmv[m2].mean():.4f}|AUC hd={R5.legauc(won[m2], hd[m2]):.4f} AUC pm={R5.legauc(won[m2], pmv[m2]):.4f}")
        # all legs (not only K-top5): is the market informative where hd is not selected on?
        al = np.isfinite(pmv) & (b.df.dn.values >= R5.EVD0) & b.keep
        tee(f"R10MKTCAL|{APP}|ALL eval legs n={int(al.sum())}|AUC hd={R5.legauc(won[al], hd[al]):.4f} AUC pm={R5.legauc(won[al], pmv[al]):.4f}")
    base_ll = ll(won, P["p0"])
    for nm in ["p0"] + list(S):
        parts = []
        for lbl, mk in (("25/26", ~sea), ("26/27", sea)):
            m = top & mk; parts.append(f"{lbl}: AUC={R5.legauc(won[m], P[nm][m]):.4f}")
        dl = base_ll - ll(won, P[nm]); a, lo, hi = boot_mean(dl, top)
        parts.append(f"logloss gain vs lh-only (x1e4, + = better) both seasons {1e4 * a:+.1f} [{1e4 * lo:+.1f},{1e4 * hi:+.1f}]")
        for lbl, mk in (("25/26", ~sea), ("26/27", sea)):
            a2, lo2, hi2 = boot_mean(dl, top & mk); parts.append(f"{lbl} {1e4 * a2:+.1f} [{1e4 * lo2:+.1f},{1e4 * hi2:+.1f}]")
        tee(f"R10LEG|{APP}|{nm}|" + " | ".join(parts))
    # residual correlation / independence
    incs = {nm: logit(P[nm]) - logit(P["p0"]) for nm in S if nm != "all"}; res = won - P["p0"]
    names = list(incs); M = np.array([incs[k][top] for k in names]); cm = np.corrcoef(M) if len(names) > 1 else np.ones((1, 1))
    tee(f"R10INDEP|{APP}|corr of increments (logit p_X - logit p_0) on K-top5 eval legs|" + " ; ".join(f"{names[i]}-{names[j]}={cm[i, j]:+.2f}" for i in range(len(names)) for j in range(i + 1, len(names))))
    tee(f"R10INDEP|{APP}|corr(increment, won - p0)|" + " ; ".join(f"{k}={np.corrcoef(incs[k][top], res[top])[0, 1]:+.4f}" for k in names))
    # sign checks (pre-registered directions): standardized single features, logit(won) ~ lh + x within K-top-5 eval legs, per season
    chk = [("mkt: logit(pm)-lh (dir +)", np.where(np.isfinite(F.get("pm", np.full(len(hd), np.nan))), logit(np.nan_to_num(F.get("pm", np.full(len(hd), .5)), nan=.5)) - logit(hd), np.nan)),
           ("game: side-signed total z (dir + for Over: more total -> Over)", (np.where(np.isfinite(F.get("tot", np.nan)), (F.get("tot", np.nan) - 228) / 12, np.nan)) * np.where(b.df.side.values == "Over", 1, -1)),
           ("game: side-signed |spread| z (dir - for Over: blowout -> fewer minutes)", (np.where(np.isfinite(F.get("spr", np.nan)), (np.abs(F.get("spr", np.nan)) - 7) / 5, np.nan)) * np.where(b.df.side.values == "Over", 1, -1)),
           ("min: side-signed teammate-out minutes (dir + )", np.where(np.isfinite(F.get("tmo", np.nan)), F.get("tmo", np.nan) / 30, np.nan) * np.where(b.df.side.values == "Over", 1, -1)),
           ("min: side-signed m5/m20 (dir + )", (F.get("mratio", np.nan) - 1) * 5 * np.where(b.df.side.values == "Over", 1, -1)),
           ("opp: side-signed opponent-allowed index (dir + )", np.where(np.isfinite(F.get("oppidx", np.nan)), F.get("oppidx", np.nan) * 10, np.nan) * np.where(b.df.side.values == "Over", 1, -1)),
           ("xapp: line easier than other apps (gap, dir + )", F.get("xgap", np.full(len(hd), np.nan))), ("xapp: payout ratio vs others (dir -  : higher payout = market thinks less likely)", F.get("xdmu", np.full(len(hd), np.nan)))]
    for nm, x in chk:
        x = np.asarray(x, float)
        for lbl, mk in (("25/26", ~sea), ("26/27", sea), ("both", np.ones(len(sea), bool))):
            m = top & mk & np.isfinite(x)
            if m.sum() < 500: continue
            xs = x[m] / max(np.std(x[m]), 1e-9); X = np.column_stack([np.ones(m.sum()), logit(hd[m]), xs]); w, se = logistic_se(X, won[m], np.zeros(3))
            tee(f"R10SIGN|{APP}|{nm}|{lbl}|n={int(m.sum())}|beta per sd={w[2]:+.4f} (se {se[2]:.4f}, t={w[2] / se[2]:+.1f})|beta on logit(hd)={w[1]:+.3f}")
    # cross-app by bins (leg ROI view): xgap > 0, = 0, < 0
    if "xgap" in F:
        x = F["xgap"]; pay = won * b.mult
        for nm, mk in (("no other listing", ~np.isfinite(x)), ("same line", np.isfinite(x) & (np.abs(x) < 1e-9)), ("own line easier", np.isfinite(x) & (x > 1e-9)), ("own line harder", np.isfinite(x) & (x < -1e-9))):
            for lbl, sm in (("25/26", ~sea), ("26/27", sea)):
                m = top & mk & sm
                if m.sum() >= 50: tee(f"R10XBIN|{APP}|{nm}|{lbl}|n={int(m.sum())}|hit={won[m].mean():.4f} mean hd={hd[m].mean():.4f} resid={won[m].mean() - hd[m].mean():+.4f}|leg ROI={100 * (pay[m].mean() - 1):+.1f}")
    # CLV check (25/26): does the stack move toward the closing consensus?  closing prob from the 'close' snapshot at the same line
    try:
        nm_of = {pid: R5.norm(nm) for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
        pc, _, _ = mkt_feats(conn, b.df.reset_index(drop=True), nm_of, "close")
        pw = F["pm"]; m = top & np.isfinite(pc) & np.isfinite(pw) & ~sea
        mv = logit(pc[m]) - logit(pw[m]); dis = logit(hd[m]) - logit(pw[m])
        tee(f"R10CLV|{APP}|25/26 K-top5 legs with window and close consensus n={int(m.sum())}|corr(close-window move, hd-window)={np.corrcoef(mv, dis)[0, 1]:+.4f}|mean |move|={np.mean(np.abs(mv)):.4f}|hit vs close prob: mean(won)={won[m].mean():.4f} mean pc={pc[m].mean():.4f} mean pw={pw[m].mean():.4f} mean hd={hd[m].mean():.4f}")
        for nm_, pp in (("hd", hd), ("window consensus", pw), ("close consensus", pc)):
            tee(f"R10CLV|{APP}|AUC {nm_} on those legs: {R5.legauc(won[m], pp[m]):.4f}")
    except Exception as e: tee(f"R10ERR|clv {type(e).__name__} {e}")


# ====================================================================================== slip-level candidates
def S_(label, q, r, fill, rule="BLD", m="ov0", role="cand"): return dict(label=label, q=q, r=r, fill=fill, rule=rule, m=m, role=role)


def specs_for(grp, have):
    out = [S_("K|K|base|BLD", "K", "K", "base", role="refB"), S_("K|K|rav|BLD", "K", "K", "rav_hand_shr", role="refR")]
    srcs = {"g1": ["mkt"], "g2": ["game", "min", "opp"], "g3": ["xapp"], "g4": ["all"]}[grp]
    for X in srcs:
        if X not in have: continue
        out += [S_(f"qK|rKs_{X}|base|BLD", "K", "Ks_" + X, "base"), S_(f"qK|rKs_{X}|rav|BLD", "K", "Ks_" + X, "rav_hand_shr"),
                S_(f"K|K|rav3x_{X}|BLD", "K", "K", "rav3x_" + X), S_(f"K|K|sx_{X}|BLD", "K", "K", "sx_" + X),
                S_(f"qK|rKsp_{X}|rav|BLD", "K", "Ksp_" + X, "rav_hand_shr", role="placebo"), S_(f"qK|rKsp_{X}|base|BLD", "K", "Ksp_" + X, "base", role="placebo")]
    if grp == "g1":
        for mk in ("mveto3", "mveto6", "mreq"):
            out += [S_(f"K|K|base|BLD|{mk}", "K", "K", "base", m=mk), S_(f"K|K|rav|BLD|{mk}", "K", "K", "rav_hand_shr", m=mk)]
        for nmk in ("3", "6"):
            for sd_ in (1, 2, 3): out.append(S_(f"K|K|rav|BLD|mvrand{nmk}_s{sd_}", "K", "K", "rav_hand_shr", m=f"mvrand{nmk}_s{sd_}", role="placebo"))
    if grp == "g4":
        for mk in ("conf50", "conf48"):
            out += [S_(f"K|K|base|BLD|{mk}", "K", "K", "base", m=mk), S_(f"K|K|rav|BLD|{mk}", "K", "K", "rav_hand_shr", m=mk),
                    S_(f"qK|rKs_all|rav|BLD|{mk}", "K", "Ks_all", "rav_hand_shr", m=mk)]
        out += [S_("qK|rKs_p0|base|BLD", "K", "Ks_p0", "base", role="comp"), S_("qK|rKs_p0|rav|BLD", "K", "Ks_p0", "rav_hand_shr", role="comp")]
    seen = set(); res = []
    for s in out:
        if s["label"] not in seen: seen.add(s["label"]); res.append(s)
    return res


def mode_run():
    conn, df, b, c, rkK, won, S = prepare10(APP)
    have = set(S) | {"p0"}; sets = os.environ.get("SETS", "UD2,UD4" if APP == "UD" else "PP5,PP4").split(","); TS, RKS, _, _ = R7.grid_env(); E = c.E; days = E.days[E.days >= R5.EVD0]; ncell = len(TS) * len(RKS)
    specs = specs_for(GRP, have); only = os.environ.get("ONLY")
    if only: specs = [s for s in specs if s["role"] == "refB" or re.search(only, s["label"])]
    for st in sets:
        size, flex, ns = R6.ST[st]
        for sp in specs:
            cells = []
            for T in TS:
                for RK in RKS:
                    XV, X0, C, sl = c.run9(sp["q"], sp["r"], sp["fill"], sp["rule"], T, RK, size, ns, flex, "rl", sp["m"]); cells.append((XV, X0, C))
            tag = f"R10P|{APP}|{st}|{sp['label']}"
            XVp, Cp = R6.plateau_line(tag, E, cells); store10(tag, days, XVp, Cp); tee(f"R10HO|{tag}|{R8.slice_line(days, XVp, Cp, ncell)}")
            if sp["role"] == "refB" and APP == "PP":
                c7 = R7.Ctx7(b); cl = []
                for T in TS:
                    for RK in RKS: XV, X0, C, sl = c7.run("hd", "base", "BLD", T, RK, size, ns, flex, False, "rl"); cl.append((XV, X0, C))
                x2, c2 = R6.plateau_line(tag + "|c7check", E, cl); tee(f"R10SANITY|{APP} {st}|run9 K ref ROI={100 * XVp.sum() / max(Cp.sum(), 1e-9):+.2f} vs c7(hd) ROI={100 * x2.sum() / max(c2.sum(), 1e-9):+.2f}")


# ====================================================================================== agg
def mode_agg():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); sets = os.environ.get("SETS", "UD2,UD4" if APP == "UD" else "PP5,PP4").split(","); ncell = 9
    rows = {}
    for st in sets:
        A = {}
        for k, d, xv, cc in conn.execute("select key, days, xv, c from nba_research.x_rank_r10_pool where key like %s", (f"R10P|{APP}|{st}|%",)).fetchall():
            A[k.split("|", 3)[3]] = (np.array(json.loads(d)), np.array(json.loads(xv)), np.array(json.loads(cc)))
        if "K|K|base|BLD" not in A: tee(f"R10AGG|{APP} {st}|no reference"); continue
        days, bx, bc = A["K|K|base|BLD"]; rB = (bx, bc); rR = (A["K|K|rav|BLD"][1], A["K|K|rav|BLD"][2]) if "K|K|rav|BLD" in A else None
        pl = {k: v for k, v in A.items() if "|rKsp_" in k or "mvrand" in k}; cand = {k: (v[1], v[2]) for k, v in A.items() if k not in ("K|K|base|BLD", "K|K|rav|BLD") and "|rKsp_" not in k and "mvrand" not in k and "|rKs_p0|" not in k}
        names, Dobs, sd, pe, sb = R7.reality_check(cand, rB)
        tee(f"R10RC|{APP} {st}|whole candidate family k={len(names)} vs builder-base|best raw dROI={Dobs.max():+.1f}|selection bias E[max]={sb:+.1f}|deflated {Dobs.max() - sb:+.1f}")
        if rR is not None:
            n2, D2, sd2, pe2, sb2 = R7.reality_check({k: v for k, v in cand.items()}, rR); tee(f"R10RC|{APP} {st}|vs builder-rav|best raw dROI={D2.max():+.1f}|bias {sb2:+.1f}|deflated {D2.max() - sb2:+.1f}")
        hoB = R8.roi_m(bx, bc, days >= HO0); roiB = 100 * bx.sum() / max(bc.sum(), 1e-9)
        def line(k, tagn):
            _, xv, cc = A[k]; s = R8.pstats(days, xv, cc, ncell); roi = 100 * xv.sum() / max(cc.sum(), 1e-9); ho = R8.roi_m(xv, cc, days >= HO0)
            dB = R6.pdiff((xv, cc), rB) if k != "K|K|base|BLD" else (0, 0, 0, .5); dR = R6.pdiff((xv, cc), rR) if (rR is not None and k != "K|K|rav|BLD") else (0, 0, 0, .5)
            roiR = 100 * rR[0].sum() / max(rR[1].sum(), 1e-9) if rR is not None else float("nan"); hoR = R8.roi_m(*rR, days >= HO0) if rR is not None else float("nan")
            defl = (roi - roiB) - sb if tagn == "CAND" else float("nan")
            tee(f"R10{tagn}|{APP} {st}|{k}|ROI={roi:+.1f}|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}|holdout={ho:+.1f}|dROI vs builder-base={roi - roiB:+.1f} [{dB[1]:+.1f},{dB[2]:+.1f}] P>0={dB[3]:.2f}"
                f"|vs builder-rav={roi - roiR:+.1f} [{dR[1]:+.1f},{dR[2]:+.1f}] P>0={dR[3]:.2f}|RC p={pe.get(k, float('nan')):.3f}|deflated={defl:+.1f}|hold dROI base={ho - hoB:+.1f} rav={ho - hoR:+.1f}"
                f"|spd={cc.sum() / ncell / len(days):.2f}|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}")
            rows.setdefault(k, {})[st] = dict(d=roi - roiB, dr=roi - roiR, p5=dB[1], p5r=dR[1], pg=dB[3], defl=defl, hod=ho - hoB, r26=s["r26"], r27=s["r27"], roi=roi)
        for k in ("K|K|base|BLD", "K|K|rav|BLD"):
            if k in A: line(k, "REF")
        for k in [x for x in A if x.endswith("|p0") or "|rKs_p0|" in x]: line(k, "COMP")
        for k in [x for x in pl]: line(k, "PLACEBO")
        for i in np.argsort(-Dobs): line(names[i], "CAND")
    tee("R10VERDICT|rule: ADOPT iff BOTH sets of the app: paired dROI vs live builder (K,K,base,BLD) p5>0 & whole-family-deflated>+1 & holdout dROI>=0 & 25/26>0 & 26/27>0 AND vs builder-rav dROI>0; "
        "SHADOW iff both sets dROI>=+2 & P(>0)>=.80 & both seasons>0 & holdout dROI>=-3; else REJECT")
    for k, m in rows.items():
        if k in ("K|K|base|BLD", "K|K|rav|BLD") or "|rKsp_" in k or "mvrand" in k or "|rKs_p0|" in k or not all(st in m for st in sets): continue
        v = [m[st] for st in sets]
        ad = all(x["p5"] > 0 and x["defl"] > 1 and x["hod"] >= 0 and x["r26"] > 0 and x["r27"] > 0 and x["dr"] > 0 for x in v)
        sh = all(x["d"] >= 2 and x["pg"] >= .8 and x["r26"] > 0 and x["r27"] > 0 and x["hod"] >= -3 for x in v)
        tee(f"R10VERDICT|{APP}|{k}|" + ("ADOPT" if ad else ("SHADOW" if sh else "REJECT")) + "|" + " ".join(f"{st}:d={x['d']:+.1f},dvsrav={x['dr']:+.1f},p5={x['p5']:+.1f},defl={x['defl']:+.1f},hold={x['hod']:+.1f}" for st, x in zip(sets, v)))


# ====================================================================================== bands (task 4)
def mode_bands():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    conn.execute("create table if not exists nba_research.x_rank_r10_bands(tag text, ts timestamptz default now(), app text, fam text, prop text, side text, ltp text, lbucket text, band text, "
                 "n25 int, h25 real, roi25 real, n26 int, h26 real, roi26 real, roi_all real, ci_lo real, ci_hi real, keep_near boolean, keep_pos boolean)")
    conn.execute("delete from nba_research.x_rank_r10_bands where tag=%s", (TAG10,))
    for app, an in (("prizepicks", "PP"), ("underdog", "UD"), ("sleeper", "SL"), ("fliff", "FL"), ("betr", "BT")):
        try:
            df = R8.load_app_legs(conn, app)
        except Exception as e: tee(f"R10B|{an}|load failed {e}"); continue
        if len(df) == 0: tee(f"R10B|{an}|no legs in legs_graded_live (betr has no graded board)"); continue
        if os.environ.get("LEVEL") == "coarse": df["lbl"] = "all lines"
        tee(f"R10B|{an}|level={os.environ.get('LEVEL', 'fine (line bucket)')}")
        tee(f"R10B|{an}|legs={len(df)}|{D.fromordinal(int(df.dn.min()))}..{D.fromordinal(int(df.dn.max()))}|25/26={int((df.sea == 0).sum())} 26/27={int((df.sea == 1).sum())}|hit={df.won.mean():.4f}")
        keys = ["fam", "prop", "side", "ltp", "lbl"]; A = R8.agg_bands(df, keys + ["band"])
        for nm, mx in (("cum<=3", 3), ("cum<=5", 5)): A = pd.concat([A, R8.agg_bands(df[df.rk <= mx].assign(band=nm), keys + ["band"])], ignore_index=True)
        both = (A.n25 >= 30) & (A.n26 >= 30) if (df.sea == 0).any() else (A.n26 >= 30)
        # pooled ROI + day-block CI for the interesting bands (single ranks r01..r10 and cum bands)
        days = np.unique(df.dn.values); di = np.searchsorted(days, df.dn.values); ib = R7.boot_idx(len(days), 600); pay = df.pay.values
        sel = A[(A.keep_pos | A.keep_near)] if (df.sea == 0).any() else A[(A.n26 >= 30) & (A.roi26 > 0)]
        sel = sel[sel.band.str.startswith(("r", "cum"))]
        grp = pd.DataFrame({"di": di, "pay": pay, "g": [tuple(x) for x in df[keys + ["band"]].values]})
        gi = grp.groupby("g").indices
        rowsout = []
        for r in sel.itertuples():
            k = (r.fam, r.prop, r.side, r.ltp, r.lbl, r.band)
            if r.band.startswith("cum"):
                mx = int(r.band[-1]); m = (df.fam == r.fam) & (df.prop == r.prop) & (df.side == r.side) & (df.ltp == r.ltp) & (df.lbl == r.lbl) & (df.rk <= mx); ix = np.where(m.values)[0]
            else: ix = gi.get(k)
            if ix is None or len(ix) < 30: continue
            s = np.bincount(di[ix], weights=pay[ix], minlength=len(days)); n = np.bincount(di[ix], minlength=len(days)).astype(float)
            rr = 100 * (s[ib].sum(1) / np.maximum(n[ib].sum(1), 1e-9) - 1)
            rowsout.append((TAG10, an, r.fam, r.prop, r.side, r.ltp, r.lbl, r.band, int(r.n25), None if pd.isna(r.h25) else float(r.h25), None if pd.isna(r.roi25) else float(r.roi25), int(r.n26),
                            None if pd.isna(r.h26) else float(r.h26), None if pd.isna(r.roi26) else float(r.roi26), float(pay[ix].mean() - 1), float(np.percentile(rr, 5) / 100), float(np.percentile(rr, 95) / 100), bool(r.keep_near), bool(r.keep_pos)))
        with conn.cursor() as cur:
            cur.executemany("insert into nba_research.x_rank_r10_bands(tag,app,fam,prop,side,ltp,lbucket,band,n25,h25,roi25,n26,h26,roi26,roi_all,ci_lo,ci_hi,keep_near,keep_pos) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rowsout)
        S1 = A[A.band.str.startswith("r") & ~A.band.isin(["r11-20", "r21+"])]; cand = S1[(S1.n25 >= 30) & (S1.n26 >= 30)]
        tee(f"R10B|{an}|stored {len(rowsout)} keep bands|single-rank bands testable in both seasons={len(cand)}|positive in both={int(cand.keep_pos.sum())}|near break-even in both (>=-2%)={int(cand.keep_near.sum())}")
        pos = pd.DataFrame(rowsout, columns=["tag", "app", "fam", "prop", "side", "ltp", "lbl", "band", "n25", "h25", "roi25", "n26", "h26", "roi26", "roi_all", "lo", "hi", "kn", "kp"])
        pp = pos[pos.kp & pos.band.str.startswith("r") & ~pos.band.isin(["r11-20", "r21+"])].assign(tot=lambda x: x.n25 + x.n26).sort_values("tot", ascending=False)
        for r in pp.head(40).itertuples():
            tee(f"R10KEEP|{an}|{r.prop}|{r.side}|{r.ltp}|line {r.lbl}|{r.band}|N={r.n25}+{r.n26}|roi25={100 * r.roi25:+.1f} roi26={100 * r.roi26:+.1f}|pooled ROI={100 * r.roi_all:+.1f} CI90 [{100 * r.lo:+.1f},{100 * r.hi:+.1f}]")
        pc = pos[pos.kp & pos.band.str.startswith("cum")].assign(tot=lambda x: x.n25 + x.n26).sort_values("tot", ascending=False)
        for r in pc.head(25).itertuples():
            tee(f"R10KEEPC|{an}|{r.prop}|{r.side}|{r.ltp}|line {r.lbl}|{r.band}|N={r.n25}+{r.n26}|roi25={100 * r.roi25:+.1f} roi26={100 * r.roi26:+.1f}|pooled ROI={100 * r.roi_all:+.1f} CI90 [{100 * r.lo:+.1f},{100 * r.hi:+.1f}]")
        # placebo: permute won within prop x side x ltp x band
        sub = df[df.rk <= 10]; bid = pd.factorize(pd.MultiIndex.from_frame(sub[keys + ["band"]]))[0]; nb_ = bid.max() + 1; sea = sub.sea.values; mult = sub.mult.values; won0 = sub.won.values
        st_ = pd.factorize(pd.MultiIndex.from_frame(sub[["prop", "side", "ltp", "band"]]))[0]; gp = pd.Series(np.arange(len(sub))).groupby(st_).indices
        def cp(w):
            p = w * mult; n = np.bincount(bid * 2 + sea, minlength=nb_ * 2).reshape(nb_, 2); s = np.bincount(bid * 2 + sea, weights=p, minlength=nb_ * 2).reshape(nb_, 2); ok = (n[:, 0] >= 30) & (n[:, 1] >= 30); r = s / np.maximum(n, 1) - 1
            return int((ok & (r[:, 0] > 0) & (r[:, 1] > 0)).sum()), int(ok.sum())
        if (df.sea == 0).any() and (df.sea == 1).any():
            ob = cp(won0); rng = np.random.RandomState(10); pls = []
            for it in range(30):
                w = won0.copy()
                for ix in gp.values(): w[ix] = won0[rng.permutation(ix)]
                pls.append(cp(w)[0])
            tee(f"R10PLB|{an}|bands positive in both seasons observed={ob[0]} of {ob[1]}|permutation mean={np.mean(pls):.1f} sd={np.std(pls):.1f}|excess={ob[0] - np.mean(pls):+.1f} ({(ob[0] - np.mean(pls)) / max(np.std(pls), 1e-9):+.1f} sd)")



# ====================================================================================== derived Sleeper / Fliff sets (26/27 only, PP-Flex proxy payouts; donor NONE = rank by the key, no qualification)
def mode_sx10():
    TS, RKS, _, _ = R7.grid_env(); ncell = len(TS) * len(RKS)
    for tgt in os.environ.get("TARGETS", "sleeper,fliff").split(","):
        conn, df0, _ = R8.R3.load(tgt, "PP", ["regular"])
        df = R8.R3.add_live(conn, df0, tgt).reset_index(drop=True); mcol = "mult_x" if "mult_x" in df else "mult"
        df = R8.refact(df[(df[mcol].astype(float) - 1.7857).abs() < .15]); df["hdx"] = np.where(np.isfinite(df.hd.values), df.hd.values, df.hre.values); df["po"] = 0; df["oid"] = np.arange(len(df))
        tb = R6.Bundle(df, True, None); tb.XK = {}; tb.MASK = {}
        nm_of = {pid: R5.norm(nm) for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
        pm, bk, dist = mkt_feats(conn, tb.df.reset_index(drop=True), nm_of); hd = tb.hd; hp = np.isfinite(pm)
        tb.RANKK["Kmk"] = np.where(hp, hd + .5 * (np.where(hp, pm, hd) - hd), hd); tb.MASK["mveto3"] = ~(hp & (pm < hd - .03)); tb.MASK["mveto6"] = ~(hp & (pm < hd - .06))
        tb.RANKK["Kmkpl"] = np.where(hp, hd + .5 * (np.random.RandomState(5).permutation(np.where(hp, pm, hd)) - hd), hd)
        tee(f"R10SX|{tgt}|standard-odds legs={len(df)}|days={df.d.nunique()}|consensus coverage={hp.mean():.3f}|AUC hd={R5.legauc(tb.E.won.astype(float)[hp], hd[hp]):.4f} AUC pm={R5.legauc(tb.E.won.astype(float)[hp], pm[hp]):.4f}")
        c = Ctx10(tb); E = tb.E; days = E.days[E.days >= R5.EVD0]; RP.PRICE = "PP"
        for st in (tgt[:2].upper() + "5", tgt[:2].upper() + "4"):
            size, flex, ns = R6.ST[st]; res = {}
            for lab, rn, mname in (("hd", "hd", "ov0"), ("Kmk blend .5", "Kmk", "ov0"), ("Kmk placebo", "Kmkpl", "ov0"), ("hd + mveto3", "hd", "mveto3"), ("hd + mveto6", "hd", "mveto6")):
                cells = []
                for T in TS:
                    for RK in RKS:
                        P2 = c.P2(rn, mname, tb.MASK.get(mname)); qb = np.zeros((E.nm, E.nb), int); qb[:, :] = RK; keep = tb.keep & (tb.MASK[mname] if mname in tb.MASK else True)
                        R6.DETG[0] = c.cx.det; sl = R5.fill(E, P2, qb, tb.RANKK[rn], c.cx.det, size, ns, RK, keep); XV, X0, C = R5.settle_exact(E, sl, flex); cells.append((XV, X0, C))
                XVp, Cp = R6.plateau_line(f"R10SX|{tgt}|{st}|{lab}", E, cells); res[lab] = (XVp, Cp)
            bx, bc = res["hd"]
            for lab, (xv, cc) in res.items():
                d_ = R6.pdiff((xv, cc), (bx, bc)) if lab != "hd" else (0, 0, 0, .5)
                tee(f"R10SXR|{tgt}|{st}|{lab}|26/27 only (PP-Flex proxy payout)|ROI={100 * xv.sum() / max(cc.sum(), 1e-9):+.1f}|slips/day={cc.sum() / ncell / len(days):.2f}|dROI vs hd rank={100 * xv.sum() / max(cc.sum(), 1e-9) - 100 * bx.sum() / max(bc.sum(), 1e-9):+.1f} [{d_[1]:+.1f},{d_[2]:+.1f}] P>0={d_[3]:.2f}")


def main(): {"feat": mode_feat, "run": mode_run, "agg": mode_agg, "bands": mode_bands, "sx": mode_sx10}[MODE10]()


if __name__ == "__main__": main()
