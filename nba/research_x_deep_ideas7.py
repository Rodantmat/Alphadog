#!/usr/bin/env python3
"""P7: the sourced ideas (RERUN_ONLINE) and variants on PRE-TIP inputs only. READ-ONLY on production.
Legs = decision-window snapshot of each app (real line, real multiplier/price). Rankings = game logs before the date,
window book prices, morning game lines, BUILD-anchor injury report. No board_roi / legs_graded / rebuilt score anywhere.
Writes only nba_research.x_deep_ideas_* (run='p7')."""
import os, sys, json, bisect, collections, math, datetime as dt, traceback
import numpy as np, pandas as pd, psycopg
D = dt.date.fromisoformat
NSH = int(os.environ.get("NSH", "30"))
APPS = os.environ.get("APPS", "underdog,prizepicks,sleeper,fliff,betr").split(",")
RUN = os.environ.get("RUN", "p7")
P25 = (D("2025-10-21"), D("2026-04-12")); PA = (D("2026-10-20"), D("2026-11-08")); PB = (D("2026-11-09"), D("2026-12-21"))
PB1 = (D("2026-11-09"), D("2026-11-30")); PB2 = (D("2026-12-01"), D("2026-12-21"))
MONTHS = [("2025-10-21","2025-11-01"),("2025-11-01","2025-12-01"),("2025-12-01","2026-01-01"),("2026-01-01","2026-02-01"),("2026-02-01","2026-03-01"),
          ("2026-03-01","2026-04-13"),("2026-10-20","2026-11-09"),("2026-11-09","2026-12-01"),("2026-12-01","2026-12-22")]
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


BOOKS = ["fanduel","draftkings","betmgm","betrivers","betonlineag","bovada","williamhill_us","fanatics","pinnacle","circasports","novig","prophetx"]
EAST = set("ATL BOS BKN CHA CHI CLE DET IND MIA MIL NYK ORL PHI TOR WAS".split()); WEST = set("DAL DEN GSW HOU LAC LAL MEM MIN NOP OKC PHX POR SAC SAS UTA".split())
def devig(B):
    po, pu = B.po.values.astype(float), B.pu.values.astype(float)
    io = np.where(po < 0, -po/(-po+100.0), 100.0/(po+100.0)); iu = np.where(pu < 0, -pu/(-pu+100.0), 100.0/(pu+100.0))
    B["p"] = io/(io+iu); return B[(io+iu > 0.98) & (io+iu < 1.25)]

def load_ctx(c):
    X = type("C",(),{})()
    nm = q(c, "select player_id, norm_name from nba_ref.player_name_map")
    pid_all = [str(a).replace("nba_","") for a in nm.player_id]
    g = q(c, """select replace(player_id,'nba_','') pid, game_date d, game_id::text game_id, team_id::text team_id, matchup, min::float8 min, pts::float8 pts, reb::float8 reb, ast::float8 ast, fg3m::float8 fg3m,
        stl::float8 stl, blk::float8 blk, tov::float8 tov, fga::float8 fga, fta::float8 fta, oreb::float8 oreb from nba_stats.player_game_log where game_date>=date '2024-10-01' and game_date<=date '2026-12-21' order by 1,2""")
    g = g.drop_duplicates(["pid","d"])
    for k in ["min","pts","reb","ast","fg3m","stl","blk","tov","fga","fta","oreb"]: g[k] = g[k].astype(float).fillna(0)
    X.log = {}
    for pid, s in g.groupby("pid", sort=False):
        X.log[pid] = dict(d=list(s.d), team=list(s.team_id), home=["vs" in str(m) for m in s.matchup], opp=[str(m).split()[-1] for m in s.matchup],
                          abbr=[str(m).split()[0] for m in s.matchup], **{k: s[k].values for k in ["min","pts","reb","ast","fg3m","stl","blk","tov","fga","fta","oreb"]})
    have = set(g.pid); X.pid_of = {}
    for p, n in zip(pid_all, nm.norm_name):
        k = "".join(ch for ch in str(n).lower() if ch.isascii() and ch.isalpha())
        if k not in X.pid_of or p in have: X.pid_of[k] = p
    X.teamdays = collections.defaultdict(set); X.tg = {}
    for d, t, gid, m in zip(g.d, g.team_id, g.game_id, g.matchup):
        X.teamdays[t].add(d); X.tg[(d,t)] = (str(gid), "vs" in str(m), str(m).split()[0], str(m).split()[-1])
    X.teamdays = {t: sorted(v) for t, v in X.teamdays.items()}
    cols = ["pts","reb","ast","fg3m","stl","blk","tov","fga","fta","oreb"]
    tt = g.groupby(["game_id","team_id","d"], as_index=False)[cols].sum()
    tt["poss"] = tt.fga + .44*tt.fta - tt.oreb + tt.tov
    opp = tt.merge(tt, on=["game_id","d"], suffixes=("","_o")); opp = opp[opp.team_id != opp.team_id_o].sort_values("d")
    X.allow = {t: (list(s.d), {k: s[k+"_o"].values for k in cols}) for t, s in opp.groupby("team_id")}
    X.pace = {t: (list(s.d), ((s.poss+s.poss_o)/2).values) for t, s in opp.groupby("team_id")}
    X.lg = {k: float(tt[k].mean()) for k in cols}; X.lgpace = float(tt.poss.mean())
    say("injuries")
    inj = q(c, """select game_date d, player_name, status from nba_research.x_online_inj_t where anchor='BUILD' and game_date>=date '2025-10-01' and asof_ts::timestamptz < first_tip_ts::timestamptz""")
    X.inj = {}
    for d, n, s in zip(inj.d, inj.player_name, inj.status):
        a = str(n)
        if "," in a: a = " ".join(reversed([z.strip() for z in a.split(",",1)]))
        X.inj[(d, "".join(ch for ch in a.lower() if ch.isascii() and ch.isalpha()))] = str(s).lower()
    X.vac = collections.defaultdict(float); X.outs = collections.defaultdict(list)
    for (d, n), s in X.inj.items():
        if not s.startswith(("out","doubt")): continue
        pid = X.pid_of.get(n); L = X.log.get(pid)
        if not L: continue
        i = bisect.bisect_left(L["d"], d)
        if i < 3 or (d - L["d"][i-1]).days > 25: continue
        m = float(np.mean(L["min"][max(0,i-10):i]))
        if m >= 15: X.vac[(d, L["team"][i-1])] += m; X.outs[(d, L["team"][i-1])].append((m, pid))
    # regulars (>=28 min) per team, to detect a returning star
    X.stars = collections.defaultdict(set)
    for pid, L in X.log.items():
        for i in range(10, len(L["d"])):
            if np.mean(L["min"][i-10:i]) >= 28: X.stars[L["team"][i]].add(pid)
    say("game lines")
    gl = q(c, """with x as (select s.game_date d, m.game_id, s.commence_time, s.market, s.outcome, s.home_team, s.point::float pt
        from nba_market.game_lines_snapshots s join nba_market.event_game_map m on m.event_id=s.event_id
        where s.snapshot_label='morning' and s.game_date>=date '2025-10-01' and s.market in ('totals','spreads'))
        select d, game_id, min(commence_time)::timestamptz tip, avg(pt) filter (where market='totals' and outcome='Over') total,
        avg(pt) filter (where market='spreads' and outcome=home_team) hspread from x group by 1,2""")
    X.gl = {str(gid): (t, h, tip) for gid, t, h, tip in zip(gl.game_id, gl.total, gl.hspread, gl.tip)}
    frames = []; apps = []; morn = []
    for a, b in MONTHS:
        B = q(c, f"""with r as (select distinct on (game_date, bookmaker, market_key, player, line, side) game_date d, bookmaker bk, market_key mk, player, line::float8 line, side, price::float8 price
              from nba_market.board_snapshots where snapshot_label='window' and game_date>=%s and game_date<%s and bookmaker = any(%s) and price is not null and line is not null
              and snapshot_ts::timestamptz < nullif(commence_time::text,'')::timestamptz order by game_date, bookmaker, market_key, player, line, side, snapshot_ts desc)
            select d, {NORM.format('player')} pn, replace(mk,'_alternate','') mk, line, bk, max(price) filter (where side='Over') po, max(price) filter (where side='Under') pu from r group by 1,2,3,4,5""", (a, b, BOOKS))
        B = B.dropna(subset=["po","pu"])
        if len(B):
            B = devig(B); key = ["d","pn","mk","line"]
            A = B.groupby(key).p.agg(["median","std","count"]).reset_index()
            for bk, col in [("fanduel","p_fd"),("draftkings","p_dk")]:
                A = A.merge(B[B.bk == bk].groupby(key).p.median().rename(col).reset_index(), on=key, how="left")
            sh = B[B.bk.isin(["fanduel","draftkings","betonlineag","pinnacle","circasports"])]
            A = A.merge(sh.groupby(key).p.mean().rename("p_sh").reset_index(), on=key, how="left")
            frames.append(A)
        W = q(c, f"""select distinct on (game_date, bookmaker, player, market_key, side, line) game_date d, bookmaker app, {NORM.format('player')} pn, market_key mk, side, line::float8 line, multiplier::float8 mult, price::float8 price
              from nba_market.board_snapshots where snapshot_label='window' and game_date>=%s and game_date<%s and bookmaker in ('underdog','prizepicks','sleeper','fliff','betr','betr_us_dfs') and line is not null
              and snapshot_ts::timestamptz < nullif(commence_time::text,'')::timestamptz order by game_date, bookmaker, player, market_key, side, line, snapshot_ts desc""", (a, b))
        apps.append(W)
        M = q(c, f"""select distinct on (game_date, bookmaker, player, market_key) game_date d, bookmaker app, {NORM.format('player')} pn, market_key mk, line::float8 mline0
              from nba_market.board_snapshots where snapshot_label='morning' and game_date>=%s and game_date<%s and bookmaker in ('underdog','prizepicks','sleeper','fliff','betr','betr_us_dfs') and line is not null
              and market_key not like '%%alternate%%' and side='Over' order by game_date, bookmaker, player, market_key, snapshot_ts""", (a, b))
        morn.append(M)
        say("loaded", a, "books", len(B), "app rows", len(W), "morning", len(M))
    X.bk = pd.concat(frames, ignore_index=True).rename(columns={"median":"p_med","std":"p_sd","count":"nbk"})
    W = pd.concat(apps, ignore_index=True); W["app"] = W.app.replace({"betr_us_dfs":"betr"})
    base = W.mk.str.replace("_alternate","",regex=False); W["prop"] = base.map(MKI); W["alt"] = W.mk.str.contains("_alternate")
    W = W.dropna(subset=["prop"]); W = W[W["prop"].isin(STAT)]
    um = {p: X.pid_of.get(p) for p in W.pn.unique()}; W["pid"] = W.pn.map(um); W = W.dropna(subset=["pid"])
    W = W.drop_duplicates(["app","d","pid","prop","side","line"])
    X.W = W.reset_index(drop=True)
    M = pd.concat(morn, ignore_index=True); M["app"] = M.app.replace({"betr_us_dfs":"betr"}); M["mk"] = M.mk
    X.morn = M.drop_duplicates(["app","d","pn","mk"])
    reg = W[~W.alt]
    X.appl = collections.defaultdict(dict)
    for d, p, pr, a, l in reg.groupby(["d","pid","prop","app"]).line.median().reset_index()[["d","pid","prop","app","line"]].values:
        X.appl[(d,p,pr)][a] = float(l)
    main = X.bk[X.bk.nbk >= 2].copy(); main["dist"] = (main.p_med - .5).abs()
    X.main = main.sort_values("dist").drop_duplicates(["d","pn","mk"])[["d","pn","mk","line"]].rename(columns={"line":"mline"})
    return X

