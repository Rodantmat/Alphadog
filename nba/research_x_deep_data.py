"""RESEARCH (read-only on production). NEW DATA AND MODELS front + PHASE 1b TRAILINGS + PHASE 3 SIGNALS (2026-12-22/23).
Writes ONLY nba_research.x_deep_data_* tables. Env: STAGE=trail|models  SMOKE=1 (short date range, debug).
All features are as-of: strictly earlier games/days, injury report and game lines as of the build time (21:30 UTC)."""
import os, sys, subprocess, math, time, json, re, unicodedata, datetime as dt, collections, warnings
warnings.filterwarnings("ignore")
STAGE = os.environ.get("STAGE", "fast"); SMOKE = os.environ.get("SMOKE", "0") == "1"
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "numba", "scikit-learn"], check=True)
import numpy as np, pandas as pd, psycopg
from numba import njit
from scipy import stats as sps
T0 = time.time()
CONN = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); CONN.execute("SET statement_timeout = 0")
PFX = "nba_research.x_deep_data_" + ("smoke_" if SMOKE else "")
CONN.execute(f"create table if not exists {PFX}log (ts timestamptz default now(), stage text, msg text)")
def log(m):
    m = f"[{time.time()-T0:7.0f}s] {m}"; print("DD|" + m, flush=True)
    try: CONN.execute(f"insert into {PFX}log(stage,msg) values (%s,%s)", (STAGE, m[:4000]))
    except Exception as e: print("logfail", e)
def q(sql, params=None):
    cur = CONN.execute(sql, params); cols = [x.name for x in cur.description]
    df = pd.DataFrame(cur.fetchall(), columns=cols)
    for c in df.columns:
        if df[c].dtype == object and len(df):
            v = df[c].dropna()
            if len(v) and type(v.iloc[0]).__name__ == "Decimal": df[c] = df[c].astype(float)
    return df
def save(name, df):
    t = PFX + name
    CONN.execute(f"drop table if exists {t}")
    if not len(df): CONN.execute(f"create table {t} (empty text)"); return
    cols = ", ".join(f'"{k}" ' + ("double precision" if pd.api.types.is_float_dtype(df[k]) else "bigint" if pd.api.types.is_integer_dtype(df[k]) or pd.api.types.is_bool_dtype(df[k]) else "text") for k in df.columns)
    CONN.execute(f"create table {t} ({cols})")
    with CONN.cursor() as cur:
        with cur.copy(f"copy {t} from stdin") as cp:
            for row in df.itertuples(index=False, name=None):
                cp.write_row([None if (v is None or (isinstance(v, (float, np.floating)) and not math.isfinite(v))) else (v.item() if isinstance(v, np.generic) else v) for v in row])
    log(f"SAVED {t} rows={len(df)}")
def nn(s):
    if s is None: return ""
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower())
def D(s): return pd.Timestamp(s)
APPS = ["prizepicks", "underdog", "sleeper", "fliff", "betr"]
REF = {"prizepicks": 1.786, "underdog": 1.7857, "sleeper": 1.81, "fliff": 1.8333, "betr": 1.7321}
MK = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes", "pra": "player_points_rebounds_assists",
      "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists", "reb_ast": "player_rebounds_assists", "steals": "player_steals", "blocks": "player_blocks",
      "stocks": "player_blocks_steals", "turnovers": "player_turnovers", "double_double": "player_double_double", "triple_double": "player_triple_double",
      "fgm": "player_field_goals", "ftm": "player_frees_made", "fta": "player_frees_attempts"}
MK_INV = {v: k for k, v in MK.items()}
STATS = ["points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast", "steals", "blocks", "stocks", "turnovers", "fg3a", "fga", "fgm", "ftm", "fta",
         "oreb", "dreb", "personal_fouls", "double_double", "triple_double", "two_pointers_made", "two_pointers_attempted", "fantasy_score"]
SI = {s: i for i, s in enumerate(STATS)}; NS = len(STATS)
log("load game logs")
G = q("""select replace(l.player_id,'nba_','') pid, l.game_id, l.season, replace(l.team_id,'nba_','') team, l.game_date d, l.matchup, l.min, l.fgm, l.fga, l.fg3m, l.fg3a, l.ftm, l.fta, l.oreb, l.dreb, l.reb, l.ast, l.tov, l.stl, l.blk, l.pf, l.pts, l.plus_minus,
   u.usg_pct usg, a.pace, a.def_rating, coalesce(s.is_starter::int,0) starter from nba_stats.player_game_log l
   left join nba_stats.player_game_log_usage u on u.player_id=l.player_id and u.game_id=l.game_id
   left join nba_stats.player_game_log_advanced a on a.player_id=l.player_id and a.game_id=l.game_id
   left join nba_stats.player_game_starter_status s on s.player_id=l.player_id and s.game_id=l.game_id""")
G["d"] = pd.to_datetime(G["d"]).astype("datetime64[ns]")
for c in ["min", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "ast", "tov", "stl", "blk", "pf", "pts", "plus_minus", "usg", "pace", "def_rating", "starter"]: G[c] = pd.to_numeric(G[c], errors="coerce").astype(float)
G = G.drop_duplicates(["pid", "game_id"]).sort_values(["pid", "d"]).reset_index(drop=True)
G["points"] = G.pts; G["rebounds"] = G.reb; G["assists"] = G.ast; G["threes_made"] = G.fg3m; G["pra"] = G.pts + G.reb + G.ast; G["pts_reb"] = G.pts + G.reb; G["pts_ast"] = G.pts + G.ast; G["reb_ast"] = G.reb + G.ast
G["steals"] = G.stl; G["blocks"] = G.blk; G["stocks"] = G.stl + G.blk; G["turnovers"] = G.tov; G["personal_fouls"] = G.pf
tens = ((G[["pts", "reb", "ast", "stl", "blk"]] >= 10).sum(axis=1)); G["double_double"] = (tens >= 2).astype(float); G["triple_double"] = (tens >= 3).astype(float)
G["two_pointers_made"] = G.fgm - G.fg3m; G["two_pointers_attempted"] = G.fga - G.fg3a
G["fantasy_score"] = G.pts + 1.2 * G.reb + 1.5 * G.ast + 3 * G.stl + 3 * G.blk - G.tov
m = G.matchup.astype(str)
G["home"] = m.str.contains("vs.", regex=False).astype(float)
G["tri"] = m.str.split(r" (?:vs\.|@) ", regex=True).str[0]; G["opp_tri"] = m.str.split(r" (?:vs\.|@) ", regex=True).str[1]
log(f"game logs {len(G)} {G.d.min().date()}..{G.d.max().date()}")
players = q("select replace(player_id,'nba_','') pid, position, height_inches, age, years_pro from nba_ref.players").drop_duplicates("pid")
posmap = {p: (str(x)[0] if x else "F") for p, x in zip(players.pid, players.position)}
G["pos"] = G.pid.map(posmap).fillna("F")
nmdf = q("select replace(player_id::text,'nba_','') pid, norm_name from nba_ref.player_name_map")
name2pid = {}
for p, n in zip(nmdf.pid, nmdf.norm_name): name2pid.setdefault(nn(n), p)
pidset = set(G.pid)
for p, n in zip(nmdf.pid, nmdf.norm_name):
    if p in pidset: name2pid[nn(n)] = p
teams = q("select replace(team_id,'nba_','') team, abbreviation tri, full_name from nba_ref.teams")
full2tri = {nn(f): t for f, t in zip(teams.full_name, teams.tri)}; full2tri["losangelesclippers"] = "LAC"; full2tri["laclippers"] = "LAC"
log("load legs")
since = "2026-11-28" if SMOKE else os.environ.get("SINCE", "2025-10-01")
L = q("""select game_date d, app, replace(player_id,'nba_','') pid, prop, line::float8 line, side, line_type lt, mult::float8 mult, won::int won from nba_research.legs_graded where game_date>=%s and won is not null
  union all select game_date, app, replace(player_id,'nba_',''), prop, line::float8, side, line_type, mult::float8, won::int from nba_research.legs_graded_live
  where game_date>=%s and coalesce(voided,false)=false and won is not null and game_date>(select max(game_date) from nba_research.legs_graded)""", (since, since))
