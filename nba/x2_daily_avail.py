#!/usr/bin/env python3
"""X2 DAILY AVAILABILITY: as-of availability-adjusted minutes for any date and cut-off, past or future slate, one function for both.

The walk, features and models are COPIED from nba/research_x2_avail.py (blob 15ec67a4), which is not edited or executed here.
Differences, all stated in nba/research/X2_DAILY_SCORING.md:
  1. a team-game can be "virtual" (no box score): the slate comes from nba_calendar.slate_games;
  2. STRICT mode: the cut-off is each leg's own board snapshot (research used one per-game median time of PrizePicks/Underdog legs,
     which let under 1% of 2026-27 legs see a later report). Roster additions from a report also use only reports at or before the cut-off;
  3. choices the research made on 2024-25 + 2025-26 are frozen constants (minutes model = gbm, rate half-lives, usage adjustment);
  4. the fill value for a missing spread is frozen on rows up to SPREAD_FREEZE (research: mean over all rows of its run);
  5. only the models the output needs are fitted (no ridge / no-availability ablation / evaluation);
  6. the minutes trees and the spread fill are fitted once per fit month and stored (MODEL_STORE): a refit on every run moves
     e_min by 0.07-0.18 min on average, so a rebuild would not equal what the live run produced;
  7. every iteration over a set is sorted, so the result does not depend on PYTHONHASHSEED.
Writes only nba_research.x2_daily_avail. env (CLI): DATE=YYYY-MM-DD CUT=ISO-timestamp|HHMM(ET)|now"""
import io, os, re, sys, time, unicodedata, datetime as dt
import numpy as np, pandas as pd

T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)

STATS = ["pts", "reb", "ast", "fg3m", "fga", "fta", "tov", "stl", "blk"]
NS = len(STATS); IPTS, IREB, IAST, IFGA, IFTA, ITOV = 0, 1, 2, 4, 5, 6
HL_R = [10, 20, 40, 80]; KS = [100, 300]; HL_M = [1, 2, 3, 5, 10]
# frozen from x2_avail_out run='all' (chosen on 2024-25 + 2025-26 only)
BEST = {0: (20, 100), 1: (20, 100), 2: (20, 100), 3: (80, 100), 4: (20, 100), 5: (40, 100), 6: (40, 100), 7: (80, 300), 8: (40, 100)}
TEAM_DELTA = {0, 1, 2, 3, 4, 5, 6}          # steals and blocks: no usage adjustment
SPREAD_FREEZE = pd.Timestamp("2026-12-22")
EVAL_FROM = pd.Timestamp("2024-10-01")
XCOLS = ["x_pts", "x_reb", "x_ast", "x_fg3m", "x_fga", "x_fta", "x_tov"]
FN = [f"ew{h}" for h in HL_M] + ["last", "l5", "l10", "smean", "nseas", "sd10", "st_last", "st5", "st10", "proj_st", "proj_st_delta", "days", "missed",
      "since_ret", "newteam", "b2b", "b2b_x", "spread", "spread_x", "own_q", "own_p", "dsame", "doth", "dsame_h", "doth_h", "wo", "vac_tot", "pos", "ngames"]
col = {n: i for i, n in enumerate(FN)}
TEAMS = dict(zip("Atlanta Hawks,Boston Celtics,Brooklyn Nets,Charlotte Hornets,Chicago Bulls,Cleveland Cavaliers,Dallas Mavericks,Denver Nuggets,Detroit Pistons,Golden State Warriors,Houston Rockets,Indiana Pacers,LA Clippers,Los Angeles Lakers,Memphis Grizzlies,Miami Heat,Milwaukee Bucks,Minnesota Timberwolves,New Orleans Pelicans,New York Knicks,Oklahoma City Thunder,Orlando Magic,Philadelphia 76ers,Phoenix Suns,Portland Trail Blazers,Sacramento Kings,San Antonio Spurs,Toronto Raptors,Utah Jazz,Washington Wizards".split(","),
    "ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAS TOR UTA WAS".split()))
TEAMS["Los Angeles Clippers"] = "LAC"

def q(conn, sql):
    buf = io.BytesIO()
    with conn.cursor() as cur:
        with cur.copy("COPY (%s) TO STDOUT (FORMAT CSV, HEADER)" % sql) as cp:
            for ch in cp:
                buf.write(bytes(ch))
    buf.seek(0)
    return pd.read_csv(buf, low_memory=False, dtype={"gid": str, "pid": str, "rawpid": str, "game_id": str})