def legs(X, app):
    L = X.W[X.W.app == app].copy()
    if app in ("prizepicks","betr"): L = L[~L.alt]; L["mult"] = 1.0       # standard legs only; flat price, payout table
    elif app == "fliff":
        L = L[L.price.notna()]; pr = L.price.values.astype(float); L["mult"] = np.where(pr > 0, 1+pr/100.0, 1+100.0/np.maximum(-pr,1))
        L = L[(L.mult >= 1.25) & (L.mult <= 6)]
    else:
        L = L[L.mult.notna()]; L = L[(L.mult > (0.3 if app == "underdog" else 1.02)) & (L.mult < (25 if app == "underdog" else 10))]
    L["lt"] = np.where(L.alt, "alt", "regular")
    return L[["d","pid","pn","prop","side","line","lt","mult","alt"]].sort_values(["d","pid","prop","side","line"]).reset_index(drop=True)

def features(L, X, app):
    L["mk"] = L["prop"].map(MK)
    L = L.merge(X.bk, on=["d","pn","mk","line"], how="left").merge(X.main, on=["d","pn","mk"], how="left")
    m0 = X.morn[X.morn.app == app][["d","pn","mk","mline0"]]; L = L.merge(m0, on=["d","pn","mk"], how="left")
    over = L.side.str.lower().str.startswith("o").values; sg = np.where(over, 1.0, -1.0); n = len(L)
    for k in ["p_med","p_fd","p_dk","p_sh"]: L[k] = np.where(over, L[k], 1-L[k])
    L["gap"] = (L.mline - L.line)*sg
    L["mv"] = np.where(L.alt, np.nan, (L.line - L.mline0)*sg*-1)      # + = line moved in this side's favour since morning
    names = ["tr3","tr5","tr10","tr20","trs","trha","tropp","trrest","trmate","med10","ew5","ew10","mean","sd","streak","minl10","mintr","minsd","usg","rest","g4","g6","missed","gp",
             "home","total","spread","tt","tiph","vac","nout","ret","opp","pace","alt_","w2e","xgap","won","void_"]
    F = {k: np.full(n, np.nan) for k in names}
    team = np.full(n, "", dtype=object); game = np.full(n, "", dtype=object); own = np.full(n, "", dtype=object)
    cache = {}
    for i, (d, pid, pr, line, pn) in enumerate(zip(L.d, L.pid, L["prop"], L.line, L.pn)):
        G = X.log.get(pid)
        F["void_"][i] = 1; F["won"][i] = 0
        if G is None: continue
        j = bisect.bisect_left(G["d"], d)
        playing = j < len(G["d"]) and G["d"][j] == d
        if playing and G["min"][j] > 0:
            v = sum(G[s][j] for s in STAT[pr])
            if v != line: F["void_"][i] = 0; F["won"][i] = float(v > line) if over[i] else float(v < line)
        if j == 0: continue
        t = G["team"][j] if playing else G["team"][j-1]
        team[i] = t; tg = X.tg.get((d,t))
        own[i] = X.inj.get((d,pn), "")
        outs = X.outs.get((d,t), [])
        F["vac"][i] = X.vac.get((d,t), 0.0); F["nout"][i] = sum(1 for m, p in outs if m >= 20)
        o = None
        if tg:
            gid, home, me, oa_ = tg; game[i] = gid; F["home"][i] = home
            venue = me if home else oa_
            F["alt_"][i] = venue in ("DEN","UTA")
            gl = X.gl.get(gid)
            if gl:
                tot, hs, tip = gl
                if tot is not None and tot == tot: F["total"][i] = tot
                if hs is not None and hs == hs:
                    F["spread"][i] = abs(hs)
                    if tot is not None and tot == tot: F["tt"][i] = tot/2 - (hs if home else -hs)/2
                if tip is not None and tip == tip: F["tiph"][i] = (tip.hour - 5) % 24
            F["w2e"][i] = (me in WEST) and (not home) and (venue in EAST)
        k = (pid, pr, d)
        c = cache.get(k)
        if c is None:
            lo = max(0, j-30)
            vals = sum(G[s][lo:j] for s in STAT[pr]); mins = G["min"][lo:j]
            td = X.teamdays.get(t, []); a = bisect.bisect_left(td, d); prev = td[max(0,a-8):a]
            last = G["d"][j-1]
            season0 = D("2026-07-01") if d >= D("2026-07-01") else D("2025-07-01")
            gp = j - bisect.bisect_left(G["d"], season0)
            use = (G["fga"]+.44*G["fta"]+G["tov"])[lo:j]/np.maximum(mins,1)
            rest = (d - prev[-1]).days if prev else 9
            opp_ab = tg[3] if tg else None
            oa = pace = np.nan
            oid = None
            if tg:
                for tt_, v_ in ((tt2, X.tg.get((d,tt2))) for tt2 in X.teamdays):
                    if v_ and v_[0] == tg[0] and tt_ != t: oid = tt_; break
            if oid in X.allow:
                od, ov = X.allow[oid]; b = bisect.bisect_left(od, d)
                if b >= 5: oa = sum(float(np.mean(ov[s][max(0,b-10):b])) for s in STAT[pr])/sum(X.lg[s] for s in STAT[pr]) - 1
                pd_, pv = X.pace[oid]; b = bisect.bisect_left(pd_, d)
                pd2, pv2 = X.pace.get(t, ([], [])); b2 = bisect.bisect_left(pd2, d)
                if b >= 5 and b2 >= 5: pace = (float(np.mean(pv[max(0,b-10):b])) + float(np.mean(pv2[max(0,b2-10):b2])))/(2*X.lgpace) - 1
            restv = [(G["d"][x] - G["d"][x-1]).days if x else 9 for x in range(lo, j)]
            mate = None
            if outs:
                top = max(outs)[1]
                if top != pid: mate = set(X.log[top]["d"])
            ret = 0
            for sp in X.stars.get(t, ()):
                S = X.log[sp]; b = bisect.bisect_left(S["d"], d)
                if sp == pid or b == 0 or S["team"][b-1] != t: continue
                miss = sum(1 for x in prev if x > S["d"][b-1])
                if 2 <= miss and b >= 10 and np.mean(S["min"][b-10:b]) >= 28 and b < len(S["d"]) and S["d"][b] == d and not X.inj.get((d, ""), ""):
                    pass
                if 2 <= miss <= 8 and b >= 10 and np.mean(S["min"][b-10:b]) >= 28 and not any(p == sp for _, p in outs): ret = 1
            c = cache[k] = (vals, G["home"][lo:j], G["opp"][lo:j], np.array(restv), [G["d"][x] for x in range(lo,j)], opp_ab, mate,
                            float(mins[-10:].mean()), float(mins[-3:].mean()-mins[-10:].mean()), float(mins[-10:].std()), float(use[-3:].mean()-use[-10:].mean()),
                            rest, sum(1 for x in prev if (d-x).days <= 3), sum(1 for x in prev if (d-x).days <= 5), sum(1 for x in prev if x > last), gp, oa, pace, ret)
        vals, hm, opps, restv, ds, opp_ab, mate, F["minl10"][i], F["mintr"][i], F["minsd"][i], F["usg"][i], F["rest"][i], F["g4"][i], F["g6"][i], F["missed"][i], F["gp"][i], F["opp"][i], F["pace"][i], F["ret"][i] = c
        if len(vals) < 5: continue
        s = sg[i]; hit = ((vals - line)*s) > 0
        F["tr3"][i] = hit[-3:].mean(); F["tr5"][i] = hit[-5:].mean(); F["tr10"][i] = hit[-10:].mean(); F["tr20"][i] = hit[-20:].mean()
        ws = np.array([1.0 if x >= (D("2026-07-01") if d >= D("2026-07-01") else D("2025-07-01")) else .4 for x in ds]); F["trs"][i] = float((hit*ws).sum()/ws.sum())
        if tg:
            h = np.array(hm) == bool(tg[1])
            if h.sum() >= 3: F["trha"][i] = hit[h][-10:].mean()
            v_ = np.array([x == opp_ab for x in opps])
            if v_.sum() >= 2: F["tropp"][i] = hit[v_].mean()
            r_ = (np.minimum(restv, 3) == min(F["rest"][i], 3))
            if r_.sum() >= 4: F["trrest"][i] = hit[r_][-10:].mean()
        if mate is not None:
            w_ = np.array([x not in mate for x in ds])
            if w_.sum() >= 3: F["trmate"][i] = hit[w_].mean()
        sd = max(float(vals[-20:].std()), .8); F["sd"][i] = sd
        age = np.arange(len(vals))[::-1]
        for nm_, hl in (("ew5",5.0),("ew10",10.0)):
            w = .5**(age/hl); F[nm_][i] = s*(float((vals*w).sum()/w.sum()) - line)/sd
        F["med10"][i] = s*(float(np.median(vals[-10:])) - line)/sd
        F["mean"][i] = s*(float(vals[-30:].mean()) - line)/sd
        r = 0
        for h_ in hit[::-1]:
            if h_: r += 1
            else: break
        F["streak"][i] = r
        al = X.appl.get((d,pid,pr))
        if al:
            oth = [v for a, v in al.items() if a != app]
            if oth: F["xgap"][i] = (float(np.median(oth)) - line)*s
    for k, v in F.items(): L[k] = v
    L["void"] = L.void_.astype(bool); L["team"] = team; L["game"] = game; L["own"] = own; L["over"] = over
    L["linegz"] = L.gap/L.sd
    L["pnorm"] = 0.5*(1+np.vectorize(math.erf)(np.nan_to_num(L.ew10.values)/math.sqrt(2))); L.loc[L.ew10.isna(), "pnorm"] = np.nan
    return L.drop(columns=["void_"])