L["d"] = pd.to_datetime(L.d).astype("datetime64[ns]")
L["mult"] = pd.to_numeric(L.mult, errors="coerce"); L["mult"] = L.mult.fillna(L.app.map(REF))
L = L.drop_duplicates(["d", "app", "pid", "prop", "line", "side", "lt"])
L = L[~((L.app == "prizepicks") & (L["lt"] != "regular") & (L.side == "Under"))]
_pp = L.app == "prizepicks"; _ud = L.app == "underdog"
bad = (_pp & (L["lt"] == "goblin") & (L.mult > 1.80)) | (_pp & (L["lt"] == "demon") & (L.mult < 1.77)) | (_ud & (L["lt"] == "lower_payout") & (L.mult > 1.79)) | (_ud & (L["lt"] == "higher_payout") & (L.mult < 1.78))
bad = bad | ((_pp | _ud) & (L["lt"] != "regular") & ((L.mult - 1.7857).abs() < 0.006))
log(f"dropped {int(bad.sum())} legs whose multiplier contradicts the line type or is the 1.7857 default")
L = L[~bad]
L["void"] = False; L["derived"] = False
log(f"graded legs {len(L)}")
DFS = ("prizepicks", "underdog", "sleeper", "fliff", "betr", "betr_us_dfs")
B = q("""select game_date d, bookmaker app, player, market_key mk, side, line::float8 line, max(multiplier::float8) mult, bool_or(snapshot_ts::timestamptz >= nullif(commence_time::text,'')::timestamptz) late
  from nba_market.board_snapshots where snapshot_label='window' and bookmaker = any(%s) and market_key not like '%%alternate%%' and game_date>=%s group by 1,2,3,4,5,6""", (list(DFS), since))
B["mult"] = pd.to_numeric(B.mult, errors="coerce"); B["d"] = pd.to_datetime(B.d).astype("datetime64[ns]"); B["app"] = B.app.replace({"betr_us_dfs": "betr"})
B["prop"] = B.mk.map(MK_INV); B = B[B.prop.notna() & B.side.isin(["Over", "Under"])]
B["pid"] = B.player.map(lambda s: name2pid.get(nn(s)))
B = B[B.pid.notna()]
log(f"window board rows {len(B)}")
late = B[B.late == True][["d", "pid"]].drop_duplicates()
n0 = len(L); L = L.merge(late.assign(late=1), on=["d", "pid"], how="left"); L = L[L.late.isna()].drop(columns="late"); log(f"dropped {n0-len(L)} legs whose window snapshot was at/after tip (leak guard)")
B = B.merge(late.assign(lt_=1), on=["d", "pid"], how="left"); B = B[B.lt_.isna()]
played = set(zip(G.d, G.pid)); maxd = G.d.max()
isp = np.array([(a, b) in played for a, b in zip(B.d, B.pid)], bool)
bt = B[(B.app == "betr") & isp].drop_duplicates(["d", "pid", "prop", "line", "side"]).copy()
if len(bt):
    bt = bt.merge(G[["d", "pid"] + STATS].drop_duplicates(["d", "pid"]), on=["d", "pid"], how="left")
    act = bt[STATS].values[np.arange(len(bt)), bt.prop.map(SI).values.astype(int)]
    bt["won"] = np.where(bt.side == "Over", act > bt.line, act < bt.line).astype(int)
    bt = bt[act != bt.line.values]
    bt["lt"] = "regular"; bt["mult"] = REF["betr"]; bt["void"] = False; bt["derived"] = False
    L = pd.concat([L, bt[L.columns]], ignore_index=True)
vd = B[(~isp) & (B.d <= maxd)].drop_duplicates(["d", "app", "pid", "prop", "line", "side"]).copy()
vd["lt"] = "regular"; vd["mult"] = vd.mult.where(vd.mult.between(1.01, 10), np.nan).fillna(vd.app.map(REF)); vd["won"] = 0; vd["void"] = True; vd["derived"] = False
L = pd.concat([L, vd[L.columns]], ignore_index=True)
log(f"betr graded {len(bt)}, void candidates {len(vd)}")
base = L[(L.app == "prizepicks") & (L["lt"] == "regular")]
for a in ("sleeper", "fliff", "betr"):
    own = set(L[L.app == a].d.unique())
    x = base[~base.d.isin(own)].copy(); x["app"] = a; x["mult"] = REF[a]; x["derived"] = True
    L = pd.concat([L, x], ignore_index=True)
L = L.reset_index(drop=True)
log(f"all legs incl derived {len(L)} by app {L.app.value_counts().to_dict()}")
log("injuries")
INJ = q("""with s as (select game_date d, team, player_name, status, snapshot_ts::timestamptz ts from nba_daily.injury_report_snapshots where game_date>=%s
      and snapshot_ts::timestamptz <= ((game_date::date + time '21:30') at time zone 'UTC'))
   select d, team, player_name, (array_agg(status order by ts desc))[1] st, (array_agg(status order by ts asc))[1] st0 from s group by 1,2,3""", (since,))
INJ["d"] = pd.to_datetime(INJ.d).astype("datetime64[ns]")
def inj_pid(s):
    s = str(s)
    if "," in s:
        a, b = s.split(",", 1); s = b + " " + a
    return name2pid.get(nn(s))
u = {s: inj_pid(s) for s in INJ.player_name.unique()}
INJ["pid"] = INJ.player_name.map(u); INJ["tri"] = INJ.team.map(lambda s: full2tri.get(nn(s)))
log(f"injury rows {len(INJ)} mapped pid {INJ.pid.notna().mean():.3f} team {INJ.tri.notna().mean():.3f} status {INJ.st.value_counts().to_dict()}")
SC = {"Available": 1, "Probable": 2, "Questionable": 3, "Doubtful": 4, "Out": 5}
INJ["sc"] = INJ.st.map(SC).fillna(0); INJ["sc0"] = INJ.st0.map(SC).fillna(0)
own_inj = INJ[INJ.pid.notna()].drop_duplicates(["d", "pid"])[["d", "pid", "sc", "sc0"]]
out_by = collections.defaultdict(list); q_by = collections.Counter()
for d_, t_, p_, s_ in zip(INJ.d, INJ.tri, INJ.pid, INJ.st):
    if t_ and p_:
        if s_ in ("Out", "Doubtful"): out_by[(d_, t_)].append(p_)
        elif s_ == "Questionable": q_by[(d_, t_)] += 1
outset = set((d_, p_) for (d_, t_), v in out_by.items() for p_ in v)
n0 = len(L); kill = L.void.values & np.array([(a, b) in outset for a, b in zip(L.d, L.pid)], bool); L = L[~kill].reset_index(drop=True); log(f"removed {n0-len(L)} voided legs of players listed Out/Doubtful at build time")
log("game lines")
GL = q("""select game_date d, snapshot_label lab, home_team, market, outcome, percentile_cont(0.5) within group (order by point::float8) pt from nba_market.game_lines_snapshots
   where market in ('spreads','totals') and game_date>=%s and snapshot_label in ('morning','window') group by 1,2,3,4,5""", (since,))
GL["d"] = pd.to_datetime(GL.d).astype("datetime64[ns]"); GL["tri"] = GL.home_team.map(lambda s: full2tri.get(nn(s)))
sp = GL[(GL.market == "spreads") & (GL.outcome == GL.home_team)].groupby(["d", "tri", "lab"]).pt.first().unstack()
tl = GL[(GL.market == "totals") & (GL.outcome == "Over")].groupby(["d", "tri", "lab"]).pt.first().unstack()
for x in (sp, tl):
    for c in ("morning", "window"):
        if c not in x: x[c] = np.nan