def nkey(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    t = [re.sub(r"[^a-z]", "", x) for x in s.split()]
    return "".join(x for x in t if x not in ("jr", "sr", "ii", "iii", "iv", "v", ""))

def et(d, hours):
    return (pd.Timestamp(d) + pd.Timedelta(hours=hours)).tz_localize("America/New_York").tz_convert("UTC")

def season_of(d):
    y = d.year if d.month >= 8 else d.year - 1
    return f"{y}-{str(y + 1)[2:]}"

# ------------------------------------------------------------------ schedule, tips, pre-tip spreads
def schedule(conn, dates):
    """one row per game on the given dates from the calendar (all-star / preseason excluded by team tricode)"""
    ds = ",".join(f"'{pd.Timestamp(d).date()}'" for d in dates)
    s = q(conn, f"select game_id::text game_id, game_date::date gd, game_datetime_utc::text tip, home_team_tricode h, away_team_tricode a from nba_calendar.slate_games where game_date in ({ds})")
    s["gd"] = pd.to_datetime(s.gd); s["tip"] = pd.to_datetime(s.tip, utc=True, format="ISO8601")
    ok = set(TEAMS.values())
    return s[s.h.isin(ok) & s.a.isin(ok) & ~s.game_id.astype(str).str.startswith("001")].drop_duplicates("game_id").sort_values(["gd", "tip", "game_id"]).reset_index(drop=True)

def computed_lines(conn, date_from):
    """tip / spread_home / line timestamp by the rule of research_x2_signals.py: median home spread of the pre-tip 'window' rows, else 'morning'"""
    g = q(conn, f"""select game_date::date gd, snapshot_label lab, snapshot_ts st, home_team, away_team, market, outcome, point::float8 point
                    from nba_market.game_lines_snapshots where game_date>='{pd.Timestamp(date_from).date()}' and snapshot_label in ('morning','window')
                    and snapshot_ts::timestamptz < commence_time::timestamptz""")
    out = {}
    if not len(g):
        return out
    g["gd"] = pd.to_datetime(g.gd); g["h"] = g.home_team.map(TEAMS); g["st"] = pd.to_datetime(g.st, utc=True, format="ISO8601")
    for (d, h, lab), x in g.groupby(["gd", "h", "lab"]):
        sp = x[(x.market == "spreads") & (x.outcome == x.home_team)].point.median()
        out[(d, h, lab)] = (sp, x.st.max())
    return out

def game_info(conn, upto):
    """gid -> (tip, |spread|, line time). Stored research table where it has the game, else computed by the same rule."""
    sg = q(conn, "select game_id::text gid, game_date::date gd, tip_utc::text tip, spread_home::float sp, line_ts_utc::text lts from nba_research.x2_signals_game")
    sg["tip"] = pd.to_datetime(sg.tip, utc=True, format="ISO8601"); sg["lts"] = pd.to_datetime(sg.lts, utc=True, format="ISO8601")
    sg = sg.drop_duplicates("gid")
    info = {g: (t, abs(s), l) for g, t, s, l in zip(sg.gid, sg.tip, sg.sp, sg.lts)}
    last = pd.to_datetime(sg.gd).max()
    cal = q(conn, f"select game_id::text game_id, game_date::date gd, game_datetime_utc::text tip, home_team_tricode h from nba_calendar.slate_games where game_date>'{last.date()}' and game_date<='{upto.date()}'")
    cal["gd"] = pd.to_datetime(cal.gd); cal["tip"] = pd.to_datetime(cal.tip, utc=True, format="ISO8601")
    lines = computed_lines(conn, last + pd.Timedelta(days=1))
    for r in cal.itertuples():
        x = lines.get((r.gd, r.h, "window")) or lines.get((r.gd, r.h, "morning"))
        info.setdefault(str(r.game_id), (r.tip, abs(x[0]) if x else np.nan, x[1] if x else None))
    return info

# ------------------------------------------------------------------ data
class Ctx:
    """everything loaded from the database, limited to what is dated before / on the newest target date"""
    def __init__(self, conn, upto, need_atline=True):
        upto = pd.Timestamp(upto); self.upto = upto
        LC = 'nba_player_id::text pid, game_id::text gid, player_id::text rawpid, season, game_date::date gd, matchup, "min"::float mn, ' + ",".join(f"{c}::float {c}" for c in STATS)
        W = f"where game_date>='2023-10-01' and game_date<'{upto.date()}' and \"min\">0"
        gl = pd.concat([q(conn, f"select {LC} from nba_stats.player_game_log {W}"), q(conn, f"select {LC} from nba_stats.player_game_log_postseason {W}")])
        gl["gd"] = pd.to_datetime(gl.gd); gl["pid"] = gl.pid.str.replace("nba_", "")
        gl = gl.drop_duplicates(["pid", "gid"])
        st = pd.concat([q(conn, "select player_id::text rawpid, game_id::text gid, is_starter::text s from nba_stats.player_game_starter_status"),
                        q(conn, "select player_id::text rawpid, game_id::text gid, is_starter::text s from nba_stats.player_game_starter_status_postseason")])
        gl = gl.merge(st.drop_duplicates(["rawpid", "gid"]), on=["rawpid", "gid"], how="left")
        gl["starter"] = gl.s.astype(str).str.lower().isin(["t", "true", "1", "1.0"]).astype(float)
        gl["team"] = gl.matchup.str[:3]
        gl[STATS] = gl[STATS].astype(float).fillna(0.0); gl["mn"] = gl.mn.astype(float)
        self.gl = gl.sort_values(["gd", "gid", "team", "pid"]).reset_index(drop=True)
        self.info = game_info(conn, upto)
        # names, positions
        ref = pd.concat([q(conn, "select nba_player_id::text pid, full_name, position from nba_ref.players"),
                         q(conn, "select nba_player_id::text pid, full_name, position from nba_ref.players_asof")]).dropna(subset=["pid"])
        ref = ref.sort_values(["pid", "full_name", "position"], kind="mergesort")
        ref["pid"] = ref.pid.str.replace(r"\.0$", "", regex=True)
        NAME = {}
        for p, n in zip(ref.pid, ref.full_name):
            NAME.setdefault(nkey(n), set()).add(p)
        self.POS = {}
        for p, x in zip(ref.pid, ref.position):
            x = str(x).upper()
            if x and x[0] in "GFC":
                self.POS.setdefault(p, x[0])
        played_ids = set(self.gl.pid)
        W2 = f"app in ('prizepicks','underdog') and line_type='regular' and player_id is not null and playable is not false and game_date>='2024-10-01' and game_date<='{upto.date()}'"
        nk = q(conn, f"select distinct player_id::text pid, name_key from nba_research.x2_legs where {W2}")
        for p, n in zip(nk.pid, nk.name_key):
            if isinstance(n, str):
                NAME.setdefault(nkey(n.replace("_", " ")), set()).add(p)
        self.ATLINE = {}
        if need_atline:
            a = q(conn, f"select game_id::text gid, percentile_cont(0.5) within group (order by extract(epoch from snapshot_ts)) e from nba_research.x2_legs where {W2} and game_id is not null group by 1")
            self.ATLINE = {g: pd.Timestamp(float(e), unit="s", tz="UTC") for g, e in zip(a.gid, a.e) if e == e}
        # injury reports
        inj = []
        for a in pd.date_range(EVAL_FROM, upto, freq="MS"):
            b = a + pd.offsets.MonthBegin(1)
            inj.append(q(conn, f"select game_date gd, team, player_name nm, status, source_url url from nba_daily.injury_report_snapshots where game_date>='{a.date()}' and game_date<'{b.date()}' and game_date<='{upto.date()}'"))
        inj = pd.concat([x for x in inj if len(x)], ignore_index=True)
        inj = inj.sort_values(list(inj.columns), kind="mergesort").reset_index(drop=True)
        urls = pd.DataFrame({"url": inj.url.unique()})
        m = urls.url.str.extract(r"Report_(\d{4}-\d\d-\d\d)_(\d\d)(?:_(\d\d))?([AP]M)")
        hh = m[1].astype(float) % 12 + np.where(m[3] == "PM", 12, 0)
        local = pd.to_datetime(m[0]) + pd.to_timedelta(hh, unit="h") + pd.to_timedelta(np.where(m[2].isna(), 30, m[2].astype(float)), unit="m")
        urls["ts"] = local.dt.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward").dt.tz_convert("UTC")
        inj = inj.merge(urls, on="url"); inj = inj[inj.ts.notna()]
        inj["gd"] = pd.to_datetime(inj.gd); inj["tm"] = inj.team.map(TEAMS)
        def inj_pid(nm):
            if not isinstance(nm, str) or "," not in nm:
                return None
            last, first = nm.split(",", 1)
            c = [x for x in NAME.get(nkey(first + " " + last), set()) if x in played_ids]
            return min(c) if c else None
        umap = {n: inj_pid(n) for n in inj.nm.dropna().unique()}
        inj["pid"] = inj.nm.map(umap)
        self.GLOBAL_TS = {d: np.array(sorted(g.ts.unique())) for d, g in inj.groupby("gd")}
        self.TSNAP = {}
        for (d, t), g in inj.dropna(subset=["tm"]).groupby(["gd", "tm"]):
            g = g[g.status != "NOT_YET_SUBMITTED"]
            snaps = {}
            for ts, p, s in zip(g.ts, g.pid, g.status):
                snaps.setdefault(ts, {})
                if isinstance(p, str):
                    snaps[ts][p] = s
            self.TSNAP[(d, t)] = (sorted(snaps), snaps)
        ny = inj[inj.status == "NOT_YET_SUBMITTED"]
        self.NYS = set(zip(ny.gd, ny.tm, ny.ts))
        log(f"ctx: logs {len(self.gl):,} (to {self.gl.gd.max().date()}), injury rows {len(inj):,}, atline games {len(self.ATLINE):,}")

    def status_at(self, d, team, T):
        g = self.GLOBAL_TS.get(d)
        if g is None:
            return {}, None
        gs = [x for x in g if x <= T]
        if not gs:
            return {}, None
        latest = max(gs)
        keys, snaps = self.TSNAP.get((d, team), ([], {}))
        if latest in snaps:
            return snaps[latest], latest
        if (d, team, latest) in self.NYS:
            prev = [k for k in keys if k <= T]
            return (snaps[prev[-1]], prev[-1]) if prev else ({}, None)
        return {}, latest

    def tip_of(self, d, gid):
        t = self.info.get(gid, (None,))[0]
        return et(d, 19) if t is None or pd.isna(t) else t

    def version(self, d, gid, T):
        """everything that can change the features of a game between two cut-offs"""
        g = self.GLOBAL_TS.get(d)
        gs = [x for x in g if x <= T] if g is not None else []
        lts = self.info.get(gid, (None, None, None))[2]
        tm, t90 = et(d, 9), self.tip_of(d, gid) - pd.Timedelta(minutes=90)
        rep = max(gs).strftime("%m%d%H%M") if gs else "none"
        return f"{rep}-{int(lts is not None and not pd.isna(lts) and lts <= T)}{int(tm <= T)}{int(t90 <= T)}"

# ------------------------------------------------------------------ the walk (history) and the slate rows (virtual)
def ewm(a, h):
    a = a[-30:]
    w = 0.5 ** (np.arange(len(a) - 1, -1, -1) / h)
    return float(np.dot(w, a) / w.sum())

def walk(C, targets):
    """targets: list of dict(d, gid, team, key, cut (UTC) or None, mode 'strict'|'research'). Returns history and slate rows.
    A slate row for date d sees box scores dated before d only."""
    P, TM = {}, {}
    POSSUM = {g: [np.zeros(NS), 1e-9] for g in "GFC"}
    H_rows, H_cols, S_rows, S_cols = [], [], [], []
    POS = C.POS
    def pos_of(pid):
        return POS.get(pid, "F")

    def team_game(d, gid, team, season, bm, bs, bv, specs, extra_times, rows, rcols, key):
        hist = TM.setdefault(team, [])
        recent = hist[-10:]
        cand = set()
        for g in recent:
            for p in g["mins"]:
                if P[p]["team"] == team:
                    cand.add(p)
        stat = {}
        for c, T in specs:
            if c != "oracle":
                stat[c] = C.status_at(d, team, T)
        listed = set()
        for c in stat:
            listed |= set(stat[c][0])
        for T in extra_times:
            listed |= set(C.status_at(d, team, T)[0])
        cand |= {p for p in listed if p in P}
        _, spread, lts = C.info.get(gid, (None, np.nan, None))
        everyone = sorted(cand | {p for p in bm if p in P})
        tu = np.mean([g["tu"] for g in recent]) if recent else 110.0
        ta = np.mean([g["ta"] for g in recent]) if recent else 25.0
        tr = np.mean([g["tr"] for g in recent]) if recent else 43.0
        B = {}
        for p in everyone:
            s = P[p]; mins = s["mins"]
            pr = {g: (POSSUM[g][0] / POSSUM[g][1]) for g in "GFC"}[pos_of(p)]
            rates = {(h, k): (s["S"][h] + k * pr) / (s["M"][h] + k) for h in HL_R for k in KS}
            missed = 0
            for g in reversed(hist[-30:]):
                if p in g["mins"]:
                    break
                missed += 1
            flags = [p in g["mins"] for g in hist[-15:]] if s["team"] == team else []
            run = 0; played_since = 0
            for f in flags:
                if f:
                    if run >= 3:
                        played_since = 1
                    elif played_since:
                        played_since += 1
                    run = 0
                else:
                    run += 1
            since_ret = 0 if run >= 3 else (played_since if played_since else 9)
            same_season = [x for x, ss in zip(mins, s["seas"]) if ss == season]
            ss5 = s["st"][-5:]; ss10 = s["st"][-10:]
            B[p] = dict(rates=rates, n=len(mins), norm=ewm(mins, 5), l5=float(np.mean(mins[-5:])), l10=float(np.mean(mins[-10:])),
                        last=mins[-1], **{f"ew{h}": ewm(mins, h) for h in HL_M},
                        smean=float(np.mean(same_season)) if same_season else float(np.mean(mins[-20:])), nseas=len(same_season),
                        sd10=float(np.std(mins[-10:])), st_last=s["st"][-1], st5=float(np.mean(ss5)), st10=float(np.mean(ss10)),
                        days=float(min((d - s["dates"][-1]).days, 200)), missed=float(min(missed, 30)), since_ret=float(since_ret),
                        newteam=float(s["team"] != team), pos=pos_of(p), incand=p in cand,
                        ur=(rates[(10, 100)][IFGA] + .44 * rates[(10, 100)][IFTA] + rates[(10, 100)][ITOV]),
                        ar=rates[(10, 100)][IAST], rr=rates[(10, 100)][IREB])
        b2b = float(bool(hist) and (d - hist[-1]["gd"]).days == 1)
        H = hist[-82:]
        idx = {}
        for g in H:
            for p in g["mins"]:
                idx.setdefault(p, len(idx))
        MM = np.full((len(H), len(idx)), np.nan)
        for i, g in enumerate(H):
            for p, v in g["mins"].items():
                MM[i, idx[p]] = v
        PL = ~np.isnan(MM)

        def absent_info(weights):
            v = {"G": 0.0, "F": 0.0, "C": 0.0}; u = a_ = r = 0.0; ab = []
            for p, w in sorted(weights.items()):
                if p not in cand or p not in B or B[p]["norm"] < 12 or w <= 0:
                    continue
                x = B[p]
                v[x["pos"]] += w * x["norm"]; u += w * x["norm"] * x["ur"] / tu; a_ += w * x["norm"] * x["ar"] / ta; r += w * x["norm"] * x["rr"] / tr
                fresh = 1.0 if (hist and p in hist[-1]["mins"]) else (0.5 if len(hist) > 2 and any(p in g["mins"] for g in hist[-3:]) else 0.0)
                ab.append((p, w, x["norm"], x["ur"], fresh))
            return v, u, a_, r, ab

        for c, T in specs:
            if c == "oracle":
                status = {p: "Out" for p in sorted(cand) if p not in bm}; snap_ts = None
            else:
                status, snap_ts = stat[c]
            if c != "oracle" and snap_ts is None and hist:
                status = {p: "Presumed" for p in sorted(cand) if p not in hist[-1]["mins"]}
            W_ = {p: {"Out": 1.0, "Doubtful": 1.0, "Questionable": 0.5, "Presumed": 0.7}.get(s, 0.0) for p, s in status.items()}
            if d.year == 2023 or season == "2023-24":
                status = {p: "Out" for p in sorted(cand) if p not in bm}; W_ = {p: 1.0 for p in status}
            v, u, a_, r, ab = absent_info(W_)
            out_set = {p for p, s in status.items() if s in ("Out", "Doubtful")}
            fresh25 = float(any(x[2] >= 25 and x[1] >= 1 and x[4] >= 1 for x in ab))
            last_st = [p for p in (hist[-1]["starters"] if hist else []) if p in B]
            proj = [p for p in last_st if p not in out_set]
            for gone in [p for p in last_st if p in out_set]:
                pool = [p for p in sorted(cand) if p in B and p not in out_set and p not in proj and B[p]["missed"] <= 5]
                if pool:
                    proj.append(max(pool, key=lambda p: (B[p]["pos"] == B[gone]["pos"], B[p]["st10"] * 10 + B[p]["norm"])))
            proj = set(proj)
            usable_spread = spread if (lts is not None and not pd.isna(lts) and c != "oracle" and lts <= T) else (spread if c == "oracle" else np.nan)
            for p in everyone:
                if p in out_set and p not in bm:
                    continue
                x = B[p]; s = P[p]
                if p in out_set and c == "oracle":
                    continue
                st_ = status.get(p, "")
                bk = np.zeros(5); wsum = 0.0
                if s["team"] == team:
                    for j, gi in enumerate(reversed(s["gix"][-10:])):
                        if gi is None or gi[0] != team:
                            continue
                        g = TM[team][gi[1]]
                        w = 0.5 ** (j / 5.0); wsum += w
                        bk += w * np.array([g["vac"]["G"], g["vac"]["F"], g["vac"]["C"], g["vu"], 0.0])
                        bk[4] += w * g["va"]
                bku_r = 0.0
                if wsum:
                    bk /= wsum
                    bku_r = sum((0.5 ** (j / 5.0)) * TM[team][gi[1]]["vr"] for j, gi in enumerate(reversed(s["gix"][-10:])) if gi and gi[0] == team) / wsum
                own = B[p]["pos"]
                own_w = W_.get(p, 0.0) * (B[p]["norm"] >= 12)
                tv = dict(v); tv[own] -= own_w * B[p]["norm"]
                tu_, ta_, tr_ = u - own_w * x["norm"] * x["ur"] / tu, a_ - own_w * x["norm"] * x["ar"] / ta, r - own_w * x["norm"] * x["rr"] / tr
                if wsum:
                    dsame = tv[own] - bk["GFC".index(own)]
                    doth = sum(tv.values()) - tv[own] - (bk[:3].sum() - bk["GFC".index(own)])
                    du, da, dr = tu_ - bk[3], ta_ - bk[4], tr_ - bku_r
                else:
                    dsame = doth = du = da = dr = 0.0
                wo = 0.0
                if p in idx and s["team"] == team:
                    i = idx[p]
                    for a, w, norm, ur, fr in sorted(ab, key=lambda z: -z[2]):
                        if a == p or a not in idx or norm < 15:
                            continue
                        j = idx[a]
                        first = int(np.argmax(PL[:, j]))
                        mi = PL[first:, i]; pa = PL[first:, j]
                        n1 = mi & ~pa; n0 = mi & pa
                        if n0.sum() < 3:
                            continue
                        lastn = np.where(PL[:, i])[0][-10:]
                        share = float(PL[lastn, j].mean())
                        if n1.sum() >= 1:
                            diff = MM[first:, i][n1].mean() - MM[first:, i][n0].mean()
                            wo += w * share * diff * n1.sum() / (n1.sum() + 10.0)
                played = p in bm
                st10p = float(p in proj)
                f = [x[f"ew{h}"] for h in HL_M] + [x["last"], x["l5"], x["l10"], x["smean"], x["nseas"], x["sd10"], x["st_last"], x["st5"], x["st10"],
                     st10p, st10p - x["st10"], x["days"], x["missed"], x["since_ret"], x["newteam"], b2b, b2b * x["norm"],
                     usable_spread, usable_spread * x["st10"] if usable_spread == usable_spread else np.nan, float(st_ == "Questionable"), float(st_ == "Probable"),
                     dsame, doth, dsame * max(36 - x["norm"], 0) / 36, doth * max(36 - x["norm"], 0) / 36, wo, sum(v.values()), "GFC".index(own), x["n"]]
                rows.append(f)
                rcols.append((d, gid, team, p, season, c if key is None else key, played, bm.get(p, np.nan), x["incand"], st_, fresh25, du, da, dr,
                              x["rates"], snap_ts, T))
        return cand, B, absent_info

    by_day = {}
    for k, box in C.gl.groupby(["gd", "gid", "team"], sort=True):
        by_day.setdefault(k[0], []).append((k[1], k[2], box))
    tg_day = {}
    for t in targets:
        tg_day.setdefault(t["d"], []).append(t)
    pending = []
    def flush_day():
        for upd in pending:
            upd()
        pending.clear()

    for d in sorted(set(by_day) | set(tg_day)):
        flush_day()
        for t in tg_day.get(d, []):       # before any box score of d is seen
            gid, team = t["gid"], t["team"]
            tm, t90 = et(d, 9), C.tip_of(d, gid) - pd.Timedelta(minutes=90)
            if t["mode"] == "research":
                al = C.ATLINE.get(gid)
                T = al if al is not None else t90
                extra, key = [tm, t90], t["key"]
            else:
                T = t["cut"]
                extra, key = [x for x in (tm, t90) if x <= T], t["key"]
            team_game(d, gid, team, season_of(d), {}, {}, {}, [("x", T)], extra, S_rows, S_cols, key)
        for gid, team, box in by_day.get(d, []):
            season = box.season.iloc[0]
            bm = dict(zip(box.pid, box.mn)); bs = dict(zip(box.pid, box.starter)); bv = dict(zip(box.pid, box[STATS].values))
            T = {"morning": et(d, 9), "t90": C.tip_of(d, gid) - pd.Timedelta(minutes=90)}
            al = C.ATLINE.get(gid)
            T["atline"] = al if al is not None else T["t90"]
            specs = [("morning", T["morning"]), ("t90", T["t90"]), ("atline", T["atline"]), ("oracle", None)]
            cand, B, absent_info = team_game(d, gid, team, season, bm, bs, bv, specs, [], H_rows, H_cols, None)
            vv, vu, va, vr, _ = absent_info({p: 1.0 for p in sorted(cand) if p not in bm})
            def upd(team=team, d=d, gid=gid, bm=bm, bs=bs, bv=bv, vv=vv, vu=vu, va=va, vr=vr, season=season):
                h = TM[team]
                ix = len(h)
                tot = np.sum(list(bv.values()), axis=0)
                h.append(dict(gd=d, gid=gid, mins=bm, st=bv, starters=[p for p in bm if bs[p] == 1], vac=vv, vu=vu, va=va, vr=vr,
                              tu=tot[IFGA] + .44 * tot[IFTA] + tot[ITOV], ta=tot[IAST], tr=tot[IREB]))
                for p, mn in bm.items():
                    s = P.setdefault(p, dict(mins=[], st=[], dates=[], seas=[], gix=[], team=team,
                                             S={k: np.zeros(NS) for k in HL_R}, M={k: 0.0 for k in HL_R}))
                    s["mins"].append(mn); s["st"].append(bs[p]); s["dates"].append(d); s["seas"].append(season); s["gix"].append((team, ix)); s["team"] = team
                    for k in HL_R:
                        lam = 0.5 ** (1.0 / k)
                        s["S"][k] = lam * s["S"][k] + bv[p]; s["M"][k] = lam * s["M"][k] + mn
                    g = pos_of(p); POSSUM[g][0] += bv[p]; POSSUM[g][1] += mn
            pending.append(upd)
    flush_day()
    log(f"walk: history rows {len(H_rows):,}, slate rows {len(S_rows):,}")
    names = ["gd", "gid", "team", "pid", "season", "cut", "played", "act", "incand", "st", "fresh25", "du", "da", "dr", "rates", "rep", "T"]
    hbox = {(g, p): v for g, p, v in zip(C.gl.gid, C.gl.pid, C.gl[STATS].values)}
    X = np.array(H_rows, dtype=float); R = pd.DataFrame(H_cols, columns=names)
    XS = np.array(S_rows, dtype=float).reshape(len(S_rows), len(FN)); RS = pd.DataFrame(S_cols, columns=names)
    return X, R, XS, RS, hbox

# ------------------------------------------------------------------ models (numpy boosted trees, copied)
NB = 48
def fit_gbm(Xtr, y, base, n_trees=160, lr=0.06, depth=4, min_leaf=150, seed=1):
    rng = np.random.default_rng(seed)
    edges = [np.unique(np.quantile(Xtr[:, j], np.linspace(0, 1, NB)[1:-1])) for j in range(Xtr.shape[1])]
    Z = np.column_stack([np.searchsorted(e, Xtr[:, j], side="left") for j, e in enumerate(edges)]).astype(np.int16)
    nf = Z.shape[1]; Zo = Z + (np.arange(nf) * NB)[None, :]
    pred = base.copy(); trees = []
    for t in range(n_trees):
        res = y - pred; g = np.clip(res, -5, 5)
        sub = rng.random(len(y)) < 0.7
        nodes = [np.where(sub)[0]]; allidx = [np.arange(len(y))]; tree = []
        for dp in range(depth):
            nn, na, level = [], [], []
            for ix, ia in zip(nodes, allidx):
                split = None
                if len(ix) >= 2 * min_leaf:
                    z = Zo[ix].ravel()
                    cnt = np.bincount(z, minlength=nf * NB).reshape(nf, NB).cumsum(1).astype(float)
                    sm = np.bincount(z, weights=np.repeat(g[ix], nf), minlength=nf * NB).reshape(nf, NB).cumsum(1)
                    nl = cnt; nr = len(ix) - cnt; sl = sm; sr = sm[:, -1:] - sm
                    gain = np.where((nl >= min_leaf) & (nr >= min_leaf), sl ** 2 / np.maximum(nl, 1) + sr ** 2 / np.maximum(nr, 1), -1.0)
                    j, b = np.unravel_index(np.argmax(gain), gain.shape)
                    if gain[j, b] > 0:
                        split = (j, b)
                level.append(split)
                if split is None:
                    nn += [ix, ix[:0]]; na += [ia, ia[:0]]
                else:
                    j, b = split
                    nn += [ix[Z[ix, j] <= b], ix[Z[ix, j] > b]]; na += [ia[Z[ia, j] <= b], ia[Z[ia, j] > b]]
            tree.append(level); nodes, allidx = nn, na
        leaves = np.array([np.median(res[ix]) if len(ix) else 0.0 for ix in nodes]) * lr
        for k, ia in enumerate(allidx):
            pred[ia] += leaves[k]
        trees.append((tree, leaves))
    return edges, trees

def pred_gbm(model, Xte, base):
    edges, trees = model
    Z = np.column_stack([np.searchsorted(e, Xte[:, j], side="left") for j, e in enumerate(edges)]).astype(np.int16)
    out = base.copy(); n = len(out)
    for tree, leaves in trees:
        node = np.zeros(n, dtype=np.int64)
        for level in tree:
            fj = np.array([s[0] if s else 0 for s in level]); fb = np.array([s[1] if s else NB for s in level])
            node = node * 2 + (Z[np.arange(n), fj[node]] > fb[node])
        out += leaves[node]
    return out

def irls(Xa, y, lam=1.0, it=25):
    w = np.zeros(Xa.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-np.clip(Xa @ w, -30, 30))); Wt = p * (1 - p) + 1e-9
        H = (Xa * Wt[:, None]).T @ Xa + lam * np.eye(Xa.shape[1])
        stp = np.linalg.solve(H, Xa.T @ (y - p) - lam * w); w += stp
        if np.abs(stp).max() < 1e-7:
            break
    return w