def history(L, app):
    """on-board records from STRICTLY earlier dates of this app's own window boards"""
    L = L.sort_values(["d","pid","prop","side","line"]).reset_index(drop=True)
    n = len(L); names = ["ob3","ob5","ob10","ob20","obs","dres","mres","bm14","bm30","lchg","lavg","pmv"]
    F = {k: np.full(n, np.nan) for k in names}
    hist = collections.defaultdict(list); res = collections.defaultdict(list); mres = collections.defaultdict(list); buck = collections.defaultdict(list); pl = collections.defaultdict(list)
    unit = L.mult.values if app in ("underdog",) else (L.mult.values if app in ("sleeper","fliff") else np.full(n, 3**.5))
    base = 3.5**.5 if app == "underdog" else 1.0
    for d, g in L.groupby("d", sort=True):
        today = {}
        for i, pid, pr, sd_, line, alt in zip(g.index, g.pid, g["prop"], g.side, g.line, g.alt):
            h = hist.get((pid,pr,sd_))
            if h:
                for nm_, k in (("ob3",3),("ob5",5),("ob10",10),("ob20",20)):
                    if len(h) >= min(k,5): F[nm_][i] = np.mean(h[-k:])
                if len(h) >= 5:
                    w = .5**(np.arange(len(h))[::-1]/10.0); F["obs"][i] = float((np.array(h)*w).sum()/w.sum())
            r = res.get(pid)
            if r and len(r) >= 8: F["dres"][i] = np.mean(r[-40:])
            r = mres.get(pid)
            if r and len(r) >= 8: F["mres"][i] = np.mean(r[-40:])
            if (pr,sd_) not in today:
                b = buck.get((pr,sd_), []); v_ = {}
                for nm_, days in (("bm14",14),("bm30",30)):
                    x = [(s_, c_) for dd, s_, c_ in b[-45:] if (d-dd).days <= days]; n_ = sum(a[1] for a in x)
                    v_[nm_] = sum(a[0] for a in x)/n_ if n_ >= 30 else np.nan
                today[(pr,sd_)] = v_
            for nm_, v_ in today[(pr,sd_)].items(): F[nm_][i] = v_
            p = pl.get((pid,pr))
            if p and not alt: F["lchg"][i] = line - p[-1]; F["lavg"][i] = line - float(np.mean(p[-10:]))
        gv = g[~g["void"]]
        first = gv.drop_duplicates(["pid","prop","side"])
        for i, pid, pr, sd_, won, pm, pn_ in zip(first.index, first.pid, first["prop"], first.side, first.won, first.p_med, first.pnorm):
            hist[(pid,pr,sd_)].append(won)
            if pm == pm: res[pid].append(won - pm)
            if pn_ == pn_: mres[pid].append(won - pn_)
        for (pr, sd_), s in gv.groupby(["prop","side"]):
            ret = s.won.values*unit[s.index.values]*base - 1
            buck[(pr,sd_)].append((d, float(ret.sum()), len(ret)))
        rg = g[~g.alt].groupby(["pid","prop"]).line.median()
        for k, v in rg.items(): pl[k].append(float(v))
    for k, v in F.items(): L[k] = v
    s = np.where(L.over.values, 1.0, -1.0)
    L["lchg"] = L.lchg*s*-1; L["lavg"] = L.lavg*s*-1      # + = today's line is friendlier to this side than before
    return L

