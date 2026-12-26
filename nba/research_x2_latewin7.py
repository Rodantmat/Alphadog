"""X2 LATEWIN7 (research only). Play later, per tip wave: rebuild selection on the late board with later news.
Writes only nba_research.x2_latewin7_out. env STAGE=sample|all

FROZEN BEFORE ANY RESULT OF THIS SCRIPT (no threshold changed after a run):
 wave   = games of a date whose tip is within 10 min of the wave's first tip. Placement = wave first tip - 20 min.
 boards = 'window' (afternoon, control) and 'close' (2024-26: T-34 per game; 2026-27: ~18:38 ET capture, used only if 15..90 min before tip).
 news   = std (15:20 ET, what the system has) | t60 (injury reports to 60 min before tip, stands for the T-45 set) | t30 (stands for T-20).
 arms   : A0 window+std (control) | A1 close+std | A2 close+t60 | A3 close+t30 | A4 window lines+t60 (news only, line assumed still posted)
          | C  A1 minus every leg whose player or a 20+ min teammate changed status std->t30 (pure removal, refilled)
          | L  A3 plus confirmed-lineup filter (no LESS on spot starters, no MORE on benched starters)
 rankers: base = baseline v2 D distribution, mean x (v2min + e_cut - e_std)/v2min | blend = logit mean of base and book de-vig at that board
 quota  : per app-day-side, N in (10,20) legs split over waves by share of games (known from the schedule; no look-ahead).
 rules (on the close board, ranked by base prob/BE inside the rule):
   Ra2/Ra4 MORE: a 20+ min teammate ruled out after std and own minutes +2 / +4.   Ra1 = only the team's biggest gainer (>=2).
   Rb0/Rb2 LESS: a 20+ min teammate back after std (Q or absent at std, clear at cut) and own minutes <= -0.5 / -2.
   Rd3/Rd5 stale line: app line and mult unchanged window->close and book de-vig prob of the side up >= .03 / .05.
   Rdn     Rd3 plus any 20+ min teammate change std->t30.   Rd0 = same stale lines, books unmoved (|move|<.01) as control.
   Re1     LESS: usual starter (>=3 of last 5) not starting tonight.   Re2 MORE: spot starter (<=1 of last 5) starting.
 Confirmed starters are the box-score starting flags (stands for the official lineup ~30 min before tip; no stored timestamp).
"""
import json, math, os, sys, time
import numpy as np, pandas as pd, psycopg
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import nba_names as NN
import research_x2_settle as SE

STAGE = os.environ.get("STAGE", "sample")
T0 = time.time()
rng = np.random.default_rng(29)
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
conn.execute("set statement_timeout='900s'")
def q(sql):
    with conn.cursor() as c:
        c.execute(sql)
        return pd.DataFrame(c.fetchall(), columns=[d.name for d in c.description])
def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
OUT = []
def emit(sec, **r):
    def cl(v):
        if isinstance(v, (np.floating, float)):
            return None if not np.isfinite(v) else round(float(v), 4)
        if isinstance(v, np.integer):
            return int(v)
        return v
    OUT.append((sec, json.dumps({k: cl(v) for k, v in r.items()})))

D0, D1 = ("2025-12-01", "2025-12-15") if STAGE == "sample" else ("2024-10-22", "2026-12-25")
def season(d):
    return np.where(d < pd.Timestamp("2025-07-01"), "2024-25", np.where(d < pd.Timestamp("2026-07-01"), "2025-26", "2026-27"))
def window_of(d):
    return np.where(d < pd.Timestamp("2026-02-01"), "dev", np.where(d < pd.Timestamp("2026-07-01"), "val", "test2627"))
MONTHS = [(a, min(a + pd.offsets.MonthBegin(1), pd.Timestamp(D1))) for a in pd.date_range(pd.Timestamp(D0).replace(day=1), D1, freq="MS")]
def mq(sqlf):
    xs = [q(sqlf(max(a, pd.Timestamp(D0)).date(), b.date())) for a, b in MONTHS if a < pd.Timestamp(D1)]
    xs = [x for x in xs if len(x)]
    return pd.concat(xs, ignore_index=True) if xs else pd.DataFrame()

# ------------------------------------------------------------------ games, waves (tips from x2_legs: the calendar table has no 2024-25)
G = mq(lambda a, b: f"""select game_date gd, game_id gid, percentile_disc(0.5) within group (order by commence_time) tip from nba_research.x2_legs
  where game_date>='{a}' and game_date<'{b}' and game_id is not null and commence_time is not null group by 1,2""")
G["gd"] = pd.to_datetime(G.gd); G["gid"] = G.gid.astype(str).str.zfill(10); G["tip"] = pd.to_datetime(G.tip, utc=True)
G = G.drop_duplicates("gid").sort_values(["gd", "tip", "gid"]).reset_index(drop=True)
wave, wfirst, prev, first, w = [], [], None, None, 0
for r in G.itertuples():
    if r.gd != prev:
        w, first, prev = 0, r.tip, r.gd
    elif (r.tip - first).total_seconds() > 600:
        w, first = w + 1, r.tip
    wave.append(w); wfirst.append(first)
G["wave"], G["wfirst"] = wave, wfirst
et = G.wfirst.dt.tz_convert("America/New_York"); h = et.dt.hour + et.dt.minute / 60
G["twin"] = np.where(h < 19.5, "early", np.where(h < 21.0, "mid", "late"))
NG = G.groupby("gd").size().to_dict()
log("games", len(G))

