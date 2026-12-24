"""X2 daily availability layer (research only). READ-ONLY on every existing table.
Writes only nba_research.x2_avail_minutes / x2_avail_team / x2_avail_out. env: STAGE=sample|all
As-of rule: game on date d uses box scores with date < d and injury-report snapshots published at/before the cut-off.
Publish time is rebuilt from the PDF file name (ET, with DST; old hourly files are published at :30) because the stored
snapshot_ts was made with a fixed UTC-5 offset. Cut-offs: morning (09:00 ET), t90 (tip-90m), atline (time the leg was taken),
oracle (actual DNPs; ceiling only, never a result)."""
import os, io, re, time, unicodedata
import numpy as np, pandas as pd, psycopg
from scipy.special import ndtri

STAGE = os.environ.get("STAGE", "sample")
T0 = time.time()
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
OUT, SEC = [], "init"
def emit(s=""):
    print(s, flush=True); OUT.append((SEC, len(OUT), str(s)))
def sec(s):
    global SEC
    SEC = s; emit("== " + s)
def table(df, fmt="%.4f", maxrows=500):
    if df is None or len(df) == 0:
        emit("(empty)"); return
    for ln in df.head(maxrows).to_csv(index=False, sep="|", float_format=fmt).strip().split("\n"):
        emit(ln)
def q(sql):
    buf = io.BytesIO()
    with conn.cursor() as cur:
        with cur.copy("COPY (%s) TO STDOUT (FORMAT CSV, HEADER)" % sql) as cp:
            for ch in cp:
                buf.write(bytes(ch))
    buf.seek(0)
    return pd.read_csv(buf, low_memory=False, dtype={"gid": str, "pid": str, "rawpid": str, "game_id": str})

S_FROM, S_TO = ("2025-10-01", "2026-01-26") if STAGE == "sample" else ("2023-10-01", "2027-01-01")
EVAL_FROM = "2026-01-05" if STAGE == "sample" else "2024-10-01"
STATS = ["pts", "reb", "ast", "fg3m", "fga", "fta", "tov", "stl", "blk"]
NS = len(STATS); IPTS, IREB, IAST, IFGA, IFTA, ITOV = 0, 1, 2, 4, 5, 6

# ---------------------------------------------------------------- box scores
LC = 'nba_player_id::text pid, game_id::text gid, player_id::text rawpid, season, game_date::date gd, matchup, "min"::float mn, ' + ",".join(f"{c}::float {c}" for c in STATS)
W = f"where game_date>='{S_FROM}' and game_date<'{S_TO}' and \"min\">0"
gl = pd.concat([q(f"select {LC} from nba_stats.player_game_log {W}"), q(f"select {LC} from nba_stats.player_game_log_postseason {W}")])
gl["gd"] = pd.to_datetime(gl.gd); gl["pid"] = gl.pid.str.replace("nba_", "")
gl = gl.drop_duplicates(["pid", "gid"])
st = pd.concat([q("select player_id::text rawpid, game_id::text gid, is_starter::text s from nba_stats.player_game_starter_status"),
                q("select player_id::text rawpid, game_id::text gid, is_starter::text s from nba_stats.player_game_starter_status_postseason")])
gl = gl.merge(st.drop_duplicates(["rawpid", "gid"]), on=["rawpid", "gid"], how="left")
gl["starter"] = gl.s.astype(str).str.lower().isin(["t", "true", "1", "1.0"]).astype(float)
gl["team"] = gl.matchup.str[:3]
gl[STATS] = gl[STATS].astype(float).fillna(0.0); gl["mn"] = gl.mn.astype(float)
gl = gl.sort_values(["gd", "gid", "team", "pid"]).reset_index(drop=True)

sg = q("select game_id::text gid, game_date::date gd, tip_utc::text tip, spread_home::float sp, line_ts_utc::text lts from nba_research.x2_signals_game")
sg["tip"] = pd.to_datetime(sg.tip, utc=True, format="ISO8601"); sg["lts"] = pd.to_datetime(sg.lts, utc=True, format="ISO8601")
sg = sg.drop_duplicates("gid").set_index("gid")