# ------------------------------------------------------------------ own pre-tip model (walk-forward by month, no market input)
FEAT = ["tr5","tr10","tr20","trha","ew5","ew10","med10","mean","mintr","usg","opp","pace","g4","missed","home","vac","spread"]
def design(L):
    Z = [np.ones(len(L))]
    for k in FEAT:
        v = L[k].values.astype(float)
        if k in ("opp","pace","mintr","usg","home"): v = v*np.where(L.over.values,1,-1)
        v = np.clip(np.where(np.isnan(v), 0, v), -40, 80); Z.append(v/(30 if k=="vac" else 10 if k in ("spread","mintr") else 1))
    ov = L.over.values.astype(float); Z.append(ov)
    for p in ["points","rebounds","assists","threes_made","pra","pts_reb","pts_ast","reb_ast","steals","blocks","stocks","turnovers"]:
        m = (L["prop"].values == p).astype(float); Z += [m, m*ov]
    mm = L.mult.values
    return np.column_stack(Z)
def fit_models(Ls):
    """one model trained on the pooled underdog + prizepicks window legs of earlier months only"""
    T = pd.concat(Ls, ignore_index=True).drop_duplicates(["d","pid","prop","side","line"])
    T = T[(~T["void"]) & T.tr10.notna()].reset_index(drop=True)
    Z = design(T); y = T.won.values; mon = np.array([d.year*100+d.month for d in T.d]); W = {}
    for m in sorted(set(mon)) + [202701]:
        tr = mon < m
        if tr.sum() < 3000: continue
        b = np.zeros(Z.shape[1]); A = Z[tr]; yy = y[tr]
        for _ in range(8):
            p = 1/(1+np.exp(-np.clip(A@b,-20,20))); H = (A*(p*(1-p))[:,None]).T@A + 20*np.eye(len(b)); b += np.linalg.solve(H, A.T@(yy-p) - 20*b)
        W[m] = b
    return W
def apply_model(L, W):
    Z = design(L); mon = np.array([d.year*100+d.month for d in L.d]); p = np.full(len(L), np.nan)
    for m in set(mon):
        if m in W:
            k = mon == m; p[k] = 1/(1+np.exp(-np.clip(Z[k]@W[m],-20,20)))
    p[np.isnan(L.tr10.values)] = np.nan
    L["mod"] = p; return L