# ------------------------------------------------------------------ availability minutes per cut and baseline rows
A = mq(lambda a, b: f"select game_date gd, game_id::text gid, player_id::text pid, cut, e_min::float8 e, status from nba_research.x2_late_minutes where cut in ('std','t60','t30') and game_date>='{a}' and game_date<'{b}'")
A["gd"] = pd.to_datetime(A.gd); A["gid"] = A.gid.str.zfill(10)
A = A.drop_duplicates(["gd", "pid", "cut"])
PID = {"points": 0, "rebounds": 1, "assists": 2, "threes": 3, "pra": 18, "pts_reb": 19, "pts_ast": 20, "reb_ast": 21}
sel = ",".join(f"mean[{i+1}]::float8 m_{k}, phi[{i+1}]/1000.0::float8 h_{k}" for k, i in PID.items())
V = mq(lambda a, b: f"select game_date gd, game_id::text gid, player_id::text pid, team_id::text team, exp_min::float8 v2min, {sel} from nba_research.x2_baseline_v2_rows where layer='D' and game_date>='{a}' and game_date<'{b}'")
V["gd"] = pd.to_datetime(V.gd); V["gid"] = V.gid.str.zfill(10); V = V.drop_duplicates(["gd", "pid"])
MAPS = {}
for r in q("select to_char(month,'YYYY-MM') mo, prop_id, array_to_string(cuts,',') cuts, array_to_string(g,',') g from nba_research.x2_baseline_v2_maps where layer='D'").itertuples():
    MAPS[(r.mo, int(r.prop_id))] = (np.fromstring(r.cuts, sep=","), np.fromstring(r.g, sep=",").reshape(-1, 51))
log("minutes", len(A), "v2", len(V), "maps", len(MAPS))

def gsel(pid_, mo, mu):
    Gm = np.tile(np.linspace(0, 1, 51), (len(mu), 1))
    for m in np.unique(mo):
        if (m, pid_) in MAPS:
            cuts, g = MAPS[(m, pid_)]; w_ = mo == m
            Gm[w_] = g[np.minimum((mu[w_][:, None] > cuts[None, :]).sum(1), len(g) - 1)]
    return Gm