# ---------------------------------------------------------------- names, positions
def nkey(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    t = [re.sub(r"[^a-z]", "", x) for x in s.split()]
    return "".join(x for x in t if x not in ("jr", "sr", "ii", "iii", "iv", "v", ""))
ref = pd.concat([q("select nba_player_id::text pid, full_name, position from nba_ref.players"),
                 q("select nba_player_id::text pid, full_name, position from nba_ref.players_asof")]).dropna(subset=["pid"])
ref["pid"] = ref.pid.str.replace(r"\.0$", "", regex=True)
NAME = {}
for p, n in zip(ref.pid, ref.full_name):
    NAME.setdefault(nkey(n), set()).add(p)
POS = {}
for p, x in zip(ref.pid, ref.position):
    x = str(x).upper()
    if x and x[0] in "GFC":
        POS.setdefault(p, x[0])
played_ids = set(gl.pid)

# ---------------------------------------------------------------- legs (needed early for the at-line cut-off)
if STAGE == "sample":
    MONTHS = [(EVAL_FROM, S_TO)]
else:
    MONTHS = [(str(a.date()), str((a + pd.offsets.MonthBegin(1)).date())) for a in pd.date_range("2024-10-01", "2026-12-01", freq="MS")]
LEG = ("game_date gd, season, app, player_id, prop, line::float line, left(upper(side),1) side, won::text won, stat_actual::float actual, "
       "p_mkt::float p_mkt, sd20::float sd20, b2b::text b2b, game_id::text gid, snapshot_ts::text snap, playable::text playable, name_key")
legs = []
for a, b in MONTHS:
    legs.append(q(f"select {LEG} from nba_research.x2_legs where app in ('prizepicks','underdog') and line_type='regular' and game_date>='{a}' and game_date<'{b}' and player_id is not null"))
legs = pd.concat([x for x in legs if len(x)], ignore_index=True)
for c_ in ("line", "actual", "p_mkt", "sd20"):
    legs[c_] = pd.to_numeric(legs[c_], errors="coerce").astype(float)
legs["gd"] = pd.to_datetime(legs.gd); legs["pid"] = legs.player_id.astype("int64").astype(str)
legs["snap"] = pd.to_datetime(legs.snap, utc=True, format="ISO8601")
legs = legs[legs.playable.astype(str).str[0] != "f"].copy()
for p, n in zip(legs.pid, legs.name_key):
    if isinstance(n, str):
        NAME.setdefault(nkey(n.replace("_", " ")), set()).add(p)
ATLINE = legs.groupby("gid").snap.median().to_dict()
emit(f"logs {len(gl):,}; legs {len(legs):,}; games with tip {sg.tip.notna().sum()}; t={time.time()-T0:.0f}s")

# ---------------------------------------------------------------- injury reports
TEAMS = dict(zip("Atlanta Hawks,Boston Celtics,Brooklyn Nets,Charlotte Hornets,Chicago Bulls,Cleveland Cavaliers,Dallas Mavericks,Denver Nuggets,Detroit Pistons,Golden State Warriors,Houston Rockets,Indiana Pacers,LA Clippers,Los Angeles Lakers,Memphis Grizzlies,Miami Heat,Milwaukee Bucks,Minnesota Timberwolves,New Orleans Pelicans,New York Knicks,Oklahoma City Thunder,Orlando Magic,Philadelphia 76ers,Phoenix Suns,Portland Trail Blazers,Sacramento Kings,San Antonio Spurs,Toronto Raptors,Utah Jazz,Washington Wizards".split(","),
    "ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAS TOR UTA WAS".split()))
TEAMS["Los Angeles Clippers"] = "LAC"
inj = []
for a in pd.date_range(max(pd.Timestamp(S_FROM), pd.Timestamp("2024-10-01")), min(pd.Timestamp(S_TO), pd.Timestamp("2026-12-31")), freq="MS"):
    b = a + pd.offsets.MonthBegin(1)
    inj.append(q(f"select game_date gd, team, player_name nm, status, source_url url, game_time gt from nba_daily.injury_report_snapshots where game_date>='{a.date()}' and game_date<'{b.date()}'"))
inj = pd.concat(inj, ignore_index=True)
urls = pd.DataFrame({"url": inj.url.unique()})
m = urls.url.str.extract(r"Report_(\d{4}-\d\d-\d\d)_(\d\d)(?:_(\d\d))?([AP]M)")
hh = m[1].astype(float) % 12 + np.where(m[3] == "PM", 12, 0)
local = pd.to_datetime(m[0]) + pd.to_timedelta(hh, unit="h") + pd.to_timedelta(np.where(m[2].isna(), 30, m[2].astype(float)), unit="m")
urls["ts"] = local.dt.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward").dt.tz_convert("UTC")
inj = inj.merge(urls, on="url"); inj = inj[inj.ts.notna()]
inj["gd"] = pd.to_datetime(inj.gd); inj["tm"] = inj.team.map(TEAMS)
emit(f"injury rows {len(inj):,}; unmapped teams {sorted(inj[inj.tm.isna()].team.dropna().unique())[:8]}; t={time.time()-T0:.0f}s")
def inj_pid(nm):
    if not isinstance(nm, str) or "," not in nm:
        return None
    last, first = nm.split(",", 1)
    c = NAME.get(nkey(first + " " + last), set())
    c2 = [x for x in c if x in played_ids]
    return c2[0] if c2 else None
umap = {n: inj_pid(n) for n in inj.nm.dropna().unique()}
inj["pid"] = inj.nm.map(umap)
real = inj[inj.nm.notna() & inj.status.isin(["Out", "Doubtful", "Questionable", "Probable", "Available"])]
emit(f"injury name match: names {len(umap)}, matched {sum(v is not None for v in umap.values())}; row match share {real.pid.notna().mean():.3f}; "
     f"matched players share of rows")
emit("most frequent unmatched report names: " + "; ".join(f"{a} {b}" for a, b in real[real.pid.isna()].drop_duplicates(["gd", "nm"]).nm.value_counts().head(25).items()))
GLOBAL_TS = {d: np.array(sorted(g.ts.unique())) for d, g in inj.groupby("gd")}
TSNAP = {}
for (d, t), g in inj.dropna(subset=["tm"]).groupby(["gd", "tm"]):
    g = g[g.status != "NOT_YET_SUBMITTED"]
    snaps = {}
    for ts, p, s in zip(g.ts, g.pid, g.status):
        snaps.setdefault(ts, {})
        if isinstance(p, str):
            snaps[ts][p] = s
    TSNAP[(d, t)] = (sorted(snaps), snaps)
NYS = set(zip(*[inj[inj.status == "NOT_YET_SUBMITTED"][c] for c in ("gd", "tm", "ts")])) if len(inj) else set()

def status_at(d, team, T):
    g = GLOBAL_TS.get(d)
    if g is None:
        return {}, None
    gs = [x for x in g if x <= T]
    if not gs:
        return {}, None
    latest = max(gs)
    keys, snaps = TSNAP.get((d, team), ([], {}))
    if latest in snaps:
        return snaps[latest], latest
    if (d, team, latest) in NYS:
        prev = [k for k in keys if k <= T]
        return (snaps[prev[-1]], prev[-1]) if prev else ({}, None)
    return {}, latest

# ---------------------------------------------------------------- walk through team-games in order
HL_R = [10, 20, 40, 80]; KS = [100, 300]; HL_M = [1, 2, 3, 5, 10]
CUTS = ["morning", "t90", "atline", "oracle"]
P = {}      # player state
TM = {}     # team history: list of games
POSSUM = {g: [np.zeros(NS), 1e-9] for g in "GFC"}
rows, rcols, team_rows, scratch = [], [], [], []

def ewm(a, h):
    a = a[-30:]
    w = 0.5 ** (np.arange(len(a) - 1, -1, -1) / h)
    return float(np.dot(w, a) / w.sum())

def pos_of(pid):
    return POS.get(pid, "F")

tg_iter = gl.groupby(["gd", "gid", "team"], sort=True)
cur_day, pending = None, []
def flush_day():
    for upd in pending:
        upd()
    pending.clear()

n_tg = 0
for (d, gid, team), box in tg_iter:
    if d != cur_day:
        flush_day(); cur_day = d
    n_tg += 1
    season = box.season.iloc[0]
    hist = TM.setdefault(team, [])
    bm = dict(zip(box.pid, box.mn)); bs = dict(zip(box.pid, box.starter)); bv = dict(zip(box.pid, box[STATS].values))
    recent = hist[-10:]
    cand = set()
    for g in recent:
        for p in g["mins"]:
            if P[p]["team"] == team:
                cand.add(p)
    tip = sg.tip.get(gid) if gid in sg.index else None
    if tip is None or pd.isna(tip):
        tip = (d + pd.Timedelta(hours=19)).tz_localize("America/New_York").tz_convert("UTC")
    T = {"morning": (d + pd.Timedelta(hours=9)).tz_localize("America/New_York").tz_convert("UTC"),
         "t90": tip - pd.Timedelta(minutes=90)}
    al = ATLINE.get(gid)
    T["atline"] = al if (al is not None and not pd.isna(al)) else T["t90"]
    stat = {}
    for c in ("morning", "t90", "atline"):
        stat[c] = status_at(d, team, T[c])
    listed = set()
    for c in stat:
        listed |= set(stat[c][0])
    cand |= {p for p in listed if p in P}
    spread = np.nan; lts = None
    if gid in sg.index:
        spread = abs(sg.sp.get(gid)); lts = sg.lts.get(gid)
    everyone = sorted(cand | {p for p in bm if p in P})
    # team per-game totals (last 10)
    tu = np.mean([g["tu"] for g in recent]) if recent else 110.0
    ta = np.mean([g["ta"] for g in recent]) if recent else 25.0
    tr = np.mean([g["tr"] for g in recent]) if recent else 43.0
    # ---- per player as-of base features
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
        since_ret, streak = 9, 0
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
    # matrix of team history for with/without
    H = hist[-82:]
    idx = {}
    for g in H:
        for p in g["mins"]:
            idx.setdefault(p, len(idx))
    MM = np.full((len(H), len(idx)), np.nan); SS = np.zeros((len(H), len(idx), NS))
    for i, g in enumerate(H):
        for p, v in g["mins"].items():
            MM[i, idx[p]] = v; SS[i, idx[p]] = g["st"][p]
    PL = ~np.isnan(MM)
    # ---- availability per cut-off
    def absent_info(weights):
        v = {"G": 0.0, "F": 0.0, "C": 0.0}; u = a_ = r = 0.0; ab = []
        for p, w in weights.items():
            if p not in cand or p not in B or B[p]["norm"] < 12 or w <= 0:
                continue
            x = B[p]
            v[x["pos"]] += w * x["norm"]; u += w * x["norm"] * x["ur"] / tu; a_ += w * x["norm"] * x["ar"] / ta; r += w * x["norm"] * x["rr"] / tr
            fresh = 1.0 if (hist and p in hist[-1]["mins"]) else (0.5 if len(hist) > 2 and any(p in g["mins"] for g in hist[-3:]) else 0.0)
            ab.append((p, w, x["norm"], x["ur"], fresh))
        return v, u, a_, r, ab
    for c in CUTS:
        if c == "oracle":
            status = {p: "Out" for p in cand if p not in bm}; snap_ts = None
        else:
            status, snap_ts = stat[c]
        if c != "oracle" and snap_ts is None and hist:   # team has not submitted by the cut-off: presume last game's absentees
            status = {p: "Presumed" for p in cand if p not in hist[-1]["mins"]}
        W_ = {p: {"Out": 1.0, "Doubtful": 1.0, "Questionable": 0.5, "Presumed": 0.7}.get(s, 0.0) for p, s in status.items()}
        if d.year == 2023 or season == "2023-24":  # warm-up training season: no reports exist
            status = {p: "Out" for p in cand if p not in bm}; W_ = {p: 1.0 for p in status}
        v, u, a_, r, ab = absent_info(W_)
        out_set = {p for p, s in status.items() if s in ("Out", "Doubtful")}
        fresh25 = float(any(x[2] >= 25 and x[1] >= 1 and x[4] >= 1 for x in ab))
        n_q = sum(1 for p, s in status.items() if s == "Questionable" and p in cand)
        if c != "oracle" and d >= pd.Timestamp(EVAL_FROM):
            team_rows.append((d.date(), gid, team, c, round(sum(v.values()), 2), round(u, 4), round(a_, 4), round(r, 4), len(ab), n_q, fresh25,
                              ",".join(f"{x[0]}:{x[2]:.0f}" for x in ab), None if snap_ts is None else snap_ts.to_pydatetime()))
        # projected starters: last game's starters minus absentees, filled by position then minutes
        last_st = [p for p in (hist[-1]["starters"] if hist else []) if p in B]
        proj = [p for p in last_st if p not in out_set]
        for gone in [p for p in last_st if p in out_set]:
            pool = [p for p in cand if p in B and p not in out_set and p not in proj and B[p]["missed"] <= 5]
            if pool:
                proj.append(max(pool, key=lambda p: (B[p]["pos"] == B[gone]["pos"], B[p]["st10"] * 10 + B[p]["norm"])))
        proj = set(proj)
        usable_spread = spread if (lts is not None and not pd.isna(lts) and c != "oracle" and lts <= T[c]) else (spread if c == "oracle" else np.nan)
        for p in everyone:
            if p in out_set and p not in bm:
                continue
            x = B[p]; s = P[p]
            if p in out_set and c == "oracle":
                continue
            st_ = status.get(p, "")
            # vacated already baked into the player's recent games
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
            # individual with / without
            wo = 0.0; ratio = []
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
                    share = float(PL[lastn, j].mean())  # how much of the recent average still had him
                    if n1.sum() >= 1:
                        diff = MM[first:, i][n1].mean() - MM[first:, i][n0].mean()
                        wo += w * share * diff * n1.sum() / (n1.sum() + 10.0)
                        if norm >= 20 and ur >= 0.40 and len(ratio) < 2:
                            m1 = MM[first:, i][n1].sum(); m0 = MM[first:, i][n0].sum()
                            r1 = SS[first:, i][n1].sum(0) / m1; r0 = SS[first:, i][n0].sum(0) / m0
                            with np.errstate(divide="ignore", invalid="ignore"):
                                raw = np.where(r0 > 0, np.clip(r1 / r0, .5, 2.0), 1.0)
                            ratio.append((raw, m1, w * share))
            played = p in bm
            cum = [p in proj, x["st10"]]
            f = [x[f"ew{h}"] for h in HL_M] + [x["last"], x["l5"], x["l10"], x["smean"], x["nseas"], x["sd10"], x["st_last"], x["st5"], x["st10"],
                 float(cum[0]), float(cum[0]) - x["st10"], x["days"], x["missed"], x["since_ret"], x["newteam"], b2b, b2b * x["norm"],
                 usable_spread, usable_spread * x["st10"] if usable_spread == usable_spread else np.nan, float(st_ == "Questionable"), float(st_ == "Probable"),
                 dsame, doth, dsame * max(36 - x["norm"], 0) / 36, doth * max(36 - x["norm"], 0) / 36, wo, sum(v.values()), "GFC".index(own), x["n"]]
            rows.append(f)
            rcols.append((d, gid, team, p, season, c, played, bm.get(p, np.nan), x["incand"], st_, out_set.__contains__(p), fresh25, du, da, dr,
                          x["rates"], ratio, bv.get(p)))
    # scratches for the timestamp check
    s90 = stat["t90"][0]
    for p in cand:
        if p in B and B[p]["norm"] >= 20 and p not in bm and d >= pd.Timestamp(EVAL_FROM):
            keys, snaps = TSNAP.get((d, team), ([], {}))
            later = next(((k, snaps[k][p]) for k in keys if k > T["t90"] and snaps[k].get(p) in ("Out", "Doubtful")), None)
            scratch.append((d.date(), team, p, s90.get(p, "not listed"), stat["t90"][1], T["t90"], tip, later))
    # ---- post-game update (applied after the whole day)
    vv, vu, va, vr, _ = absent_info({p: 1.0 for p in cand if p not in bm})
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
emit(f"team-games {n_tg:,}; feature rows {len(rows):,}; t={time.time()-T0:.0f}s")

FN = [f"ew{h}" for h in HL_M] + ["last", "l5", "l10", "smean", "nseas", "sd10", "st_last", "st5", "st10", "proj_st", "proj_st_delta", "days", "missed",
      "since_ret", "newteam", "b2b", "b2b_x", "spread", "spread_x", "own_q", "own_p", "dsame", "doth", "dsame_h", "doth_h", "wo", "vac_tot", "pos", "ngames"]
X = np.array(rows, dtype=float); del rows
R = pd.DataFrame(rcols, columns=["gd", "gid", "team", "pid", "season", "cut", "played", "act", "incand", "st", "isout", "fresh25", "du", "da", "dr", "rates", "ratio", "box"])
del rcols
col = {n: i for i, n in enumerate(FN)}
sp_mean = np.nanmean(X[:, col["spread"]])
X[:, col["spread"]] = np.where(np.isnan(X[:, col["spread"]]), sp_mean, X[:, col["spread"]])
X[:, col["spread_x"]] = np.where(np.isnan(X[:, col["spread_x"]]), sp_mean * X[:, col["st10"]], X[:, col["spread_x"]])
X = np.nan_to_num(X)
AVAIL = ["proj_st", "proj_st_delta", "own_q", "own_p", "dsame", "doth", "dsame_h", "doth_h", "wo", "vac_tot"]

# ---------------------------------------------------------------- numpy boosted trees (Huber split gradient, median leaf)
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

def ridge(Xa, y, lam=10.0):
    mu = Xa.mean(0); sd = Xa.std(0) + 1e-9; Z = np.c_[np.ones(len(Xa)), (Xa - mu) / sd]
    I = np.eye(Z.shape[1]) * lam; I[0, 0] = 0
    w = np.linalg.solve(Z.T @ Z + I, Z.T @ y)
    return lambda Q: np.c_[np.ones(len(Q)), (Q - mu) / sd] @ w

def irls(Xa, y, lam=1.0, it=25):
    w = np.zeros(Xa.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-np.clip(Xa @ w, -30, 30))); Wt = p * (1 - p) + 1e-9
        H = (Xa * Wt[:, None]).T @ Xa + lam * np.eye(Xa.shape[1])
        stp = np.linalg.solve(H, Xa.T @ (y - p) - lam * w); w += stp
        if np.abs(stp).max() < 1e-7:
            break
    return w

