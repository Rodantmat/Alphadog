#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - deep-ideas front + phase 6 gates (2026-12-23).
Writes only nba_research.x_deep_ideas_* tables. Stages per app (env APPS, default all):
  ~165 ideas (ranking keys and filters) x line-type scope x 2-6 Power/Flex x 1/3/6 slips a day.
  Slips are fixed from pre-game information; outcomes are applied afterwards, so the same slips are re-graded on shuffled
  outcomes (placebo: permute won within day x prop x side x line type). Gates: A/B/25-26/B halves, ex best 3 days, losing
  days, run, drawdown, day-block bootstrap, concentration, weekly walk-forward selection, board-only day profiles.
Void-aware: DNP / push legs come from nba_score.board_roi rows never graded, and voided rows of legs_graded_live."""
import os, sys, json, bisect, collections, datetime as dt, traceback
import numpy as np, pandas as pd, psycopg
D = dt.date.fromisoformat
NSH = int(os.environ.get("NSH", "60"))
APPS = os.environ.get("APPS", "underdog,prizepicks,sleeper,fliff,betr").split(",")
RUN = os.environ.get("RUN", "di1")
P25 = (D("2025-11-01"), D("2026-04-12")); PA = (D("2026-10-20"), D("2026-11-08")); PB = (D("2026-11-09"), D("2026-12-21"))
PB1 = (D("2026-11-09"), D("2026-11-30")); PB2 = (D("2026-12-01"), D("2026-12-21"))
def in_reg(d): return P25[0] <= d <= P25[1] or D("2026-10-20") <= d <= PB[1]
MK = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes",
      "pra": "player_points_rebounds_assists", "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists",
      "reb_ast": "player_rebounds_assists", "steals": "player_steals", "blocks": "player_blocks", "stocks": "player_blocks_steals",
      "turnovers": "player_turnovers", "double_double": "player_double_double"}
MKI = {v: k for k, v in MK.items()}
STAT = {"points": ("pts",), "rebounds": ("reb",), "assists": ("ast",), "threes_made": ("fg3m",), "pra": ("pts", "reb", "ast"),
        "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast"), "steals": ("stl",), "blocks": ("blk",),
        "stocks": ("stl", "blk"), "turnovers": ("tov",)}
NORM = "lower(regexp_replace({},'[^A-Za-z]','','g'))"
T0 = dt.datetime.now()
def say(*a): print(f"[{(dt.datetime.now()-T0).seconds:5d}s]", *a, flush=True)

def q(c, sql, p=None):
    cur = c.execute(sql, p); cols = [x.name for x in cur.description]
    df = pd.DataFrame(cur.fetchall(), columns=cols)
    for col in df.columns:
        if df[col].dtype == object:
            s = df[col].dropna()
            if len(s) and type(s.iloc[0]).__name__ == "Decimal": df[col] = df[col].astype(float)
    return df

# ------------------------------------------------------------------ shared context
class Ctx: pass
def load_ctx(c):
    X = Ctx()
    nm = q(c, "select player_id, norm_name from nba_ref.player_name_map")
    X.pn = {str(a).replace("nba_", ""): b for a, b in zip(nm.player_id, nm.norm_name)}
    X.pid_of = {}
    for a, b in X.pn.items(): X.pid_of.setdefault(b, a)
    say("player log")
    g = q(c, """select replace(player_id,'nba_','') pid, game_date d, game_id, team_id, matchup, min, pts, reb, ast, fg3m, stl, blk, tov
        from nba_stats.player_game_log where game_date>=date '2024-10-01' order by 1,2""")
    for k in ["min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]: g[k] = g[k].astype(float).fillna(0)
    X.log = {}
    for pid, s in g.groupby("pid", sort=False):
        X.log[pid] = dict(d=list(s.d), team=list(s.team_id), game=list(s.game_id), home=["vs" in str(m) for m in s.matchup],
                          **{k: s[k].values for k in ["min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]})
    X.teamdays = collections.defaultdict(set)
    X.tg = {}
    for d, t, gid, m in zip(g.d, g.team_id, g.game_id, g.matchup): X.teamdays[t].add(d); X.tg[(d, t)] = (gid, "vs" in str(m))
    X.teamdays = {t: sorted(v) for t, v in X.teamdays.items()}
    # opponent allowance: per team, list of (date, {stat: total allowed})
    tt = g.groupby(["game_id", "team_id", "d"], as_index=False)[["pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]].sum()
    opp = tt.merge(tt, on=["game_id", "d"], suffixes=("", "_o")); opp = opp[opp.team_id != opp.team_id_o].sort_values("d")
    X.allow = {t: (list(s.d), {k: s[k + "_o"].values for k in ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]}) for t, s in opp.groupby("team_id")}
    X.lg = {k: float(tt[k].mean()) for k in ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]}
    X.opp_of = {}
    for d, t, o in zip(opp.d, opp.team_id, opp.team_id_o): X.opp_of[(d, t)] = o
    say("injuries")
    inj = q(c, "select game_date d, player_name, status from nba_research.x_online_inj_t where anchor='BUILD' and game_date>=date '2025-10-01'")
    X.inj = {}
    for d, n, s in zip(inj.d, inj.player_name, inj.status):
        a = str(n)
        if "," in a: a = " ".join(reversed([z.strip() for z in a.split(",", 1)]))
        X.inj[(d, "".join(ch for ch in a.lower() if ch.isascii() and ch.isalpha()))] = str(s)
    X.vac = collections.defaultdict(float)
    for (d, n), s in X.inj.items():
        if not s.lower().startswith(("out", "doubt")): continue
        pid = X.pid_of.get(n); L = X.log.get(pid)
        if not L: continue
        i = bisect.bisect_left(L["d"], d)
        if i < 3 or (d - L["d"][i - 1]).days > 25: continue
        m = float(np.mean(L["min"][max(0, i - 10):i]))
        if m >= 15: X.vac[(d, L["team"][i - 1])] += m
    say("game lines")
    gl = q(c, """with x as (select s.game_date d, m.game_id, s.commence_time, s.bookmaker, s.market, s.outcome, s.home_team, s.point::float pt
        from nba_market.game_lines_snapshots s join nba_market.event_game_map m on m.event_id=s.event_id
        where s.snapshot_label='morning' and s.game_date>=date '2025-10-01' and s.market in ('totals','spreads'))
        select d, game_id, min(commence_time) tip, avg(pt) filter (where market='totals' and outcome='Over') total,
        avg(pt) filter (where market='spreads' and outcome=home_team) hspread from x group by 1,2""")
    X.gl = {str(gid): (t, h, tip) for gid, t, h, tip in zip(gl.game_id, gl.total, gl.hspread, gl.tip)}
    say("books")
    frames = []; main = []
    BOOKS = ["fanduel", "draftkings", "betmgm", "betrivers", "betonlineag", "bovada", "williamhill_us", "fanatics", "pinnacle", "circasports", "novig", "prophetx"]
    months = [("2025-11-01", "2025-12-01"), ("2025-12-01", "2026-01-01"), ("2026-01-01", "2026-02-01"), ("2026-02-01", "2026-03-01"),
              ("2026-03-01", "2026-04-13"), ("2026-10-20", "2026-11-09"), ("2026-11-09", "2026-12-01"), ("2026-12-01", "2026-12-22")]
    for a, b in months:
        B = q(c, f"""with r as (select distinct on (game_date, bookmaker, market_key, player, line, side) game_date d, bookmaker bk, market_key mk, player, line::float line, side, price::float price
              from nba_market.board_snapshots where snapshot_label='window' and game_date>=%s and game_date<%s and bookmaker = any(%s) and price is not null and line is not null
              and snapshot_ts < commence_time order by game_date, bookmaker, market_key, player, line, side, snapshot_ts desc)
            select d, {NORM.format('player')} pn, replace(mk,'_alternate','') mk, line, bk,
              max(price) filter (where side='Over') po, max(price) filter (where side='Under') pu from r group by 1,2,3,4,5""", (a, b, BOOKS))
        B = B.dropna(subset=["po", "pu"])
        if not len(B): continue
        po, pu = B.po.values, B.pu.values
        dec = np.nanmedian(np.abs(po)) < 30          # decimal odds vs american
        if dec: io, iu = 1 / po, 1 / pu
        else:
            io = np.where(po < 0, -po / (-po + 100.0), 100.0 / (po + 100.0)); iu = np.where(pu < 0, -pu / (-pu + 100.0), 100.0 / (pu + 100.0))
        B["p"] = io / (io + iu)
        B = B[(io + iu > 0.98) & (io + iu < 1.25)]
        key = ["d", "pn", "mk", "line"]
        A = B.groupby(key).p.agg(["median", "std", "count"]).reset_index()
        for bk, col in [("fanduel", "p_fd"), ("draftkings", "p_dk")]:
            A = A.merge(B[B.bk == bk].groupby(key).p.median().rename(col).reset_index(), on=key, how="left")
        sh = B[B.bk.isin(["fanduel", "draftkings", "betonlineag", "pinnacle", "circasports", "novig", "prophetx"])]
        A = A.merge(sh.groupby(key).p.mean().rename("p_sh").reset_index(), on=key, how="left")
        frames.append(A)
        m = A[A["count"] >= 2].copy(); m["dist"] = (m["median"] - .5).abs()
        m = m.sort_values("dist").drop_duplicates(["d", "pn", "mk"])
        main.append(m[["d", "pn", "mk", "line"]].rename(columns={"line": "mline"}))
        say("books", a, len(B), "keys", len(A))
    X.bk = pd.concat(frames, ignore_index=True).rename(columns={"median": "p_med", "std": "p_sd", "count": "nbk"})
    X.main = pd.concat(main, ignore_index=True)
    say("app lines")
    al = q(c, """select d, pn, prop, app, percentile_cont(0.5) within group (order by line) line from (
        select game_date d, replace(player_id,'nba_','') pn, prop, app, line::float line from nba_research.legs_graded where line_type='regular' and game_date>=date '2025-11-01'
        union all select game_date, replace(player_id,'nba_',''), prop, app, line::float from nba_research.legs_graded_live where line_type='regular'
          and game_date>(select max(game_date) from nba_research.legs_graded)) z group by 1,2,3,4""")
    X.appl = collections.defaultdict(dict)
    for d, p, pr, a, l in zip(al.d, al.pn, al.prop, al.app, al.line): X.appl[(d, p, pr)][a] = float(l)
    return X

# ------------------------------------------------------------------ legs
COLS = "game_date d, replace(player_id,'nba_','') pid, prop, side, line::float line, line_type lt, mult::float mult, hit_prob hp, score_certified sc, hit_rate_est hre, hit_rate_d hd, roi, roi_floor roif, score_roi sroi, breakeven be"
def load_legs(c, X, app):
    src = "prizepicks" if app == "betr" else app
    G = q(c, f"select {COLS}, won from nba_research.legs_graded where app=%s and game_date>=date '2025-11-01'", (src,))
    G["void"] = False
    mx = G.d.max()
    V = q(c, f"""select {COLS}, won, coalesce(voided,false) "void" from nba_research.legs_graded_live where app=%s and game_date>%s and coalesce(is_playoff,false)=false""", (src, mx))
    # DNP / push rows: on the board, never graded
    B = q(c, f"select {COLS} from nba_score.board_roi where app=%s and game_date>=date '2025-11-01' and game_date<=%s and hit_rate_est is not null", (src, mx))
    key = ["d", "pid", "prop", "side", "line", "lt"]
    have = G[["d", "prop"]].drop_duplicates(); B = B.merge(have, on=["d", "prop"])
    B = B.merge(G[key].drop_duplicates().assign(g=1), on=key, how="left"); B = B[B.g.isna()].drop(columns="g")
    B["won"] = 0; B["void"] = True
    L = pd.concat([G, V, B], ignore_index=True)
    L = L[L.d.map(in_reg) & L.hre.notna() & L.mult.notna()].drop_duplicates(key).reset_index(drop=True)
    L["derived"] = False
    if app in ("sleeper", "fliff"):   # 2025-26 derived from PrizePicks regular legs at the app's median native multiplier
        med = float(L[L["lt"] == "regular"].mult.median())
        H = q(c, f"select {COLS}, won from nba_research.legs_graded where app='prizepicks' and line_type='regular' and game_date>=date '2025-11-01' and game_date<=date '2026-04-12'")
        H["void"] = False; H["mult"] = med; H["derived"] = True
        L = pd.concat([L, H[H.d.map(in_reg) & H.hre.notna()]], ignore_index=True)
    L["won"] = L.won.fillna(0).astype(float); L["void"] = L["void"].fillna(False).astype(bool)
    for k in ["mult", "hp", "sc", "hre", "hd", "roi", "roif", "sroi", "be", "line"]: L[k] = L[k].astype(float)
    L["pn"] = L.pid.map(X.pn)
    if app == "betr":
        bt = q(c, f"select distinct game_date d, {NORM.format('player')} pn, replace(market_key,'_alternate','') mk, line::float line from nba_market.board_snapshots where bookmaker in ('betr','betr_us_dfs') and game_date>=date '2025-11-01' and line is not null")
        bt["prop"] = bt.mk.map(MKI)
        L = L[L["lt"] == "regular"].merge(bt[["d", "pn", "prop", "line"]].dropna().drop_duplicates(), on=["d", "pn", "prop", "line"])
        L["mult"] = 3 ** 0.5
    if app in ("sleeper", "fliff", "betr"): L = L[L["lt"] == "regular"]
    return L.sort_values(["d", "pid", "prop", "side", "line"]).reset_index(drop=True)

def features(L, X, app):
    n = len(L)
    L["mk"] = L.prop.map(MK)
    L = L.merge(X.bk, on=["d", "pn", "mk", "line"], how="left").merge(X.main, on=["d", "pn", "mk"], how="left")
    over = L.side.str.lower().str.startswith("o").values
    sg = np.where(over, 1.0, -1.0)
    for k in ["p_med", "p_fd", "p_dk", "p_sh"]: L[k] = np.where(over, L[k], 1 - L[k])
    L["gap"] = (L.mline - L.line) * sg
    say(app, "market coverage", round(float(L.p_med.notna().mean()), 3))
    F = {k: np.full(len(L), np.nan) for k in ["tr5", "tr10", "tr20", "ew", "med", "mean", "sd", "minl10", "mintr", "minsd", "rest", "g4", "missed", "home",
                                              "total", "spread", "tt", "tiph", "vac", "opp", "streak", "xgap", "xhard"]}
    team = np.full(len(L), "", dtype=object); game = np.full(len(L), "", dtype=object); own = np.full(len(L), "", dtype=object)
    cache = {}
    for i, (d, pid, pr, line, pn) in enumerate(zip(L.d, L.pid, L.prop, L.line, L.pn)):
        G = X.log.get(pid)
        if G is None: continue
        j = bisect.bisect_left(G["d"], d)
        if j == 0: continue
        playing = j < len(G["d"]) and G["d"][j] == d
        t = G["team"][j] if playing else G["team"][j - 1]   # team known pre-game
        team[i] = str(t)
        tg = X.tg.get((d, t)); o = X.opp_of.get((d, t))
        if tg:
            game[i] = str(tg[0]); F["home"][i] = tg[1]
            gl = X.gl.get(str(tg[0]))
            if gl:
                tot, hs, tip = gl
                if tot == tot and tot is not None: F["total"][i] = tot
                if hs == hs and hs is not None:
                    F["spread"][i] = abs(hs)
                    if tot == tot and tot is not None: F["tt"][i] = tot / 2 - (hs if tg[1] else -hs) / 2
                if tip is not None: F["tiph"][i] = (int(str(tip)[11:13]) - 5) % 24 if len(str(tip)) > 13 else np.nan
        own[i] = X.inj.get((d, pn), "")
        F["vac"][i] = X.vac.get((d, t), 0.0)
        k = (pid, pr, d)
        c = cache.get(k)
        if c is None:
            m = G["min"][max(0, j - 10):j]
            td = X.teamdays.get(t, [])
            a = bisect.bisect_left(td, d); prev = td[max(0, a - 6):a]
            missed = sum(1 for x in prev if x > G["d"][j - 1])
            rest = (d - prev[-1]).days if prev else 9
            g4 = sum(1 for x in prev if (d - x).days <= 3)
            vals = None
            if pr in STAT:
                vals = sum(G[s][max(0, j - 20):j] for s in STAT[pr])
            oa = np.nan
            if o is not None and pr in STAT and o in X.allow:
                od, ov = X.allow[o]; b = bisect.bisect_left(od, d)
                if b >= 5: oa = sum(float(np.mean(ov[s][max(0, b - 10):b])) for s in STAT[pr]) / sum(X.lg[s] for s in STAT[pr]) - 1
            c = cache[k] = (vals, float(m.mean()), float(G["min"][max(0, j - 3):j].mean() - m.mean()), float(m.std()), rest, g4, missed, oa)
        vals, F["minl10"][i], F["mintr"][i], F["minsd"][i], F["rest"][i], F["g4"][i], F["missed"][i], F["opp"][i] = c
        if vals is not None and len(vals) >= 5:
            s = 1.0 if over[i] else -1.0
            hit = ((vals - line) * s) > 0
            F["tr5"][i] = hit[-5:].mean(); F["tr10"][i] = hit[-10:].mean(); F["tr20"][i] = hit.mean()
            sd = max(float(vals.std()), 0.8)
            w = 0.5 ** (np.arange(len(vals))[::-1] / 7.0)
            F["ew"][i] = s * (float((vals * w).sum() / w.sum()) - line) / sd
            F["med"][i] = s * (float(np.median(vals[-10:])) - line) / sd
            F["mean"][i] = s * (float(vals.mean()) - line) / sd
            F["sd"][i] = sd
            r = 0
            for h in hit[::-1]:
                if h: r += 1
                else: break
            F["streak"][i] = r
        al = X.appl.get((d, pid, pr))
        if al:
            oth = [v for a, v in al.items() if a != ("prizepicks" if app == "betr" else app)]
            if oth:
                m_ = float(np.median(oth)); F["xgap"][i] = (m_ - line) * (1 if over[i] else -1)
    for k, v in F.items(): L[k] = v
    L["team"] = team; L["game"] = game; L["own"] = own; L["over"] = over
    L["linegz"] = L.gap / L.sd
    # trailing on-board hit of player-prop-side, strictly earlier dates
    ob = np.full(len(L), np.nan); hist = collections.defaultdict(list)
    for d, g in L.groupby("d", sort=True):
        keys = list(zip(g.pid, g.prop, g.side))
        for i, k in zip(g.index, keys):
            h = hist[k]
            if len(h) >= 5: ob[i] = np.mean(h[-10:])
        seen = {}
        for i, k in zip(g.index, keys):
            if not L.at[i, "void"]: seen.setdefault(k, L.at[i, "won"])
        for k, v in seen.items(): hist[k].append(v)
    L["ob"] = ob
    return L

# ------------------------------------------------------------------ ideas
def nz(a, v=0.0): return np.where(np.isnan(a), v, a)
def ideas(L, app):
    c = {k: L[k].values.astype(float) for k in ["mult", "hp", "sc", "hre", "hd", "roi", "roif", "sroi", "be", "line", "p_med", "p_fd", "p_dk", "p_sh", "p_sd", "nbk", "gap", "linegz",
         "tr5", "tr10", "tr20", "ew", "med", "mean", "sd", "minl10", "mintr", "minsd", "rest", "g4", "missed", "home", "total", "spread", "tt", "tiph", "vac", "opp", "streak", "xgap", "ob"]}
    over = L.over.values; under = ~over; prop = L.prop.values; own = np.array([str(x).lower() for x in L.own.values])
    m, h, p = c["mult"], c["hre"], c["p_med"]
    mm = m / 1.7857 if app == "underdog" else m / (1.786 if app == "prizepicks" else 1.788)
    if app in ("sleeper", "betr", "fliff"): mm = m / np.nanmedian(m)
    w = np.where(app == "underdog", mm, mm)
    K = {}   # ranking keys; NaN = not eligible
    K["hre"] = h; K["hd"] = c["hd"]; K["hp"] = c["hp"]; K["score_cert"] = c["sc"]; K["roi"] = c["roi"]; K["roi_floor"] = c["roif"]; K["score_roi"] = c["sroi"]
    K["hre_x_mult"] = h * w; K["hd_x_mult"] = c["hd"] * w; K["hp_x_mult"] = c["hp"] * w; K["hre_minus_be"] = h - c["be"]
    K["mkt"] = p; K["mkt_fd"] = c["p_fd"]; K["mkt_dk"] = c["p_dk"]; K["mkt_sharp"] = c["p_sh"]
    K["mkt_ev"] = p * w; K["sharp_ev"] = c["p_sh"] * w; K["fd_ev"] = c["p_fd"] * w
    K["blend50"] = .5 * h + .5 * p; K["blend25"] = .25 * h + .75 * p; K["min_hre_mkt"] = np.minimum(h, p)
    K["blend_ev"] = (.5 * h + .5 * p) * w; K["min_ev"] = np.minimum(h, p) * w
    K["mkt_minus_hre"] = p - h; K["hre_minus_mkt"] = h - p; K["linegap_pts"] = c["gap"] + .01 * p; K["linegap_z"] = c["linegz"]
    K["xapp_gap"] = c["xgap"] / c["sd"]
    K["tr5"] = c["tr5"] + .01 * h; K["tr10"] = c["tr10"] + .01 * h; K["tr20"] = c["tr20"] + .01 * h; K["tr10_ev"] = c["tr10"] * w + .01 * h
    K["onboard"] = c["ob"] + .01 * h; K["ewma_z"] = c["ew"]; K["median10_z"] = c["med"]; K["mean20_z"] = c["mean"]
    K["vote3"] = (h + nz(p, .5) + (nz(c["tr10"], .5) * .3 + .35)) / 3 * w
    K["kelly"] = (np.minimum(h, p) * m - 1) / np.maximum(m - 1, .05)
    F = {}   # filters; applied on top of two reference keys
    def f(name, mask): F[name] = np.asarray(mask, bool)
    for t in (.50, .52, .55, .58): f(f"mkt_p>={t}", nz(p) >= t)
    for t in (1.0, 1.03, 1.08): f(f"mkt_ev>{t}", nz(p * m) > t * (1.0))
    f("sharp_ev>1", nz(c["p_sh"] * m) > 1); f("books>=4", nz(c["nbk"]) >= 4); f("books_agree", nz(c["p_sd"], 9) < .02); f("books_disagree", nz(c["p_sd"]) > .035)
    f("line_beats_mkt>=.5", nz(c["gap"]) >= .5); f("line_beats_mkt>=1", nz(c["gap"]) >= 1); f("line_not_worse", nz(c["gap"], -9) >= 0); f("line_worse_veto", ~(nz(c["gap"]) < 0))
    f("xapp_easier>=.5", nz(c["xgap"]) >= .5); f("xapp_not_harder", ~(nz(c["xgap"]) < 0)); f("xapp_easier>=1", nz(c["xgap"]) >= 1)
    v = nz(c["vac"])
    f("benef_over_vac25", over & (v >= 25)); f("benef_over_vac50", over & (v >= 50)); f("benef_any_over_under_no_vac", (over & (v >= 25)) | (under & (v < 15)))
    f("under_no_vac", under & (v < 15)); f("no_vac", v < 15); f("vac>=40", v >= 40)
    q_ = np.char.startswith(own, "question"); pr_ = np.char.startswith(own, "prob"); od = np.char.startswith(own, "out") | np.char.startswith(own, "doubt")
    f("veto_questionable", ~(q_ | od)); f("own_probable", pr_); f("unlisted_only", own == "")
    f("return_under_missed>=3", under & (nz(c["missed"]) >= 3)); f("return_over_missed>=3", over & (nz(c["missed"]) >= 3)); f("veto_return", nz(c["missed"]) < 2)
    r = nz(c["rest"], 2); g4 = nz(c["g4"])
    f("b2b_under", under & (r <= 1)); f("b2b_over_veto", ~(over & (r <= 1))); f("rest>=3", r >= 3); f("3in4_under", under & (g4 >= 2)); f("no_b2b", r > 1)
    s = nz(c["spread"], 5); tot = nz(c["total"], 228); tt = nz(c["tt"], 114)
    f("spread<6", s < 6); f("spread>=9_under", under & (s >= 9)); f("blowout_over_veto", ~(over & (s >= 8))); f("total>=234_over", over & (tot >= 234)); f("total<224_under", under & (tot < 224))
    f("total>=234", tot >= 234); f("teamtot>=118_over", over & (tt >= 118)); f("teamtot<110_under", under & (tt < 110))
    tip = nz(c["tiph"], 19); f("early_tip", tip < 18); f("late_tip", tip >= 21)
    f("home", nz(c["home"], .5) == 1); f("away_under", under & (nz(c["home"], .5) == 0)); f("home_over", over & (nz(c["home"], .5) == 1))
    mt = nz(c["mintr"]); f("min_up_over", over & (mt >= 3)); f("min_down_under", under & (mt <= -3)); f("min_stable", nz(c["minsd"], 9) < 4)
    ml = nz(c["minl10"]); f("starters_32", ml >= 32); f("bench_lt22", (ml > 0) & (ml < 22)); f("mid_22_30", (ml >= 22) & (ml < 30))
    for t in (.6, .7, .8): f(f"tr10>={t}", nz(c["tr10"]) >= t)
    f("tr5=1", nz(c["tr5"]) >= .99); f("onboard>=.7", nz(c["ob"]) >= .7); f("mkt_and_tr", (nz(p) >= .52) & (nz(c["tr10"]) >= .6)); f("triple_agree", (h >= .54) & (nz(p) >= .52) & (nz(c["tr10"]) >= .6) & (nz(c["ew"]) > 0))
    f("fade_streak_veto", nz(c["streak"]) < 5); f("cold_tr_value", (nz(c["tr10"], 1) <= .4) & (nz(p) >= .52))
    op = nz(c["opp"]); f("opp_soft_over", over & (op >= .04)); f("opp_tough_under", under & (op <= -.04))
    f("unders", under); f("overs", over)
    f("points", prop == "points"); f("rebounds", prop == "rebounds"); f("assists", prop == "assists"); f("threes", prop == "threes_made")
    f("combos", np.isin(prop, ["pra", "pts_reb", "pts_ast", "reb_ast"])); f("stl_blk_to", np.isin(prop, ["steals", "blocks", "stocks", "turnovers"]))
    f("periods_q1_h1", np.array([x.endswith(("_q1", "_h1")) for x in prop])); f("fantasy", prop == "fantasy_score")
    f("pts_unders", under & (prop == "points")); f("reb_unders", under & (prop == "rebounds")); f("ast_unders", under & (prop == "assists")); f("combo_unders", under & np.isin(prop, ["pra", "pts_reb", "pts_ast", "reb_ast"]))
    f("low_line<=2.5", c["line"] <= 2.5); f("low_line_under", under & (c["line"] <= 2.5)); f("high_line>=20", c["line"] >= 20); f("half_lines", (c["line"] % 1) != 0)
    f("mult_high", mm > 1.03); f("mult_low", mm < .97); f("mult_std", (mm >= .97) & (mm <= 1.03))
    out = [(k, v_, np.ones(len(L), bool), "one") for k, v_ in K.items()]
    refs = [("hre_x_mult", K["hre_x_mult"]), ("blend_ev", K["blend_ev"])]
    for fn, mask in F.items():
        for rn, rk in refs: out.append((f"{fn}|by_{rn}", rk, mask, "one"))
    for rn, rk in refs + [("mkt_ev", K["mkt_ev"]), ("tr10_ev", K["tr10_ev"])]:
        out.append((f"comp_one_per_game|by_{rn}", rk, np.ones(len(L), bool), "game"))
        out.append((f"comp_game_stack|by_{rn}", rk, np.ones(len(L), bool), "stack"))
        out.append((f"comp_distinct_prop|by_{rn}", rk, np.ones(len(L), bool), "prop"))
        out.append((f"comp_high_total_stack|by_{rn}", rk, tot >= 232, "stack"))
    return out

# ------------------------------------------------------------------ structures
def tables(app):
    """{(size, kind): T[n_alive, hits]} payout multiple; multiplied by product of mm of winning legs"""
    if app == "underdog":
        P = {2: {2: 3.5}}; Fx = {3: {3: 3.25, 2: 1.09}, 4: {4: 7.2, 3: 1.5}, 5: {5: 10.0, 4: 2.5}, 6: {6: 25.0, 5: 2.6, 4: .25}}
    elif app == "sleeper":
        P = {n: {n: x} for n, x in {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 35.0}.items()}
        Fx = {2: {2: 2.0, 1: .5}, 3: {3: 3.0, 2: 1.0}, 4: {4: 5.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0}, 6: {6: 20.0, 5: 2.5}}
    elif app == "betr":
        P = {2: {2: 3.0}, 3: {3: 6.0}, 4: {4: 10.0}}; Fx = {}
    else:
        P = {n: {n: x} for n, x in {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}.items()}
        Fx = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: .4}, 6: {6: 25.0, 5: 2.0, 4: .4}}
    def reduced(kind, n2):
        if kind == "F" and n2 in Fx: return Fx[n2]
        return P.get(n2, {})
    out = {}
    for kind, src in (("P", P), ("F", Fx)):
        for n in src:
            T = np.zeros((7, 7))
            for n2 in range(2, n + 1):
                tab = src[n] if n2 == n else reduced(kind, n2)
                for h, x in tab.items(): T[n2, h] = x
            out[(n, kind)] = T
    return out

# ------------------------------------------------------------------ builder
def build(L, ID, sizes, days, scope_mask):
    """returns {size: (idx[nslips,size], idea_i, day_i, k)}"""
    dayix = {d: i for i, d in enumerate(days)}
    di = L.d.map(dayix).values
    order_by_day = [np.where((di == i) & scope_mask & (L.team.values != ""))[0] for i in range(len(days))]
    pid = L.pid.values; team = L.team.values; game = L.game.values; prop = L.prop.values
    res = {s: ([], [], [], []) for s in sizes}
    for ii, (name, key, mask, mode) in enumerate(ID):
        for dd, ix in enumerate(order_by_day):
            if not len(ix): continue
            sel = ix[mask[ix] & ~np.isnan(key[ix])]
            if len(sel) < 2: continue
            srt = sel[np.argsort(-key[sel], kind="stable")]
            cand = [(int(j), pid[j], team[j], game[j], prop[j]) for j in srt[:400]]
            for size in sizes:
                sets = []; pc = {}
                for k in range(6):
                    cur = []; ts = set(); ps = set()
                    if mode == "stack":        # best leg, then best leg of the other team in the same game, then others
                        for a in cand:
                            if pc.get(a[1], 0) >= 2: continue
                            for b in cand:
                                if b[3] == a[3] and b[2] != a[2] and b[1] != a[1] and pc.get(b[1], 0) < 2 and not any(len({a[1], b[1]} & u) > 1 for u in sets):
                                    cur = [a, b]; break
                            if cur: break
                        if not cur: break
                        ts = {cur[0][2], cur[1][2]}; ps = {cur[0][1], cur[1][1]}
                    used_g = {c[3] for c in cur}; used_p = {c[4] for c in cur}
                    for c in cand:
                        if len(cur) >= size: break
                        _, p_, t_, g_, pr_ = c
                        if t_ in ts or p_ in ps or pc.get(p_, 0) >= 2: continue
                        if mode in ("game", "stack") and g_ in used_g: continue
                        if mode == "prop" and pr_ in used_p: continue
                        if sets and any(len((ps | {p_}) & u) > 1 for u in sets): continue
                        cur.append(c); ts.add(t_); ps.add(p_); used_g.add(g_); used_p.add(pr_)
                    if len(cur) != size: break
                    sets.append(ps)
                    for c in cur: pc[c[1]] = pc.get(c[1], 0) + 1
                    R = res[size]; R[0].append([c[0] for c in cur]); R[1].append(ii); R[2].append(dd); R[3].append(k)
    return {s: (np.array(v[0], np.int64).reshape(-1, s), np.array(v[1]), np.array(v[2]), np.array(v[3])) for s, v in res.items()}

NSLOTS = (1, 3, 6)
def grade(B, T, won, void, mm, nidea, nday):
    """daily profit and slip counts, shape [cells, days]; cells = (struct, ns, idea)"""
    P, S, meta = [], [], []
    for (size, kind), tab in T.items():
        if size not in B: continue
        idx, ii, dd, k = B[size]
        if not len(idx): continue
        al = ~void[idx]; w = (won[idx] > .5) & al
        n2 = al.sum(1); hh = w.sum(1)
        mw = np.prod(np.where(w, mm[idx], 1.0), axis=1)
        pnl = np.where(n2 >= 2, tab[n2, hh] * mw - 1.0, 0.0)
        key = ii * nday + dd
        for ns in NSLOTS:
            m = k < ns
            P.append(np.bincount(key[m], pnl[m], nidea * nday).reshape(nidea, nday)); S.append(np.bincount(key[m], minlength=nidea * nday).reshape(nidea, nday).astype(float))
            meta += [(f"{size}{kind}", ns, i) for i in range(nidea)]
    if not P: return np.zeros((0, nday)), np.zeros((0, nday)), meta
    return np.vstack(P), np.vstack(S), meta

def roi(P, S, m):
    s = S[:, m].sum(1); return np.where(s > 0, 100 * P[:, m].sum(1) / np.maximum(s, 1), np.nan), s
def masks(days):
    f = lambda r: np.array([r[0] <= d <= r[1] for d in days])
    return dict(s25=f(P25), A=f(PA), B=f(PB), B1=f(PB1), B2=f(PB2), cur=f((PA[0], PB[1])), all=np.ones(len(days), bool))
def metrics(P, S, days):
    M = masks(days); o = {}
    for k in ["s25", "A", "B", "B1", "B2", "cur", "all"]: o["roi_" + k], o["n_" + k] = roi(P, S, M[k])
    cur = M["cur"]; Pc = P[:, cur]; Sc = S[:, cur]
    o["losing_pct"] = 100 * ((Pc < 0).sum(1)) / np.maximum((Sc > 0).sum(1), 1)
    cs = np.cumsum(Pc, 1); o["maxdd"] = (np.maximum(np.maximum.accumulate(cs, 1), 0) - cs).max(1)
    run = np.zeros(len(P)); best = np.zeros(len(P))
    for j in range(Pc.shape[1]):
        run = np.where(Pc[:, j] < 0, run + 1, np.where(Sc[:, j] > 0, 0, run)); best = np.maximum(best, run)
    o["run"] = best
    for tag, mm_ in (("ex3", cur), ("Bex3", M["B"])):
        X = P[:, mm_]; Y = S[:, mm_]
        top = np.argsort(-X, axis=1)[:, :3]
        o["roi_" + tag] = 100 * (X.sum(1) - np.take_along_axis(X, top, 1).sum(1)) / np.maximum(Y.sum(1) - np.take_along_axis(Y, top, 1).sum(1), 1)
    o["units"] = Pc.sum(1)
    o["spd"] = Sc.sum(1) / np.maximum((Sc > 0).sum(1), 1)
    return o
def passes(o):
    ok = (np.nan_to_num(o["roi_A"], nan=-999) > 30) & (np.nan_to_num(o["roi_B"], nan=-999) > 45) & (o["n_A"] >= 15) & (o["n_B"] >= 30)
    return ok, ok & (np.nan_to_num(o["roi_s25"], nan=-999) > 0), ok & (np.nan_to_num(o["roi_B1"], nan=-999) > 0) & (np.nan_to_num(o["roi_B2"], nan=-999) > 0) & (o["roi_Bex3"] > 0)
def boot(x, s, B=2000, blk=3, seed=1):
    nb = int(np.ceil(len(x) / blk)); X = np.array([x[i * blk:(i + 1) * blk].sum() for i in range(nb)]); N = np.array([s[i * blk:(i + 1) * blk].sum() for i in range(nb)])
    ix = np.random.default_rng(seed).integers(0, nb, (B, nb)); r = 100 * X[ix].sum(1) / np.maximum(N[ix].sum(1), 1)
    return float(np.percentile(r, 5)), float(np.percentile(r, 95)), float((r > 45).mean()), float((r > 0).mean())

# ------------------------------------------------------------------ walk-forward and profiles
def wf_select(P, S, days, cls=None, minslips=60, mindays=20):
    """weekly re-selection on strictly earlier days (same class if cls given); previous season weighted .4. returns daily pnl, n, picks"""
    n = len(days); out = np.zeros(n); cnt = np.zeros(n); pick = np.full(n, -1)
    wk = [d.isocalendar()[:2] for d in days]
    w = np.array([1.0 if d >= D("2026-07-01") else .4 for d in days])
    A1 = np.zeros(P.shape[0]); A2 = A1.copy(); W = A1.copy(); SS = A1.copy(); WS = A1.copy(); PS = A1.copy()
    groups = sorted(set(cls)) if cls is not None else [0]
    cl = np.asarray(cls) if cls is not None else np.zeros(n, int)
    acc = {g: [np.zeros(P.shape[0]) for _ in range(7)] for g in groups + ["ALL"]}
    def best(a, md):
        A1, A2, Wn, SS, PS, WS, ND = a
        ok = (SS >= minslips) & (ND >= md) & (PS > 0)
        if not ok.any(): return -1
        mu = A1 / np.maximum(Wn, 1e-9); var = np.maximum(A2 / np.maximum(Wn, 1e-9) - mu * mu, 1e-9)
        t = np.where(ok, mu / np.sqrt(var) * np.sqrt(Wn), -1e18)
        return int(np.argmax(t))
    i = 0
    while i < n:
        j = i
        while j < n and wk[j] == wk[i]: j += 1
        chosen = {}
        for g in set(cl[i:j]):
            b = best(acc[g], 15) if cls is not None else -1
            if b < 0: b = best(acc["ALL"], mindays)
            chosen[g] = b
        for t in range(i, j):
            b = chosen[cl[t]]
            if b >= 0: out[t] = P[b, t]; cnt[t] = S[b, t]; pick[t] = b
        for t in range(i, j):
            x = P[:, t]; s = S[:, t]; on = s > 0
            for g in (cl[t], "ALL"):
                a = acc[g]
                a[0] += w[t] * x; a[1] += w[t] * x * x; a[2] += w[t] * on; a[3] += s; a[4] += w[t] * x; a[6] += on
        i = j
    return out, cnt, pick

def profiles(L, days):
    """board-only day features (no outcomes)"""
    g = L.groupby("d")
    F = pd.DataFrame(index=days)
    F["games"] = g.game.nunique().reindex(days)
    F["legs"] = g.size().reindex(days)
    one = L.drop_duplicates(["d", "game"]).groupby("d")
    F["total"] = one.total.mean().reindex(days); F["blow"] = one.spread.apply(lambda s: float((s >= 9).mean())).reindex(days)
    F["vac"] = L.drop_duplicates(["d", "team"]).groupby("d").vac.mean().reindex(days)
    ev = (L.p_med * L.mult > 1).astype(float)
    F["edge"] = ev.groupby(L.d).mean().reindex(days)
    F["b2b"] = (L.drop_duplicates(["d", "team"]).rest <= 1).groupby(L.drop_duplicates(["d", "team"]).d).mean().reindex(days)
    F = F.astype(float).fillna(F.astype(float).median())
    def terc(col):
        v = F[col].values; o = np.zeros(len(v), int)
        for i in range(len(v)):
            h = v[:i] if i >= 20 else v[:20]
            lo, hi = np.quantile(h, [1 / 3, 2 / 3]); o[i] = 0 if v[i] <= lo else (2 if v[i] > hi else 1)
        return o
    T = {k: terc(k) for k in ["games", "total", "blow", "vac", "edge", "b2b", "legs"]}
    S = {f"by_{k}": T[k] for k in T}
    S["slate_x_total"] = T["games"] * 3 + T["total"]
    S["slate_x_injury"] = T["games"] * 3 + T["vac"]
    S["edge_x_blow"] = T["edge"] * 3 + T["blow"]
    S["weekday_group"] = np.array([0 if d.weekday() in (5, 6) else (1 if d.weekday() in (0, 2, 4) else 2) for d in days])
    Z = F[["games", "total", "blow", "vac", "edge", "b2b"]].values
    tr = np.array([d < D("2026-07-01") for d in days])
    mu, sd = Z[tr].mean(0), Z[tr].std(0) + 1e-9; Zn = (Z - mu) / sd
    for k in (4, 6):
        rng = np.random.default_rng(7); C = Zn[tr][rng.choice(tr.sum(), k, replace=False)]
        for _ in range(60):
            a = ((Zn[tr][:, None, :] - C[None]) ** 2).sum(2).argmin(1)
            C = np.array([Zn[tr][a == j].mean(0) if (a == j).any() else C[j] for j in range(k)])
        S[f"kmeans{k}_fit2526"] = ((Zn[:, None, :] - C[None]) ** 2).sum(2).argmin(1)
    return F, S

# ------------------------------------------------------------------ db
def ddl(c):
    c.execute("""create table if not exists nba_research.x_deep_ideas_cells(run text, app text, scope text, idea text, struct text, ns int, m jsonb)""")
    c.execute("""create table if not exists nba_research.x_deep_ideas_series(run text, app text, kind text, name text, d date, profit double precision, n double precision)""")
    c.execute("""create table if not exists nba_research.x_deep_ideas_log(run text, ts timestamptz default now(), app text, kind text, m jsonb)""")
def clean(o): return {k: (None if isinstance(v, float) and not np.isfinite(v) else v) for k, v in o.items()}
def logrow(c, app, kind, m):
    c.execute("insert into nba_research.x_deep_ideas_log(run,app,kind,m) values(%s,%s,%s,%s)", (RUN, app, kind, json.dumps(clean(m), default=str)))
    say("LOG", app, kind, json.dumps(clean(m), default=str))
R = lambda x: None if not np.isfinite(x) else round(float(x), 1)
def row(o, i): return {k: R(o[k][i]) for k in o}

def run_app(c, X, app):
    say("=== ", app); NSH_ = NSH
    L = load_legs(c, X, app)
    say(app, "legs", len(L), "void", int(L["void"].sum()), "days", L.d.nunique())
    L = features(L, X, app); say(app, "features done")
    days = sorted(L.d.unique())
    ID = ideas(L, app); say(app, "ideas", len(ID))
    T = tables(app); sizes = sorted({s for s, _ in T})
    scopes = {"reg": (L["lt"] == "regular").values}
    if app == "underdog": scopes["all"] = np.ones(len(L), bool)
    if app == "prizepicks": scopes["all"] = np.ones(len(L), bool); scopes["goblin"] = (L["lt"] == "goblin").values; scopes["demon"] = (L["lt"] == "demon").values
    mm = L.mult.values / {"underdog": 1.7857, "prizepicks": 1.786, "fliff": 1.788, "sleeper": 1.808, "betr": 3 ** .5}[app]
    won = L.won.values.copy(); void = L["void"].values.copy()
    grp = L.groupby(["d", "prop", "side", "lt"]).indices
    Ps, Ss, meta, Bs = [], [], [], {}
    for sc, mask in scopes.items():
        B = build(L, ID, sizes, days, mask); Bs[sc] = B
        P, S, mt = grade(B, T, won, void, mm, len(ID), len(days))
        Ps.append(P); Ss.append(S); meta += [(sc, st, ns, i) for st, ns, i in mt]
        say(app, sc, "slips", sum(len(v[1]) for v in B.values()), "cells", len(mt))
    P = np.vstack(Ps); S = np.vstack(Ss); del Ps, Ss
    o = metrics(P, S, days); ok, ok25, robust = passes(o)
    tried = int((o["n_B"] >= 30).sum())
    # placebo: same slips, shuffled outcomes
    rng = np.random.default_rng(11)
    plc = []; better = np.zeros(len(P)); maxB = []
    wfr = []
    Fd, prof = profiles(L, days)
    for it in range(NSH):
        w2 = won.copy()
        for ix in grp.values():
            a = ix[~void[ix]]
            if len(a) > 1: w2[a] = won[rng.permutation(a)]
        Qs = [grade(Bs[sc], T, w2, void, mm, len(ID), len(days))[:2] for sc in scopes]
        P2 = np.vstack([x[0] for x in Qs]); S2 = np.vstack([x[1] for x in Qs])
        rA, nA = roi(P2, S2, masks(days)["A"]); rB, nB = roi(P2, S2, masks(days)["B"]); r25, _ = roi(P2, S2, masks(days)["s25"])
        k_ = (np.nan_to_num(rA, nan=-999) > 30) & (np.nan_to_num(rB, nan=-999) > 45) & (nA >= 15) & (nB >= 30)
        plc.append((int(k_.sum()), int((k_ & (np.nan_to_num(r25, nan=-999) > 0)).sum())))
        better += np.nan_to_num(rB, nan=-999) >= np.nan_to_num(o["roi_B"], nan=1e9)
        maxB.append(float(np.nanmax(np.where(nB >= 30, rB, np.nan))))
        if it < 20:
            wp, wn, _ = wf_select(P2, S2, days); M = masks(days)
            wfr.append({k: 100 * wp[M[k]].sum() / max(wn[M[k]].sum(), 1) for k in ["s25", "A", "B"]})
    say(app, "placebo done")
    logrow(c, app, "summary", dict(legs=len(L), void_legs=int(void.sum()), ideas=len(ID), cells=len(P), cells_tried_B30=tried,
        pass_bar=int(ok.sum()), pass_bar_and_2526pos=int(ok25.sum()), pass_robust=int(robust.sum()),
        placebo_pass_mean=float(np.mean([a for a, b in plc])), placebo_pass_max=int(max(a for a, b in plc)),
        placebo_pass25_mean=float(np.mean([b for a, b in plc])), placebo_bestB_median=float(np.median(maxB)), placebo_bestB_max=float(max(maxB)),
        real_bestB=float(np.nanmax(np.where(o["n_B"] >= 30, o["roi_B"], np.nan))), shuffles=NSH, days=len(days)))
    # cells to db
    keep = np.where((o["n_B"] >= 30) & ((np.nan_to_num(o["roi_B"], nan=-999) > 0) | (np.nan_to_num(o["roi_A"], nan=-999) > 30)))[0]
    with c.cursor() as cur:
        with cur.copy("copy nba_research.x_deep_ideas_cells(run,app,scope,idea,struct,ns,m) from stdin") as cp:
            for i in keep:
                sc, st, ns, j = meta[i]; m = row(o, i)
                m.update(placebo_p=round(float(better[i]) / NSH, 3), bar=bool(ok[i]), bar25=bool(ok25[i]), robust=bool(robust[i]))
                cp.write_row([RUN, app, sc, ID[j][0], st, ns, json.dumps(m)])
    # finalists: robust + 25/26 positive first, then by min margin over the bar
    marg = np.minimum(np.nan_to_num(o["roi_A"], nan=-999) - 30, np.nan_to_num(o["roi_B"], nan=-999) - 45)
    rank = np.lexsort((-marg, -(robust.astype(int) * 2 + ok25.astype(int) * 3 + ok.astype(int) * 4)))
    seen = set(); fin = []
    for i in rank:
        sc, st, ns, j = meta[i]
        if (ID[j][0], st) in seen or o["n_B"][i] < 30: continue
        seen.add((ID[j][0], st)); fin.append(i)
        if len(fin) >= 25: break
    M = masks(days)
    for i in fin:
        sc, st, ns, j = meta[i]
        size = int(st[:-1]); idx, ii, dd, k = Bs[sc][size]
        sel = idx[(ii == j) & (k < ns) & M["cur"][dd]]
        legs = sel.ravel()
        pc = collections.Counter(L.pid.values[legs]); gc = collections.Counter(zip(L.d.values[legs], L.game.values[legs])); pr = collections.Counter(L.prop.values[legs])
        p5, p95, p45, p0 = boot(P[i, M["B"]], S[i, M["B"]]); c5, c95, _, c0 = boot(P[i, M["cur"]], S[i, M["cur"]])
        m = row(o, i); m.update(scope=sc, idea=ID[j][0], struct=st, ns=ns, bar=bool(ok[i]), bar25=bool(ok25[i]), robust=bool(robust[i]),
            placebo_p=round(float(better[i]) / NSH, 3), boot_B_p5=R(p5), boot_B_p95=R(p95), boot_B_prob_gt45=round(p45, 2), boot_cur_p5=R(c5), boot_cur_prob_pos=round(c0, 2),
            top_player_leg_pct=R(100 * max(pc.values()) / len(legs)) if len(legs) else None, top_prop_pct=R(100 * max(pr.values()) / len(legs)) if len(legs) else None,
            max_game_legs_day=int(max(gc.values())) if gc else 0, under_pct=R(100 * float((~L.over.values[legs]).mean())) if len(legs) else None,
            void_pct=R(100 * float(void[legs].mean())) if len(legs) else None, unconfirmed_payout=app in ("sleeper", "fliff", "betr") or (app == "prizepicks" and sc != "reg"))
        logrow(c, app, "finalist", m)
        with c.cursor() as cur:
            with cur.copy("copy nba_research.x_deep_ideas_series(run,app,kind,name,d,profit,n) from stdin") as cp:
                for t, d in enumerate(days):
                    if S[i, t] > 0: cp.write_row([RUN, app, "finalist", f"{sc}|{ID[j][0]}|{st}|x{ns}", d, float(P[i, t]), float(S[i, t])])
    # walk-forward + profiles
    def rep(name, cls, kind):
        wp, wn, pick = wf_select(P, S, days, cls)
        m = dict(name=name)
        for k in ["s25", "A", "B", "B1", "B2", "cur"]:
            m["roi_" + k] = R(100 * wp[M[k]].sum() / wn[M[k]].sum()) if wn[M[k]].sum() else None; m["n_" + k] = int(wn[M[k]].sum())
        x = wp[M["cur"]]; cs = np.cumsum(x); m["maxdd"] = R((np.maximum(np.maximum.accumulate(cs), 0) - cs).max()); m["losing_pct"] = R(100 * (x < 0).sum() / max((wn[M["cur"]] > 0).sum(), 1))
        run = best = 0
        for v, s in zip(x, wn[M["cur"]]):
            run = run + 1 if v < 0 else (0 if s > 0 else run); best = max(best, run)
        m["run"] = best
        top = np.argsort(-wp[M["B"]])[:3]; m["roi_Bex3"] = R(100 * (wp[M["B"]].sum() - wp[M["B"]][top].sum()) / max(wn[M["B"]].sum() - wn[M["B"]][top].sum(), 1))
        m["distinct_picks"] = len(set(pick[pick >= 0]))
        last = [meta[p] for p in pick[-1:] if p >= 0]
        m["current_pick"] = f"{last[0][0]}|{ID[last[0][3]][0]}|{last[0][1]}|x{last[0][2]}" if last else None
        logrow(c, app, kind, m)
        with c.cursor() as cur:
            with cur.copy("copy nba_research.x_deep_ideas_series(run,app,kind,name,d,profit,n) from stdin") as cp:
                for t, d in enumerate(days):
                    if wn[t] > 0: cp.write_row([RUN, app, kind, name, d, float(wp[t]), float(wn[t])])
    rep("global", None, "walkforward")
    for k in ["B", "A", "s25"]:
        logrow(c, app, "walkforward_placebo", dict(period=k, mean=float(np.mean([w[k] for w in wfr])), max=float(max(w[k] for w in wfr)), n=len(wfr)))
    for name, cls in prof.items():
        cnt = collections.Counter(int(x) for x in cls)
        rep(name, cls, "profile_walkforward")
        logrow(c, app, "profile_days", dict(name=name, days_per_class={str(k): v for k, v in sorted(cnt.items())}))

def main():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout = 0")
    ddl(c)
    X = load_ctx(c)
    for app in APPS:
        try:
            c.execute("delete from nba_research.x_deep_ideas_cells where run=%s and app=%s", (RUN, app))
            c.execute("delete from nba_research.x_deep_ideas_series where run=%s and app=%s", (RUN, app))
            c.execute("delete from nba_research.x_deep_ideas_log where run=%s and app=%s", (RUN, app))
            run_app(c, X, app)
        except Exception:
            say("FAIL", app, traceback.format_exc())
            logrow(c, app, "fail", dict(err=traceback.format_exc()[-1500:]))
if __name__ == "__main__": main()