def fill(X, sp_mean):
    X = X.copy()
    X[:, col["spread"]] = np.where(np.isnan(X[:, col["spread"]]), sp_mean, X[:, col["spread"]])
    X[:, col["spread_x"]] = np.where(np.isnan(X[:, col["spread_x"]]), sp_mean * X[:, col["st10"]], X[:, col["spread_x"]])
    return np.nan_to_num(X)

MODEL_STORE = None          # (load(month) -> (spread fill, model) or None, save(month, spread fill, model))

def predict(X, R, XS, RS, hbox):
    """monthly walk-forward: every parameter used for month M is fitted on rows dated before the first day of its fit month"""
    frozen = MODEL_STORE[0]("sp") if MODEL_STORE else None
    sp_mean = frozen[0] if frozen else np.nanmean(X[(R.gd <= SPREAD_FREEZE).values, col["spread"]])
    if MODEL_STORE and not frozen and R.gd.max() >= SPREAD_FREEZE - pd.Timedelta(days=1):
        MODEL_STORE[1]("sp", float(sp_mean), None)
    X = fill(X, sp_mean); XS = fill(XS, sp_mean)
    R = R.assign(mo=R.gd.dt.strftime("%Y-%m")); RS = RS.assign(mo=RS.gd.dt.strftime("%Y-%m"))
    MOS = sorted(set(R[R.gd >= EVAL_FROM].mo) | set(RS.mo))
    played = R.played.values.astype(bool); act = R.act.values.astype(float); cut = R.cut.values
    base_min = X[:, col["ew3"]]
    t9 = (cut == "t90") & played
    T9 = R[t9]
    box = np.vstack([hbox[(g, p)] for g, p in zip(T9.gid, T9.pid)])
    mins = T9.act.values.astype(float)
    rate = np.column_stack([np.vstack([r[BEST[i]] for r in T9.rates.values])[:, i] for i in range(NS)])
    du9, da9, dr9 = T9.du.values.astype(float), T9.da.values.astype(float), T9.dr.values.astype(float)
    out = RS[["gd", "gid", "team", "pid", "cut", "fresh25", "rep", "T", "incand"]].copy().reset_index(drop=True)
    out["e_min"] = np.nan; out["p_play"] = np.nan
    for s in XCOLS:
        out[s] = 1.0
    models = {}
    srates = [np.vstack([r[BEST[i]] for r in RS.rates.values])[:, i] for i in range(NS)] if len(RS) else []
    for mo in sorted(set(RS.mo)):
        te = (RS.mo == mo).values
        mi = MOS.index(mo)
        fm = MOS[mi] if mi % 2 == 0 else MOS[mi - 1]          # research refits the trees every second month
        if fm not in models:
            stored = MODEL_STORE[0](fm) if MODEL_STORE else None
            if stored:
                models[fm] = stored[1]
                log(f"minutes model {fm}: stored")
            else:
                trp = (R.gd < pd.Timestamp(fm + "-01")).values & t9
                models[fm] = fit_gbm(X[trp], act[trp], base_min[trp])
                log(f"minutes model {fm}: train {trp.sum():,}")
                complete = R.gd.max() >= pd.Timestamp(fm + "-01") - pd.Timedelta(days=4)      # the training window was fully loaded
                if MODEL_STORE and complete:
                    MODEL_STORE[1](fm, float(sp_mean), models[fm])
        out.loc[te, "e_min"] = np.clip(pred_gbm(models[fm], XS[te], XS[te][:, col["ew3"]]), 1, 42)
        before = (R.gd < pd.Timestamp(mo + "-01")).values
        tra = before & (cut == "t90") & R.incand.values.astype(bool) & (R.season != "2023-24").values
        if tra.sum() < 2000:
            tra = before & (cut == "t90") & R.incand.values.astype(bool)
        cols8 = [col[c] for c in ("ew5", "st10", "proj_st", "own_q", "own_p", "dsame", "doth", "newteam")]
        Zp = lambda A, m_: np.c_[np.ones(m_.sum()), A[m_][:, cols8] / np.array([30, 1, 1, 1, 1, 30, 30, 1]),
                                 np.minimum(A[m_][:, col["missed"]], 10) / 10, (A[m_][:, col["missed"]] == 0), np.minimum(A[m_][:, col["days"]], 30) / 30]
        wp = irls(Zp(X, tra), played[tra].astype(float))
        out.loc[te, "p_play"] = 1 / (1 + np.exp(-(Zp(XS, te) @ wp)))
        tr_ = (T9.gd < pd.Timestamp(mo + "-01")).values
        for i in TEAM_DELTA:
            exp = rate[:, i] * mins
            second = da9 if i == IAST else dr9 if i == IREB else du9 * 0
            A = np.column_stack([exp * du9, exp * second, exp])
            w = np.linalg.lstsq(A[tr_], (box[:, i] - exp)[tr_], rcond=None)[0]
            sdu = RS.du.values.astype(float)[te]
            ssec = RS.da.values.astype(float)[te] if i == IAST else RS.dr.values.astype(float)[te] if i == IREB else sdu * 0
            out.loc[te, "x_" + STATS[i]] = np.clip(1 + w[0] * sdu + w[1] * ssec, .7, 1.4)
    out["p_play"] = np.where(out.incand.astype(bool), np.clip(out.p_play, 0.02, 0.995), np.nan)
    out = out.drop_duplicates(["gd", "pid", "cut"]).reset_index(drop=True)
    for c_ in ["e_min", "p_play"] + XCOLS:       # same precision as the stored history table
        out[c_] = [np.nan if v != v else round(float(v), 3) for v in out[c_]]
    log(f"spread fill value {sp_mean:.6f}")
    return out