R["mo"] = R.gd.dt.strftime("%Y-%m")
EV = R.gd >= pd.Timestamp(EVAL_FROM)
MOS = sorted(R[EV].mo.unique())
played = R.played.values.astype(bool); act = R.act.values.astype(float); cut = R.cut.values
base_min = X[:, col["ew3"]].copy()
for k in ("ridge", "gbm", "gbm_noavail", "p_play"):
    R[k] = np.nan
noav = [i for i, n in enumerate(FN) if n not in AVAIL]
pm_model = None
for mi, mo in enumerate(MOS):
    te = (R.mo == mo).values
    before = (R.gd < pd.Timestamp(mo + "-01")).values if STAGE != "sample" else (R.gd < pd.Timestamp(EVAL_FROM)).values
    trp = before & played & (cut == "t90")
    if trp.sum() < 3000:
        continue
    rf = ridge(X[trp], act[trp] - base_min[trp])
    R.loc[te, "ridge"] = base_min[te] + rf(X[te])
    if mi % 2 == 0 or pm_model is None:
        pm_model = fit_gbm(X[trp], act[trp], base_min[trp])
        na_model = fit_gbm(X[trp][:, noav], act[trp], base_min[trp])
    R.loc[te, "gbm"] = pred_gbm(pm_model, X[te], base_min[te])
    R.loc[te, "gbm_noavail"] = pred_gbm(na_model, X[te][:, noav], base_min[te])
    tra = before & (cut == "t90") & R.incand.values.astype(bool) & (R.season != "2023-24").values
    if tra.sum() < 2000:
        tra = before & (cut == "t90") & R.incand.values.astype(bool)
    Zp = lambda m_: np.c_[np.ones(m_.sum()), X[m_][:, [col[c] for c in ("ew5", "st10", "proj_st", "own_q", "own_p", "dsame", "doth", "newteam")]] / np.array([30, 1, 1, 1, 1, 30, 30, 1]),
                          np.minimum(X[m_][:, col["missed"]], 10) / 10, (X[m_][:, col["missed"]] == 0), np.minimum(X[m_][:, col["days"]], 30) / 30]
    wp = irls(Zp(tra), played[tra].astype(float))
    R.loc[te, "p_play"] = 1 / (1 + np.exp(-(Zp(te) @ wp)))
    emit(f"fit {mo}: train {trp.sum():,} test {te.sum():,} t={time.time()-T0:.0f}s")