spd = {k: (a, b) for k, a, b in zip(sp.index, sp["window"], sp["morning"])}; tld = {k: (a, b) for k, a, b in zip(tl.index, tl["window"], tl["morning"])}
log("referees")
OFF = q("select game_id, official_id from nba_stats.game_officials")
gtot = G.groupby("game_id").agg(d=("d", "first"), pf=("pf", "sum"), fta=("fta", "sum"), pts=("pts", "sum"))
OFF = OFF.merge(gtot, on="game_id", how="inner").sort_values(["official_id", "d"])
for c in ("pf", "fta", "pts"):
    OFF["r_" + c] = OFF.groupby("official_id")[c].transform(lambda s: s.shift().expanding(5).mean())
refg = OFF.groupby("game_id")[["r_pf", "r_fta", "r_pts"]].mean()
lead = OFF.groupby("game_id").official_id.min().to_dict()
log("team context")
TG = G.groupby(["team", "d"]).agg(game_id=("game_id", "first"), tri=("tri", "first"), opp_tri=("opp_tri", "first"), home=("home", "first"), pace=("pace", "mean"), def_rating=("def_rating", "mean"), pts=("pts", "sum")).reset_index().sort_values(["team", "d"])
tg = TG.groupby("team")
TG["rest"] = tg.d.diff().dt.days.clip(upper=10)
TG["pace10"] = tg.pace.transform(lambda s: s.shift().rolling(10, min_periods=3).mean())
TG["def10"] = tg.def_rating.transform(lambda s: s.shift().rolling(10, min_periods=3).mean())
TG["g4"] = [0] * len(TG); TG["g6"] = [0] * len(TG); TG["road"] = 0
for t, ix in tg.indices.items():
    ds = TG.d.values[ix].astype("datetime64[D]").astype(int); h = TG.home.values[ix]
    TG.iloc[ix, TG.columns.get_loc("g4")] = [int(((ds[:i + 1] >= ds[i] - 3)).sum()) for i in range(len(ds))]
    TG.iloc[ix, TG.columns.get_loc("g6")] = [int(((ds[:i + 1] >= ds[i] - 5)).sum()) for i in range(len(ds))]
    r = 0; out = []
    for x in h:
        r = 0 if x == 1 else r + 1; out.append(r)
    TG.iloc[ix, TG.columns.get_loc("road")] = out
tgk = {(a, b): i for i, (a, b) in enumerate(zip(TG.tri, TG.d))}
al = G.groupby(["opp_tri", "pos", "d"])[STATS].sum().reset_index().sort_values(["opp_tri", "pos", "d"])
al_roll = al.groupby(["opp_tri", "pos"])[STATS].transform(lambda s: s.shift().rolling(20, min_periods=5).mean())
lg = al.groupby(["pos", "d"])[STATS].mean().sort_index()
lg_roll = lg.groupby(level=0).transform(lambda s: s.shift().rolling(30, min_periods=5).mean())
lgv = lg_roll.reindex(pd.MultiIndex.from_arrays([al.pos, al.d])).values
DEFP = al_roll.values / np.where(lgv > 0, lgv, np.nan)
defhist = {k: (v.d.values, v.index.values) for k, v in al.groupby(["opp_tri", "pos"])}
log("on/off redistribution")
OO = ["min", "points", "rebounds", "assists", "threes_made", "fga", "stocks", "turnovers", "usg"]
gv = np.nan_to_num(G[OO].values.astype(float))
need = collections.defaultdict(set)
for d_, p_ in zip(L.d, L.pid): need[d_].add(p_)
team_games = collections.defaultdict(list)
for (t_, d_), ix in G.groupby(["tri", "d"]).indices.items(): team_games[t_].append((d_, ix))
pid_arr = G.pid.values
ooacc = {}
for t_, games in team_games.items():
    games.sort(key=lambda x: x[0]); gdates = {g[0] for g in games}
    sched = sorted(gdates | {d_ for (d_, tt) in out_by if tt == t_ and d_ > games[-1][0]})
    by = {g[0]: g[1] for g in games}; W = {}; O = {}; recent = collections.deque(maxlen=15)
    for d_ in sched:
        outs = out_by.get((d_, t_), [])
        roster = set().union(*recent) if recent else set()
        if outs and d_ in need:
            for p_ in roster & need[d_]:
                acc = np.zeros(len(OO)); cnt = 0
                for t2 in outs:
                    if t2 == p_: continue
                    w = W.get((p_, t2)); o = O.get((p_, t2))
                    if w and o and w[1] >= 3 and o[1] >= 1:
                        acc += (o[0] / o[1] - w[0] / w[1]) * (o[1] / (o[1] + 6.0)); cnt += 1
                ooacc[(d_, p_)] = (acc, cnt)
        if d_ in by:
            ix = by[d_]; pl = {pid_arr[i]: i for i in ix}
            for p_, i in pl.items():
                for t2 in roster | set(pl):
                    if t2 == p_: continue
                    dct = W if t2 in pl else O
                    e = dct.get((p_, t2))
                    if e is None: dct[(p_, t2)] = [gv[i].copy(), 1]
                    else: e[0] += gv[i]; e[1] += 1
            recent.append(set(pl))
log(f"on/off entries {len(ooacc)}")
log("player state")
def roll_state(G_, cols_n=20):
    """state AFTER each game (merge_asof strictly-backward later)."""
    V = G_[STATS].values.astype(float); n = len(G_)
    mins = G_["min"].values.astype(float); usg = G_["usg"].values.astype(float); st = G_["starter"].values.astype(float)
    last = np.full((n, cols_n, NS), np.nan, np.float32); mlast = np.full((n, cols_n), np.nan); ulast = np.full((n, cols_n), np.nan); slast = np.full((n, cols_n), np.nan)
    pid = G_.pid.values; start = 0
    for i in range(n):
        if i and pid[i] != pid[i - 1]: start = i
        k = min(cols_n, i - start + 1)
        last[i, :k] = V[i - k + 1:i + 1][::-1]; mlast[i, :k] = mins[i - k + 1:i + 1][::-1]; ulast[i, :k] = usg[i - k + 1:i + 1][::-1]; slast[i, :k] = st[i - k + 1:i + 1][::-1]
    return last, mlast, ulast, slast
LAST, MLAST, ULAST, SLAST = roll_state(G)
def nm_(a, k, ax=1): return np.nanmean(a[:, :k], axis=ax)
w_ew = (0.5 ** (np.arange(20) / 5.0))
def ew(a):
    mask = ~np.isnan(a); w = w_ew.reshape((1, 20) + (1,) * (a.ndim - 2))
    return np.nansum(a * w, axis=1) / np.maximum((mask * w).sum(axis=1), 1e-9)
