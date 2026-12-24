#!/usr/bin/env python3
"""research_x2_signals.py - AS-OF pre-tip signal tables for slip research (x2 front 0f).

Writes ONLY nba_research.x2_signals_player (game_date, player_id) and nba_research.x2_signals_game (game_date, game_id).
Reads everything else. Env STAGE = sample | month | all (MONTH=YYYY-MM for month). Certification: nba/research/X2_SIGNALS_CERT.md.

AS-OF RULE: every value uses only rows dated strictly before game_date; weekly tables use as_of_date < game_date; injury
report uses snapshot_ts < first tip of the slate (suffix _w: snapshot_ts <= the window snapshot time, and before first tip);
game lines use the window snapshot (else morning) with snapshot_ts < tip; never the closing table.
player_id / team_id are the numeric NBA ids as text (same as nba_research.legs_graded.player_id).
"""
import os, re, json, math, bisect, unicodedata, datetime as dt
from collections import defaultdict
import numpy as np
import pandas as pd
import psycopg

pd.set_option("future.infer_string", False)   # pandas 3 would turn SQL NULL text into NaN (truthy)

STAGE = os.environ.get("STAGE", "sample")
MONTH = os.environ.get("MONTH", "2026-01")
TODAY = dt.datetime.now(dt.timezone.utc).date().isoformat()
SAMPLE = ["2024-10-25", "2024-12-10", "2025-01-15", "2025-03-05", "2025-04-25",
          "2025-10-24", "2025-12-05", "2026-01-15", "2026-03-10", "2026-04-22",
          "2026-10-24", "2026-11-05", "2026-11-20", "2026-12-10", "2026-12-20"]

conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
conn.execute("SET statement_timeout = '180s'")


def q(sql, params=None):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [c.name for c in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)


def nid(x):
    return None if x is None else str(x).replace("nba_arena_", "").replace("nba_", "")


def ds(x):
    return str(x)[:10]


def season_of(d):
    y = int(d[:4]); m = int(d[5:7])
    a = y if m >= 8 else y - 1
    return f"{a}-{str(a + 1)[2:]}"


def dnum(d):
    return dt.date.fromisoformat(d).toordinal()


def num(df, cols):
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)


db_before = q("SELECT pg_database_size(current_database())/1048576 m").m[0]
print("db MB before", db_before, flush=True)

# ---------------------------------------------------------------- static venue facts
# abbr: (lat, lon, UTC offset standard time, altitude ft)
CITY = {"ATL": (33.757, -84.396, -5, 1050), "BOS": (42.366, -71.062, -5, 20), "BKN": (40.683, -73.975, -5, 30),
        "CHA": (35.225, -80.839, -5, 750), "CHI": (41.881, -87.674, -6, 594), "CLE": (41.496, -81.688, -5, 650),
        "DAL": (32.790, -96.810, -6, 430), "DEN": (39.749, -105.008, -7, 5280), "DET": (42.341, -83.055, -5, 600),
        "GSW": (37.768, -122.388, -8, 10), "HOU": (29.751, -95.362, -6, 50), "IND": (39.764, -86.156, -5, 715),
        "LAC": (33.945, -118.343, -8, 100), "LAL": (34.043, -118.267, -8, 270), "MEM": (35.138, -90.051, -6, 340),
        "MIA": (25.781, -80.188, -5, 6), "MIL": (43.045, -87.917, -6, 620), "MIN": (44.979, -93.276, -6, 830),
        "NOP": (29.949, -90.082, -6, 3), "NYK": (40.751, -73.993, -5, 30), "OKC": (35.463, -97.515, -6, 1200),
        "ORL": (28.539, -81.384, -5, 82), "PHI": (39.901, -75.172, -5, 40), "PHX": (33.446, -112.071, -7, 1090),
        "POR": (45.532, -122.667, -8, 50), "SAC": (38.580, -121.500, -8, 30), "SAS": (29.427, -98.437, -6, 650),
        "TOR": (43.643, -79.379, -5, 250), "UTA": (40.768, -111.901, -7, 4230), "WAS": (38.898, -77.021, -5, 25)}
NEUTRAL = {"Mexico City": (19.496, -99.175, -6, 7350), "London": (51.503, 0.003, 0, 15), "Manchester": (53.488, -2.200, 0, 125),
           "Paris": (48.838, 2.378, 1, 115), "Berlin": (52.506, 13.443, 1, 110), "Las Vegas": (36.103, -115.178, -8, 2000),
           "Austin": (30.282, -97.732, -6, 490), "Abu Dhabi": (24.47, 54.60, 4, 10)}
ALLSTAR = {"2023-24": "2024-02-18", "2024-25": "2025-02-16", "2025-26": "2026-02-15", "2026-27": "2027-02-21"}

teams = q("SELECT team_id, abbreviation, full_name FROM nba_ref.teams")
T_ABBR = {nid(r.team_id): r.abbreviation for r in teams.itertuples()}
T_NAME = {r.full_name: nid(r.team_id) for r in teams.itertuples()}
if "LA Clippers" in T_NAME:
    T_NAME["Los Angeles Clippers"] = T_NAME["LA Clippers"]


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def nosuf(s):
    return re.sub(r"\s+(jr|sr|ii|iii|iv|v)\.?$", "", str(s).strip(), flags=re.I)