for k in ("ridge", "gbm", "gbm_noavail"):
    R[k] = np.clip(R[k], 1, 42)
R["blend"] = 0.5 * R.gbm + 0.5 * R.ridge

# ---- team-total constraint
own_out = np.where(R.st == "Questionable", 0.55, 1.0)
R["pp"] = np.where(R.incand, np.clip(R.p_play * np.where(R.st == "Questionable", 1.0, 1.0), 0.02, 0.995), np.nan)
grp = R.groupby(["gd", "gid", "team", "cut"], sort=False)
e_unc = (R.pp * R.blend).where(R.incand)
tot = e_unc.groupby([R.gd, R.gid, R.team, R.cut], sort=False).transform("sum")
head = (R.pp * np.clip(40 - R.blend, 0, None) * np.clip(R.blend, 0, None) / 40).where(R.incand)
htot = head.groupby([R.gd, R.gid, R.team, R.cut], sort=False).transform("sum")
for lam in (0.25, 0.5, 1.0):
    R[f"scale{int(lam*100)}"] = np.clip(R.blend * (1 + lam * (np.clip(240 / tot, .7, 1.35) - 1)), 1, 44)
    R[f"head{int(lam*100)}"] = np.clip(R.blend + lam * np.clip(240 - tot, -60, 60) * np.clip(40 - R.blend, 0, None) * R.blend / 40 / htot.replace(0, np.nan), 1, 44)
    R[f"head{int(lam*100)}"] = R[f"head{int(lam*100)}"].fillna(R.blend)

R["l5"] = X[:, col["l5"]]; R["l10"] = X[:, col["l10"]]; R["b2b"] = X[:, col["b2b"]]
for h in HL_M:
    R[f"ew{h}"] = X[:, col[f"ew{h}"]]

TUNE = (R.cut == "t90") & R.played & EV & (R.season != "2026-27") & R.gbm.notna()
cands = ["gbm", "ridge", "blend", "scale25", "scale50", "scale100", "head25", "head50", "head100"]
tm = {c: float((R.loc[TUNE, c] - R.loc[TUNE, "act"]).abs().mean()) for c in cands}
FINAL = min(tm, key=tm.get)
sec("minutes model choice on tune seasons (t90, played)")
emit("; ".join(f"{k} {v:.4f}" for k, v in tm.items()) + f" -> chosen {FINAL}")
emit("half-life MAE on tune: " + "; ".join(f"hl{h} {(R.loc[TUNE, f'ew{h}'] - R.loc[TUNE, 'act']).abs().mean():.4f}" for h in HL_M))
R["emin"] = R[FINAL]

# ---- old system projected minutes
old = []
for a, b in MONTHS:
    old.append(q(f"select distinct on (game_date, player_id) game_date gd, player_id::text pid, proj_min::float proj_min from nba_score.baseline_history where game_date>='{a}' and game_date<'{b}' and proj_min is not null and coalesce(period,'FULL')='FULL' and prop='points'"))
old = pd.concat([x for x in old if len(x)], ignore_index=True); old["proj_min"] = old.proj_min.astype(float); old["gd"] = pd.to_datetime(old.gd); old["pid"] = old.pid.str.replace("nba_", "")
R = R.merge(old.drop_duplicates(["gd", "pid"]), on=["gd", "pid"], how="left")
EV = R.gd >= pd.Timestamp(EVAL_FROM)
rng = np.random.default_rng(7)

def boot(dfd, gd, n=500):
    s = pd.DataFrame({"g": np.asarray(gd), "d": np.asarray(dfd)}).dropna().groupby("g").d.agg(["sum", "size"])
    if len(s) < 3:
        return (np.nan, np.nan)
    ix = rng.integers(0, len(s), (n, len(s)))
    v = s["sum"].values[ix].sum(1) / s["size"].values[ix].sum(1)
    return tuple(np.percentile(v, [2.5, 97.5]))

sec("MINUTES MAE vs actual (players who played; same rows across columns; only rows with old proj_min)")
base = R[EV & R.played & R.gbm.notna()]
wide = base.pivot_table(index=["gd", "gid", "team", "pid"], columns="cut", values="emin", aggfunc="first")
wide.columns = ["m_" + c for c in wide.columns]
one = base[base.cut == "t90"].set_index(["gd", "gid", "team", "pid"])
# players removed as Out at a cut-off but who played get the no-availability number
W2 = one.join(wide)
for c in CUTS:
    W2["m_" + c] = W2["m_" + c].fillna(W2.gbm_noavail)
rowsM = []
def mrow(lbl, g):
    g = g.dropna(subset=["proj_min"])
    if len(g) < 30:
        return
    e = lambda c: (g[c] - g.act).abs().mean()
    lo, hi = boot((g.m_t90 - g.act).abs() - (g.l5 - g.act).abs(), g.index.get_level_values(0))
    rowsM.append(dict(set=lbl, n=len(g), old_sys=e("proj_min"), last5=e("l5"), last10=e("l10"), ewm3=e("ew3"), noavail=e("gbm_noavail"),
                      morning=e("m_morning"), atline=e("m_atline"), t90=e("m_t90"), oracle=e("m_oracle"),
                      bias_old=(g.proj_min - g.act).mean(), bias_t90=(g.m_t90 - g.act).mean(), d_t90_l5_lo=lo, d_t90_l5_hi=hi))
for s_, g in [("all", W2)] + list(W2.groupby("season")):
    mrow(f"{s_} all", g); mrow(f"{s_} fresh25 absence", g[g.fresh25 == 1]); mrow(f"{s_} no fresh25", g[g.fresh25 == 0])
    mrow(f"{s_} role-up(l5-l10>=4)", g[g.l5 - g.l10 >= 4]); mrow(f"{s_} b2b", g[g.b2b == 1])
table(pd.DataFrame(rowsM), "%.3f")

# ---------------------------------------------------------------- rates and usage adjustment
sec("RATES: choice of half-life / position prior by stat (MAE given actual minutes, tune seasons)")
T9 = R[(R.cut == "t90") & R.played].copy().reset_index(drop=True)
box = np.vstack(T9.box.values)
tune = ((T9.gd >= pd.Timestamp(EVAL_FROM)) & (T9.season != "2026-27")).values
mins = T9.act.values
BEST = {}
arr = {k: np.vstack([r[k] for r in T9.rates.values]) for k in [(h, kk) for h in HL_R for kk in KS]}
for i, s in enumerate(STATS):
    sc = {k: np.mean(np.abs(box[tune, i] - arr[k][tune, i] * mins[tune])) for k in arr}
    BEST[i] = min(sc, key=sc.get)
    emit(f"{s}: hl {BEST[i][0]} k {BEST[i][1]} mae {sc[BEST[i]]:.4f} (worst {max(sc.values()):.4f})")
rate = np.column_stack([arr[BEST[i]][:, i] for i in range(NS)])
del arr

def team_mult(dfm, rate_m, min_m, y, train):
    """per stat walk-forward coefficients of residual on vacated-usage delta and the stat's own vacated share delta"""
    mult = np.ones_like(rate_m); coefs = []
    exp = rate_m * min_m[:, None]
    for i in range(NS):
        second = dfm.da.values if i == IAST else dfm.dr.values if i == IREB else dfm.du.values * 0
        A = np.column_stack([exp[:, i] * dfm.du.values, exp[:, i] * second, exp[:, i]])
        res = y[:, i] - exp[:, i]
        for mo in MOS:
            te = (dfm.mo == mo).values; tr_ = train & (dfm.gd < pd.Timestamp(mo + "-01")).values
            if STAGE == "sample":
                tr_ = train & (dfm.gd < pd.Timestamp(EVAL_FROM)).values
            if tr_.sum() < 3000:
                continue
            w = np.linalg.lstsq(A[tr_], res[tr_], rcond=None)[0]
            mult[te, i] = np.clip(1 + w[0] * dfm.du.values[te] + w[1] * second[te], .7, 1.4)
            if mo == MOS[-1]:
                coefs.append((STATS[i], w[0], w[1], w[2]))
    return mult, coefs