# ------------------------------------------------------------------ THE function: history and live
def make_targets(C, sched, cuts, mode="strict"):
    """cuts: {game_id: [UTC timestamps]} (strict). Returns targets and {(game_id, timestamp): version key}."""
    targets, vmap, seen = [], {}, set()
    for g in sched.itertuples():
        gid = str(g.game_id)
        times = [None] if mode == "research" else sorted(set(cuts.get(gid, [])))
        for T in times:
            key = "research" if mode == "research" else C.version(g.gd, gid, T)
            vmap[(gid, T)] = key
            if (gid, key) in seen:
                continue
            seen.add((gid, key))
            for team in (g.h, g.a):
                targets.append(dict(d=g.gd, gid=gid, team=team, key=key, cut=T, mode=mode))
    return targets, vmap

def compute(conn, sched, cuts, mode="strict", ctx=None):
    C = ctx or Ctx(conn, sched.gd.max())
    targets, vmap = make_targets(C, sched, cuts, mode)
    out = predict(*walk(C, targets))
    return out, vmap

DDL = """create table if not exists nba_research.x2_daily_avail (game_date date not null, game_id text not null, player_id bigint not null, cut_key text not null,
 mode text not null, cut_ts timestamptz, report_ts timestamptz, e_min real, p_play real, fresh25 smallint, x_pts real, x_reb real, x_ast real, x_fg3m real,
 x_fga real, x_fta real, x_tov real, computed_at timestamptz not null default now(), primary key (game_date, mode, game_id, player_id, cut_key))"""