# ---------------------------------------------------------------- raw pulls (history 2023-24 onwards)
STATS = ["min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "fga", "fg3a", "fta", "pf", "pfd", "plus_minus"]
logs = []
for season in ["2023-24", "2024-25", "2025-26", "2026-27"]:
    for tbl in ["player_game_log", "player_game_log_postseason"]:
        d = q(f"SELECT player_id, game_id, season, team_id, game_date, matchup, {','.join(STATS)} FROM nba_stats.{tbl} WHERE season=%s", (season,))
        logs.append(d)
L = pd.concat([x for x in logs if len(x)], ignore_index=True)
L["pid"] = L.player_id.map(nid); L["tid"] = L.team_id.map(nid); L["d"] = L.game_date.map(ds)
num(L, STATS)
L = L.drop_duplicates(["pid", "game_id"])
st = pd.concat([q(f"SELECT player_id, game_id, is_starter, start_position FROM nba_stats.{t}") for t in
                ["player_game_starter_status", "player_game_starter_status_postseason"]], ignore_index=True)
st["pid"] = st.player_id.map(nid)
L = L.merge(st[["pid", "game_id", "is_starter", "start_position"]].drop_duplicates(["pid", "game_id"]), on=["pid", "game_id"], how="left")
adv = pd.concat([q(f"SELECT player_id, game_id, usg_pct FROM nba_stats.{t}") for t in
                 ["player_game_log_advanced", "player_game_log_advanced_postseason"]], ignore_index=True)
adv["pid"] = adv.player_id.map(nid)
L = L.merge(adv[["pid", "game_id", "usg_pct"]].drop_duplicates(["pid", "game_id"]), on=["pid", "game_id"], how="left")
L["usg"] = pd.to_numeric(L.usg_pct, errors="coerce").astype(float)
L["is_starter"] = pd.to_numeric(L.is_starter, errors="coerce").astype(float)
L = L[L["min"] > 0].copy()
L["points"] = L.pts; L["rebounds"] = L.reb; L["assists"] = L.ast; L["threes_made"] = L.fg3m
L["steals"] = L.stl; L["blocks"] = L.blk; L["turnovers"] = L.tov
L["pra"] = L.pts + L.reb + L.ast; L["pts_reb"] = L.pts + L.reb; L["pts_ast"] = L.pts + L.ast; L["reb_ast"] = L.reb + L.ast
L["stocks"] = L.stl + L.blk
L["fantasy"] = L.pts + 1.2 * L.reb + 1.5 * L.ast + 3 * L.stl + 3 * L.blk - L.tov
PROPS = ["points", "rebounds", "assists", "threes_made", "steals", "blocks", "turnovers", "pra", "pts_reb", "pts_ast", "reb_ast", "stocks", "fantasy"]
L = L.sort_values(["pid", "d", "game_id"]).reset_index(drop=True)
print("player rows", len(L), flush=True)

TG = []
for tbl in ["team_game_log", "team_game_log_postseason"]:
    for season in ["2023-24", "2024-25", "2025-26", "2026-27"]:
        d = q(f"SELECT team_id, game_id, season, game_date, matchup, wl, pts, reb, ast, fg3m, fg3a, fta, pf, tov FROM nba_team.{tbl} WHERE season=%s", (season,))
        if len(d):
            TG.append(d)
TG = pd.concat(TG, ignore_index=True)
TG["tid"] = TG.team_id.map(nid); TG["d"] = TG.game_date.map(ds)
num(TG, ["pts", "reb", "ast", "fg3m", "fg3a", "fta", "pf", "tov"])
ta = pd.concat([q(f"SELECT team_id, game_id, off_rating, def_rating, pace FROM nba_team.{t}") for t in
                ["team_game_log_advanced", "team_game_log_advanced_postseason"]], ignore_index=True)
ta["tid"] = ta.team_id.map(nid); num(ta, ["off_rating", "def_rating", "pace"])
TG = TG.drop_duplicates(["tid", "game_id"]).merge(ta[["tid", "game_id", "off_rating", "def_rating", "pace"]].drop_duplicates(["tid", "game_id"]), on=["tid", "game_id"], how="left")
TG["home"] = ~TG.matchup.str.contains("@")
opp = TG[["game_id", "tid", "pts", "reb", "ast", "fg3m", "fg3a", "fta", "tov"]].rename(columns={c: "opp_" + c for c in ["tid", "pts", "reb", "ast", "fg3m", "fg3a", "fta", "tov"]})
TG = TG.merge(opp, on="game_id")
TG = TG[TG.tid != TG.opp_tid].sort_values(["tid", "d"]).reset_index(drop=True)

# calendar (tips, neutral sites, scheduled games without a box yet)
CAL = q("SELECT game_id, season, game_date, game_datetime_utc, home_team_id, away_team_id, arena_city, game_label FROM nba_calendar.games")
CAL["d"] = CAL.game_date.map(ds); CAL["h"] = CAL.home_team_id.map(nid); CAL["a"] = CAL.away_team_id.map(nid)
CALM = {r.game_id: r for r in CAL.itertuples()}

# schedule of games
G = {}
for r in TG[TG.home].itertuples():
    G[r.game_id] = dict(game_id=r.game_id, d=r.d, h=r.tid, a=r.opp_tid)
for r in CAL.itertuples():
    if r.game_id not in G and r.game_id[:3] != "001" and r.h in T_ABBR and r.a in T_ABBR and "2026-10-01" <= r.d <= TODAY:
        G[r.game_id] = dict(game_id=r.game_id, d=r.d, h=r.h, a=r.a)
# neutral-site games can lack a home row: add any played game that is still missing
for gid, grp in TG.groupby("game_id"):
    if gid not in G and len(grp) == 2:
        c = CALM.get(gid)
        h = c.h if c is not None else grp.tid.iloc[0]
        a = [t for t in grp.tid if t != h][0]
        G[gid] = dict(game_id=gid, d=grp.d.iloc[0], h=h, a=a)
ALLDATES = sorted({g["d"] for g in G.values() if g["d"] >= "2024-10-22" and g["d"] <= TODAY})
ALLDATES = [d for d in ALLDATES if d < TODAY]   # never a half-pulled current day
if STAGE == "sample":
    avail = set(ALLDATES)
    DATES = [d if d in avail else max([x for x in ALLDATES if x <= d]) for d in SAMPLE]
elif STAGE == "month":
    DATES = [d for d in ALLDATES if d.startswith(MONTH)]
else:
    DATES = ALLDATES
DATES = sorted(set(DATES))
MONTHS = sorted({d[:7] for d in DATES})
print("stage", STAGE, "dates", len(DATES), DATES[0], DATES[-1], flush=True)

# ---------------------------------------------------------------- game lines (pre-tip snapshots only)
GL = []
for m in MONTHS:
    ms = [d for d in DATES if d.startswith(m)]
    GL.append(q("""SELECT game_date, snapshot_label, snapshot_ts, commence_time, home_team, away_team, bookmaker, market, outcome, point, price
                   FROM nba_market.game_lines_snapshots WHERE game_date = ANY(%s::date[]) AND snapshot_label IN ('morning','window')
                     AND snapshot_ts::timestamptz < commence_time::timestamptz""", (ms,)))
GL = pd.concat(GL, ignore_index=True)
GL["d"] = GL.game_date.map(ds)
GL["h"] = GL.home_team.map(T_NAME); GL["a"] = GL.away_team.map(T_NAME)
GL["ct"] = pd.to_datetime(GL.commence_time, utc=True); GL["st"] = pd.to_datetime(GL.snapshot_ts, utc=True)
num(GL, ["point", "price"])


def imp(p):
    if p is None or not np.isfinite(p):
        return np.nan
    if p >= 100: return 100 / (p + 100)
    if p <= -100: return -p / (-p + 100)
    return 1 / p if p > 1 else np.nan


LINES = {}
for (d, h, a, lab), g in GL.groupby(["d", "h", "a", "snapshot_label"]):
    hs = g[(g.market == "spreads") & (g.outcome == g.home_team)].point.median()
    tot = g[(g.market == "totals") & (g.outcome == "Over")].point.median()
    ph = []
    for bk, b in g[g.market == "h2h"].groupby("bookmaker"):
        x = {r.outcome == r.home_team: imp(r.price) for r in b.itertuples()}
        if True in x and False in x and x[True] + x[False] > 0:
            ph.append(x[True] / (x[True] + x[False]))
    LINES[(d, h, a, lab)] = dict(spread=hs, total=tot, pwin=float(np.median(ph)) if ph else np.nan,
                                 books=g.bookmaker.nunique(), ct=g.ct.min(), st=g.st.max())

# tips
TIP = {}
for gid, g in G.items():
    c = CALM.get(gid)
    t = None
    if c is not None and pd.notna(c.game_datetime_utc):
        t = pd.to_datetime(c.game_datetime_utc, utc=True)
    if t is None:
        for lab in ("window", "morning"):
            if (g["d"], g["h"], g["a"], lab) in LINES:
                t = LINES[(g["d"], g["h"], g["a"], lab)]["ct"]; break
    TIP[gid] = t
BYDATE = defaultdict(list)
for g in G.values():
    BYDATE[g["d"]].append(g)

FIRST_TIP, WIN_TS = {}, {}
for d in DATES:
    tips = [TIP[g["game_id"]] for g in BYDATE[d] if TIP[g["game_id"]] is not None]
    # no tip on record: noon ET, deliberately early
    FIRST_TIP[d] = min(tips) if tips else pd.Timestamp(d + "T12:00:00", tz="America/New_York").tz_convert("UTC")
    w = [v["st"] for k, v in LINES.items() if k[0] == d and k[3] == "window"]
    if not w:
        # sportsbook board time (DFS rows can carry an old line-update time as snapshot_ts)
        for books in (["fanduel", "draftkings"], ["underdog"]):
            x = q("SELECT min(snapshot_ts::timestamptz) t FROM nba_market.board_snapshots WHERE game_date=%s AND bookmaker = ANY(%s) AND snapshot_label='window'", (d, books))
            if x.t[0] is not None:
                w = [pd.to_datetime(x.t[0], utc=True)]
                break
    WIN_TS[d] = min(w) if w else None

# ---------------------------------------------------------------- injury report
INJ = {}   # (d, cut) -> {team: (snapshot_ts, submitted, [(name, status, reason_class)])}
for m in MONTHS:
    ms = [d for d in DATES if d.startswith(m)]
    I = q("""SELECT game_date, snapshot_ts, team, player_name, status, reason_class FROM nba_daily.injury_report_snapshots
             WHERE game_date = ANY(%s::date[])""", (ms,))
    if not len(I):
        continue
    I["d"] = I.game_date.map(ds); I["ts"] = pd.to_datetime(I.snapshot_ts, utc=True); I["tid"] = I.team.map(T_NAME)
    for d, g in I.groupby("d"):
        for cut in ("p", "w"):
            lim = FIRST_TIP[d] - pd.Timedelta(seconds=1)
            if cut == "w":
                if WIN_TS[d] is None:
                    continue
                lim = min(lim, WIN_TS[d])
            h = g[(g.ts <= lim) & g.tid.notna()]
            out = {}
            for tid, t in h.groupby("tid"):
                last = t[t.ts == t.ts.max()]
                sub = not (last.status == "NOT_YET_SUBMITTED").any()
                out[tid] = (t.ts.max(), sub, [(r.player_name, r.status, r.reason_class) for r in last.itertuples()
                                              if r.player_name and r.status != "NOT_YET_SUBMITTED"])
            INJ[(d, cut)] = out
    del I

# ---------------------------------------------------------------- names, static player facts
pl = q("SELECT player_id, full_name, position, birth_date FROM nba_ref.players")
pl["pid"] = pl.player_id.map(nid)
POS = {r.pid: r.position for r in pl.itertuples()}
NAMES = defaultdict(set)
# age: player_age by season (static fact) from career totals; fallback = current players.age minus season offset
AGE = {}
for r in q("SELECT player_id, season_id, max(player_age) a FROM nba_stats.player_career_season_totals GROUP BY 1,2").itertuples():
    if r.a is not None:
        AGE[(nid(r.player_id), r.season_id)] = float(r.a)
AGE_NOW = {nid(r.player_id): float(r.age) for r in q("SELECT player_id, age FROM nba_ref.players WHERE age IS NOT NULL").itertuples()}


def age_of(p, season):
    y = int(season[:4])
    for back in range(0, 4):
        k = (p, f"{y - back}-{str(y - back + 1)[2:]}")
        if k in AGE:
            return AGE[k] + back
    return AGE_NOW[p] - (2026 - y) if p in AGE_NOW else np.nan

for r in pl.itertuples():
    NAMES[norm(r.full_name)].add(r.pid); NAMES[norm(nosuf(r.full_name))].add(r.pid)
for r in q("SELECT player_id, norm_name, display_name FROM nba_ref.player_name_map").itertuples():
    p = nid(r.player_id)
    NAMES[norm(r.display_name or r.norm_name)].add(p); NAMES[norm(nosuf(r.display_name or r.norm_name))].add(p)

P = {p: {"d": g.d.to_numpy(), "n": g.d.map(dnum).to_numpy(), "season": g.season.to_numpy(), "tid": g.tid.to_numpy(),
         "gid": g.game_id.to_numpy(), "matchup": g.matchup.to_numpy(), "sp": g.start_position.to_numpy(),
         "v": {c: g[c].to_numpy(float) for c in PROPS + ["min", "usg", "is_starter", "pf", "pfd", "fga", "fg3a", "fta", "plus_minus"]}}
     for p, g in L.groupby("pid")}


def resolve(name, cands_first):
    """'Last, First' or 'First Last' -> pid, preferring the given candidate set (team roster)."""
    s = str(name)
    if "," in s:
        last, first = s.split(",", 1); s = first.strip() + " " + last.strip()
    alias = {"carltoncarrington": "bubcarrington", "nicolasclaxton": "nicclaxton", "ronholland": "ronaldholland", "herbjones": "herbertjones",
             "vincentwilliamsjr": "vincewilliams", "moewagner": "moritzwagner", "alexandresarr": "alexsarr", "sarralexandre": "alexsarr",
             "bjbostonjr": "brandonboston", "kenyonmartinjr": "kjmartin", "mohamedbamba": "mobamba", "joshuagiddey": "joshgiddey",
             "camjohnson": "cameronjohnson", "jameshuff": "jayhuff", "xaviertillmansr": "xaviertillman", "gregoryjackson": "ggjackson",
             "ronhollandii": "ronaldholland", "hugogonzalezpena": "hugogonzalez", "yongxicui": "cuicui"}
    for key in (norm(s), norm(nosuf(s)), norm(nosuf(s.replace(" Jr.", "").replace(" III", "").replace(" II", "").replace(" IV", "")))):
        c = NAMES.get(alias.get(key, key))
        if not c:
            continue
        x = [p for p in c if p in cands_first]
        if x:
            return x[0]
        x = [p for p in c if p in P]
        if len(x) == 1:
            return x[0]
        if x:
            return max(x, key=lambda p: P[p]["d"][-1])
    return None


def prior(pid, d):
    a = P.get(pid)
    return (a, 0) if a is None else (a, bisect.bisect_left(a["d"], d))


def mean(x):
    x = x[~np.isnan(x)]
    return float(x.mean()) if len(x) else np.nan


# ---------------------------------------------------------------- team history
TH = {}
for t, g in TG.groupby("tid"):
    TH[t] = {"d": g.d.to_numpy(), "n": g.d.map(dnum).to_numpy(), "season": g.season.to_numpy(), "gid": g.game_id.to_numpy(),
             "v": {c: g[c].to_numpy(float) for c in ["off_rating", "def_rating", "pace", "pts", "opp_pts", "opp_reb", "opp_ast", "opp_fg3m", "opp_fg3a", "opp_fta", "opp_tov", "reb", "ast", "fg3m"]},
             "win": (g.wl == "W").to_numpy(float)}
SCHED = defaultdict(list)
for g in G.values():
    SCHED[g["h"]].append((g["d"], g["game_id"])); SCHED[g["a"]].append((g["d"], g["game_id"]))
for t in SCHED:
    SCHED[t].sort()


def venue_of(gid, home_tid):
    c = CALM.get(gid)
    if c is not None and c.arena_city in NEUTRAL:
        return NEUTRAL[c.arena_city], True
    return CITY.get(T_ABBR.get(home_tid)), False


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def sched_feats(tid, d, gid, home_tid):
    s = SCHED[tid]
    i = bisect.bisect_left(s, (d, ""))
    n = dnum(d)
    prev = [(dnum(x[0]), x[1]) for x in s[:i] if season_of(x[0]) == season_of(d)]
    out = dict(rest_days=(n - prev[-1][0] - 1) if prev else np.nan)
    out["b2b"] = bool(prev and n - prev[-1][0] == 1)
    out["g_prev3d"] = sum(1 for x, _ in prev if n - x <= 3)
    out["three_in_4"] = sum(1 for x, _ in prev if n - x <= 3) >= 2
    out["four_in_6"] = sum(1 for x, _ in prev if n - x <= 5) >= 3
    out["g_last7"] = sum(1 for x, _ in prev if n - x <= 7)
    out["g_last14"] = sum(1 for x, _ in prev if n - x <= 14)
    out["season_game_no"] = len(prev) + 1
    v, neutral = venue_of(gid, home_tid)
    if prev:
        pc = CALM.get(prev[-1][1]); pg0 = G.get(prev[-1][1])
        out["prev_city"] = pc.arena_city if pc is not None and pc.arena_city else (T_ABBR.get(pg0["h"]) if pg0 else None)
    if prev and v:
        pg = G.get(prev[-1][1])
        pv = venue_of(prev[-1][1], pg["h"])[0] if pg else None
        if pv:
            out["travel_km"] = km(pv, v); out["tz_change"] = v[2] - pv[2]; out["prev_alt_ft"] = pv[3]
    return out


def team_form(tid, d):
    a = TH.get(tid)
    out = {}
    if a is None:
        return out
    i = bisect.bisect_left(a["d"], d)
    season = season_of(d)
    idx = np.where(a["season"][:i] == season)[0]
    out["tg_n"] = len(idx)
    if not len(idx):
        return out
    for c, nm in [("off_rating", "off_rtg"), ("def_rating", "def_rtg"), ("pace", "pace"), ("opp_pts", "allow_pts"), ("opp_reb", "allow_reb"),
                  ("opp_ast", "allow_ast"), ("opp_fg3m", "allow_fg3m"), ("opp_fg3a", "allow_fg3a"), ("opp_fta", "allow_fta"), ("opp_tov", "forced_tov"), ("pts", "pts_for")]:
        out[nm + "_std"] = mean(a["v"][c][idx]); out[nm + "_l10"] = mean(a["v"][c][idx[-10:]])
    out["win_pct_std"] = mean(a["win"][idx])
    return out


# ---------------------------------------------------------------- defence vs position (computed from logs)
L["pg"] = L.pid.map(lambda p: (POS.get(p) or "?")[:1])
DVP_STATS = ["points", "rebounds", "assists", "threes_made", "steals", "blocks", "turnovers"]
OPPMAP = {(r.game_id, r.tid): r.opp_tid for r in TG.itertuples()}
L["opp_tid"] = [OPPMAP.get((g, t)) for g, t in zip(L.game_id, L.tid)]
dv = L[L.opp_tid.notna() & L.pg.isin(list("GFC"))].groupby(["season", "opp_tid", "pg", "d"])[DVP_STATS].sum().reset_index()
DVP = {k: (g.d.to_numpy(), g[DVP_STATS].to_numpy(float)) for k, g in dv.groupby(["season", "opp_tid", "pg"])}
DVPL = {}


def dvp(season, opp, pg, d):
    a = DVP.get((season, opp, pg))
    if a is None:
        return None
    i = bisect.bisect_left(a[0], d)
    if i < 5:
        return None
    key = (season, pg, d)
    if key not in DVPL:
        arr = [v[1][:bisect.bisect_left(v[0], d)] for k, v in DVP.items() if k[0] == season and k[2] == pg]
        DVPL[key] = np.vstack([x for x in arr if len(x)]).mean(0)
    lg = DVPL[key]
    return i, a[1][:i].mean(0) / np.where(lg > 0, lg, np.nan)


# ---------------------------------------------------------------- defender ratings (weekly, as_of_date < game_date)
DR = q("SELECT season, as_of_date, player_id, shrunk_rating FROM nba_ref.defender_ratings WHERE channel='def_pts'")
DR["pid"] = DR.player_id.map(nid); DR["a"] = DR.as_of_date.map(ds); num(DR, ["shrunk_rating"])
DRS = {s: {a: dict(zip(x.pid, x.shrunk_rating)) for a, x in g.groupby("a")} for s, g in DR.groupby("season")}


def defr(d):
    s = DRS.get(season_of(d), {})
    c = [a for a in s if a < d]
    return (max(c), s[max(c)]) if c else (None, {})


# ---------------------------------------------------------------- officials
go = pd.concat([q(f"SELECT game_id, official_id, full_name FROM nba_stats.{t}") for t in ["game_officials", "game_officials_postseason"]], ignore_index=True)
CREW = {k: sorted({str(x) for x in g.official_id}) for k, g in go.groupby("game_id")}
NAME2OFF = {norm(r.full_name): str(r.official_id) for r in go.itertuples()}
ra = q("SELECT game_id, game_date, slot, official_name, captured_at FROM nba_ref.referee_assignments_log WHERE game_id IS NOT NULL")
PUB = defaultdict(set)
ra_late = 0
for r in ra.itertuples():
    t = TIP.get(r.game_id)
    if t is None or pd.to_datetime(r.captured_at, utc=True) >= t:
        ra_late += 1; continue
    if str(r.slot).lower().startswith("alt"):
        continue
    PUB[r.game_id].add(NAME2OFF.get(norm(re.sub(r"\(.*?\)|#\d+", "", r.official_name)), "name:" + norm(r.official_name)))
print("ref log rows", len(ra), "after tip (dropped)", ra_late, "slots", sorted(set(ra.slot.astype(str))), flush=True)
gs = TG.groupby("game_id").agg(d=("d", "first"), pf=("pf", "sum"), fta=("fta", "sum"), pts=("pts", "sum"), pace=("pace", "mean"), n=("pf", "size"))
gs = gs[gs.n == 2].join(TG[TG.home].drop_duplicates("game_id").set_index("game_id").wl.eq("W").astype(float).rename("homew"))
OH = defaultdict(list)
for gid, c in CREW.items():
    if gid in gs.index:
        r = gs.loc[gid]
        for o in c:
            OH[o].append((r.d, r.pf, r.fta, r.pts, r.pace, r.homew))
for o in OH:
    OH[o] = (np.array([x[0] for x in OH[o]]), np.array([x[1:] for x in OH[o]], float))
    order = np.argsort(OH[o][0], kind="stable"); OH[o] = (OH[o][0][order], OH[o][1][order])
gss = gs.sort_values("d"); LGD = gss.d.to_numpy(); LGV = gss[["pf", "fta", "pts", "pace", "homew"]].to_numpy(float)
RK = ["pf", "fta", "pts", "pace", "homew"]


def ref_feats(gid, d):
    if season_of(d) == "2026-27" and PUB.get(gid):
        crew, src = sorted(PUB[gid]), "published_pregame"
    elif CREW.get(gid):
        crew, src = CREW[gid], "boxscore_crew"
    else:
        return {}
    lo = (dt.date.fromisoformat(d) - dt.timedelta(days=730)).isoformat()
    lg = LGV[bisect.bisect_left(LGD, lo):bisect.bisect_left(LGD, d)]
    lgm = np.nanmean(lg, 0) if len(lg) else np.full(5, np.nan)
    out = {"ref_src": src, "ref_n": len(crew)}
    vals, ns = [], []
    for i, o in enumerate(crew[:3]):
        h = OH.get(o)
        out[f"ref{i+1}_id"] = o
        n = 0
        if h is not None:
            a, b = bisect.bisect_left(h[0], lo), bisect.bisect_left(h[0], d)
            n = b - a
        out[f"ref{i+1}_games"] = n
        if n >= 5:
            m = np.nanmean(h[1][a:b], 0)
            for k, x in zip(RK, m):
                out[f"ref{i+1}_{k}"] = x
            # shrunk toward the league mean with 20 pseudo-games
            vals.append((m * n + lgm * 20) / (n + 20)); ns.append(n)
    out["crew_rated"] = len(vals)
    if vals:
        cm = np.mean(vals, 0)
        for k, x, l in zip(RK, cm, lgm):
            out[f"crew_{k}"] = x; out[f"crew_{k}_vs_lg"] = x - l
        out["crew_min_games"] = min(ns)
    return out


# ---------------------------------------------------------------- tracking (2026-27 weekly snapshots, as_of_date < game_date)
TRK = q("""SELECT player_id, measure_type, as_of_date, metrics FROM nba_stats.player_tracking_detail_asof
           WHERE measure_type IN ('ElbowTouch','Passing','Drives','Rebounding') AND as_of_date >= '2026-10-20'""")


def mj(x):
    while isinstance(x, str):
        x = json.loads(x)
    return x or {}


TK = defaultdict(dict)
bad_gp = tot_gp = 0
for r in TRK.itertuples():
    m = mj(r.metrics); p = nid(r.player_id); a = ds(r.as_of_date)
    rec = TK[p].setdefault(a, {})
    if r.measure_type == "ElbowTouch":
        rec["touches"] = m.get("TOUCHES"); rec["trk_gp"] = m.get("GP")
        if p in P and m.get("GP") is not None:
            x = P[p]; k = int(((x["season"] == "2026-27") & (x["d"] <= a)).sum()); tot_gp += 1; bad_gp += m["GP"] > k
    elif r.measure_type == "Passing":
        rec["passes_made"] = m.get("PASSES_MADE"); rec["potential_ast"] = m.get("POTENTIAL_AST")
    elif r.measure_type == "Drives":
        rec["drives"] = m.get("DRIVES")
    else:
        rec["reb_chances"] = (m.get("OREB_CHANCES") or 0) + (m.get("DREB_CHANCES") or 0)
print(f"tracking leak check: {bad_gp} of {tot_gp} snapshot rows have GP greater than games played through as_of_date", flush=True)
TRACK_OK = False   # EXCLUDED: snapshots are stale (prior-season values to mid-Nov, then frozen near 13-14 games); see cert

# ---------------------------------------------------------------- market (window consensus)
MK = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made",
      "player_points_rebounds_assists": "pra", "player_points_rebounds": "pts_reb", "player_points_assists": "pts_ast",
      "player_rebounds_assists": "reb_ast", "player_steals": "steals", "player_blocks": "blocks"}