# ------------------------------------------------------------------ ideas: (code, name, rank key, mask, mode)
def nz(a, v=0.0): return np.where(np.isnan(a), v, a)
def ideas(L, app):
    c = {k: L[k].values.astype(float) for k in ["mult","line","p_med","p_fd","p_dk","p_sh","p_sd","nbk","gap","linegz","mv","tr3","tr5","tr10","tr20","trs","trha","tropp","trrest","trmate","med10","ew5","ew10","mean","sd","streak",
         "minl10","mintr","minsd","usg","rest","g4","g6","missed","gp","home","total","spread","tt","tiph","vac","nout","ret","opp","pace","alt_","w2e","xgap","ob3","ob5","ob10","ob20","obs","dres","mres","bm14","bm30","lchg","lavg","pnorm","mod"]}
    over = L.over.values; under = ~over; prop = L["prop"].values; own = L.own.values.astype(str)
    m = c["mult"]; p = c["p_med"]; h = c["mod"]; t10 = c["tr10"]
    fair = {"underdog": 1.0, "prizepicks": 1.0, "betr": 1.0, "sleeper": 1.0/1.808, "fliff": 1.0/1.85}[app]
    w = m*fair                                       # relative price of the leg
    dec = m*{"underdog": 3.5**.5, "prizepicks": 3**.5, "betr": 3**.5, "sleeper": 1.0, "fliff": 1.0}[app]   # decimal value of one leg
    tb = 1e-4*nz(p, .45) + 1e-5*nz(t10, .4)
    ev = lambda a: a*w
    consensus = np.where(np.isnan(p), h, p)
    R = {}
    R["R01 mkt"] = p; R["R02 mkt_fd"] = c["p_fd"]; R["R03 mkt_dk"] = c["p_dk"]; R["R04 mkt_weighted"] = c["p_sh"]; R["R05 mkt_ev"] = ev(p); R["R06 mkt_minus_be"] = p - 1/dec
    R["R07 min_model_mkt"] = np.minimum(h, p); R["R07b min_ev"] = ev(np.minimum(h,p)); R["R08 mean_model_mkt"] = .5*(h+p); R["R08b blend_ev"] = ev(.5*h+.5*p); R["R09 mkt75_model25"] = ev(.75*p+.25*h)
    R["R10 mkt_minus_model"] = p-h; R["R11 model_minus_mkt"] = h-p; R["R12 linegap_pts"] = c["gap"] + .01*nz(p,.5); R["R13 linegap_z"] = c["linegz"]; R["R14 book_agree"] = -c["p_sd"] + .001*nz(p); R["R15 book_count"] = c["nbk"] + nz(p)
    R["R16 model_x_mult"] = ev(h); R["R19 model_over_be"] = h*dec; R["R20 shrunk_trail"] = (t10*10+.5*8)/18 + tb; R["R22 rankavg"] = (nz(h,.5)+nz(p,.5)+nz(t10,.5)*.4+.3)/3; R["R22b rankavg_ev"] = ev(R["R22 rankavg"])
    R["R23 kelly"] = (consensus*dec-1)/np.maximum(dec-1, .05); R["R24 loggrowth"] = consensus*np.log1p(.05*(dec-1)) + (1-consensus)*np.log(.95)
    R["R25 normal_margin"] = c["pnorm"]; R["R25b normal_ev"] = ev(c["pnorm"]); R["R21 model"] = h
    for k, nm_ in (("ob3","T01 onboard3"),("ob5","T01 onboard5"),("ob10","T01 onboard10"),("ob20","T01 onboard20"),("obs","T02 onboard_wtd"),("tr5","T03 last5"),("tr10","T03 last10"),("tr20","T03 last20"),("trs","T02b season_wtd_games"),
                   ("trha","T04 homeaway"),("tropp","T05 vs_opp"),("trrest","T06 same_rest"),("trmate","T07 mate_out"),("med10","T08 median10"),("ew5","T09 ewma5"),("ew10","T09 ewma10"),("mean","T10 mean"),
                   ("dres","T15 player_vs_mkt"),("mres","T16 player_vs_model"),("lchg","T18 line_change"),("lavg","T19 line_vs_avg"),("bm14","T13 bucket14"),("bm30","T13 bucket30")):
        R[nm_] = c[k] + tb; R[nm_ + "_ev"] = ev(np.clip(.5 + (c[k]-.5 if k[:2] in ("ob","tr") else c[k]*.1), .02, .98)) + tb
    BASE = [("mktev", ev(np.where(np.isnan(p), np.nan, p))), ("modev", ev(h)), ("blendev", ev(.5*h+.5*consensus))]
    F = {}
    def f(n, mask): F[n] = np.asarray(mask, bool)
    for t in (.50,.52,.54,.56,.58): f(f"L01 mkt>={t}", nz(p) >= t)
    for a in (.52,.55):
        for t in (.6,.7):
            f(f"L02 mkt>={a}&tr10>={t}", (nz(p) >= a) & (nz(t10) >= t))
    v1 = nz(h) >= .54; v2 = nz(p) >= .53; v3 = nz(t10) >= .6
    f("L03 vote2of3", (v1.astype(int)+v2+v3) >= 2); f("L03 vote3of3", v1 & v2 & v3)
    s = nz(c["spread"], 5); tot = nz(c["total"], 228); tt = nz(c["tt"], 114)
    for t in (8,10,12): f(f"L04 veto_over_spread>={t}", ~(over & (s >= t))); f(f"L04b under_spread>={t}", under & (s >= t))
    f("L05 small_spread<4", s < 4); f("L05b small_spread_over", over & (s < 6))
    q1, q2 = np.nanquantile(c["total"], [1/3, 2/3]) if np.isfinite(c["total"]).any() else (224, 234)
    f("L06 hitotal_over", over & (tot >= q2)); f("L06 lototal_under", under & (tot <= q1)); f("L06 hitotal_under", under & (tot >= q2)); f("L06 lototal_over", over & (tot <= q1))
    f("L07 teamtot_hi_over", over & (tt >= 118)); f("L07 teamtot_lo_under", under & (tt <= 110))
    r = nz(c["rest"], 2); g4 = nz(c["g4"]); g6 = nz(c["g6"])
    f("L08 b2b_under", under & (r <= 1)); f("L08 b2b_over", over & (r <= 1)); f("L08 3in4_under", under & (g4 >= 2)); f("L08 4in6_under", under & (g6 >= 3)); f("L08 no_b2b", r > 1); f("L09 rest>=3", r >= 3); f("L09 rest>=3_over", over & (r >= 3))
    v = nz(c["vac"])
    f("L10 benef_over_vac28", over & (v >= 28)); f("L10 benef_over_vac50", over & (v >= 50)); f("L11 veto_under_vac28", ~(under & (v >= 28))); f("L11b under_no_vac", under & (v < 15)); f("L12 two_out_over", over & (nz(c["nout"]) >= 2)); f("L12 two_out_under", under & (nz(c["nout"]) >= 2)); f("L12 no_outs", v < 15)
    f("L13 return_star_under", under & (nz(c["ret"]) >= 1)); f("L13 return_star_veto_over", ~(over & (nz(c["ret"]) >= 1)))
    qn = np.char.startswith(own, "question"); prb = np.char.startswith(own, "prob"); od = np.char.startswith(own, "out") | np.char.startswith(own, "doubt")
    f("L14 veto_q_d", ~(qn | od)); f("L14 own_probable", prb); f("L14 unlisted", own == "")
    f("L15 return_under", under & (nz(c["missed"]) >= 3)); f("L15b veto_return", nz(c["missed"]) < 2)
    mt = nz(c["mintr"]); f("L16 min_up_over", over & (mt >= 3)); f("L16 min_dn_under", under & (mt <= -3)); f("L16 min_stable", nz(c["minsd"], 9) < 4)
    ug = nz(c["usg"]); f("L18 usage_up_over", over & (ug >= .04)); f("L18 usage_dn_under", under & (ug <= -.04))
    al = nz(c["alt_"]) > 0; f("L19 altitude_under_rebpts", under & al & np.isin(prop, ["rebounds","points","pra","pts_reb"])); f("L20 west_to_east_under", under & (nz(c["w2e"]) > 0))
    tip = nz(c["tiph"], 19); f("L21 early_tip", tip < 17); f("L21b late_tip", tip >= 21)
    ng = L.drop_duplicates(["d","game"]).groupby("d").size(); slate = L.d.map(ng).values
    f("L22 big_slate", slate >= 10); f("L22b small_slate", slate <= 5)
    op = nz(c["opp"]); f("L24 opp_soft_over", over & (op >= .04)); f("L24 opp_tough_under", under & (op <= -.04))
    pc = nz(c["pace"]); f("L25 fast_over", over & (pc >= .02)); f("L25 slow_under", under & (pc <= -.02))
    ln = c["line"]; low = (ln <= 2.5) & np.isin(prop, ["rebounds","assists","threes_made"])
    f("L26 low_line_under", under & low); f("L26b low_line_over_veto", ~(over & low)); f("L27 high_line_under", under & (ln >= 20)); f("L28 half_lines", (ln % 1) != 0); f("L28b integer_lines", (ln % 1) == 0)
    if app in ("underdog","sleeper","fliff"):
        f("L29 mult_low", w < .93); f("L29 mult_std", (w >= .93) & (w <= 1.08)); f("L29 mult_high", w > 1.08)
    xg = nz(c["xgap"]); f("L30 xapp_easier>=.5", xg >= .5); f("L30 xapp_easier>=1", xg >= 1); f("L31 xapp_harder_veto", ~(xg < 0))
    mv = nz(c["mv"]); f("L32 moved_favour", mv > 0); f("L33 moved_against_veto", ~(mv < 0)); f("L33b moved_against_only", mv < 0)
    wd = np.array([d.weekday() for d in L.d]); f("L34 weekend", wd >= 5); f("L34 midweek", wd < 4)
    gp = nz(c["gp"], 30); f("L35 early_season", gp < 10); f("L35 established", gp >= 10)
    g_ = nz(c["gap"]); f("R12f line_beats_mkt>=.5", g_ >= .5); f("R12f line_beats_mkt>=1", g_ >= 1)
    f("R14f books_agree", nz(c["p_sd"], 9) < .02); f("R14f books_disagree", nz(c["p_sd"]) > .035); f("R15f books>=4", nz(c["nbk"]) >= 4)
    for t in (1.0, 1.04, 1.08): f(f"C20 leg_mktev>={t}", nz(p)*dec >= t)
    for t in (.6,.7,.8): f(f"T03f tr10>={t}", nz(t10) >= t)
    f("T12 fade_streak", nz(c["streak"]) < 5); f("T11 streak>=3", nz(c["streak"]) >= 3); f("T14 drop_neg_bucket", nz(c["bm14"]) >= 0); f("T14b pos_bucket30", nz(c["bm30"], -1) > 0); f("T17 stable_minutes", nz(c["minsd"], 9) < 5)
    for pr_ in ["points","rebounds","assists","threes_made","steals","blocks","turnovers"]: f(f"C01 only_{pr_}", prop == pr_)
    f("C01 only_combos", np.isin(prop, ["pra","pts_reb","pts_ast","reb_ast"])); f("C01 only_stocks", prop == "stocks")
    out = [(k.split()[0], k, v_, np.ones(len(L), bool), "one") for k, v_ in R.items()]
    for fn, mask in F.items():
        for rn, rk in BASE: out.append((fn.split()[0], f"{fn}|{rn}", rk, mask, "one"))
        for sn, sm in (("over", over), ("under", under)):
            out.append((fn.split()[0], f"{fn}|{sn}|blendev", BASE[2][1], mask & sm, "one"))
    for rn, rk in BASE + [("mkt", p), ("last10", t10 + tb)]:
        A = np.ones(len(L), bool)
        for code, nm_, mask, mode in (("C02","mixed_props",A,"prop"),("C03","all_under",under,"one"),("C04","all_over",over,"one"),("C05","balanced",A,"bal"),("C06","team_over_stack",over,"team"),
                  ("C07","game_stack_hitotal",tot >= 232,"stack"),("C07b","game_stack",A,"stack"),("C08","opp_rebounders",prop == "rebounds","stack"),("C09","one_per_game",A,"game"),("C11","anchor_plus_prob",A,"anchor"),
                  ("C13","max2_per_game",A,"g2"),("C14","max_prop40",A,"p40"),("C17","disjoint_slips",A,"disj"),("C12","player_cap1",A,"disj")):
            if code == "C12": continue
            out.append((code, f"{code} {nm_}|{rn}", rk, mask, mode))
        if app == "underdog": out.append(("C19", f"C19 lower_plus_higher|{rn}", rk, w != 1, "lohi"))
    anchor_prob = np.where(np.isnan(consensus), h, consensus)
    return out, anchor_prob, w