def write(conn, out, mode):
    """replace this mode's rows of the games in `out` (own table only)"""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(DDL)
        for (d, gid), _ in out.groupby(["gd", "gid"]):
            cur.execute("delete from nba_research.x2_daily_avail where game_date=%s and game_id=%s and mode=%s", (d.date(), gid, mode))
        with cur.copy("copy nba_research.x2_daily_avail (game_date,game_id,player_id,cut_key,mode,cut_ts,report_ts,e_min,p_play,fresh25,x_pts,x_reb,x_ast,x_fg3m,x_fga,x_fta,x_tov) from stdin") as cp:
            for r in out.itertuples(index=False):
                f = lambda v: None if v != v else float(v)
                ts = lambda v: None if v is None or pd.isna(v) else v.to_pydatetime()
                cp.write_row((r.gd.date(), r.gid, int(r.pid), r.cut, mode, ts(r.T), ts(r.rep), f(r.e_min), f(r.p_play), int(r.fresh25)) + tuple(f(getattr(r, c)) for c in XCOLS))
    return len(out)

def parse_cut(d, s):
    if not s or s == "now":
        return pd.Timestamp.now(tz="UTC")
    if re.fullmatch(r"\d{4}", s):
        return et(d, int(s[:2]) + int(s[2:]) / 60)
    return pd.Timestamp(s).tz_convert("UTC")

def main():
    import psycopg
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("set statement_timeout='600s'")
    d = pd.Timestamp(os.environ["DATE"])
    sched = schedule(conn, [d])
    if not len(sched):
        log("no games on", d.date()); return
    T = parse_cut(d, os.environ.get("CUT"))
    out, _ = compute(conn, sched, {str(g): [T] for g in sched.game_id}, "strict")
    log("rows", write(conn, out, "cut"))

if __name__ == "__main__":
    main()