trainmask = np.ones(len(T9), bool)
mT, coefs = team_mult(T9, rate, mins, box, trainmask)
def wow_mult(dfm, k):
    mult = np.ones((len(dfm), NS))
    for n, lst in enumerate(dfm.ratio.values):
        for raw, m1, w in lst:
            mult[n] *= 1 + (raw - 1) * (m1 / (m1 + k)) * w
    return np.clip(mult, .7, 1.4)
KW = [100, 250, 500, 1000, 2000, 5000]
mw = {k: wow_mult(T9, k) for k in KW}
ev = (T9.gd >= pd.Timestamp(EVAL_FROM)).values
has = np.array([len(x) > 0 for x in T9.ratio.values])
freshm = (T9.fresh25 == 1).values
ures = []
for i, s in enumerate(STATS):
    for lbl, m_ in [("tune all", ev & tune), ("tune with high-usage out", ev & tune & has), ("2026-27 all", ev & (T9.season == "2026-27").values),
                    ("2026-27 with high-usage out", ev & (T9.season == "2026-27").values & has), ("all fresh25", ev & freshm)]:
        if m_.sum() < 100:
            continue
        e = lambda mm: np.mean(np.abs(box[m_, i] - rate[m_, i] * mins[m_] * mm[m_, i]))
        ures.append(dict(stat=s, set=lbl, n=int(m_.sum()), none=e(np.ones_like(rate)), team_delta=e(mT), **{f"wow_k{k}": e(mw[k]) for k in KW}))
ures = pd.DataFrame(ures)
sec("USAGE ADJUSTMENT: stat MAE with ACTUAL minutes (isolates the rate). none vs team vacated-share delta vs individual with/without shrunk k")
table(ures, "%.4f")
emit("team-delta coefficients (last fold): " + "; ".join(f"{a} du={b:.3f} own={c:.3f} level={d_:.3f}" for a, b, c, d_ in coefs))
# pick, per stat, the adjustment with the lowest tune MAE
CHOICE = {}
for i, s in enumerate(STATS):
    g = ures[(ures.stat == s) & (ures.set == "tune all")]
    if not len(g):
        CHOICE[i] = "none"; continue
    r = g.iloc[0]; opts = ["none", "team_delta"] + [f"wow_k{k}" for k in KW]
    CHOICE[i] = min(opts, key=lambda o: r[o])
emit("chosen adjustment per stat: " + ", ".join(f"{STATS[i]}={v}" for i, v in CHOICE.items()))

# ---------------------------------------------------------------- projections per cut-off
MINCOL = "emin"
PROPS = {"points": {0: 1}, "rebounds": {1: 1}, "assists": {2: 1}, "threes_made": {3: 1}, "turnovers": {6: 1}, "steals": {7: 1}, "blocks": {8: 1},
         "pra": {0: 1, 1: 1, 2: 1}, "pts_reb": {0: 1, 1: 1}, "pts_ast": {0: 1, 2: 1}, "reb_ast": {1: 1, 2: 1}, "stocks": {7: 1, 8: 1},
         "fantasy_score": {0: 1, 1: 1.2, 2: 1.5, 7: 3, 8: 3, 6: -1}}
PROJ, MULT = {}, {}
for c in CUTS:
    d_ = R[(R.cut == c) & EV & R.gbm.notna()].reset_index(drop=True)
    rt = {k: np.vstack([r[k] for r in d_.rates.values]) for k in set(BEST.values())}
    rm = np.column_stack([rt[BEST[i]][:, i] for i in range(NS)])
    d_full = pd.concat([T9[["gd", "mo", "du", "da", "dr"]], d_[["gd", "mo", "du", "da", "dr"]]], ignore_index=True)
    n0 = len(T9)
    # team-delta coefficients are always fitted on t90 played rows before the month, then applied to this cut-off
    mt_, _ = team_mult(d_full, np.vstack([rate, rm]), np.r_[mins, d_.emin.values], np.vstack([box, np.zeros_like(rm)]), np.r_[np.ones(n0, bool), np.zeros(len(d_), bool)])
    mt_ = mt_[n0:]
    mm = np.ones_like(rm)
    cache = {}
    for i in range(NS):
        ch = CHOICE[i]
        if ch == "team_delta":
            mm[:, i] = mt_[:, i]
        elif ch.startswith("wow"):
            k = int(ch.split("_k")[1])
            if k not in cache:
                cache[k] = wow_mult(d_, k)
            mm[:, i] = cache[k][:, i]
    stats = rm * mm * d_.emin.values[:, None]
    noadj = rm * d_.emin.values[:, None]
    keep = d_[["gd", "gid", "team", "pid", "season", "mo", "played", "emin", "pp", "fresh25", "du"]].copy()
    for i, s in enumerate(STATS):
        keep["m_" + s] = stats[:, i]; keep["n_" + s] = noadj[:, i]; keep["x_" + s] = mm[:, i]
    keep = keep.drop_duplicates(["gd", "pid"])
    MULT[c] = keep
    fr = []
    for prop, wts in PROPS.items():
        v = sum(w * keep["m_" + STATS[i]] for i, w in wts.items())
        v0 = sum(w * keep["n_" + STATS[i]] for i, w in wts.items())
        fr.append(keep[["gd", "pid", "mo", "emin", "fresh25"]].assign(prop=prop, mean=v.values, mean_noadj=v0.values))
    PROJ[c] = pd.concat(fr, ignore_index=True)
    if c == "t90":   # same rates, minutes model without any availability feature, no usage adjustment
        nv_ = d_[["gd", "pid", "mo", "fresh25"]].copy(); nv_["emin"] = d_.gbm_noavail.values
        st0 = rm * d_.gbm_noavail.values[:, None]
        fr0 = []
        for prop, wts in PROPS.items():
            v = sum(w * st0[:, i] for i, w in wts.items())
            fr0.append(nv_.assign(prop=prop, mean=v, mean_noadj=v))
        PROJ["noavail"] = pd.concat(fr0, ignore_index=True).drop_duplicates(["gd", "pid", "prop"])

# actual by prop for median calibration
BOX = gl[["gd", "pid"] + STATS].drop_duplicates(["gd", "pid"])
ACT = pd.concat([BOX[["gd", "pid"]].assign(prop=p, y=sum(w * BOX[STATS[i]] for i, w in wts.items())) for p, wts in PROPS.items()], ignore_index=True)
def median_cal(df):
    df = df.merge(ACT, on=["gd", "pid", "prop"], how="left")
    df["med"] = np.nan
    for prop, g in df.groupby("prop"):
        for mo in MOS:
            te = g.index[g.mo == mo]; tr_ = g[(g.mo < mo) & g.y.notna()]
            if STAGE == "sample":
                tr_ = g[g.y.notna()]   # sample only: in-sample median offset
            if len(tr_) < 500:
                df.loc[te, "med"] = df.loc[te, "mean"]; continue
            edges = np.unique(np.quantile(tr_["mean"], np.linspace(0, 1, 11)))
            b = np.clip(np.searchsorted(edges, tr_["mean"].values, side="right") - 1, 0, len(edges) - 2)
            off = pd.Series(tr_.y.values - tr_["mean"].values).groupby(b).median()
            mid = pd.Series(tr_["mean"].values).groupby(b).mean()
            df.loc[te, "med"] = df.loc[te, "mean"] + np.interp(df.loc[te, "mean"], mid.values, off.reindex(mid.index).values)
    df["med"] = df.med.clip(lower=0)
    return df.drop(columns="y")
for c in CUTS + ["noavail"]:
    PROJ[c] = median_cal(PROJ[c])
    emit(f"median calibration {c} done t={time.time()-T0:.0f}s")