PS = {}
PS["min_ew"] = ew(MLAST); PS["min_l3"] = nm_(MLAST, 3); PS["min_l10"] = nm_(MLAST, 10); PS["min_sd"] = np.nanstd(MLAST[:, :10], axis=1); PS["min_trend"] = PS["min_l3"] - np.nanmean(MLAST[:, :15], axis=1)
PS["usg_ew"] = ew(ULAST); PS["usg_trend"] = nm_(ULAST, 3) - np.nanmean(ULAST[:, :15], axis=1); PS["start5"] = nm_(SLAST, 5); PS["start_chg"] = SLAST[:, 0] - np.nanmean(SLAST[:, 1:10], axis=1)
PS["pm_last"] = G.plus_minus.values; PS["min_last"] = MLAST[:, 0]; PS["pf5"] = np.nanmean(LAST[:, :5, SI["personal_fouls"]], axis=1)
PS["gms_season"] = G.groupby(["pid", "season"]).cumcount().values + 1.0; PS["gms_total"] = G.groupby("pid").cumcount().values + 1.0
S2 = {}
S2["l5"] = np.nanmean(LAST[:, :5], axis=1); S2["l10"] = np.nanmean(LAST[:, :10], axis=1); S2["m20"] = np.nanmedian(LAST, axis=1); S2["ew"] = ew(LAST)
S2["sd"] = np.nanstd(LAST, axis=1); S2["q20"] = np.nanpercentile(LAST, 20, axis=1); S2["q80"] = np.nanpercentile(LAST, 80, axis=1)
cen = LAST - np.nanmean(LAST, axis=1, keepdims=True); S2["skew"] = np.nanmean(cen ** 3, axis=1) / np.maximum(np.nanstd(LAST, axis=1), 1e-6) ** 3
S2["lastg"] = LAST[:, 0]
S2["rate"] = ew(LAST) / np.maximum(PS["min_ew"][:, None], 4.0)
seas = G.groupby(["pid", "season"])[STATS].expanding().mean().reset_index(level=[0, 1], drop=True).sort_index()
S2["seas"] = seas.values
S2 = {k: v.astype(np.float32) for k, v in S2.items()}
G["dint"] = G.d.values.astype("datetime64[D]").astype(int)
K = pd.concat([L[["d", "pid"]], G[["d", "pid"]]]).drop_duplicates().sort_values(["d", "pid"]).reset_index(drop=True)
Gs = G[["d", "pid"]].copy(); Gs["srow"] = np.arange(len(G)); Gs = Gs.sort_values("d", kind="stable")
K = pd.merge_asof(K, Gs, on="d", by="pid", allow_exact_matches=False)
K["srow"] = K.srow.fillna(-1).astype(np.int64)
K = K.merge(G[["d", "pid", "team", "tri", "game_id"]], on=["d", "pid"], how="left")
inj_tri = dict(zip(zip(INJ.d, INJ.pid), INJ.tri))
prev_tri = G.tri.values
miss = K.tri.isna().values
K.loc[miss, "tri"] = [inj_tri.get((a, b)) or (prev_tri[r] if r >= 0 else None) for a, b, r in zip(K.d[miss], K.pid[miss], K.srow[miss])]
log(f"player-date keys {len(K)}")
nk = len(K); sr = K.srow.values; has = sr >= 0
F = {}
for k_, v in PS.items(): F[k_] = np.where(has, v[np.maximum(sr, 0)], np.nan).astype(np.float32)
gd = K.d.values.astype("datetime64[D]").astype(int)
F["days_off"] = np.where(has, np.minimum(gd - G.dint.values[np.maximum(sr, 0)], 30), np.nan).astype(np.float32)
pl = players.set_index("pid")
for c in ("height_inches", "age", "years_pro"): F[c] = pd.to_numeric(K.pid.map(pl[c]), errors="coerce").values.astype(np.float32)
F["pos_c"] = K.pid.map(posmap).map({"G": 0, "F": 1, "C": 2}).fillna(1).values.astype(np.float32)
ik = K[["d", "pid"]].merge(own_inj, on=["d", "pid"], how="left")
F["own_status"] = ik.sc.fillna(0).values.astype(np.float32); F["status_chg"] = (ik.sc.fillna(0) - ik.sc0.fillna(0)).values.astype(np.float32)
cols = ["home", "rest", "b2b", "g4", "g6", "road", "pace10", "def10", "opp_pace10", "opp_def10", "opp_rest", "opp_b2b", "altitude", "spread", "abs_spread", "total", "implied", "spread_move", "total_move",
        "ref_pf", "ref_fta", "ref_pts", "n_out", "vac_min", "vac_usg", "n_q", "month", "dow", "season_day", "revenge", "days_to_asb", "spread_signed_fav"]
for c in cols: F[c] = np.full(nk, np.nan, np.float32)
oppcol = np.empty(nk, object); leadref = np.zeros(nk, np.int64)
vac_stat = np.zeros((nk, NS), np.float32)
prior_teams = collections.defaultdict(list)
for p_, d_, t_ in zip(G.pid, G.d, G.tri): prior_teams[p_].append((d_, t_))
phist = {p_: (v.d.values, v.index.values) for p_, v in G.groupby("pid")}
def state_row(p_, d64):
    h = phist.get(p_)
    if h is None: return -1
    i = np.searchsorted(h[0], d64) - 1
    return int(h[1][i]) if i >= 0 else -1
vac_cache = {}
def vac(d_, t_):
    k_ = (d_, t_)
    if k_ not in vac_cache:
        vm = 0.0; vu = 0.0; vs = np.zeros(NS); n = 0
        for p_ in out_by.get(k_, []):
            r = state_row(p_, np.datetime64(d_))
            if r < 0 or (np.datetime64(d_) - G.d.values[r]) > np.timedelta64(30, "D"): continue
            vm += np.nan_to_num(PS["min_ew"][r]); vu += np.nan_to_num(PS["usg_ew"][r]); vs += np.nan_to_num(S2["ew"][r]); n += 1
        vac_cache[k_] = (vm, vu, vs, n)
    return vac_cache[k_]
def ssn_start(d_):
    y = d_.year if d_.month >= 7 else d_.year - 1
    return pd.Timestamp(y, 10, 21)
asb = {2024: pd.Timestamp("2025-02-15"), 2025: pd.Timestamp("2026-02-14"), 2026: pd.Timestamp("2027-02-20"), 2023: pd.Timestamp("2024-02-17")}
sched_opp = {}
M = q("select distinct game_date d, home_team, away_team from nba_market.game_lines_snapshots where game_date>=%s", (since,))
for d_, h_, a_ in zip(pd.to_datetime(M.d).astype("datetime64[ns]"), M.home_team, M.away_team):
    h = full2tri.get(nn(h_)); a = full2tri.get(nn(a_))
    if h and a: sched_opp[(h, d_)] = (a, 1); sched_opp[(a, d_)] = (h, 0)
for i, (d_, p_, t_) in enumerate(zip(K.d, K.pid, K.tri)):
    if not t_ or not isinstance(t_, str): continue
    j = tgk.get((t_, d_))
    if j is not None: opp = TG.opp_tri.values[j]; home = TG.home.values[j]
    else:
        so = sched_opp.get((t_, d_))
        if not so: continue
        opp, home = so
    oppcol[i] = opp; F["home"][i] = home
    if j is not None:
        for c, sc_ in (("rest", "rest"), ("g4", "g4"), ("g6", "g6"), ("road", "road"), ("pace10", "pace10"), ("def10", "def10")): F[c][i] = TG[sc_].values[j]
        F["b2b"][i] = 1.0 if TG.rest.values[j] == 1 else 0.0
        gid = TG.game_id.values[j]
        if gid in refg.index:
            r = refg.loc[gid]; F["ref_pf"][i] = r.r_pf; F["ref_fta"][i] = r.r_fta; F["ref_pts"][i] = r.r_pts; leadref[i] = hash(lead.get(gid)) % (10 ** 9)
    jo = tgk.get((opp, d_))
    if jo is not None:
        F["opp_pace10"][i] = TG.pace10.values[jo]; F["opp_def10"][i] = TG.def10.values[jo]; F["opp_rest"][i] = TG.rest.values[jo]; F["opp_b2b"][i] = 1.0 if TG.rest.values[jo] == 1 else 0.0
    F["altitude"][i] = 1.0 if (home == 0 and opp in ("DEN", "UTA")) else 0.0
    htri = t_ if home == 1 else opp
    s = spd.get((d_, htri)); tt = tld.get((d_, htri))
    if s is not None:
        sv = s[0] if home == 1 else -s[0]; F["spread"][i] = sv; F["abs_spread"][i] = abs(s[0]); F["spread_move"][i] = (s[0] - s[1]) * (1 if home == 1 else -1); F["spread_signed_fav"][i] = 1.0 if sv < 0 else 0.0
    if tt is not None:
        F["total"][i] = tt[0]; F["total_move"][i] = tt[0] - tt[1]
        if s is not None: F["implied"][i] = tt[0] / 2 - (F["spread"][i]) / 2
    vm, vu, vs, n = vac(d_, t_); F["vac_min"][i] = vm; F["vac_usg"][i] = vu; F["n_out"][i] = n; vac_stat[i] = vs; F["n_q"][i] = q_by.get((d_, t_), 0)
    F["month"][i] = d_.month; F["dow"][i] = d_.dayofweek
    st_ = ssn_start(d_); F["season_day"][i] = (d_ - st_).days; F["days_to_asb"][i] = max(-60, min(60, (asb.get(st_.year, d_) - d_).days))
    F["revenge"][i] = 1.0 if any(tm == opp and pdd < d_ and tm != t_ for pdd, tm in prior_teams.get(p_, [])) else 0.0