def probs(pid_, mo, mu, phi, line):
    """P(over) conditional on no push (v2 negative binomial + monthly calibration map, as x2_bv2_px)."""
    n = len(mu); po = np.full(n, np.nan)
    for a in range(0, n, 40000):
        s = slice(a, a + 40000); ln = line[s]; Gm = gsel(pid_, mo[s], mu[s])
        m_ = np.maximum(mu[s], .003); ph = np.maximum(phi[s], 1.02); r = m_ / (ph - 1); t = np.exp(-r * np.log(ph))
        hi = np.floor(ln + 1e-6); lo = np.where(np.abs(ln - np.round(ln)) < 1e-6, hi - 1, hi)
        Fh = np.zeros(len(ln)); Fl = np.zeros(len(ln)); F = np.zeros(len(ln)); i0 = np.arange(len(ln))
        for k in range(int(hi.max()) + 1):
            F = F + t; t = t * (k + r) / (k + 1) * (1 - 1 / ph)
            x = np.clip(F, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i
            Fk = Gm[i0, i] * (1 - f) + Gm[i0, i + 1] * f
            Fh = np.where(hi == k, Fk, Fh); Fl = np.where(lo == k, Fk, Fl)
        over = 1 - Fh; under = Fl
        po[s] = over / np.maximum(over + under, 1e-9)
    return po

# ------------------------------------------------------------------ wide player frame and team news
W = V.copy()
for c in ("std", "t60", "t30"):
    x = A[A.cut == c][["gd", "pid", "e", "status"]].rename(columns={"e": f"e_{c}", "status": f"s_{c}"})
    x[f"in_{c}"] = True
    W = W.merge(x, on=["gd", "pid"], how="left")
for c in ("std", "t60", "t30"):
    W[f"in_{c}"] = W[f"in_{c}"].fillna(False).astype(bool)
W = W[W.in_std | W.in_t60 | W.in_t30].reset_index(drop=True)
W["big_std"] = W.in_std & (W.e_std >= 20)
for c in ("t60", "t30"):
    W[f"d_{c}"] = np.where(W.in_std & W[f"in_{c}"], W[f"e_{c}"] - W.e_std, 0.0)
    out = (W.big_std & ~W[f"in_{c}"]).astype(int)
    back = (W[f"in_{c}"] & (W[f"e_{c}"] >= 20) & (~W.in_std | (W.s_std == "Q")) & ~W[f"s_{c}"].isin(["Q", "O"])).astype(int)
    for nm, v in (("out", out), ("back", back)):
        W[f"_{nm}"] = v
        tot = W.groupby(["gd", "gid", "team"])[f"_{nm}"].transform("sum")
        W[f"tm_{nm}_{c}"] = (tot - v) > 0
    W[f"own_chg_{c}"] = (W.in_std != W[f"in_{c}"]) | (W.s_std.fillna("-") != W[f"s_{c}"].fillna("-"))
    mx = W.groupby(["gd", "gid", "team"])[f"d_{c}"].transform("max")
    W[f"top_gain_{c}"] = (W[f"d_{c}"] >= mx - 1e-9) & (W[f"d_{c}"] >= 2)

# actual minutes and starters
GL = q("""select replace(nba_player_id::text,'nba_','') pid, player_id::text raw, game_id::text gid, game_date gd, "min"::float8 mn, pts::float8 pts, reb::float8 reb, ast::float8 ast, fg3m::float8 fg3m
  from nba_stats.player_game_log where game_date>='2024-09-01' and "min">0
  union all select replace(nba_player_id::text,'nba_',''), player_id::text, game_id::text, game_date, "min"::float8, pts::float8, reb::float8, ast::float8, fg3m::float8 from nba_stats.player_game_log_postseason where game_date>='2024-09-01' and "min">0""")
GL["gd"] = pd.to_datetime(GL.gd); GL["gid"] = GL.gid.str.zfill(10)
ST = q("select player_id::text raw, game_id::text gid, is_starter::int st from nba_stats.player_game_starter_status union all select player_id::text, game_id::text, is_starter::int from nba_stats.player_game_starter_status_postseason")
ST["gid"] = ST.gid.str.zfill(10)
GL = GL.merge(ST.drop_duplicates(["raw", "gid"]), on=["raw", "gid"], how="left").drop_duplicates(["pid", "gid"]).sort_values(["pid", "gd"])
GL["st"] = GL.st.astype(float)
GL["st5"] = GL.groupby("pid").st.transform(lambda s: s.shift().rolling(5, min_periods=3).sum())
W = W.merge(GL[["gd", "pid", "mn", "pts", "reb", "ast", "fg3m", "st", "st5"]].drop_duplicates(["gd", "pid"]), on=["gd", "pid"], how="left")
W["benched"] = (W.st == 0) & (W.st5 >= 3)
W["spot"] = (W.st == 1) & (W.st5 <= 1)
for k, parts in {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "threes": ["fg3m"], "pra": ["pts", "reb", "ast"],
                 "pts_reb": ["pts", "reb"], "pts_ast": ["pts", "ast"], "reb_ast": ["reb", "ast"]}.items():
    W["y_" + k] = sum(W[p] for p in parts)
log("player frame", len(W), "teammate-out share", W.tm_out_t30.mean(), "back share", W.tm_back_t30.mean())

# ------------------------------------------------------------------ x2_legs evidence (player ids, playability, settlement flags)
XL = mq(lambda a, b: f"""select game_date gd, app, name_key nk, prop, left(upper(side),1) side, max(player_id)::text pid,
   max(side_status)::int ss, max(special)::int sp, bool_or(coalesce(prediction_market,false)) pm
   from nba_research.x2_legs where game_date>='{a}' and game_date<'{b}' and line_type='regular' and player_id is not null group by 1,2,3,4,5""")
XL["gd"] = pd.to_datetime(XL.gd)
NAMEPID = XL.drop_duplicates(["gd", "nk"])[["gd", "nk", "pid"]]
DAYNAMES = {d: set(g.nk) for d, g in NAMEPID.groupby("gd")}
EE = q("select distinct game_date gd, name_key nk, prop from nba_research.x2_settle_legs where (flags & 2)=2")
EE["gd"] = pd.to_datetime(EE.gd); EE["early"] = True
log("x2 keys", len(XL), "early exits", len(EE))

# ------------------------------------------------------------------ boards
MK = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes",
      "player_points_rebounds_assists": "pra", "player_points_rebounds": "pts_reb", "player_points_assists": "pts_ast", "player_rebounds_assists": "reb_ast"}