# ---------------------------------------------------------------- old baseline medians and naive references
def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def ladder_median(f):
    f = f.dropna().sort_values(["gd", "pid", "prop", "line"]).copy()
    f["z"] = logit(f.bhp); k = ["gd", "pid", "prop"]
    f["z"] = f.groupby(k).z.cummin()
    nx = f.groupby(k)[["line", "z"]].shift(-1)
    cr = f[(f.z >= 0) & (nx.z < 0)].copy()
    cr["med"] = cr.line + (nx.loc[cr.index, "line"] - cr.line) * (cr.z / (cr.z - nx.loc[cr.index, "z"]))
    cr = cr.drop_duplicates(k)[k + ["med"]]
    f["az"] = f.z.abs()
    near = f.sort_values("az").drop_duplicates(k)[k + ["line", "bhp"]].rename(columns={"line": "nl", "bhp": "np_"})
    return near.merge(cr, on=k, how="left")
bm_ = []
for a, b in MONTHS:
    fh = q(f"select game_date gd, player_id::text pid, prop, line::float line, baseline_hp::float bhp from nba_score.final_hp where game_date>='{a}' and game_date<'{b}' and left(side,1)='O'")
    fh["gd"] = pd.to_datetime(fh.gd); fh["pid"] = fh.pid.str.replace("nba_", ""); fh["prop"] = fh.prop.replace({"fantasy_points": "fantasy_score"})
    if len(fh):
        fh["line"] = fh.line.astype(float); fh["bhp"] = fh.bhp.astype(float)
        bm_.append(ladder_median(fh[fh.prop.isin(PROPS)]))
    emit(f"final_hp {a} t={time.time()-T0:.0f}s")
bm_ = pd.concat(bm_, ignore_index=True)

L = legs.copy()
L["prop"] = L.prop.replace({"fantasy_points": "fantasy_score"})
L = L[L.prop.isin(PROPS) & L.actual.notna()].copy()
L["pm_o"] = np.where(L.side == "O", L.p_mkt, 1 - L.p_mkt)
# main line per app, then one row per player/prop/day (PrizePicks preferred)
L["dist"] = (L.p_mkt - .5).abs().fillna(1.0)
L["d2"] = (L.line - L.groupby(["gd", "app", "pid", "prop"]).line.transform("median")).abs()
key = L.sort_values(["dist", "d2", "line"]).drop_duplicates(["gd", "app", "pid", "prop"])
key = key.sort_values("app").drop_duplicates(["gd", "pid", "prop"])   # 'prizepicks' < 'underdog'
P1 = key[["gd", "season", "app", "pid", "prop", "line", "actual", "pm_o", "sd20", "gid", "snap"]].copy()
P1["ov"] = np.where(P1.actual > P1.line, 1.0, np.where(P1.actual < P1.line, 0.0, np.nan))
chk = P1.merge(ACT, on=["gd", "pid", "prop"], how="left")
emit(f"stat check: x2_legs.stat_actual equals box-score recompute on {np.isclose(chk.y, chk.actual)[chk.y.notna()].mean():.4f} of {chk.y.notna().sum():,}")
P1 = P1.merge(bm_[["gd", "pid", "prop", "med", "nl", "np_"]], on=["gd", "pid", "prop"], how="left")
sd = P1.sd20.where(P1.sd20 > 0, np.sqrt(P1.line + 1.0)).clip(lower=0.8)
P1["sd"] = sd
P1["B"] = P1.med.fillna(P1.nl + sd * ndtri(np.clip(P1.np_.astype(float), .02, .98))).clip(lower=0)
P1 = P1.drop(columns=["med", "nl", "np_"])
# last-10 mean (strictly before d)
nv = []
gs = BOX.sort_values(["pid", "gd"])
for p, wts in PROPS.items():
    v = sum(w * gs[STATS[i]] for i, w in wts.items())
    nv.append(gs[["gd", "pid"]].assign(prop=p, l10s=v.groupby(gs.pid).transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())))
P1 = P1.merge(pd.concat(nv), on=["gd", "pid", "prop"], how="left")
for c in CUTS + ["noavail"]:
    z = PROJ[c][["gd", "pid", "prop", "med", "mean", "mean_noadj"]].drop_duplicates(["gd", "pid", "prop"]).rename(columns={"med": "U_" + c, "mean": "Um_" + c, "mean_noadj": "Un_" + c})
    P1 = P1.merge(z, on=["gd", "pid", "prop"], how="left")
ctx = MULT["t90"][["gd", "pid", "emin", "fresh25"]]
P1 = P1.merge(ctx, on=["gd", "pid"], how="left")
minctx = R[(R.cut == "t90")][["gd", "pid", "l5", "l10", "b2b"]].drop_duplicates(["gd", "pid"])
P1 = P1.merge(minctx, on=["gd", "pid"], how="left")
n_before = len(P1)
P1 = P1.dropna(subset=["B", "l10s", "U_t90", "U_morning", "U_atline"]).reset_index(drop=True)
emit(f"main legs {n_before:,}; with old baseline + last10 + all cut-off projections {len(P1):,}")
P1["mins_lead"] = P1.gid.map(sg.tip.to_dict())
P1["mins_lead"] = (pd.to_datetime(P1.mins_lead, utc=True) - P1.snap).dt.total_seconds() / 60
SUB = {"all": P1.line.notna(), "fresh25 absence": P1.fresh25 == 1, "role-up l5-l10>=4": (P1.l5 - P1.l10) >= 4, "model min up>=4 vs l10": (P1.emin - P1.l10) >= 4,
       "back-to-back": P1.b2b == 1, "fresh25 & model up": (P1.fresh25 == 1) & ((P1.emin - P1.l10) >= 3), "line taken <=90m pre-tip": P1.mins_lead <= 90}
# walk-forward median offset fitted on EARLIER MONTHS' board legs, same treatment for every projection (first month: none)
P1["mo_"] = P1.gd.dt.strftime("%Y-%m")
for src, dst in [("B", "B_cal"), ("l10s", "L10_cal"), ("U_noavail", "N_cal"), ("U_morning", "Cm"), ("U_t90", "Ct"), ("U_atline", "Ca")]:
    P1[dst] = P1[src]
    for prop, g in P1.groupby("prop"):
        for mo in MOS:
            te = g.index[g.mo_ == mo]; tr_ = g[g.mo_ < mo]
            if len(tr_) < 500 or not len(te):
                continue
            ed = np.unique(np.quantile(tr_[src], np.linspace(0, 1, 9)))
            bb = np.clip(np.searchsorted(ed, tr_[src].values, side="right") - 1, 0, max(len(ed) - 2, 0))
            off = pd.Series(tr_.actual.values - tr_[src].values).groupby(bb).median()
            mid = pd.Series(tr_[src].values).groupby(bb).mean()
            P1.loc[te, dst] = np.clip(P1.loc[te, src] + np.interp(P1.loc[te, src], mid.values, off.reindex(mid.index).values), 0, None)
SUB_ = {"all": P1.line.notna(), "fresh25 absence": P1.fresh25 == 1, "role-up l5-l10>=4": (P1.l5 - P1.l10) >= 4, "model min up>=4 vs l10": (P1.emin - P1.l10) >= 4,
        "back-to-back": P1.b2b == 1, "fresh25 & model up": (P1.fresh25 == 1) & ((P1.emin - P1.l10) >= 3)}
CALS = [("line", "line"), ("oldbase_raw", "B"), ("oldbase", "B_cal"), ("last10", "L10_cal"), ("noavail", "N_cal"), ("morning", "Cm"), ("t90", "Ct"), ("atline", "Ca")]
sec("LEVEL-FIXED MAE: every projection given the same walk-forward median offset from earlier months' legs; gap_closed = share of (oldbase - line) removed")
rr = []
for s_ in ["all", "2025-26", "2026-27"]:
    for nm, f in SUB_.items():
        g = P1[f.fillna(False) & ((P1.season == s_) | (s_ == "all")) & (P1.gd >= "2024-11-01")]
        if len(g) < 100:
            continue
        r = dict(season=s_, set=nm, n=len(g))
        for n_, c_ in CALS:
            r[n_] = (g.actual - g[c_]).abs().mean()
        r["gap_closed"] = (r["oldbase"] - r["atline"]) / (r["oldbase"] - r["line"]) if r["oldbase"] != r["line"] else np.nan
        r["avail_part"] = (r["noavail"] - r["atline"]) / (r["oldbase"] - r["line"]) if r["oldbase"] != r["line"] else np.nan
        r["atl-noav_lo"], r["atl-noav_hi"] = boot((g.actual - g.Ca).abs() - (g.actual - g.N_cal).abs(), g.gd)
        r["atl-line_lo"], r["atl-line_hi"] = boot((g.actual - g.Ca).abs() - (g.actual - g.line).abs(), g.gd)
        rr.append(r)