log("context filled")
OOA = np.zeros((nk, len(OO)), np.float32); OOC = np.zeros(nk, np.float32)
for i, (d_, p_) in enumerate(zip(K.d, K.pid)):
    e = ooacc.get((d_, p_))
    if e: OOA[i] = e[0]; OOC[i] = e[1]
F["oo_min"] = OOA[:, 0]; F["oo_usg"] = OOA[:, 8]; F["oo_n"] = OOC
log("leg features")
L = L.reset_index(drop=True)
kidx = pd.Series(np.arange(nk), index=pd.MultiIndex.from_frame(K[["d", "pid"]]))
ki = kidx.reindex(pd.MultiIndex.from_frame(L[["d", "pid"]])).values.astype(np.int64)
si = L.prop.map(SI).fillna(-1).values.astype(np.int64)
line = L.line.values.astype(np.float32); over = (L.side.values == "Over")
srow = K.srow.values[ki]; okS = (srow >= 0) & (si >= 0)
rr = np.maximum(srow, 0); ss = np.maximum(si, 0)
X = {k_: v[ki] for k_, v in F.items()}
def S(k_): return np.where(okS, S2[k_][rr, ss], np.nan).astype(np.float32)
for k_ in ("l5", "l10", "m20", "ew", "sd", "q20", "q80", "skew", "rate", "seas", "lastg"): X["st_" + k_] = S(k_)
sgn = np.where(over, 1.0, -1.0).astype(np.float32)
sdv = np.maximum(X["st_sd"], 0.5)
X["z_ew"] = sgn * (X["st_ew"] - line) / sdv; X["z_med"] = sgn * (X["st_m20"] - line) / sdv; X["z_seas"] = sgn * (X["st_seas"] - line) / sdv; X["z_l5"] = sgn * (X["st_l5"] - line) / sdv
X["floor_gap"] = sgn * (np.where(over, X["st_q20"], X["st_q80"]) - line); X["cv"] = X["st_sd"] / np.maximum(X["st_ew"], 0.5)
X["hot"] = sgn * (X["st_l5"] - X["st_m20"]) / sdv; X["regress"] = sgn * (X["st_lastg"] - X["st_ew"]) / sdv
X["proj"] = X["st_rate"] * np.maximum(X["min_ew"] + X["oo_min"], 0); X["z_proj"] = sgn * (X["proj"] - line) / sdv
vs_ = np.where(si >= 0, vac_stat[ki, ss], np.nan).astype(np.float32); X["vac_stat"] = vs_; X["vac_ratio"] = vs_ / np.maximum(X["st_ew"], 1.0)
ood = np.zeros(len(L), np.float32)
for p_, parts in {"points": [1], "rebounds": [2], "assists": [3], "threes_made": [4], "fga": [5], "stocks": [6], "turnovers": [7], "pra": [1, 2, 3], "pts_reb": [1, 2], "pts_ast": [1, 3], "reb_ast": [2, 3]}.items():
    m_ = L.prop.values == p_; ood[m_] = OOA[ki[m_]][:, parts].sum(1)
X["oo_stat"] = ood; X["oo_z"] = sgn * ood / sdv
def gl_hit(N):
    out = np.full(len(L), np.nan, np.float32); cnt = np.zeros(len(L), np.float32)
    for c0 in range(0, len(L), 400000):
        sl = slice(c0, c0 + 400000)
        vals = LAST[rr[sl], :N, ss[sl]]; ln = line[sl][:, None]; ov = over[sl][:, None]
        nanm = np.isnan(vals); hit = np.where(ov, vals > ln, vals < ln) & ~nanm
        c = (~nanm).sum(1); out[sl] = np.where(okS[sl] & (c > 0), hit.sum(1) / np.maximum(c, 1), np.nan); cnt[sl] = np.where(okS[sl], c, 0)
    return out, cnt
for N in (5, 10, 20): X[f"gl{N}"], X[f"gl{N}_n"] = gl_hit(N)
def gl_group(keycols, N, tag):
    """hit rate vs current line over last N games of the same player within a condition (opp / venue / rest)."""
    gg = G.sort_values(keycols + ["d"], kind="stable").reset_index()
    V = gg[STATS].values.astype(np.float32); gid = gg.groupby(keycols, sort=False).ngroup().values
    last = np.full((len(gg), N, NS), np.nan, np.float32); start = 0
    for i in range(len(gg)):
        if i and gid[i] != gid[i - 1]: start = i
        k_ = min(N, i - start + 1); last[i, :k_] = V[i - k_ + 1:i + 1][::-1]
    right = gg[keycols + ["d"]].copy(); right["row"] = np.arange(len(gg)); right = right.sort_values("d", kind="stable")
    return last, right
def gl_cond(tag, keycols, keyvals, N):
    last, right = gl_group(keycols, N, tag)
    left = pd.DataFrame(keyvals); left["d"] = L.d.values; left["i"] = np.arange(len(L))
    for c in keycols:
        right[c] = right[c].astype(str); left[c] = left[c].astype(str)
    mm_ = pd.merge_asof(left.sort_values("d", kind="stable"), right, on="d", by=keycols, allow_exact_matches=False).sort_values("i")
    row = mm_.row.fillna(-1).values.astype(np.int64); ok = (row >= 0) & (si >= 0)
    out = np.full(len(L), np.nan, np.float32); cnt = np.zeros(len(L), np.float32)
    for c0 in range(0, len(L), 400000):
        sl = slice(c0, c0 + 400000)
        vals = last[np.maximum(row[sl], 0), :, ss[sl]]; nanm = np.isnan(vals)
        hit = np.where(over[sl][:, None], vals > line[sl][:, None], vals < line[sl][:, None]) & ~nanm
        c = (~nanm).sum(1); out[sl] = np.where(ok[sl] & (c > 0), hit.sum(1) / np.maximum(c, 1), np.nan); cnt[sl] = np.where(ok[sl], c, 0)
    return out, cnt
L["opp"] = oppcol[ki]; L["tri"] = K.tri.values[ki]
homev = X["home"]; b2bv = np.nan_to_num(X["b2b"], nan=0)
G["opp_k"] = G.opp_tri; G["home_k"] = G.home.astype(int).astype(str)
G["rest_k"] = (G.groupby("pid").d.diff().dt.days.fillna(3) <= 1).astype(int).astype(str)
X["glopp"], X["glopp_n"] = gl_cond("opp", ["pid", "opp_k"], {"pid": L.pid.values, "opp_k": L.opp.fillna("?").values}, 8)
X["glha"], X["glha_n"] = gl_cond("ha", ["pid", "home_k"], {"pid": L.pid.values, "home_k": np.where(np.nan_to_num(homev, nan=-1) == 1, "1", "0")}, 15)
X["glrest"], X["glrest_n"] = gl_cond("rest", ["pid", "rest_k"], {"pid": L.pid.values, "rest_k": np.where(b2bv == 1, "1", "0")}, 15)
dpv = np.full(len(L), np.nan, np.float32)
pos_l = L.pid.map(posmap).fillna("F").values
dp_cache = {}
for i, (o, p_, d_, s_) in enumerate(zip(L.opp.values, pos_l, L.d.values, si)):
    if s_ < 0 or not isinstance(o, str): continue
    k_ = (o, p_, d_)
    j = dp_cache.get(k_)
    if j is None:
        h = defhist.get((o, p_))
        if h is None: j = -1
        else:
            t = np.searchsorted(h[0], d_)
            if t < len(h[0]) and h[0][t] == d_: j = int(h[1][t])
            elif t > 0: j = int(h[1][t - 1])
            else: j = -1
        dp_cache[k_] = j
    if j >= 0: dpv[i] = DEFP[j, s_]