# ------------------------------------------------------------------ payouts
def tables(app):
    if app == "underdog":            # owner rule: Power 2 only, Flex above 2 (table: build_ud_slip_engine probe)
        P = {2:{2:3.5}}; Fx = {3:{3:3.25,2:1.09}, 4:{4:7.2,3:1.4}, 5:{5:10.0,4:2.5}, 6:{6:25.0,5:2.6,4:.25}}
    elif app == "sleeper":           # payout = product of leg multipliers; flex shares unconfirmed
        P = {n:{n:1.0} for n in range(2,7)}; Fx = {3:{3:.5,2:.167},4:{4:.5,3:.15},5:{5:.5,4:.1},6:{6:.57,5:.071}}
    elif app == "fliff":             # parlay = product of decimal prices; no flex
        P = {n:{n:1.0} for n in range(2,7)}; Fx = {}
    elif app == "betr": P = {2:{2:3.0},3:{3:6.0},4:{4:10.0}}; Fx = {}
    else:
        P = {n:{n:x} for n,x in {2:3.0,3:6.0,4:10.0,5:20.0,6:37.5}.items()}
        Fx = {3:{3:3.0,2:1.0}, 4:{4:6.0,3:1.5}, 5:{5:10.0,4:2.0,3:.4}, 6:{6:25.0,5:2.0,4:.4}}
    out = {}
    for kind, src in (("P",P),("F",Fx)):
        for n in src:
            T = np.zeros((7,7))
            for n2 in range(2, n+1):
                tab = src[n] if n2 == n else (Fx[n2] if kind == "F" and n2 in Fx else P.get(n2, {}))
                for h, x in tab.items(): T[n2,h] = x
            out[(n,kind)] = T
    return out