table(pd.DataFrame(rr), "%.4f")
sec("LEVEL-FIXED side pick (hit = leaned side) with side-specific base: expected = share of leans Over x over rate + share Under x under rate of the same subset")
rr = []
for nm, f in SUB_.items():
    for n_, c_ in [("oldbase", "B_cal"), ("noavail", "N_cal"), ("atline", "Ca"), ("t90", "Ct")]:
        for s_ in ["2024-25", "2025-26", "2026-27"]:
            g = P1[f.fillna(False) & (P1.season == s_) & P1.ov.notna()]
            z = (g[c_] - g.line) / g.sd
            for lo in (0.1, 0.25, 0.5):
                m_ = z.abs() >= lo
                if m_.sum() < 100:
                    continue
                over = z[m_] > 0; y = g.ov[m_]
                hit = np.where(over, y, 1 - y).mean()
                exp = over.mean() * g.ov.mean() + (1 - over.mean()) * (1 - g.ov.mean())
                rr.append(dict(set=nm, model=n_, min_sd=lo, season=s_, n=int(m_.sum()), over_share=over.mean(), hit=hit, expected=exp, lift=hit - exp))
table(pd.DataFrame(rr).pivot_table(index=["set", "model", "min_sd"], columns="season", values=["n", "hit", "lift"]).reset_index().pipe(lambda w: w.set_axis(["_".join(str(y) for y in x).strip("_") for x in w.columns], axis=1)), "%.3f")
PRED = [("line", "line"), ("oldbase", "B"), ("last10", "l10s"), ("u_morning", "U_morning"), ("u_atline", "U_atline"), ("u_t90", "U_t90"), ("u_oracle", "U_oracle")]
def mae_rows(df, label, extra):
    if len(df) < 100:
        return None
    r = dict(extra); r["set"] = label; r["n"] = len(df)
    for n_, c_ in PRED:
        r[n_] = (df.actual - df[c_]).abs().mean()
    r["u_atline_noadj_mean"] = (df.actual - df.Un_atline).abs().mean(); r["u_atline_mean"] = (df.actual - df.Um_atline).abs().mean()
    lo, hi = boot((df.actual - df.U_atline).abs() - (df.actual - df.line).abs(), df.gd)
    r["atl-line_lo"], r["atl-line_hi"] = lo, hi
    for n_, c_ in [("base", "B"), ("u", "U_atline")]:
        e = (df.actual - df[c_]).abs(); l = (df.actual - df.line).abs(); ne = ~np.isclose(e, l)
        r["closer_" + n_] = (e[ne] < l[ne]).mean()
    r["bias_u"] = (df.U_atline - df.actual).mean(); r["bias_base"] = (df.B - df.actual).mean()
    return r
sec("SCORECARD MAE vs actual stat, main lines (PrizePicks preferred, else Underdog)")
out = []
for s_ in ["all", "2024-25", "2025-26", "2026-27"]:
    for nm, f in SUB.items():
        out.append(mae_rows(P1[f.fillna(False) & ((P1.season == s_) | (s_ == "all"))], nm, {"season": s_}))
table(pd.DataFrame([x for x in out if x]), "%.3f")
sec("SCORECARD MAE by prop x season")
out = [mae_rows(g, p, {"season": s_}) for (p, s_), g in P1.groupby(["prop", "season"])]
table(pd.DataFrame([x for x in out if x]), "%.3f")
sec("SCORECARD MAE by app (deduped source app)")
table(pd.DataFrame([x for x in [mae_rows(g, a, {"season": s_}) for (a, s_), g in P1.groupby(["app", "season"])] if x]), "%.3f")

def hit_frame(df, c):
    d = df[c] - df.line
    h = np.where(d > 0, df.ov, 1 - df.ov)
    return pd.Series(np.where(np.abs(d) < 1e-9, np.nan, h), index=df.index)
sec("SIDE PICK by disagreement size (hit = side the projection leans; under_base = always-Under hit on same legs)")
out = []
for c, nm in [("U_morning", "morning"), ("U_atline", "atline"), ("U_t90", "t90"), ("U_oracle", "oracle"), ("B", "oldbase")]:
    adz = (P1[c] - P1.line).abs() / P1.sd
    h = hit_frame(P1, c)
    for snm, f in SUB.items():
        if nm not in ("atline", "oldbase") and snm not in ("all", "fresh25 absence", "line taken <=90m pre-tip"):
            continue
        for lo, hi in [(0, .1), (.1, .25), (.25, .5), (.5, .75), (.75, 99), (.5, 99)]:
            for s_ in ["2024-25", "2025-26", "2026-27"]:
                m_ = f.fillna(False) & (adz >= lo) & (adz < hi) & (P1.season == s_) & h.notna()
                if m_.sum() >= 50:
                    out.append(dict(model=nm, set=snm, size=f"{lo}-{hi}", season=s_, n=int(m_.sum()), hit=h[m_].mean(), under_base=1 - P1.ov[m_].mean(), over_lean=(P1[c] > P1.line)[m_].mean()))
o = pd.DataFrame(out)
w = o.pivot_table(index=["model", "set", "size"], columns="season", values=["n", "hit", "under_base"]).reset_index()
w.columns = ["_".join(x).strip("_") for x in w.columns]
table(w, "%.3f")

# ---- top-k per day with shuffled-outcome placebo
sec("TOP-K a day by |disagreement|/sd, per prop and side; placebo = outcomes shuffled within day x prop (300 reps)")
def topk(c, c_name, reps=300):
    res = []
    d = P1[P1.ov.notna()].copy()
    d["z"] = (d[c] - d.line) / d.sd
    d["sidep"] = np.where(d.z > 0, "O", "U")
    d["win"] = np.where(d.z > 0, d.ov, 1 - d.ov)
    d = d[d.z != 0]
    # probability a shuffled outcome wins for that day/prop/side = day-prop share of that side
    pool = P1[P1.ov.notna()].groupby(["gd", "prop"]).ov.mean()
    po = pool.reindex(pd.MultiIndex.from_frame(d[["gd", "prop"]])).values
    d["p0"] = np.where(d.sidep == "O", po, 1 - po)
    d["az"] = d.z.abs()
    groups = [(("ALL", s_), g) for s_, g in d.groupby("sidep")] + [(("ALL", "both"), d)]
    groups += [((p, s_), g) for (p, s_), g in d.groupby(["prop", "sidep"])]
    for (p, s_), g in groups:
        g = g.sort_values("az", ascending=False, kind="stable")
        rank = g.groupby("gd").cumcount()
        for k in (1, 2, 3, 5, 10):
            sel = g[rank < k]
            for season, h in sel.groupby("season"):
                if len(h) < 30:
                    continue
                sim = rng.binomial(1, h.p0.values[None, :], (reps, len(h))).mean(1)
                res.append(dict(model=c_name, prop=p, side=s_, k=k, season=season, n=len(h), hit=h.win.mean(), plc=h.p0.mean(), plc95=np.quantile(sim, .95), pv=(1 + (sim >= h.win.mean()).sum()) / (reps + 1)))
    return pd.DataFrame(res)
TK = pd.concat([topk("U_atline", "atline"), topk("U_morning", "morning"), topk("U_t90", "t90"), topk("B", "oldbase")], ignore_index=True)
w = TK.pivot_table(index=["model", "prop", "side", "k"], columns="season", values=["n", "hit", "plc", "pv"]).reset_index()
w.columns = ["_".join(str(y) for y in x).strip("_") for x in w.columns]
table(w[(w["prop"] == "ALL")], "%.3f")
if "hit_2026-27" in w.columns:
    s1 = w.dropna(subset=["hit_2025-26", "hit_2026-27"])
    for mdl, g in s1[s1["prop"] != "ALL"].groupby("model"):
        both = g[(g["pv_2025-26"] < .05) & (g["pv_2026-27"] < .05)]
        emit(f"{mdl}: prop x side x k cells tested {len(g)}; beat placebo p<.05 in BOTH 2025-26 and 2026-27: {len(both)} (chance would give about {len(g)*.0025:.1f} if independent; k cells are nested)")
        table(both, "%.3f", 60)
        strong = g[(g["hit_2025-26"] >= .55) & (g["hit_2026-27"] >= .55) & (g["n_2025-26"] >= 100) & (g["n_2026-27"] >= 60)]
        emit(f"{mdl}: cells with hit>=55% in both (n>=100 / 60)"); table(strong, "%.3f", 60)