X["def_pos"] = dpv; X["def_pos_side"] = sgn * (dpv - 1)
log("market")
RM = q("select game_date d, player, market, line::float8 line, p_over_book p, p_over_sd sd, books from nba_market.rung_market where snapshot_label='window' and game_date>=%s", (since,))
RM["d"] = pd.to_datetime(RM.d).astype("datetime64[ns]"); RM["prop"] = RM.market.map(lambda s: MK_INV.get(str(s).replace("_alternate", "")))
RM = RM[RM.prop.notna() & RM.p.notna()]
u = {s: name2pid.get(nn(s)) for s in RM.player.unique()}; RM["pid"] = RM.player.map(u); RM = RM[RM.pid.notna()]
for c in ("p", "sd", "books", "line"): RM[c] = pd.to_numeric(RM[c], errors="coerce")
RM = RM.sort_values("books", ascending=False).drop_duplicates(["d", "pid", "prop", "line"])
log(f"rung rows {len(RM)}")
disp = {}
gm = G.groupby(["pid", "season"])[STATS].agg(["mean", "var", "count"])
for s in STATS:
    a = gm[s]; a = a[(a["count"] >= 20) & (a["mean"] > 0.3)]
    ex = (a["var"] - a["mean"]); r = float(np.median((a["mean"] ** 2 / ex)[ex > 0])) if (ex > 0).mean() > 0.5 else 200.0
    disp[s] = max(min(r, 200.0), 1.0)
MUG = np.exp(np.linspace(np.log(0.01), np.log(90), 600))
SF = {}
for s in STATS:
    r = disp[s]; k_ = np.arange(0, 121)
    SF[s] = sps.nbinom.sf(k_[None, :], r, (r / (r + MUG))[:, None])
def mu_from_p(prop, ln, p):
    out = np.full(len(ln), np.nan)
    kk = np.clip(np.floor(ln).astype(int), 0, 120)
    for k_ in np.unique(kk):
        m_ = kk == k_; col = SF[prop][:, k_]
        out[m_] = np.exp(np.interp(np.clip(p[m_], .01, .99), col, np.log(MUG)))
    return out
def p_from_mu(prop, mu, ln):
    kk = np.clip(np.floor(ln).astype(int), 0, 120)
    out = np.full(len(mu), np.nan)
    for k_ in np.unique(kk):
        m_ = (kk == k_) & np.isfinite(mu)
        out[m_] = np.interp(np.log(np.clip(mu[m_], .01, 90)), np.log(MUG), SF[prop][:, k_])
    return out
RM["mu"] = np.nan
for s, ix in RM.groupby("prop").indices.items():
    RM.iloc[ix, RM.columns.get_loc("mu")] = mu_from_p(s, RM.line.values[ix], RM.p.values[ix])
RM["dist50"] = (RM.p - .5).abs()
w_ = np.clip(RM.books.fillna(1).values, 1, 12) * np.clip(1 - 1.6 * RM.dist50.values, .1, 1)
RM["wmu"] = w_ * RM.mu; RM["w"] = w_
agg = RM.groupby(["d", "pid", "prop"]).agg(wmu=("wmu", "sum"), w=("w", "sum"), books=("books", "max"), sd=("sd", "mean"), nl=("line", "size"))
agg["mu"] = agg.wmu / agg.w
main = RM.sort_values(["dist50", "books"], ascending=[True, False]).drop_duplicates(["d", "pid", "prop"]).set_index(["d", "pid", "prop"])
ex = RM.set_index(["d", "pid", "prop", "line"])[["p", "books"]]
mi = pd.MultiIndex.from_frame(L[["d", "pid", "prop"]])
A = agg.reindex(mi); Mn = main.reindex(mi)
E = ex.reindex(pd.MultiIndex.from_frame(L[["d", "pid", "prop", "line"]]))
mu_m = A.mu.values
p_over = np.full(len(L), np.nan)
for s, ix in L.groupby("prop").indices.items():
    if s in SF: p_over[ix] = p_from_mu(s, mu_m[ix], line[ix])
p_over = np.where(np.isfinite(E.p.values), E.p.values, p_over)
X["p_mkt"] = np.where(over, p_over, 1 - p_over).astype(np.float32)
X["mkt_exact"] = np.isfinite(E.p.values).astype(np.float32)
X["books"] = A.books.values.astype(np.float32); X["mkt_sd"] = A.sd.values.astype(np.float32); X["n_lines"] = A.nl.values.astype(np.float32)
X["gap_book"] = (sgn * (Mn.line.values - line) / sdv).astype(np.float32)
X["mkt_mu_z"] = (sgn * (mu_m - line) / sdv).astype(np.float32)
for a, tag in (("prizepicks", "pp"), ("underdog", "ud")):
    ref_l = L[(L.app == a) & (L["lt"] == "regular") & (~L.derived)].groupby(["d", "pid", "prop"]).line.median()
    X["gap_" + tag] = (sgn * (ref_l.reindex(mi).values - line) / sdv).astype(np.float32)
X["n_apps"] = L[~L.derived].groupby(["d", "pid", "prop"]).app.nunique().reindex(mi).values.astype(np.float32)
MV = q("""select game_date d, bookmaker app, player, market_key mk, side, percentile_cont(0.5) within group (order by line::float8) line0 from nba_market.board_snapshots
   where snapshot_label='morning' and game_date>=date '2026-10-01' and bookmaker = any(%s) and market_key not like '%%alternate%%' group by 1,2,3,4,5""", (list(DFS),))
MV["d"] = pd.to_datetime(MV.d).astype("datetime64[ns]"); MV["prop"] = MV.mk.map(MK_INV); MV = MV[MV.prop.notna()]
u = {s: name2pid.get(nn(s)) for s in MV.player.unique()}; MV["pid"] = MV.player.map(u); MV = MV[MV.pid.notna()]
mvs = MV.groupby(["d", "pid", "prop", "app"]).line0.median()
l0 = mvs.reindex(pd.MultiIndex.from_frame(L[["d", "pid", "prop", "app"]])).values
X["line_move"] = (sgn * (line - l0)).astype(np.float32)
log(f"market p coverage {np.isfinite(X['p_mkt']).mean():.3f} exact {X['mkt_exact'].mean():.3f}; by app " + str({a: round(float(np.isfinite(X['p_mkt'][L.app.values == a]).mean()), 2) for a in APPS}))
def period(d):
    y = d.year if d.month >= 7 else d.year - 1
    if d.month >= 7 and d.month < 10: return -1
    if (d.month == 4 and d.day > 13) or d.month in (5, 6): return -1
    a = d <= pd.Timestamp(y, 11, 8)
    return {2024: 0, 2025: 2, 2026: 4}.get(y, -2) + (0 if a else 1)