APPMAP = {"prizepicks": "prizepicks", "underdog": "underdog", "betr_us_dfs": "betr", "betr": "betr", "sleeper": "sleeper", "fliff": "fliff"}
BOOKS = ["draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "betonlineag", "bovada", "fanatics", "pinnacle"]
allb = list(APPMAP) + BOOKS
mk_ = "('" + "','".join(MK) + "')"
NORMC = {}
def nk_of(s):
    v = NORMC.get(s)
    if v is None:
        v = NORMC[s] = NN.norm_name(s)
    return v
apps_rows, book_rows = [], []
for a, b in MONTHS:
    if a >= pd.Timestamp(D1):
        continue
    B = q(f"""select game_date gd, bookmaker b, snapshot_label l, market_key mk, player, left(side,1) side, line::float8 line, price::float8 price,
      multiplier::float8 mult, snapshot_ts ts from nba_market.board_snapshots where game_date>='{max(a, pd.Timestamp(D0)).date()}' and game_date<'{b.date()}'
      and bookmaker in ('{"','".join(allb)}') and snapshot_label in ('window','close') and market_key in {mk_} and line is not null""")
    if not len(B):
        continue
    B["gd"] = pd.to_datetime(B.gd); B["ts"] = pd.to_datetime(B.ts, utc=True)
    for col in ("line", "price", "mult"):      # all-null months arrive as object dtype
        B[col] = pd.to_numeric(B[col]).astype(float)
    B["prop"] = B.mk.map(MK)
    B["nk"] = B.player.map(nk_of)
    # aliases to the x2_legs key of that date
    miss = B[["gd", "nk"]].drop_duplicates()
    ali = {}
    for d, g in miss.groupby("gd"):
        names = DAYNAMES.get(d, set())
        for n in g.nk:
            if n not in names:
                m, _ = NN.resolve(n, names, None)
                if m:
                    ali[(d, n)] = m
    if ali:
        B["nk"] = [ali.get((d, n), n) for d, n in zip(B.gd, B.nk)]
    B = B.merge(NAMEPID, on=["gd", "nk"], how="inner")
    B = B.merge(W[["gd", "pid", "gid"]], on=["gd", "pid"], how="inner").merge(G[["gid", "tip"]], on="gid", how="inner")
    B = B[B.ts < B.tip]
    B["gap"] = (B.tip - B.ts).dt.total_seconds() / 60
    B = B[(B.l == "window") | ((B.gap >= 15) & (B.gap <= 90))]
    B = B.sort_values("ts", kind="mergesort")
    ap = B[B.b.isin(list(APPMAP))].copy(); ap["app"] = ap.b.map(APPMAP)
    ap = ap[ap.ts == ap.groupby(["gd", "app", "l", "pid", "prop", "side"]).ts.transform("max")]
    ap["dist"] = np.where(ap.app == "fliff", 0.0, np.abs(ap.mult.fillna(1.0) - np.where(ap.app == "sleeper", 1.8, 1.0)))
    ap = ap.sort_values(["dist", "line"], kind="mergesort").drop_duplicates(["gd", "app", "l", "pid", "prop", "side"])
    apps_rows.append(ap[["gd", "app", "l", "pid", "nk", "gid", "prop", "side", "line", "price", "mult", "gap"]])
    bk = B[B.b.isin(BOOKS) & B.price.notna()]
    bk = bk.drop_duplicates(["gd", "b", "l", "pid", "prop", "line", "side"], keep="last")
    bk = bk.assign(ip=np.where(bk.price > 0, 100 / (bk.price + 100), -bk.price / (-bk.price + 100)))
    o = bk[bk.side == "O"].merge(bk[bk.side == "U"], on=["gd", "b", "l", "pid", "prop", "line"], suffixes=("_o", "_u"))
    if len(o):
        o["po"] = o.ip_o / (o.ip_o + o.ip_u)
        book_rows.append(o.groupby(["gd", "l", "pid", "prop", "line"], as_index=False).po.mean())
    log("boards", a.date(), len(B))
L = pd.concat(apps_rows, ignore_index=True)
BK = pd.concat(book_rows, ignore_index=True)
L = L.merge(BK, on=["gd", "l", "pid", "prop", "line"], how="left")
L["mkt"] = np.where(L.side == "O", L.po, 1 - L.po)
# decimal price / break-even
dec = np.where(L.app == "sleeper", L.mult, np.nan)
am = np.where(L.price > 0, 1 + L.price / 100, 1 + 100 / np.where(L.price < 0, -L.price, np.nan))
dec = np.where(L.app == "fliff", am, dec)
um = L.mult.where((L.app == "underdog") & (L.mult > 0), 1.0).fillna(1.0).values
L["m"] = np.where(L.app.isin(["sleeper", "fliff"]), dec, um)
L["be"] = np.where(L.app.isin(["prizepicks", "betr"]), 6 ** (-1 / 3), np.where(L.app == "underdog", 6.5 ** (-1 / 3) / um, 1 / dec))
L = L[np.isfinite(L.be)]
L = L.merge(XL.drop(columns="pid"), on=["gd", "app", "nk", "prop", "side"], how="left")
new = L.gd >= pd.Timestamp("2026-07-01")
n0 = int(new.sum())
L = L[~new | ((L.ss == 1) & (L.sp == 0) & ~((L.app == "underdog") & (L.pm == True)))]
log("legs", len(L), "26-27 before/after playability", n0, int((L.gd >= pd.Timestamp('2026-07-01')).sum()))
cols = ["gd", "pid", "gid", "team", "v2min", "mn", "benched", "spot", "e_std", "e_t60", "e_t30", "in_std", "in_t60", "in_t30", "d_t60", "d_t30",
        "tm_out_t60", "tm_out_t30", "tm_back_t60", "tm_back_t30", "own_chg_t30", "top_gain_t60", "top_gain_t30"]
L = L.merge(W[cols + [c for c in W.columns if c[:2] in ("m_", "h_", "y_")]], on=["gd", "pid", "gid"], how="inner")
L = L[L.in_std].reset_index(drop=True)
L = L.merge(G[["gid", "wave", "twin", "tip"]], on="gid", how="left")
L["mo"] = L.gd.dt.strftime("%Y-%m"); L["season"] = season(L.gd.values); L["per"] = window_of(L.gd.values)
# actual and probabilities
y = np.full(len(L), np.nan)
for k in PID:
    s = (L["prop"] == k).values; y[s] = L["y_" + k].values[s]
L["y"] = y
for c in ("std", "t60", "t30"):
    po = np.full(len(L), np.nan)
    e = L[f"e_{c}"].fillna(L.e_std).values
    ratio = np.clip((L.v2min.values + e - L.e_std.values) / np.maximum(L.v2min.values, 1), .5, 1.8)
    for k, pid_ in PID.items():
        s = np.flatnonzero((L["prop"] == k).values)
        if len(s):
            po[s] = probs(pid_, L.mo.values[s], L[f"m_{k}"].values[s] * ratio[s], L[f"h_{k}"].values[s], L.line.values[s])
    L[f"p_{c}"] = np.where(L.side == "O", po, 1 - po)
    log("probs", c)
L = L[L.p_std.notna()].reset_index(drop=True)
L = L.drop(columns=[c for c in L.columns if c[:2] in ("m_", "h_", "y_")])
# settlement
L = L.merge(EE, on=["gd", "nk", "prop"], how="left")
win = np.where(L.side == "O", L.y > L.line, L.y < L.line)
status = np.where(L.y.isna(), "V", np.where(np.abs(L.y - L.line) < 1e-9, "T", np.where(win, "W", "L")))
status = np.where((L.early == True) & (L.side == "O") & L.app.isin(["prizepicks", "sleeper", "betr"]) & (status == "L"), "V", status)
L["status"] = status
L["win"] = np.where(status == "W", 1.0, np.where(status == "L", 0.0, np.nan))
L["pnl"] = np.where(status == "W", 1 / L.be - 1, np.where(status == "L", -1.0, np.nan))
L["half"] = np.abs(L.line % 1 - .5) < 1e-9
L["player"] = L.pid
# stale: same line and mult at both boards
wn = L[L.l == "window"][["gd", "app", "pid", "prop", "side", "line", "m", "mkt"]].rename(columns={"line": "wline", "m": "wm", "mkt": "wmkt"})
L = L.merge(wn, on=["gd", "app", "pid", "prop", "side"], how="left")
L["stale"] = (L.l == "close") & (np.abs(L.line - L.wline) < 1e-9) & (np.abs(L.m - L.wm) < .015)
L["mmove"] = L.mkt - L.wmkt
for c in ("tm_out_t60", "tm_out_t30", "tm_back_t60", "tm_back_t30", "own_chg_t30", "top_gain_t60", "top_gain_t30", "benched", "spot"):
    L[c] = L[c].fillna(False).astype(bool)

# coverage
for (se, app, l), g in L.groupby(["season", "app", "l"]):
    emit("cover", season=se, app=app, board=l, days=int(g.gd.nunique()), games=int(g.gid.nunique()), legs=len(g), book_price=float(g.mkt.notna().mean()),
         med_gap=float(g.gap.median()), first=str(g.gd.min().date()), last=str(g.gd.max().date()))
    if l == "close":
        emit("lines", season=se, app=app, stale=float(g.stale[g.wline.notna()].mean()), moved_line=float((np.abs(g.line - g.wline) > 1e-9)[g.wline.notna()].mean()),
             new_on_close=float(g.wline.isna().mean()), stale_book_moved3=float((g.stale & (g.mmove.abs() >= .03)).mean()))
# games that have a late board (per app) so every arm sees the same games
have = L[L.l == "close"][["gd", "app", "gid"]].drop_duplicates(); have["has_close"] = True
have2 = L[L.l == "window"][["gd", "app", "gid"]].drop_duplicates(); have2["has_win"] = True
L = L.merge(have, on=["gd", "app", "gid"], how="left").merge(have2, on=["gd", "app", "gid"], how="left")
L = L[(L.has_close == True) & (L.has_win == True)].reset_index(drop=True)
log("legs on games with both boards", len(L))

# ------------------------------------------------------------------ statistics
def boot(day, num, den, B=2000):
    d = pd.DataFrame({"g": day, "n": num, "d": den}).groupby("g")[["n", "d"]].sum()
    if len(d) < 5 or d.d.sum() == 0:
        return np.nan, np.nan
    ix = rng.integers(0, len(d), (B, len(d)))
    v = d.n.values[ix].sum(1) / np.maximum(d.d.values[ix].sum(1), 1e-9)
    return tuple(np.quantile(v, [.025, .975]))
def legrow(sec, T, keys, ci=True, **kw):
    g = T[T.pnl.notna()]
    if not len(g):
        return
    lo, hi = boot(g.gd.values, g.pnl.values, np.ones(len(g))) if ci else (np.nan, np.nan)
    emit(sec, **keys, legs=len(g), days=int(g.gd.nunique()), per_day=len(T) / max(T.gd.nunique(), 1), hit=float(g.win.mean()), be=float(g.be.mean()),
         roi=float(g.pnl.mean()), lo=lo, hi=hi, voids=int((T.status == "V").sum()), **kw)
def splits(T):
    yield "all", T
    for s, g in T.groupby("season"):
        yield s, g
    for s, g in T.groupby("per"):
        if s != "test2627":
            yield s, g

# ------------------------------------------------------------------ arms
ARM = {"A0": ("window", "std"), "A1": ("close", "std"), "A2": ("close", "t60"), "A3": ("close", "t30"), "A4": ("window", "t60"),
       "C": ("close", "std"), "L": ("close", "t30")}
def pool_of(arm, ranker):
    l, c = ARM[arm]
    T = L[L.l == l].copy()
    if c != "std":
        T = T[T[f"in_{c}"].fillna(False).astype(bool)]           # player ruled out by the cut: leg removed
    if arm == "C":
        T = T[~(T.own_chg_t30 | T.tm_out_t30 | T.tm_back_t30)]
    if arm == "L":
        T = T[~(((T.side == "U") & T.spot) | ((T.side == "O") & T.benched))]
    p = T[f"p_{c}"].clip(.02, .98)
    if ranker == "blend":
        mk = T.mkt.clip(.02, .98)
        lg = lambda v: np.log(v / (1 - v))
        p = np.where(mk.notna(), 1 / (1 + np.exp(-(lg(p) + lg(mk.fillna(.5))) / 2)), p)
    T["score"] = np.asarray(p) / T.be.values
    return T.sort_values(["gd", "app", "score", "pid", "prop"], ascending=[True, True, False, True, True], kind="mergesort")
NWAVE = G.groupby(["gd", "wave"]).size().to_dict()
def quota_pick(T, N):
    """one leg per player; per wave k = max(1, round(N * games_wave / games_day))."""
    T = T.drop_duplicates(["gd", "app", "pid"])
    rank = T.groupby(["gd", "app", "wave"]).cumcount()
    k = np.array([max(1, int(N * NWAVE[(d, w)] / NG[d] + .5)) for d, w in zip(T.gd, T.wave)])
    return T[rank.values < k]
SIDES = {"less": ["U"], "more": ["O"], "both": ["U", "O"]}
PICKS = {}
for ranker in ("base", "blend"):
    for arm in ARM:
        P_ = pool_of(arm, ranker)
        for sd, ss in SIDES.items():
            T = P_[P_.side.isin(ss)]
            for N in (10, 20):
                S = quota_pick(T, N)
                PICKS[(ranker, arm, sd, N)] = S
                for app, g in S.groupby("app"):
                    for se, x in splits(g):
                        legrow("arm", x, dict(ranker=ranker, arm=arm, side=sd, N=N, app=app, split=se))
                    if N == 10 and sd != "both" and ranker == "base":
                        for mo, x in g.groupby("mo"):
                            legrow("arm_month", x, dict(arm=arm, side=sd, app=app, month=mo), ci=False)
                        for tw, x in g.groupby("twin"):
                            legrow("arm_win", x, dict(arm=arm, side=sd, app=app, twin=tw))
                        for hf, x in g.groupby("half"):
                            legrow("arm_half", x, dict(arm=arm, side=sd, app=app, half=bool(hf)), ci=False)
        log("arm", ranker, arm)
# paired difference against the afternoon control (day-clustered)
for (ranker, arm, sd, N), S in PICKS.items():
    if arm == "A0":
        continue
    C0 = PICKS[(ranker, "A0", sd, N)]
    for app in S.app.unique():
        for se, x in splits(S[S.app == app]):
            a = x[x.pnl.notna()].groupby("gd").pnl.agg(["sum", "size"])
            c = C0[(C0.app == app) & C0.pnl.notna()].groupby("gd").pnl.agg(["sum", "size"])
            j = a.join(c, how="inner", lsuffix="_a", rsuffix="_c")
            if len(j) < 5:
                continue
            ix = rng.integers(0, len(j), (2000, len(j)))
            v = j.sum_a.values[ix].sum(1) / j.size_a.values[ix].sum(1) - j.sum_c.values[ix].sum(1) / j.size_c.values[ix].sum(1)
            emit("diff", ranker=ranker, arm=arm, side=sd, N=N, app=app, split=se, days=len(j),
                 d_roi=float(j.sum_a.sum() / j.size_a.sum() - j.sum_c.sum() / j.size_c.sum()), lo=float(np.quantile(v, .025)), hi=float(np.quantile(v, .975)))
        k0 = set(map(tuple, C0[C0.app == app][["gd", "pid", "side"]].values)); k1 = S[S.app == app][["gd", "pid", "side"]].values
        emit("overlap", ranker=ranker, arm=arm, side=sd, N=N, app=app, same_player_side=float(np.mean([tuple(r) in k0 for r in k1])) if len(k1) else None)
# random-leg control: all eligible legs on the same games, board and side
for l in ("window", "close"):
    for sd, ss in SIDES.items():
        T = L[(L.l == l) & L.side.isin(ss)]
        for app, g in T.groupby("app"):
            for se, x in splits(g):
                legrow("random", x, dict(board=l, side=sd, app=app, split=se))

# ------------------------------------------------------------------ rules
BASEC = pool_of("A1", "base")
def rule_mask(T, r, c):
    big = T[f"tm_out_{c}"]; d = T[f"d_{c}"].fillna(0)
    teamnews = T.tm_out_t30 | T.tm_back_t30
    if r == "Ra2": return (T.side == "O") & big & (d >= 2)
    if r == "Ra4": return (T.side == "O") & big & (d >= 4)
    if r == "Ra1": return (T.side == "O") & big & T[f"top_gain_{c}"]
    if r == "Rb0": return (T.side == "U") & T[f"tm_back_{c}"] & (d <= -.5)
    if r == "Rb2": return (T.side == "U") & T[f"tm_back_{c}"] & (d <= -2)
    if r == "Rd3": return T.stale & (T.mmove >= .03)
    if r == "Rd5": return T.stale & (T.mmove >= .05)
    if r == "Rdn": return T.stale & (T.mmove >= .03) & teamnews
    if r == "Rd0": return T.stale & (T.mmove.abs() < .01)
    if r == "Re1": return (T.side == "U") & T.benched
    if r == "Re2": return (T.side == "O") & T.spot
    raise ValueError(r)
RULEC = [(r, c) for r in ("Ra2", "Ra4", "Ra1", "Rb0", "Rb2") for c in ("t60", "t30")] + [(r, "t30") for r in ("Rd3", "Rd5", "Rdn", "Rd0", "Re1", "Re2")]
RULES = {}
for r, c in RULEC:
    T = BASEC[BASEC[f"in_{c}"].fillna(False).astype(bool)]
    T = T[rule_mask(T, r, c)].copy()
    T["score"] = T[f"p_{c}"] / T.be
    T = T.sort_values(["gd", "app", "score", "pid", "prop"], ascending=[True, True, False, True, True], kind="mergesort").drop_duplicates(["gd", "app", "pid"])
    RULES[(r, c)] = T
    for app, g in T.groupby("app"):
        for se, x in splits(g):
            legrow("rule", x, dict(rule=r, cut=c, app=app, split=se))
        for mo, x in g.groupby("mo"):
            legrow("rule_month", x, dict(rule=r, cut=c, app=app, month=mo), ci=False)
        for hf, x in g.groupby("half"):
            legrow("rule_half", x, dict(rule=r, cut=c, app=app, half=bool(hf)), ci=False)
        # the same player-prop-side at the afternoon board
        k = g[["gd", "app", "pid", "prop", "side"]]
        a0 = L[L.l == "window"].merge(k, on=["gd", "app", "pid", "prop", "side"], how="inner")
        for se, x in splits(a0):
            legrow("rule_at_window", x, dict(rule=r, cut=c, app=app, split=se))
    log("rule", r, c, len(T))

# ------------------------------------------------------------------ slips
STAKE = {"prizepicks": 5, "underdog": 2, "fliff": 10, "sleeper": 5, "betr": 2}
PNAME = {"prizepicks": "power", "underdog": "standard", "sleeper": "max", "betr": "perfect", "fliff": "max"}
def structs(app):
    out = [("power", n) for n in range(2, 7)] + [("flex", n) for n in range(2, 7)]
    if app == "underdog":
        out = [("power", 2)] + [("flex", n) for n in range(3, 7)]
    if app == "fliff":
        out = [("power", n) for n in range(2, 7)]
    if app == "sleeper":
        out = [("power", n) for n in range(2, 7)] + [("flex", n) for n in range(3, 7)]
    return out
def pack(rows, n):
    """greedy slips inside one wave, ranked order, distinct players, two teams minimum, each leg once."""
    left = list(rows); out = []
    while len(left) >= n:
        sl = [left[0]]; used = {left[0].pid}
        for x in left[1:]:
            if len(sl) == n:
                break
            if x.pid in used:
                continue
            if len(sl) == n - 1 and len({z.team for z in sl} | {x.team}) < 2:
                continue
            sl.append(x); used.add(x.pid)
        if len(sl) < n:
            left = left[1:]; continue
        out.append(sl); ids = {id(z) for z in sl}; left = [z for z in left if id(z) not in ids]
    return out
def settle(app, kind, sl):
    legs = [{"line_type": "standard", "mult": float(z.m), "side": "less" if z.side == "U" else "more", "game_id": z.gid, "team": z.team, "player": z.nk, "status": z.status} for z in sl]
    name = PNAME[app] if kind == "power" else "flex"
    return float(SE.settle_slip(app, name, legs))
DAILY = {}
ERR = {}
def risk(x, stake):
    pnl = x.p.values * stake; cum = np.cumsum(pnl); dd = float((np.maximum.accumulate(np.maximum(cum, 0)) - cum).max()) if len(cum) else 0.0
    ls = dr = a = b = 0
    for p, w_, n in zip(x.p.values, x.w.values, x.n.values):
        if n > 0:
            a = a + 1 if p < -1e-9 else 0
            b = 0 if w_ > 0 else b + 1
        ls, dr = max(ls, a), max(dr, b)
    played = x.n > 0
    return dict(profit=float(pnl.sum()), max_dd=dd, lose_streak=int(ls), drought=int(dr), losing_days=float((x.p[played] < -1e-9).mean()))
def slip_eval(label, S, meta):
    for app, g in S.groupby("app"):
        if app == "prizepicks":
            g = g[g.half]
        if not len(g):
            continue
        waves = [list(x.itertuples(index=False)) for _, x in g.groupby(["gd", "wave"], sort=True)]
        dates = [x[0].gd for x in waves]
        alld = sorted(g.gd.unique())
        for kind, n in structs(app):
            rec = []
            for d, rows in zip(dates, waves):
                for sl in pack(rows, n):
                    try:
                        pay = settle(app, kind, sl)
                    except Exception as ex:
                        ERR[(app, kind, n)] = str(ex)[:150]; continue
                    rec.append((d, pay - 1, pay > 1))
            if len(rec) < 10:
                continue
            R = pd.DataFrame(rec, columns=["d", "p", "w"])
            D = R.groupby("d").agg(p=("p", "sum"), n=("p", "size"), w=("w", "sum")).reindex(pd.DatetimeIndex(alld), fill_value=0)
            DAILY[(label, app, kind, n)] = D
            seas = season(D.index.values)
            for se in ["all"] + sorted(set(seas)):
                x = D if se == "all" else D[seas == se]
                if x.n.sum() < 5:
                    continue
                lo, hi = boot(x.index.values, x.p.values, x.n.values)
                emit("slip", **meta, app=app, kind=kind, n=n, split=se, slips=int(x.n.sum()), per_day=float(x.n.sum() / len(x)), days=len(x),
                     roi=float(x.p.sum() / x.n.sum()), lo=lo, hi=hi, **risk(x, STAKE[app]))
for ranker in ("base", "blend"):
    for arm in ARM:
        for sd in SIDES:
            for N in (10, 20):
                slip_eval(("arm", ranker, arm, sd, N), PICKS[(ranker, arm, sd, N)], dict(src="arm", ranker=ranker, arm=arm, side=sd, N=N))
    log("slips", ranker)
for (r, c), T in RULES.items():
    slip_eval(("rule", r, c), T, dict(src="rule", rule=r, cut=c))
# news book: Ra2 + Rb0 together
for c in ("t60", "t30"):
    T = pd.concat([RULES[("Ra2", c)], RULES[("Rb0", c)]]).sort_values(["gd", "app", "score"], ascending=[True, True, False], kind="mergesort").drop_duplicates(["gd", "app", "pid"])
    slip_eval(("rule", "RaRb", c), T, dict(src="rule", rule="RaRb", cut=c))
    for app, g in T.groupby("app"):
        for se, x in splits(g):
            legrow("rule", x, dict(rule="RaRb", cut=c, app=app, split=se))
log("slip errors", ERR)
# combined portfolio over apps (2- and 3-pick)
for ranker in ("base", "blend"):
    for arm in ARM:
        for sd in SIDES:
            for N in (10, 20):
                for kind, n in (("power", 2), ("power", 3), ("flex", 3), ("flex", 4)):
                    parts = []
                    for app, st in STAKE.items():
                        D = DAILY.get((("arm", ranker, arm, sd, N), app, kind, n))
                        if D is None and kind == "power" and n == 3 and app == "underdog":
                            D = DAILY.get((("arm", ranker, arm, sd, N), app, "flex", 3))
                        if D is not None:
                            parts.append(pd.DataFrame({"p": D.p * st, "n": D.n, "w": D.w, "stake": D.n * st}))
                    if not parts:
                        continue
                    X = pd.concat(parts).groupby(level=0).sum().sort_index()
                    seas = season(X.index.values)
                    for se in ["all"] + sorted(set(seas)):
                        x = X if se == "all" else X[seas == se]
                        lo, hi = boot(x.index.values, x.p.values, x.stake.values)
                        emit("combined", ranker=ranker, arm=arm, side=sd, N=N, kind=kind, n=n, split=se, days=len(x), slips=int(x.n.sum()), per_day=float(x.n.sum() / len(x)),
                             roi=float(x.p.sum() / x.stake.sum()), lo=lo, hi=hi, **risk(x, 1.0))

# ------------------------------------------------------------------ upper bound: 4+ extra minute losers
for N, sd in ((20, "less"), (10, "less")):
    base = PICKS[("base", "A0", sd, N)]
    for app, g in base.groupby("app"):
        for se, x in splits(g):
            x = x[x.pnl.notna()].copy()
            x["big"] = (x.mn - x.e_std) >= 4
            lose = x[x.big & (x.status == "L")]; winr = x[x.status == "W"]
            if len(x) < 30 or not len(lose):
                continue
            r = dict(N=N, app=app, split=se, legs=len(x), losers=int((x.status == "L").sum()), big_losers=len(lose), share=len(lose) / max((x.status == "L").sum(), 1))
            for c in ("t60", "t30"):
                for nm, f in (("lose", lose), ("win", winr)):
                    r[f"{nm}_min_up2_{c}"] = float(((f[f"d_{c}"] >= 2) | ~f[f"in_{c}"].fillna(False).astype(bool)).mean())
                    r[f"{nm}_tmout_{c}"] = float(f[f"tm_out_{c}"].mean())
            r["lose_spot"] = float(lose.spot.mean()); r["win_spot"] = float(winr.spot.mean())
            for arm in ("A1", "A2", "A3", "L", "C"):
                k = set(map(tuple, PICKS[("base", arm, sd, N)].query("app==@app")[["gd", "pid"]].values))
                r[f"lose_removed_{arm}"] = float(np.mean([tuple(v) not in k for v in lose[["gd", "pid"]].values]))
                r[f"win_removed_{arm}"] = float(np.mean([tuple(v) not in k for v in winr[["gd", "pid"]].values]))
            # drop-only filter: remove legs whose minutes rose >=2 by the cut, no refill, at the afternoon price
            for c in ("t60", "t30"):
                keep = x[(x[f"d_{c}"].fillna(0) < 2)]
                r[f"filter_roi_{c}"] = float(keep.pnl.mean()); r[f"filter_kept_{c}"] = len(keep) / len(x)
            r["roi_all"] = float(x.pnl.mean()); r["oracle_drop_roi"] = float(x[~(x.big & (x.status == "L"))].pnl.mean())
            emit("upper", **r)

# spot checks: three settled 2-pick slips of the control and late arms, raw
for arm in ("A0", "A3"):
    S = PICKS[("base", arm, "less", 10)]
    S = S[(S.app == "prizepicks") & S.half]
    n_ = 0
    for (d, w_), x in S.groupby(["gd", "wave"]):
        for sl in pack(list(x.itertuples(index=False)), 2):
            if n_ < 3 and d >= pd.Timestamp("2025-12-03"):
                emit("spot", arm=arm, date=str(d.date()), pay=settle("prizepicks", "power", sl),
                     legs=[dict(nk=z.nk, prop=z.prop, side=z.side, line=z.line, actual=None if not np.isfinite(z.y) else z.y, status=z.status, gid=z.gid) for z in sl]); n_ += 1

conn.execute("create table if not exists nba_research.x2_latewin7_out (stage text, section text, j jsonb)")
conn.execute("delete from nba_research.x2_latewin7_out where stage=%s", (STAGE,))
with conn.cursor() as cur, cur.copy("copy nba_research.x2_latewin7_out (stage,section,j) from stdin") as cp:
    for s, j in OUT:
        cp.write_row((STAGE, s, j))
log("done rows", len(OUT), "slip errors", ERR)