# ---- walk-forward blend with market
sec("BLEND walk-forward: logit(over) ~ a + w_mkt*logit(p_mkt) + w_u*(proj-line)/sd ; d_logloss vs market-only (negative = projection adds)")
def blend(df, label, out):
    for c, nm in [("U_morning", "morning"), ("U_atline", "atline"), ("U_t90", "t90"), ("B", "oldbase")]:
        g = df.dropna(subset=["ov", "pm_o", c]).sort_values("gd").reset_index(drop=True)
        if len(g) < 1500:
            continue
        mo = g.gd.dt.strftime("%Y-%m").values; y = g.ov.values
        X1 = np.c_[np.ones(len(g)), logit(g.pm_o)]
        X2 = np.c_[X1, np.clip((g[c] - g.line) / g.sd, -3, 3)]
        p1 = np.full(len(g), np.nan); p2 = p1.copy(); wlast = None
        for m_ in sorted(set(mo)):
            te = mo == m_; tr_ = mo < m_
            if tr_.sum() < 500:
                continue
            a = irls(X1[tr_], y[tr_]); b = irls(X2[tr_], y[tr_])
            p1[te] = 1 / (1 + np.exp(-(X1[te] @ a))); p2[te] = 1 / (1 + np.exp(-(X2[te] @ b))); wlast = b
        ok = ~np.isnan(p1)
        if ok.sum() < 300:
            continue
        ll = lambda p: -(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))
        dl = ll(p2) - ll(p1)
        r = dict(set=label, model=nm, n_oos=int(ok.sum()), w_mkt=wlast[1], w_u=wlast[2], ll_mkt=ll(p1)[ok].mean(), d_ll=dl[ok].mean())
        r["lo"], r["hi"] = boot(dl[ok], g.gd[ok])
        for s_ in ["2025-26", "2026-27"]:
            m_ = ok & (g.season == s_).values
            if m_.sum() > 200:
                r["d_" + s_] = dl[m_].mean()
        out.append(r)
out = []
for nm, f in SUB.items():
    blend(P1[f.fillna(False)], nm, out)
for p, g in P1.groupby("prop"):
    blend(g, "prop " + p, out)
table(pd.DataFrame(out), "%.5f")

# ---------------------------------------------------------------- timestamp verification
sec("TIMESTAMP CHECK")
gt = inj[["gd", "tm", "gt"]].dropna().drop_duplicates(["gd", "tm"])
tg = gl[["gd", "team", "gid"]].drop_duplicates()
j = gt.merge(tg, left_on=["gd", "tm"], right_on=["gd", "team"])
j["tip"] = j.gid.map(sg.tip.to_dict())
j = j.dropna(subset=["tip"])
et = pd.to_datetime(j.tip, utc=True).dt.tz_convert("America/New_York")
rep = j["gt"].astype(str).str.extract(r"(\d\d):(\d\d)").astype(float)
diff = ((et.dt.hour % 12) * 60 + et.dt.minute).values - ((rep[0] % 12) * 60 + rep[1]).values
emit(f"tip_utc (ET) vs report game_time: within 15 min on {np.mean(np.abs(diff) <= 15):.3f} of {len(diff):,} team-games")
for c in ("morning", "t90", "atline"):
    tr_ = pd.DataFrame(team_rows, columns=["gd", "gid", "team", "cut", "vac", "u", "a", "r", "nab", "nq", "fr", "list", "snap"])
    emit(f"{c}: team-games {int((tr_.cut == c).sum())}, with a report used {int(((tr_.cut == c) & tr_.snap.notna()).sum())}")
chk = R[EV & (R.cut == "t90")]
allst = []
for c in ("morning", "t90", "atline"):
    g = R[EV & (R.cut == c) & (R.season != "2023-24") & R.incand]
    for s_ in ["", "Questionable", "Probable", "Available"]:
        h = g[g.st == s_]
        allst.append(dict(cut=c, status=s_ or "not listed", n=len(h), played=h.played.mean()))
for c in ("morning", "t90", "atline"):
    listed_out = [(t[0], t[1], t[2]) for t in team_rows if t[3] == c]
table(pd.DataFrame(allst), "%.4f")
played_set = set(zip(gl.gd.dt.date, gl.pid))
for c in ("morning", "t90", "atline"):
    n = k = 0
    for t in team_rows:
        if t[3] != c or not t[11]:
            continue
        stt = status_at(pd.Timestamp(t[0]), t[2], (pd.Timestamp(t[12]) if t[12] is not None else None))[0] if t[12] is not None else {}
        for it in t[11].split(","):
            p = it.split(":")[0]
            if stt.get(p) == "Out":
                n += 1; k += (t[0], p) in played_set
    emit(f"{c}: players listed OUT at cut-off (rotation) n={n:,}, of which played {k} ({k/max(n,1):.4f})")
nm_of = dict(zip(ref.pid, ref.full_name))
pk = np.random.default_rng(3)
known = [s for s in scratch if s[3] == "Out"]; late = [s for s in scratch if s[3] not in ("Out", "Doubtful") and s[7] is not None]
emit(f"DNP rotation players: listed Out at t90 {len(known):,}; NOT Out at t90 but Out in a later report (late scratch, never used) {len(late):,}")
for lbl, pool in (("KNOWN", known), ("LATE", late)):
    for i in pk.choice(len(pool), size=min(10, len(pool)), replace=False) if pool else []:
        s = pool[i]
        emit(f"{lbl} {s[0]} {s[1]} {nm_of.get(s[2], s[2])} status@t90={s[3]} report_published={str(s[4])[:16]} cutoff={str(s[5])[:16]} tip={str(s[6])[:16]} played=no"
             + (f" later_report={str(s[7][0])[:16]}:{s[7][1]}" if s[7] else ""))

# ---------------------------------------------------------------- persist
if STAGE != "sample":
    with conn.cursor() as cur:
        cur.execute("create table if not exists nba_research.x2_avail_minutes (game_date date, game_id text, player_id bigint, cut smallint, e_min real, p_play real, fresh25 smallint, x_pts real, x_reb real, x_ast real, x_fg3m real, x_fga real, x_fta real, x_tov real)")
        cur.execute("truncate nba_research.x2_avail_minutes")
        with cur.copy("copy nba_research.x2_avail_minutes from stdin") as cp:
            for ci, c in enumerate(["morning", "t90", "atline"]):
                k = MULT[c]
                for r in zip(k.gd.dt.date, k.gid, k.pid, k.emin, k.pp, k.fresh25, k.x_pts, k.x_reb, k.x_ast, k.x_fg3m, k.x_fga, k.x_fta, k.x_tov):
                    f = lambda v: None if v != v else round(float(v), 3)
                    cp.write_row((r[0], r[1], int(r[2]), ci, f(r[3]), f(r[4]), int(r[5])) + tuple(f(v) for v in r[6:]))
        cur.execute("create table if not exists nba_research.x2_avail_team (game_date date, game_id text, team text, cut text, vac_min real, vac_usg real, vac_ast real, vac_reb real, n_absent smallint, n_quest smallint, fresh25 smallint, absent text, report_ts timestamptz)")
        cur.execute("truncate nba_research.x2_avail_team")
        with cur.copy("copy nba_research.x2_avail_team from stdin") as cp:
            for t in team_rows:
                cp.write_row(t[:10] + (int(t[10]), t[11], t[12]))
with conn.cursor() as cur:
    cur.execute("create table if not exists nba_research.x2_avail_out (run text, section text, ord int, line text)")
    cur.execute("delete from nba_research.x2_avail_out where run=%s", (STAGE,))
    with cur.copy("copy nba_research.x2_avail_out (run,section,ord,line) from stdin") as cp:
        for s_, o_, l_ in OUT:
            cp.write_row((STAGE, s_, o_, l_))
print("done", len(OUT), f"t={time.time()-T0:.0f}s")