pm = {pd.Timestamp(d_): period(pd.Timestamp(d_)) for d_ in L.d.unique()}
L["per"] = L.d.map(pm).astype(int)
L["ym"] = L.d.dt.year * 12 + L.d.dt.month
L["mm"] = (L.mult / L.app.map(REF)).astype(float)
L.loc[L["lt"] == "regular", "mm"] = L.loc[L["lt"] == "regular", "mm"].where(L.app.isin(["sleeper", "fliff"]), 1.0)
PER = ["24A", "24B", "25A", "25B", "26A", "26B"]
APPC = L.app.map({a: i for i, a in enumerate(APPS)}).values.astype(np.int64)
won = L.won.values.astype(np.float32); void = L.void.values.astype(bool); per = L.per.values.astype(np.int64)
day_codes, days_u = pd.factorize(L.d, sort=True); days_u = pd.DatetimeIndex(days_u)
pidc = pd.factorize(L.pid)[0].astype(np.int64); teamc = pd.factorize(L.tri.fillna("?"))[0].astype(np.int64)
mult = L.mult.values.astype(np.float64); mmv = L.mm.values.astype(np.float64)
ltv = L["lt"].to_numpy(dtype=object); sidev = L.side.to_numpy(dtype=object); propv = L.prop.to_numpy(dtype=object)
log(f"periods {L.per.value_counts().sort_index().to_dict()} voidrate {void.mean():.4f}")
@njit(cache=False)
def greedy(starts, order, pid, team, size, nmax, cap, npid):
    nd = len(starts) - 1
    out = np.full((nd * nmax, size), -1, np.int64); meta = np.zeros((nd * nmax, 2), np.int64); ns = 0
    used = np.zeros(npid, np.int64)
    for d in range(nd):
        a = starts[d]; b = min(starts[d + 1], a + 220)
        if b - a < size: continue
        first = ns
        for k in range(nmax):
            cur = np.full(size, -1, np.int64); c = 0
            for j in range(a, b):
                i = order[j]; p = pid[i]
                if used[p] >= cap: continue
                bad = False
                for x in range(c):
                    if team[cur[x]] == team[i] or pid[cur[x]] == p: bad = True
                if bad: continue
                for s in range(first, ns):
                    sh = 0; inn = False
                    for y in range(size):
                        q_ = pid[out[s, y]]
                        if q_ == p: inn = True
                        for x in range(c):
                            if pid[cur[x]] == q_: sh += 1
                    if inn and sh >= 1:
                        bad = True; break
                if bad: continue
                cur[c] = i; c += 1
                if c == size: break
            if c < size: break
            for x in range(size):
                out[ns, x] = cur[x]; used[pid[cur[x]]] += 1
            meta[ns, 0] = d; meta[ns, 1] = k; ns += 1
        for s in range(first, ns):
            for y in range(size): used[pid[out[s, y]]] = 0
    return out[:ns], meta[:ns]
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
UDF = {3: {3: 3.25, 2: 1.09}, 4: {4: 7.2, 3: 1.5}, 5: {5: 10.0, 4: 2.5}, 6: {6: 25.0, 5: 2.6, 4: 0.25}}
STRUCT = {"prizepicks": [(2, 0), (3, 0), (4, 0), (5, 0), (6, 0), (3, 1), (4, 1), (5, 1), (6, 1)], "underdog": [(2, 0), (3, 1), (4, 1), (5, 1), (6, 1)],
          "sleeper": [(2, 0), (3, 0), (4, 0), (5, 0), (6, 0), (3, 1), (4, 1), (5, 1), (6, 1)], "fliff": [(2, 0), (3, 0), (4, 0), (5, 0), (6, 0), (3, 1), (4, 1), (5, 1), (6, 1)],
          "betr": [(2, 0), (3, 0), (4, 0), (3, 1), (4, 1)]}
def price(app, size, flex, W, V, idx):
    """W: (..., nslips, size) won; V void (nslips,size). returns payout multiple."""
    mm = np.where(V, 1.0, mmv[idx]); ml = np.where(V, 1.0, mult[idx])
    n2 = size - V.sum(1); hitm = (W > 0) & ~V; h = hitm.sum(-1)
    out = np.zeros(h.shape)
    if app == "sleeper":
        F_ = ml.prod(1)
        allh = h == n2
        power = F_ * 0.92
        if flex:
            rr_all = F_ * np.where(V, 0, 1 / ml).sum(1) / np.maximum(n2, 1) * 0.92
            missm = np.where((~hitm) & ~V, ml, 1.0).prod(-1)
            rr_one = F_ / missm / np.maximum(n2, 1) * 0.92
            out = np.where(n2 >= 3, np.where(allh, rr_all, np.where(h == n2 - 1, rr_one, 0.0)), np.where(allh, power, 0.0))
        else: out = np.where(allh, power, 0.0)
        return np.where(n2 < 2, 1.0, out)
    F_all = (ml if app == "fliff" and not flex else mm).prod(1)
    F_hit = np.where(hitm, mm, 1.0).prod(-1)
    pw2 = {"underdog": 3.5, "prizepicks": 3.0, "betr": 3.0, "fliff": 3.0}[app]
    for n in range(2, size + 1):
        msk = n2 == n
        if not msk.any(): continue
        allh = h == n
        if app == "fliff" and not flex: val = np.where(allh, F_all, 0.0)
        elif app == "underdog":
            if n == 2: val = np.where(allh, pw2 * F_all, 0.0)
            else:
                tab = np.zeros(7)
                for k_, v_ in UDF[n].items(): tab[k_] = v_
                val = tab[h] * np.where(allh, F_all, np.minimum(F_all, F_hit))
        else:
            if (not flex) or n == 2: val = np.where(allh, PPP[n] * F_all, 0.0)
            else:
                tab = np.zeros(7)
                for k_, v_ in PPF[n].items(): tab[k_] = v_
                val = tab[h] * np.where(allh, F_all, np.minimum(F_all, F_hit))
        out = np.where(msk, val, out)
    return np.where(n2 < 2, 1.0, out)
NPERM = 10
mbin = np.digitize(L.mult.values, [1.15, 1.25, 1.35, 1.45, 1.55, 1.65, 1.73, 1.80, 1.87, 1.95, 2.1, 2.3, 2.6, 3.0, 3.6, 4.5, 6, 8])
gk = pd.factorize(pd.MultiIndex.from_arrays([L.d, L.app, L.prop, L["lt"], L.side, L.void, mbin]))[0]
rng = np.random.default_rng(11)
ordg = np.argsort(gk, kind="stable")
WP = np.zeros((NPERM, len(L)), np.int8)
for k_ in range(NPERM):
    perm = np.lexsort((rng.random(len(L)), gk)); WP[k_, ordg] = won[perm].astype(np.int8)
NLIST = (1, 3, 6, 10, 20, 30)
LTSETS = {"reg": ("regular",), "reg+low": ("regular", "goblin", "lower_payout"), "all": ("regular", "goblin", "lower_payout", "demon", "higher_payout"),
          "low": ("goblin", "lower_payout"), "high": ("demon", "higher_payout")}