NSLOTS = (1,3,6,10)
def build(L, ID, sizes, days, anchor_p):
    dayix = {d:i for i,d in enumerate(days)}; di = L.d.map(dayix).values
    valid = (L.team.values != "") & (L.game.values != "")
    obd = [np.where((di == i) & valid)[0] for i in range(len(days))]
    pid = L.pid.values; team = L.team.values; game = L.game.values; prop = L["prop"].values; over = L.over.values; mu = L.mult.values
    res = {s: ([],[],[],[],[]) for s in sizes}
    for ii, (code, name, key, mask, mode) in enumerate(ID):
        for dd, ix in enumerate(obd):
            if not len(ix): continue
            sel = ix[mask[ix] & ~np.isnan(key[ix])]
            if len(sel) < 2: continue
            srt = sel[np.argsort(-key[sel], kind="stable")]
            if len(srt) > 400: srt = srt[:400]
            cand = [(int(j), pid[j], team[j], game[j], prop[j], bool(over[j]), mu[j]) for j in srt]
            byp = None
            for size in sizes:
                sets = []; pc = {}; nq = len({c[1] for c in cand})
                cap = 1 if mode == "disj" else 2
                for k in range(10):
                    cur = []; ts = set(); ps = set(); gc = {}; prc = {}
                    def ok(c):
                        _, p_, t_, g_, pr_, ov_, m_ = c
                        if p_ in ps or pc.get(p_,0) >= cap: return False
                        if t_ in ts and mode != "team": return False
                        if mode == "game" and gc.get(g_,0) >= 1: return False
                        if mode in ("g2","team") and gc.get(g_,0) >= 2: return False
                        if mode == "prop" and pr_ in prc: return False
                        if mode == "p40" and prc.get(pr_,0) >= max(1, int(.4*size+.5)): return False
                        if mode == "bal" and sum(1 for x in cur if x[5] == ov_) >= (size+1)//2: return False
                        if mode == "lohi" and sum(1 for x in cur if (x[6] > 1) == (m_ > 1)) >= (size+1)//2: return False
                        if sets and any(len((ps|{p_}) & u) > 1 for u in sets): return False
                        return True
                    def add(c):
                        cur.append(c); ps.add(c[1]); ts.add(c[2]); gc[c[3]] = gc.get(c[3],0)+1; prc[c[4]] = prc.get(c[4],0)+1
                    if mode in ("stack","team"):
                        for a in cand:
                            if not ok(a): continue
                            for b in cand:
                                if b[3] != a[3] or b[1] == a[1] or pc.get(b[1],0) >= cap: continue
                                if (b[2] == a[2]) != (mode == "team"): continue
                                if any(len({a[1],b[1]} & u) > 1 for u in sets): continue
                                add(a); add(b); break
                            if cur: break
                        if not cur: break
                        if mode == "team" and size < 3: break       # slips need two teams
                        if mode == "team":
                            t0 = cur[0][2]
                            for c_ in cand:
                                if c_[2] != t0 and ok(c_): add(c_); break
                            if len({x[2] for x in cur}) < 2: break
                    if mode == "anchor":
                        for a in cand:
                            if ok(a): add(a); break
                        if byp is None: byp = sorted(cand, key=lambda c_: -np.nan_to_num(anchor_p[c_[0]]))
                        for c_ in byp:
                            if len(cur) >= size: break
                            if ok(c_): add(c_)
                    else:
                        for c_ in cand:
                            if len(cur) >= size: break
                            if ok(c_): add(c_)
                    if len(cur) != size: break
                    if len({x[2] for x in cur}) < 2: break
                    sets.append(set(ps))
                    for c_ in cur: pc[c_[1]] = pc.get(c_[1],0)+1
                    R = res[size]; R[0].append([c_[0] for c_ in cur]); R[1].append(ii); R[2].append(dd); R[3].append(k); R[4].append(min(nq // (3*size), 10))
    return {s: (np.array(v[0], np.int32).reshape(-1,s), np.array(v[1], np.int32), np.array(v[2], np.int32), np.array(v[3], np.int16), np.array(v[4], np.int16)) for s, v in res.items()}

class G_:
    pass
def prep(L, B, app):
    """per size: same-game factor"""
    game = pd.factorize(L.game)[0]; same = {}
    for s, v in B.items():
        idx = v[0]
        if app == "underdog" and len(idx):
            gm = np.sort(game[idx], 1); same[s] = np.where((np.diff(gm,axis=1) == 0).any(1), .95, 1.0)
        else: same[s] = np.ones(len(idx))
    return same
def grade(B, same, T, won, void, mm, ev_leg, nidea, nday):
    P, S, meta = [], [], []
    sizes = sorted({s for s,_ in T})
    pnls = {}
    for (size, kind), tab in T.items():
        idx = B[size][0]
        if not len(idx): continue
        al = ~void[idx]; w = (won[idx] > .5) & al
        n2 = al.sum(1); hh = w.sum(1); mw = np.prod(np.where(w, mm[idx], 1.0), axis=1)
        pnls[(size,kind)] = np.where(n2 >= 2, tab[n2,hh]*mw*np.where(n2 >= 2, same[size], 1) - 1.0, 0.0)
    def emit(size, label, pnl, ns_list):
        idx, ii, dd, k, vol = B[size]; key = ii.astype(np.int64)*nday + dd
        for ns in ns_list:
            if ns == "vol": m = k < np.maximum(vol,1); st = np.ones(len(k))
            elif ns == "half": m = k < 10; st = np.where(k < 3, 1.0, .5)
            elif ns == "kelly":
                m = k < 6; e = np.prod(ev_leg[idx], axis=1); st = np.clip((e-1)/3+.25, .1, 1.0)
            else: m = k < ns; st = np.ones(len(k))
            P.append(np.bincount(key[m], (pnl*st)[m], nidea*nday).reshape(nidea,nday).astype(np.float32))
            S.append(np.bincount(key[m], st[m], nidea*nday).reshape(nidea,nday).astype(np.float32))
            meta.extend([(label, ns, i) for i in range(nidea)])
    for (size,kind), pnl in pnls.items():
        emit(size, f"{size}{kind}", pnl, NSLOTS + (("vol","half","kelly") if size in (2,3) else ()))
    for size in sizes:
        if (size,"P") in pnls and (size,"F") in pnls and size > 2:
            emit(size, f"{size}S(split)", .5*pnls[(size,"P")] + .5*pnls[(size,"F")], (3,))
            e = ev_leg[B[size][0]].min(1) if len(B[size][0]) else np.zeros(0)
            emit(size, f"{size}E(power if edge)", np.where(e > 1.04, pnls[(size,"P")], pnls[(size,"F")]), (3,))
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
    if tr.sum() < 20: tr = np.arange(len(days)) < 20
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


def passes(o, has25):
    ok = (np.nan_to_num(o["roi_A"], nan=-999) > 30) & (np.nan_to_num(o["roi_B"], nan=-999) > 45) & (o["n_A"] >= 12) & (o["n_B"] >= 30)
    ok25 = ok & ((np.nan_to_num(o["roi_s25"], nan=-999) > 0) if has25 else True)
    rob = ok25 & (np.nan_to_num(o["roi_B1"], nan=-999) > 0) & (np.nan_to_num(o["roi_B2"], nan=-999) > 0) & (o["roi_Bex3"] > 0) & (o["roi_ex3"] > 0)
    return ok, ok25, rob
def run_app(c, X, app, L, W):
    say("===", app)
    L = history(apply_model(L, W), app)
    L = L[L.d.map(lambda d: P25[0] <= d <= P25[1] or PA[0] <= d <= PB[1])].reset_index(drop=True)
    days = sorted(L.d.unique()); M = masks(days); has25 = int(M["s25"].sum()) > 40
    g = L[~L["void"]].copy(); g["per"] = np.where(g.d < D("2026-07-01"), "s25", np.where(g.d <= PA[1], "A", "B"))
    unit = g.mult * (3.5**.5 if app == "underdog" else (3**.5 if app in ("prizepicks","betr") else 1.0))
    g["ret"] = g.won*unit - 1
    logrow(c, app, "audit", dict(legs=len(L), void=int(L["void"].sum()), days=len(days), has25=has25,
        days_per={k: int(M[k].sum()) for k in ["s25","A","B"]}, hit={f"{p}|{'O' if o else 'U'}": round(float(x.won.mean()),3) for (p,o), x in g.groupby(["per","over"])},
        flat_leg_roi={p: round(float(x.ret.mean()),3) for p, x in g.groupby("per")}, market_cov=round(float(L.p_med.notna().mean()),3), model_cov=round(float(L["mod"].notna().mean()),3),
        morning_cov=round(float(L.mv.notna().mean()),3), lines_cov=round(float(L.total.notna().mean()),3),
        brier_model=round(float(((g["mod"]-g.won)**2).mean()),4), brier_mkt=round(float(((g.p_med-g.won)**2).mean()),4)))
    ID, anchor_p, w_ = ideas(L, app); say(app, "ideas", len(ID), "days", len(days), "legs", len(L))
    T = tables(app); sizes = sorted({s for s,_ in T})
    B = build(L, ID, sizes, days, anchor_p); say(app, "slips", sum(len(v[1]) for v in B.values()))
    mm = L.mult.values if app not in ("prizepicks","betr") else np.ones(len(L))
    dec = L.mult.values*{"underdog": 3.5**.5, "prizepicks": 3**.5, "betr": 3**.5, "sleeper": 1.0, "fliff": 1.0}[app]
    pm = np.where(np.isnan(L.p_med.values), L["mod"].values, L.p_med.values); ev_leg = np.nan_to_num(pm*dec, nan=.95)
    same = prep(L, B, app); won = L.won.values.astype(float); void = L["void"].values
    def G(wv):
        return grade(B, same, T, wv, void, mm, ev_leg, len(ID), len(days))
    P, S, meta = G(won); meta = [(st, ns, i) for st, ns, i in meta]; say(app, "cells", len(meta))
    o = metrics(P, S, days); ok, ok25, rob = passes(o, has25)
    marg = np.minimum(np.nan_to_num(o["roi_A"], nan=-999)-30, np.nan_to_num(o["roi_B"], nan=-999)-45)
    elig = (o["n_A"] >= 12) & (o["n_B"] >= 30)
    rng = np.random.default_rng(11)
    grp = L.groupby(["d","prop","side", np.digitize(L.mult.values, [.7,.85,.95,1.05,1.3,1.6,1.75,1.85,2.0,2.6,4.0])]).indices
    better = np.zeros(len(P), np.int16); betm = np.zeros(len(P), np.int16); plc = []; wfr = []
    Fd, prof = profiles(L, days)
    for it in range(NSH):
        w2 = won.copy()
        for ix in grp.values():
            a = ix[~void[ix]]
            if len(a) > 1: w2[a] = won[rng.permutation(a)]
        P2, S2, _ = G(w2)
        rA, _n = roi(P2, S2, M["A"]); rB, _n = roi(P2, S2, M["B"]); r25, _n = roi(P2, S2, M["s25"])
        m2 = np.where(elig, np.minimum(np.nan_to_num(rA, nan=-999)-30, np.nan_to_num(rB, nan=-999)-45), -999)
        k_ = (m2 > 0); k25 = k_ & ((np.nan_to_num(r25, nan=-999) > 0) if has25 else True)
        plc.append((int(k_.sum()), int(k25.sum()), float(m2.max())))
        better += (np.nan_to_num(rB, nan=-999) >= np.nan_to_num(o["roi_B"], nan=1e9))
        if it < 15:
            wp, wn, _p = wf_select(P2, S2, days); wfr.append({k: 100*wp[M[k]].sum()/max(wn[M[k]].sum(),1) for k in ["s25","A","B"]})
        del P2, S2
    say(app, "placebo done")
    pp = better/NSH
    logrow(c, app, "summary", dict(ideas=len(ID), codes=len({x[0] for x in ID}), cells=len(P), cells_eligible=int(elig.sum()), has25=has25,
        real_pass=int(ok.sum()), real_pass25=int(ok25.sum()), real_robust=int(rob.sum()), robust_p05=int((rob & (pp <= .05)).sum()),
        plc_pass_mean=float(np.mean([a for a,b,c_ in plc])), plc_pass_max=int(max(a for a,b,c_ in plc)), plc_pass25_mean=float(np.mean([b for a,b,c_ in plc])), plc_pass25_max=int(max(b for a,b,c_ in plc)),
        real_best_margin=float(np.max(np.where(elig, marg, -999))), plc_best_margin_median=float(np.median([c_ for a,b,c_ in plc])), plc_best_margin_max=float(max(c_ for a,b,c_ in plc)), shuffles=NSH))
    # per idea code: how many variants pass
    codes = np.array([ID[i][0] for _,_,i in meta])
    logrow(c, app, "by_code", {k: [int(((codes == k) & elig).sum()), int(((codes == k) & ok25).sum()), None if not ((codes == k) & elig).any() else round(float(marg[(codes == k) & elig].max()),1)] for k in sorted(set(codes))})
    keep = np.where(ok | rob)[0]
    keep = keep[np.argsort(-marg[keep])][:3000]
    with c.cursor() as cur:
        with cur.copy("copy nba_research.x_deep_ideas_cells(run,app,scope,idea,struct,ns,m) from stdin") as cp:
            for i in keep:
                st, ns, j = meta[i]; m = row(o, i); m.update(placebo_p=round(float(pp[i]),3), bar25=bool(ok25[i]), robust=bool(rob[i]), ns=str(ns))
                cp.write_row([RUN, app, "all", ID[j][1], st, ns if isinstance(ns,int) else 0, json.dumps(m)])
    # finalists
    rank = np.lexsort((-marg, pp, -(rob.astype(int)*2 + ok25.astype(int))))
    seen = set(); nf = 0
    for i in rank:
        st, ns, j = meta[i]
        if not ok25[i] or nf >= 12: break
        if ID[j][1] in seen: continue
        seen.add(ID[j][1]); nf += 1
        size = int(st[:1]); idx, ii, dd, k, vol = B[size]
        sel = idx[(ii == j) & (k < (ns if isinstance(ns,int) else 6)) & M["cur"][dd]]; lg = sel.ravel()
        pc = collections.Counter(L.pid.values[lg]); pr = collections.Counter(L["prop"].values[lg])
        neigh = [dict(s=f"{a}x{b}", A=R(o["roi_A"][x]), B=R(o["roi_B"][x])) for x, (a,b,jj) in enumerate(meta) if jj == j and (a == st or b == ns)]
        m = row(o, i); m.update(idea=ID[j][1], struct=st, ns=str(ns), placebo_p=round(float(pp[i]),3), robust=bool(rob[i]), neigh_pass=sum(1 for z in neigh if (z["A"] or -999) > 30 and (z["B"] or -999) > 45), neigh_n=len(neigh),
            top_prop_pct=R(100*max(pr.values())/len(lg)) if len(lg) else None, over_pct=R(100*float(L.over.values[lg].mean())) if len(lg) else None, players=len(pc), void_pct=R(100*float(void[lg].mean())) if len(lg) else None)
        logrow(c, app, "finalist", m)
    def rep(name, cls, kind):
        wp, wn, pick = wf_select(P, S, days, cls)
        m = dict(name=name)
        for k in ["s25","A","B","B1","B2","cur"]:
            m["roi_"+k] = R(100*wp[M[k]].sum()/wn[M[k]].sum()) if wn[M[k]].sum() else None; m["n_"+k] = int(wn[M[k]].sum())
        x = wp[M["cur"]]; cs = np.cumsum(x); m["maxdd"] = R((np.maximum(np.maximum.accumulate(cs),0)-cs).max()) if len(x) else None
        m["losing_days"] = int((x < 0).sum()); m["betting_days"] = int((wn[M["cur"]] > 0).sum())
        run = best = 0
        for v_, s_ in zip(x, wn[M["cur"]]):
            run = run+1 if v_ < 0 else (0 if s_ > 0 else run); best = max(best, run)
        m["run"] = best
        top = np.argsort(-wp[M["B"]])[:3]; m["roi_Bex3"] = R(100*(wp[M["B"]].sum()-wp[M["B"]][top].sum())/max(wn[M["B"]].sum()-wn[M["B"]][top].sum(),1))
        if len(pick) and pick[-1] >= 0:
            st, ns, j = meta[pick[-1]]; m["current_pick"] = f"{ID[j][1]}|{st}|x{ns}"
        logrow(c, app, kind, m)
    rep("global", None, "walkforward")
    for k in ["A","B","s25"]:
        logrow(c, app, "walkforward_placebo", dict(period=k, mean=float(np.mean([z[k] for z in wfr])), max=float(max(z[k] for z in wfr)), n=len(wfr)))
    for name, cls in prof.items(): rep(name, cls, "profile_walkforward")

def main():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout = 0")
    ddl(c)
    c.execute("delete from nba_research.x_deep_ideas_cells where run=%s and app = any(%s)", (RUN, APPS))
    c.execute("delete from nba_research.x_deep_ideas_log where run=%s and app = any(%s)", (RUN, APPS))
    X = load_ctx(c)
    Ls = {}
    for app in ["underdog","prizepicks"] + [a for a in APPS if a not in ("underdog","prizepicks")]:
        L = legs(X, app); say(app, "raw legs", len(L), "days", L.d.nunique())
        Ls[app] = features(L, X, app); say(app, "features done")
    W = fit_models([Ls["underdog"], Ls["prizepicks"]]); say("model months", sorted(W))
    for app in APPS:
        try: run_app(c, X, app, Ls[app], W)
        except Exception:
            say("FAIL", app, traceback.format_exc()); logrow(c, app, "fail", dict(err=traceback.format_exc()[-1500:]))
if __name__ == "__main__": main()