MKT = {}
for m in MONTHS:
    ms = [d for d in DATES if d.startswith(m)]
    M = q("""SELECT game_date, player, market_key, line, books, p_over_mean FROM nba_market.market_consensus
             WHERE game_date = ANY(%s::date[]) AND snapshot_label='window' AND market_key = ANY(%s)""", (ms, list(MK)))
    if not len(M):
        continue
    num(M, ["line", "books", "p_over_mean"]); M["d"] = M.game_date.map(ds)
    M["k"] = (M.p_over_mean - 0.5).abs()
    M = M.sort_values(["d", "player", "market_key", "books", "k"], ascending=[True, True, True, False, True]).drop_duplicates(["d", "player", "market_key"])
    for (d, name), g in M.groupby(["d", "player"]):
        r = {"mkt_books_max": g.books.max(), "mkt_n_markets": len(g)}
        for x in g.itertuples():
            s = MK[x.market_key]
            r[f"mkt_{s}_line"] = x.line; r[f"mkt_{s}_books"] = x.books; r[f"mkt_{s}_pover"] = x.p_over_mean
        MKT.setdefault(d, {})[name] = r
    del M

# PrizePicks main (anchor) line, morning and window boards, both taken before tip (morning boards exist 2026-27 only)
PPM = {}
for m in MONTHS:
    ms = [d for d in DATES if d.startswith(m) and season_of(d) == "2026-27"]
    if not ms:
        continue
    A = q("""SELECT game_date, snapshot_label, nm, base_market, percentile_cont(0.5) WITHIN GROUP (ORDER BY anchor_line::float8) al
             FROM nba_market.board_tiers_v2 WHERE game_date = ANY(%s::date[]) AND bookmaker='prizepicks'
               AND snapshot_label IN ('morning','window') AND base_market = ANY(%s) GROUP BY 1,2,3,4""", (ms, list(MK)))
    for x in A.itertuples():
        if x.al is not None:
            PPM.setdefault(ds(x.game_date), {}).setdefault(x.nm, {})[(MK[x.base_market], x.snapshot_label)] = float(x.al)
    del A