PGRP = {"ALL": None, "core4": ["points", "rebounds", "assists", "threes_made"], "combos": ["pra", "pts_reb", "pts_ast", "reb_ast"], "defmisc": ["steals", "blocks", "stocks", "turnovers", "double_double", "fantasy_score"]}
for p_ in ["points", "rebounds", "assists", "threes_made", "pra"]: PGRP["p:" + p_] = [p_]
LTMASK = {k_: np.isin(ltv, v) for k_, v in LTSETS.items()}
SIDEMASK = {"both": np.ones(len(L), bool), "Over": sidev == "Over", "Under": sidev == "Under"}
PGMASK = {k_: (np.ones(len(L), bool) if v is None else np.isin(propv, v)) for k_, v in PGRP.items()}
APPIDX = {a: np.where((L.app.values == a) & (per >= 0))[0] for a in APPS}
npid = int(pidc.max()) + 1
dper = np.array([pm[d_] for d_ in days_u])
b_days = np.where(dper == 5)[0]; bmid = b_days[len(b_days) // 2] if len(b_days) else 10 ** 9
class Results:
    def __init__(self):
        self.tried = 0; self.eligible = 0; self.keep = []; self.clear_real = collections.Counter(); self.clear_perm = collections.Counter()
        self.pclear = collections.defaultdict(lambda: np.zeros(NPERM)); self.sel = collections.defaultdict(list); self.hon = collections.defaultdict(list)
R = Results(); SORT = {}
def metrics(dd_, prof, stk):
    nd = len(days_u); P = np.bincount(dd_, prof, nd); S_ = np.bincount(dd_, stk, nd)
    bet = S_ > 0; m = {}
    for j, nm__ in enumerate(PER):
        s = S_[dper == j].sum(); m["roi" + nm__] = 100 * P[dper == j].sum() / s if s else np.nan; m["n" + nm__] = int(s)
    for y, js in (("24", (0, 1)), ("25", (2, 3)), ("26", (4, 5))):
        mk_ = np.isin(dper, js); s = S_[mk_].sum(); m["roi" + y] = 100 * P[mk_].sum() / s if s else np.nan
    idx = np.arange(nd)
    for tag, mk_ in (("B1", (dper == 5) & (idx < bmid)), ("B2", (dper == 5) & (idx >= bmid))):
        s = S_[mk_].sum(); m["roi" + tag] = 100 * P[mk_].sum() / s if s else np.nan
    m26 = np.isin(dper, (4, 5)) & bet; x = P[m26]; s = S_[m26]
    if m26.sum() > 3:
        o = np.argsort(x)[:-3]; m["roi26_ex3"] = 100 * x[o].sum() / s[o].sum()
    else: m["roi26_ex3"] = np.nan
    m23 = np.isin(dper, (2, 3, 4, 5)) & bet; x = P[m23]
    cs = np.cumsum(x); m["maxdd"] = float((np.maximum.accumulate(np.concatenate([[0], cs])) - np.concatenate([[0], cs])).max()) if len(x) else 0.0
    run = best = 0
    for v in x: run = run + 1 if v < 0 else 0; best = max(best, run)
    m["lose_run"] = best; m["lose_days"] = 100 * float((x < 0).mean()) if len(x) else np.nan
    m["slips_day"] = float(S_[m23].mean()) if m23.any() else 0; m["slips"] = int(S_[m23].sum()); m["units"] = float(x.sum())
    return m
def run_build(app, score, mask, meta_info, sizes=None, nlist=NLIST):
    """mask: bool over all legs; score: array over all legs."""
    key = (app, id(score))
    if key not in SORT:
        SORT.clear(); ix = APPIDX[app]; ix = ix[np.isfinite(score[ix])]
        SORT[key] = (score, ix[np.lexsort((-score[ix], day_codes[ix]))])
    order = SORT[key][1]; order = order[mask[order]]
    if len(order) < 200: return
    starts = np.searchsorted(day_codes[order], np.arange(len(days_u) + 1))
    structs = STRUCT[app]
    for size in sorted(set(s for s, _ in structs)):
        if sizes and size not in sizes: continue
        nmax = max(nlist)
        sl, meta = greedy(starts, order, pidc, teamc, size, nmax, 3, npid)
        if len(sl) < 40: continue
        V = void[sl]; W = won[sl]; Wp = WP[:, sl]
        dd_ = meta[:, 0]; k_ = meta[:, 1]; pj = dper[dd_]
        for flex in (0, 1):
            if (size, flex) not in structs: continue
            pay = price(app, size, flex, W, V, sl) - 1.0
            payp = price(app, size, flex, Wp, V, sl) - 1.0
            prev = -1
            for n in nlist:
                sel = k_ < n; cnt = int(sel.sum())
                if cnt == prev: continue
                prev = cnt
                R.tried += 1
                nper = np.bincount(pj[sel] + 0, minlength=6)[:6] if cnt else np.zeros(6)
                sp_ = np.bincount(pj[sel], pay[sel], 6)[:6]
                with np.errstate(all="ignore"): roi = 100 * sp_ / nper
                r25 = 100 * (sp_[2] + sp_[3]) / max(nper[2] + nper[3], 1)
                elig = nper[4] >= 10 and nper[5] >= 30
                clear = elig and roi[4] > 30 and roi[5] > 45
                if elig:
                    R.eligible += 1
                    pp_ = payp[:, sel]; pjs = pj[sel]
                    a_ = 100 * pp_[:, pjs == 4].sum(1) / nper[4]; b_ = 100 * pp_[:, pjs == 5].sum(1) / nper[5]
                    R.pclear[app] += (a_ > 30) & (b_ > 45)
                if clear: R.clear_real[app] += 1
                if nper[2] + nper[3] >= 50 and elig:
                    ms_ = (pj[sel] >= 2) & (pj[sel] <= 4)
                    mat = np.vstack([pay[sel][None, :], payp[:3][:, sel]])
                    xs = mat[:, ms_]; tt = xs.sum(1) / (xs.std(1) * math.sqrt(xs.shape[1]) + 1e-9)
                    pjs_ = pj[sel]
                    r25_ = 100 * mat[:, (pjs_ == 2) | (pjs_ == 3)].sum(1) / (nper[2] + nper[3])
                    rA_ = 100 * mat[:, pjs_ == 4].sum(1) / nper[4]; rB_ = 100 * mat[:, pjs_ == 5].sum(1) / nper[5]
                    for k2 in range(4): R.hon[(app, k2)].append((tt[k2], r25_[k2], rA_[k2], rB_[k2], int(nper[5])))
                info = dict(app=app, size=size, flex=flex, n=n, **meta_info)
                score_k = min(roi[4] - 30, roi[5] - 45) if elig else -999
                h1 = None
                if nper[2] + nper[3] >= 100 and nper[4] >= 20 and nper[5] >= 30 and r25 > 0 and roi[4] > 0:
                    h1 = (r25 * 0.4 + roi[4] * 0.6, roi[5])
                    hp = R.sel[(app, "sel_on_25+26A")]; hp.append((h1[0], roi[5], nper[5]))
                if nper[1] + nper[2] + nper[3] >= 150 and nper[4] + nper[5] >= 40:
                    r2425 = 100 * sp_[:4].sum() / max(nper[:4].sum(), 1)
                    r26 = 100 * (sp_[4] + sp_[5]) / (nper[4] + nper[5])
                    if r2425 > 0: R.sel[(app, "sel_on_24+25")].append((r2425, r26, nper[4] + nper[5]))
                keep = clear or (elig and score_k > -25) or (elig and roi[5] > 25 and roi[4] > 15 and r25 > 0) or (nper[2] + nper[3] >= 200 and r25 > 10 and nper[5] >= 30 and roi[5] > 10)
                if len(R.keep) > 50000:
                    R.keep.sort(key=lambda r: (-r["clear"], -r["score"])); cntk = collections.Counter(); kk_ = []
                    for r in R.keep:
                        cntk[r["app"]] += 1
                        if cntk[r["app"]] <= 5000: kk_.append(r)
                    R.keep = kk_
                if keep:
                    info.update(metrics(dd_[sel], pay[sel], np.ones(cnt))); info["clear"] = int(clear); info["score"] = float(score_k)
                    info["_pp"] = 0
                    R.keep.append(info)
        for key_, lst in R.sel.items():
            if len(lst) > 4000:
                lst.sort(key=lambda t: -t[0]); del lst[2000:]
def flush(tag, note=""):
    df = pd.DataFrame(R.keep)
    if len(df):
        df = df.drop(columns="_pp")
        df = df.sort_values(["app", "clear", "score"], ascending=[True, False, False])
        top = df.groupby("app").head(400)
        top = pd.concat([top, df[df.clear == 1].groupby("app").head(1500), df.sort_values("roi25", ascending=False)[lambda t: (t.roi26 > 10)].groupby("app").head(150)]).drop_duplicates()
        save(f"slips_{tag}", top)
    rows = []
    for a in APPS:
        row = dict(app=a, tried=R.tried, eligible=R.eligible, clear_real=R.clear_real[a], placebo_mean=float(R.pclear[a].mean()), placebo_max=float(R.pclear[a].max()))
        for key_ in ("sel_on_25+26A", "sel_on_24+25"):
            lst = sorted(R.sel.get((a, key_), []), key=lambda t: -t[0])[:20]
            row[key_.replace("+", "_") + "_n"] = len(lst)
            row[key_.replace("+", "_") + "_insample"] = float(np.mean([t[0] for t in lst])) if lst else np.nan
            row[key_.replace("+", "_") + "_oos"] = float(np.mean([t[1] for t in lst])) if lst else np.nan
            row[key_.replace("+", "_") + "_oos_pos"] = float(np.mean([t[1] > 0 for t in lst])) if lst else np.nan
        rows.append(row)
    save(f"placebo_{tag}", pd.DataFrame(rows))
    log(f"flush {tag}: tried {R.tried} eligible {R.eligible} clear {dict(R.clear_real)} placebo {({a: round(float(R.pclear[a].mean()),1) for a in APPS})} {note}")
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "research_x_deep_data_" + STAGE + ".py")).read())
log("DONE")