# ---------------------------------------------------------------- environment (league to date vs last full season)
REG = TG[TG.game_id.str[:3] == "002"].sort_values("d")


def env_feats(season, d):
    y = int(season[:4]); prev = f"{y - 1}-{str(y)[2:]}"
    cur = REG[(REG.season == season) & (REG.d < d)]; last = REG[REG.season == prev]
    out = {"env_games_todate": len(cur) // 2}
    if len(cur) >= 30 and len(last):
        for c, nm in (("pts", "pts"), ("pace", "pace"), ("fta", "fta"), ("fg3a", "fg3a"), ("pf", "pf")):
            out[f"env_{nm}_todate"] = cur[c].mean()
            out[f"env_{nm}_ratio"] = cur[c].mean() / last[c].mean()
    return out


# games whose sportsbook "window" board was captured at/after tip (in play): their market fields are left empty
LATE = set()
for m in MONTHS:
    ms = [d for d in DATES if d.startswith(m)]
    x = q("""SELECT game_date, home_team FROM nba_market.board_snapshots WHERE game_date = ANY(%s::date[]) AND bookmaker='fanduel'
             AND snapshot_label='window' AND snapshot_ts::timestamptz >= commence_time::timestamptz GROUP BY 1,2""", (ms,))
    LATE |= {(ds(r.game_date), T_NAME.get(r.home_team)) for r in x.itertuples()}
print("games with in-play window board (market fields dropped)", sorted(LATE), flush=True)

# ---------------------------------------------------------------- build rows
game_rows, player_rows = [], []
unmatched_inj, unmatched_mkt = defaultdict(int), defaultdict(int)
opening = {s: min(g["d"] for g in G.values() if season_of(g["d"]) == s and g["game_id"][:3] == "002") for s in ["2024-25", "2025-26", "2026-27"]}
for di, d in enumerate(DATES):
    season = season_of(d); n = dnum(d)
    games = BYDATE[d]
    playing = {}
    for g in games:
        playing[g["h"]] = g; playing[g["a"]] = g
    # recent roster: last appearance (strictly before d) was for this team, within 60 days
    uni = {}
    for p, a in P.items():
        i = bisect.bisect_left(a["d"], d)
        if i and n - a["n"][i - 1] <= 60 and a["tid"][i - 1] in playing:
            uni[p] = a["tid"][i - 1]
    # players in this date's box (roster membership only; no outcome is read from it)
    day = L[L.d == d]
    for p, t in zip(day.pid, day.tid):
        uni[p] = t
    listed = {}   # cut -> {pid: (team, status, reason)}
    for cut in ("p", "w"):
        listed[cut] = {}
        for tid, (ts, sub, rows) in INJ.get((d, cut), {}).items():
            if tid not in playing:
                continue
            roster = {p for p, t in uni.items() if t == tid}
            for name, status, rc in rows:
                p = resolve(name, roster)
                if p is None:
                    unmatched_inj[name] += 1; continue
                listed[cut][p] = (tid, status, rc)
                uni.setdefault(p, tid)
    mk_pid = {}
    for name, r in MKT.get(d, {}).items():
        p = resolve(name, set(uni))
        if p is None:
            unmatched_mkt[name] += 1; continue
        if p not in uni:
            a, i = prior(p, d)
            if i and a["tid"][i - 1] in playing:
                uni[p] = a["tid"][i - 1]
            else:
                continue
        mk_pid[p] = r

    # per player light history, used for vacated minutes
    def lite(p):
        a, i = prior(p, d)
        if not i or n - a["n"][i - 1] > 45:
            return None
        j = max(0, i - 10)
        return dict(min=mean(a["v"]["min"][j:i]), usg=mean(a["v"]["usg"][j:i]), pts=mean(a["v"]["points"][j:i]),
                    reb=mean(a["v"]["rebounds"][j:i]), ast=mean(a["v"]["assists"][j:i]), last_gid=a["gid"][i - 1])

    def prev_gid(tid):
        a = TH.get(tid)
        if a is None:
            return None
        i = bisect.bisect_left(a["d"], d)
        return a["gid"][i - 1] if i else None

    dr_asof, DRm = defr(d)
    VAC = {}
    for cut in ("p", "w"):
        for tid in playing:
            v = dict(out_n=0, q_n=0, out_rot_n=0, vac_min=0.0, vac_min_new=0.0, vac_usg=0.0, vac_pts=0.0, vac_reb=0.0, vac_ast=0.0,
                     out_def_min=0.0, out_def_w=0.0, out_good_def_n=0, players=[])
            pg_ = prev_gid(tid)
            for p, (t, status, rc) in listed[cut].items():
                if t != tid:
                    continue
                if status == "Questionable":
                    v["q_n"] += 1
                if status not in ("Out", "Doubtful"):
                    continue
                v["out_n"] += 1
                h = lite(p)
                if h is None:
                    continue
                v["players"].append((p, h))
                if h["min"] >= 15:
                    v["out_rot_n"] += 1
                v["vac_min"] += h["min"]; v["vac_pts"] += h["pts"]; v["vac_reb"] += h["reb"]; v["vac_ast"] += h["ast"]
                v["vac_usg"] += 0 if np.isnan(h["usg"]) else h["usg"] * h["min"] / 48
                if h["last_gid"] == pg_:
                    v["vac_min_new"] += h["min"]
                if p in DRm:
                    v["out_def_min"] += h["min"]; v["out_def_w"] += -DRm[p] * h["min"]
                    if h["min"] >= 20 and DRm[p] < 0:
                        v["out_good_def_n"] += 1
            VAC[(tid, cut)] = v

    FORM = {t: team_form(t, d) for t in playing}
    SF = {t: sched_feats(t, d, playing[t]["game_id"], playing[t]["h"]) for t in playing}
    firsttip, wts = FIRST_TIP[d], WIN_TS[d]
    for g in games:
        gid, h, a = g["game_id"], g["h"], g["a"]
        tip = TIP[gid]
        c = CALM.get(gid)
        label = (c.game_label if c is not None else None) or None
        r = dict(game_date=d, game_id=gid, season=season, home_team_id=h, away_team_id=a, home_abbr=T_ABBR.get(h), away_abbr=T_ABBR.get(a),
                 tip_utc=None if tip is None else tip.isoformat(), first_tip_utc=firsttip.isoformat(), window_ts_utc=None if wts is None else wts.isoformat(),
                 window_before_tip=None if (wts is None or tip is None) else bool(wts < tip), slate_games=len(games),
                 opening_weeks=(dnum(d) - dnum(opening[season])) < 21, bar_period="A" if f"{season[:4]}-08-01" <= d < f"{season[:4]}-11-09" else "B",
                 post_allstar=d > ALLSTAR[season], is_playoffs=gid[:3] == "004", is_playin=gid[:3] == "005",
                 is_cup=None if c is None else bool(label and "Cup" in label), neutral_site=venue_of(gid, h)[1],
                 venue_alt_ft=(venue_of(gid, h)[0] or (None,) * 4)[3])
        lw, lm = LINES.get((d, h, a, "window")), LINES.get((d, h, a, "morning"))
        x = lw or lm
        r["line_src"] = "window" if lw else ("morning" if lm else None)
        if x:
            sp, tot = x["spread"], x["total"]
            r.update(spread_home=sp, total=tot, ml_home_prob=x["pwin"], line_books=x["books"], line_ts_utc=x["st"].isoformat(),
                     implied_home=(tot - sp) / 2, implied_away=(tot + sp) / 2,
                     blowout_p15=0.5 * math.erfc((15 - abs(sp)) / (13.5 * math.sqrt(2))) + 0.5 * math.erfc((15 + abs(sp)) / (13.5 * math.sqrt(2))) if np.isfinite(sp) else np.nan)
        if lw and lm:
            r.update(spread_move=lw["spread"] - lm["spread"], total_move=lw["total"] - lm["total"], ml_home_move=lw["pwin"] - lm["pwin"])
        for side, t in (("home", h), ("away", a)):
            for k, v in SF[t].items():
                r[f"{side}_{k}"] = v
            for k, v in FORM[t].items():
                r[f"{side}_{k}"] = v
            for cut, suf in (("p", ""), ("w", "_w")):
                v = VAC[(t, cut)]
                rep = INJ.get((d, cut), {}).get(t)
                r[f"{side}_report_in{suf}"] = None if rep is None else rep[1]
                for k in ("out_n", "q_n", "out_rot_n", "vac_min", "vac_min_new", "vac_usg"):
                    r[f"{side}_{k}{suf}"] = None if rep is None or not rep[1] else v[k]
                r[f"{side}_out_def_quality{suf}"] = v["out_def_w"] / v["out_def_min"] if v["out_def_min"] else np.nan
                r[f"{side}_out_good_def_n{suf}"] = None if rep is None or not rep[1] or dr_asof is None else v["out_good_def_n"]
        r["def_rating_asof"] = dr_asof
        r.update(env_feats(season, d))
        r.update(ref_feats(gid, d))
        game_rows.append(r)

    pp_pid = {}
    for name, r_ in PPM.get(d, {}).items():
        p = resolve(name, set(uni))
        if p is not None:
            pp_pid[p] = r_
    for p, tid in uni.items():
        g = playing.get(tid)
        if g is None:
            continue
        gid = g["game_id"]; is_home = tid == g["h"]; opp = g["a"] if is_home else g["h"]
        a, i = prior(p, d)
        pos = POS.get(p); pos_src = "ref" if pos else None
        if not pos and i:   # fallback: most common starting slot in the player's prior starts
            sp = [x for x in a["sp"][:i] if isinstance(x, str) and x]
            if sp:
                pos = max(set(sp), key=sp.count); pos_src = "prior_starts"
        pg_ = (pos or "?")[:1]
        r = dict(game_date=d, player_id=p, season=season, game_id=gid, team_id=tid, opp_team_id=opp, is_home=is_home, position=pos,
                 position_src=pos_src, age=age_of(p, season))
        for k, v in SF[tid].items():
            r[("team_" if k not in ("travel_km", "tz_change", "prev_alt_ft", "prev_city") else "") + k] = v
        r["venue_alt_ft"] = (venue_of(gid, g["h"])[0] or (None,) * 4)[3]
        r["high_alt_venue"] = None if r["venue_alt_ft"] is None else bool(r["venue_alt_ft"] >= 4000)
        r["travel_east"] = None if r.get("tz_change") is None else bool(r["tz_change"] > 0)
        for k in ("rest_days", "b2b", "three_in_4", "four_in_6", "g_last7", "g_last14", "travel_km", "tz_change"):
            r["opp_" + k] = SF[opp].get(k)
        tf, of = FORM[tid], FORM[opp]
        for k in ("pace_std", "pace_l10", "off_rtg_std", "off_rtg_l10"):
            r["team_" + k] = tf.get(k)
        for k in ("tg_n", "def_rtg_std", "def_rtg_l10", "pace_std", "pace_l10", "allow_pts_std", "allow_pts_l10", "allow_reb_std", "allow_reb_l10",
                  "allow_ast_std", "allow_ast_l10", "allow_fg3m_std", "allow_fg3m_l10", "allow_fg3a_std", "allow_fta_std", "forced_tov_std"):
            r["opp_" + k] = of.get(k)
        x = dvp(season, opp, pg_, d) if pg_ in "GFC" else None
        if x:
            r["dvp_games"] = x[0]
            for s, v in zip(DVP_STATS, x[1]):
                r["dvp_" + s] = v
        r["n_prior_games"] = i
        if i:
            si = np.where(a["season"][:i] == season)[0]
            r["n_season_games"] = len(si)
            r["last_game_date"] = a["d"][i - 1]
            r["days_rest"] = int(n - a["n"][i - 1] - 1)
            r["g_last7"] = int((n - a["n"][:i] <= 7).sum()); r["g_last14"] = int((n - a["n"][:i] <= 14).sum())
            r["b2b_played"] = bool(n - a["n"][i - 1] == 1)
            r["new_team"] = bool(a["tid"][i - 1] != tid)
            cur = [k for k in si if a["tid"][k] == tid]
            r["games_with_team_season"] = len(cur)
            mn = a["v"]["min"]
            r["min_l1"] = mn[i - 1]
            for w in (3, 5, 10):
                r[f"min_l{w}"] = mean(mn[max(0, i - w):i])
            r["min_std"] = mean(mn[si]) if len(si) else np.nan
            r["min_trend"] = r["min_l3"] - r["min_l10"]
            if i >= 6:
                base = mean(mn[max(0, i - 13):i - 3])
                r["role_jump_min"] = r["min_l3"] - base; r["role_up"] = bool(r["min_l3"] - base >= 6); r["role_down"] = bool(r["min_l3"] - base <= -6)
            s_ = a["v"]["is_starter"]
            r["started_last"] = s_[i - 1]; r["starter_share_l10"] = mean(s_[max(0, i - 10):i])
            u = a["v"]["usg"]
            r["usg_l1"] = u[i - 1]
            for w in (3, 5, 10):
                r[f"usg_l{w}"] = mean(u[max(0, i - w):i])
            r["usg_trend"] = r["usg_l3"] - r["usg_l10"]
            pf = a["v"]["pf"][max(0, i - 20):i]
            r["pf_l20"] = mean(pf); r["foul_trouble_rate_l20"] = float((pf >= 5).mean())
            r["pf_per36_l20"] = float(np.nansum(pf) * 36 / np.nansum(mn[max(0, i - 20):i]))
            r["plus_minus_l10"] = mean(a["v"]["plus_minus"][max(0, i - 10):i])
            for c_ in ("fga", "fg3a", "fta", "pfd"):
                r[f"{c_}_l10"] = mean(a["v"][c_][max(0, i - 10):i])
            # absences: team games of the current team between the player's appearances
            sd = [x[0] for x in SCHED[tid] if season_of(x[0]) == season and x[0] < d]
            mine = set(a["d"][k] for k in cur)
            if cur:
                first = a["d"][cur[0]]
                flags = [x in mine for x in sd if x >= first]
                miss = 0
                for f in reversed(flags):
                    if f:
                        break
                    miss += 1
                r["team_games_missed_just_before"] = miss
                gsr, run, since = None, 0, 0
                for f in flags:
                    if f:
                        if run >= 3:
                            since = 0; gsr = 0
                        elif gsr is not None:
                            since += 1; gsr = since
                        run = 0
                    else:
                        run += 1
                if run >= 3:
                    gsr = -1   # still absent: today would be the first game back
                r["games_since_return"] = 0 if gsr == -1 else (np.nan if gsr is None else gsr + 1)
            # home/away and opponent from the player's own prior matchup strings
            mh = np.array(["@" not in m for m in a["matchup"][:i]])
            oppab = T_ABBR.get(opp)
            vs = np.where(np.array([m[-3:] == oppab for m in a["matchup"][:i]]))[0]
            same = np.where(mh == is_home)[0][-30:]; other = np.where(mh != is_home)[0][-30:]
            r["vsopp_n"] = len(vs); r["venue_n"] = len(same)
            for s in PROPS:
                v = a["v"][s]
                w = v[max(0, i - 10):i]
                r[f"{s}_l10_mean"] = w.mean(); r[f"{s}_l10_sd"] = w.std(ddof=1) if len(w) > 1 else np.nan
                r[f"{s}_l10_med"] = float(np.median(w)); r[f"{s}_l10_min"] = w.min(); r[f"{s}_l10_max"] = w.max()
                r[f"{s}_venue_mean"] = v[same].mean() if len(same) else np.nan
                r[f"{s}_othervenue_mean"] = v[other].mean() if len(other) else np.nan
                r[f"{s}_vsopp_mean"] = v[vs].mean() if len(vs) else np.nan
        for cut, suf in (("p", ""), ("w", "_w")):
            rep = INJ.get((d, cut), {}).get(tid)
            st_ = listed[cut].get(p)
            r[f"team_report_in{suf}"] = None if rep is None else rep[1]
            r[f"inj_status{suf}"] = st_[1] if st_ else ("NotListed" if rep and rep[1] else None)
            r[f"inj_reason{suf}"] = st_[2] if st_ else None
            if rep and rep[1]:
                v = VAC[(tid, cut)]
                me = [h for q_, h in v["players"] if q_ == p]
                sub_ = me[0] if me else None
                for k, key in (("vac_min", "min"), ("vac_pts", "pts"), ("vac_reb", "reb"), ("vac_ast", "ast")):
                    r[f"tm_{k}{suf}"] = v[k] - (sub_[key] if sub_ else 0)
                r[f"tm_out_n{suf}"] = v["out_n"] - (1 if st_ and st_[1] in ("Out", "Doubtful") else 0)
                r[f"tm_q_n{suf}"] = v["q_n"] - (1 if st_ and st_[1] == "Questionable" else 0)
                r[f"tm_out_rot_n{suf}"] = v["out_rot_n"] - (1 if sub_ and sub_["min"] >= 15 else 0)
                r[f"tm_vac_min_new{suf}"] = v["vac_min_new"] - (sub_["min"] if sub_ and sub_["last_gid"] == prev_gid(tid) else 0)
                r[f"tm_vac_usg{suf}"] = v["vac_usg"] - (sub_["usg"] * sub_["min"] / 48 if sub_ and not np.isnan(sub_["usg"]) else 0)
            o = VAC[(opp, cut)]
            orep = INJ.get((d, cut), {}).get(opp)
            if orep and orep[1]:
                r[f"opp_out_n{suf}"] = o["out_n"]; r[f"opp_vac_min{suf}"] = o["vac_min"]
                r[f"opp_out_good_def_n{suf}"] = o["out_good_def_n"] if dr_asof else None
                r[f"opp_out_def_quality{suf}"] = o["out_def_w"] / o["out_def_min"] if o["out_def_min"] else np.nan
        if TRACK_OK and season == "2026-27" and p in TK:
            c_ = sorted(x for x in TK[p] if x < d)
            if c_:
                for k, v in TK[p][c_[-1]].items():
                    r["trk_" + k if not k.startswith("trk_") else k] = v
                r["trk_asof"] = c_[-1]
                if len(c_) > 2:
                    for k in ("touches", "potential_ast"):
                        a1, a0 = TK[p][c_[-1]].get(k), TK[p][c_[-3]].get(k)
                        if a1 is not None and a0 is not None:
                            r[f"trk_{k}_delta2w"] = a1 - a0
        if (d, g["h"]) in LATE:
            mk_pid.pop(p, None); pp_pid.pop(p, None)
        if p in mk_pid:
            tip = TIP[gid]
            if wts is None or tip is None or wts < tip:
                r.update(mk_pid[p])
        if p in pp_pid and (wts is None or TIP[gid] is None or wts < TIP[gid]):
            for (s_, lab), v in pp_pid[p].items():
                if lab == "window":
                    r[f"pp_{s_}_line"] = v
                    mv = pp_pid[p].get((s_, "morning"))
                    if mv is not None:
                        r[f"pp_{s_}_move"] = v - mv
        player_rows.append(r)
    if di % 25 == 0:
        print("built", d, len(player_rows), flush=True)

# ---------------------------------------------------------------- write
INTS = re.compile(r"(_n|_games|games_since_return|days_rest|g_last\d+|g_prev3d|season_game_no|slate_games|dvp_games|n_prior_games|line_books|trk_gp)(_w)?$")


def write(table, rows, keys):
    df = pd.DataFrame(rows)
    types = {}
    for c in df.columns:
        vals = df[c].dropna()
        if c in ("game_date", "last_game_date", "def_rating_asof", "trk_asof"):
            types[c] = "date"
        elif c.endswith("_utc"):
            types[c] = "timestamptz"
        elif len(vals) and all(isinstance(v, (bool, np.bool_)) for v in vals.iloc[:2000]):
            types[c] = "boolean"
        elif len(vals) and isinstance(vals.iloc[0], str):
            types[c] = "text"
        elif INTS.search(c):
            types[c] = "smallint"
        else:
            types[c] = "real"
    with conn.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS nba_research.{table}")
        cur.execute(f"CREATE TABLE nba_research.{table} ({', '.join(f'{chr(34)}{c}{chr(34)} {t}' for c, t in types.items())})")
        with cur.copy(f"COPY nba_research.{table} ({', '.join(chr(34) + c + chr(34) for c in df.columns)}) FROM STDIN") as cp:
            cols = [df[c].tolist() for c in df.columns]
            tl = [types[c] for c in df.columns]
            for row in zip(*cols):
                out = []
                for v, t in zip(row, tl):
                    if v is None or (isinstance(v, float) and not math.isfinite(v)) or (not isinstance(v, str) and pd.isna(v)):
                        out.append(None)
                    elif t == "smallint":
                        out.append(int(round(float(v))))
                    elif t == "real":
                        out.append(float(f"{float(v):.6g}"))
                    elif t == "boolean":
                        out.append(bool(v))
                    else:
                        out.append(str(v))
                cp.write_row(out)
        cur.execute(f"CREATE UNIQUE INDEX {table}_pk ON nba_research.{table} ({keys})")
        cur.execute(f"ANALYZE nba_research.{table}")
    mb = q(f"SELECT pg_total_relation_size('nba_research.{table}')/1048576.0 m").m[0]
    print(f"TABLE {table}: rows {len(df)} cols {len(df.columns)} size {float(mb):.1f} MB", flush=True)
    df["_s"] = df.season
    cov = df.groupby("_s").apply(lambda g: g.notna().mean()).T
    print(f"COVERAGE {table} (column: 2024-25 2025-26 2026-27 | mean p01 p50 p99)")
    for c in df.columns:
        if c == "_s":
            continue
        sh = " ".join(f"{100 * cov.loc[c, s]:5.1f}" if s in cov.columns else "  -  " for s in ["2024-25", "2025-26", "2026-27"])
        extra = ""
        if types[c] in ("real", "smallint"):
            x = pd.to_numeric(df[c], errors="coerce").dropna()
            if len(x):
                extra = f"{x.mean():.3g} {x.quantile(.01):.3g} {x.median():.3g} {x.quantile(.99):.3g}"
        print(f"COV {table[11:]} {c}: {sh} | {extra}")
    return df


write("x2_signals_game", game_rows, "game_date, game_id")
PF = write("x2_signals_player", player_rows, "game_date, player_id")
# 2026-12-24 SIGFIX: the DROP above removes the derived columns (true minutes sd, time-zone fixed injury fields, report-team fix): add them again
import research_x2_sigfix as SIGFIX
SIGFIX.backfill()
print("rows per season", PF.groupby("season").size().to_dict())
print("unmatched injury names", len(unmatched_inj), sorted(unmatched_inj.items(), key=lambda x: -x[1])[:25])
print("unmatched market names", len(unmatched_mkt), sorted(unmatched_mkt.items(), key=lambda x: -x[1])[:25])
print("dates without window ts", sum(1 for d in DATES if WIN_TS[d] is None), "window at/after first tip", sum(1 for d in DATES if WIN_TS[d] is not None and WIN_TS[d] >= FIRST_TIP[d]))
ws = [(WIN_TS[d].hour + WIN_TS[d].minute / 60) for d in DATES if WIN_TS[d] is not None]
print("window snapshot UTC hour p05/p50/p95", np.quantile(ws, [.05, .5, .95]) if ws else None)
print("db MB after", q("SELECT pg_database_size(current_database())/1048576 m").m[0], "before", db_before)
print("DONE")
