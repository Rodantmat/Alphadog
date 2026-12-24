#!/usr/bin/env python3
"""X2 SIGFIX (research only): repairs of derived signal columns and the re-tests that depend on them.
Env MODE = backfill | dev | test.   Writes: new columns on nba_research.x2_signals_player (nothing dropped or renamed),
nba_research.x2_sigfix_out, nba_research.x2_sigfix_evidence.

FROZEN TEST LIST (committed before the single MODE=test run, which is the only read of 2026-27 PP/UD/Betr outcomes and of
Sleeper/Fliff December outcomes). Nothing below is chosen after seeing test data.
Periods: dev = 2024-25 (weight .5) + 2025-26 to 01-31; val = 02-01..06-30; test = 2026-27 10-20..12-22.
Sleeper/Fliff: dev 10-20..11-09, val 11-10..11-30, test 12-01..12-22.  95% intervals are clustered by day.
A1 minutes volatility beyond price: (hit - price) of legs in the top volatility third minus the bottom third, per app x side
   x prop group x measure (season sd, last-10 sd, sd/mean). Third cuts from dev. Hypothesis: positive for LESS (U),
   negative for MORE (O). Pass = BH q .10 across all A1 dev tests in the hypothesised direction AND val same sign, z >= 1.
A2 beyond price with minutes level held fixed: logistic model, offset logit(price), terms level + volatility, fitted on dev;
   per app x side x measure (all props).
A3 beyond the baseline ranking: top N (3/5/10/20) by pb or hp, with and without the gate (top or bottom volatility third);
   uplift in ROI at break-even. Hypothesis: U gains with volatile, O gains with stable. Same pass rule as A1.
B  rest gates corrected (days_rest 0 / 1 / 2+) and old (>=3 / ==2), layer2 cells app x side x group x key x N, help and hurt,
   against 20 shuffles. All cells passing dev z>=2.5 + val same direction z>=1 are then scored on test.
C1 layer2 injury gates, stored columns against time-zone-fixed columns, same cell grid, same rule, same test scoring.
C2 residual walk-forward (research_x2_resid): group h (teammates/usage) stored against fixed, plus a new group of true
   minutes volatility, all against the recalibrated price (priced) or prop base rates (unpriced PP/UD).
D  matchup cells for rows whose team was corrected: count graded legs; if any, list gate changes.
"""
import os, sys, io, re, json, math, time, signal, datetime as dt
from collections import defaultdict
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
T0 = time.time()
MODE = os.environ.get("MODE", "")
EVID = "nba_research.x2_sigfix_evidence"
OUTT = "nba_research.x2_sigfix_out"
TBL = "nba_research.x2_signals_player"
MARK = "# ---------------------------------------------------------------- build rows"


def log(*a):
    print(f"[sigfix {time.time()-T0:6.0f}s]", *a, flush=True)


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if v is None:
        return None
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return None if not math.isfinite(v) else round(float(v), 5)
    return str(v)


def ensure_tables(conn):
    with conn.cursor() as cur:
        cur.execute(f"CREATE TABLE IF NOT EXISTS {OUTT} (mode text, section text, ord int, data jsonb, run_ts timestamptz DEFAULT now())")
        cur.execute(f"CREATE TABLE IF NOT EXISTS {EVID} (fix text, season text, game_date date, player_id text, before jsonb, after jsonb)")


def save(conn, mode, section, rows):
    with conn.cursor() as cur:
        cur.execute(f"DELETE FROM {OUTT} WHERE mode=%s AND section=%s", (mode, section))
        with cur.copy(f"COPY {OUTT} (mode, section, ord, data) FROM STDIN") as cp:
            for i, r in enumerate(rows):
                cp.write_row((mode, section, i, json.dumps(clean(r))))
    log("saved", section, len(rows))


# ====================================================================== backfill
def load_prefix():
    """the signals build's own loading code and helpers (everything above the row builder): reads only."""
    src = open(os.path.join(HERE, "research_x2_signals.py")).read()
    if MARK not in src:
        raise RuntimeError("marker not found in research_x2_signals.py")
    keep = os.environ.get("STAGE")
    os.environ["STAGE"] = "all"
    ns = {"__name__": "x2_signals_prefix", "__file__": os.path.join(HERE, "research_x2_signals.py")}
    exec(compile(src.split(MARK)[0], "x2_signals_prefix", "exec"), ns)
    if keep is None:
        os.environ.pop("STAGE", None)
    else:
        os.environ["STAGE"] = keep
    return ns


FNAME = re.compile(r"(\d{4}-\d{2}-\d{2})_(\d{1,2})(?:_(\d{2}))?(AM|PM)\.pdf", re.I)


def true_ts(urls, stored):
    """publish time from the report file name (New York wall time) -> UTC. Fallback: stored value read as ET wall at -05:00."""
    cache, out, bad = {}, [], 0
    for u, s in zip(urls, stored):
        m = FNAME.search(str(u))
        if m:
            key = m.group(0)
            if key not in cache:
                h = int(m.group(2)) % 12 + (12 if m.group(4).upper() == "PM" else 0)
                mi = int(m.group(3)) if m.group(3) else max(30, (s - pd.Timedelta(hours=5)).minute)  # hourly names carry no minute: :30, or the later stored wall minute
                wall = pd.Timestamp(f"{m.group(1)} {h:02d}:{mi:02d}:00")
                cache[key] = wall.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward").tz_convert("UTC")
            out.append(cache[key])
        else:
            bad += 1
            wall = (s - pd.Timedelta(hours=5)).tz_localize(None)
            out.append(wall.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward").tz_convert("UTC"))
    return out, bad


def load_injuries(ns):
    q, T_NAME, ds = ns["q"], ns["T_NAME"], ns["ds"]
    INJ = {"old": {}, "tz": {}}
    nbad = ntot = nshift = 0
    for m in ns["MONTHS"]:
        ms = [d for d in ns["DATES"] if d.startswith(m)]
        I = q("""SELECT game_date, snapshot_ts, source_url, team, player_name, status, reason_class FROM nba_daily.injury_report_snapshots
                 WHERE game_date = ANY(%s::date[])""", (ms,))
        if not len(I):
            continue
        I["d"] = I.game_date.map(ds); I["tid"] = I.team.map(T_NAME)
        I["old"] = pd.to_datetime(I.snapshot_ts, utc=True)
        tz, bad = true_ts(I.source_url.tolist(), I["old"].tolist())
        I["tz"] = pd.to_datetime(pd.Series(tz, index=I.index), utc=True)
        nbad += bad; ntot += len(I); nshift += int((I["tz"] != I["old"]).sum())
        for var in ("old", "tz"):
            for d, g in I.groupby("d"):
                for cut in ("p", "w"):
                    lim = ns["FIRST_TIP"][d] - pd.Timedelta(seconds=1)
                    if cut == "w":
                        if ns["WIN_TS"][d] is None:
                            continue
                        lim = min(lim, ns["WIN_TS"][d])
                    h = g[(g[var] <= lim) & g.tid.notna()]
                    out = {}
                    for tid, t in h.groupby("tid"):
                        last = t[t[var] == t[var].max()]
                        sub = not (last.status == "NOT_YET_SUBMITTED").any()
                        out[tid] = (t[var].max(), sub, [(r.player_name, r.status, r.reason_class) for r in last.itertuples()
                                                       if r.player_name and r.status != "NOT_YET_SUBMITTED"])
                    INJ[var][(d, cut)] = out
    stat = dict(rows=ntot, rows_time_changed=nshift, rows_file_name_unparsed=nbad)
    log("injury times", stat)
    return INJ, stat


BASE_INJ = ["inj_status", "inj_reason", "team_report_in", "tm_vac_min", "tm_vac_pts", "tm_vac_reb", "tm_vac_ast", "tm_vac_usg",
            "tm_vac_min_new", "tm_out_n", "tm_q_n", "tm_out_rot_n", "opp_out_n", "opp_vac_min", "opp_out_good_def_n", "opp_out_def_quality"]
INJCOLS = [k + s for s in ("", "_w") for k in BASE_INJ]
TYPES = {"inj_status": "text", "inj_reason": "text", "team_report_in": "boolean", "tm_out_n": "smallint", "tm_q_n": "smallint",
         "tm_out_rot_n": "smallint", "opp_out_n": "smallint", "opp_out_good_def_n": "smallint"}
NEWCOLS = [("min_season_mean", "real"), ("min_season_sd", "real"), ("min_l10_sd", "real")]
NEWCOLS += [(k + s + "_tzfix", TYPES.get(k, "real")) for s in ("", "_w") for k in BASE_INJ]
NEWCOLS += [("team_fix", "text"), ("opp_fix", "text"), ("game_id_fix", "text"), ("is_home_fix", "boolean"), ("team_changed", "boolean")]


def date_injury(ns, d, uni0, playing, INJ):
    """the signals build's injury block for one date and one timestamp variant. Returns ({pid: {col: value}}, listed)."""
    P, resolve, prior, mean, TH, dnum = ns["P"], ns["resolve"], ns["prior"], ns["mean"], ns["TH"], ns["dnum"]
    n = dnum(d)
    uni = dict(uni0)
    listed = {}
    for cut in ("p", "w"):
        listed[cut] = {}
        for tid, (ts, sub, rows) in INJ.get((d, cut), {}).items():
            if tid not in playing:
                continue
            roster = {p for p, t in uni.items() if t == tid}
            for name, status, rc in rows:
                p = resolve(name, roster)
                if p is None:
                    continue
                listed[cut][p] = (tid, status, rc)
                uni.setdefault(p, tid)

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
        i = int(np.searchsorted(a["d"].astype(str), d, side="left"))
        return a["gid"][i - 1] if i else None

    dr_asof, DRm = ns["defr"](d)
    VAC, PG = {}, {t: prev_gid(t) for t in playing}
    for cut in ("p", "w"):
        for tid in playing:
            v = dict(out_n=0, q_n=0, out_rot_n=0, vac_min=0.0, vac_min_new=0.0, vac_usg=0.0, vac_pts=0.0, vac_reb=0.0, vac_ast=0.0,
                     out_def_min=0.0, out_def_w=0.0, out_good_def_n=0, players={})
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
                v["players"][p] = h
                if h["min"] >= 15:
                    v["out_rot_n"] += 1
                v["vac_min"] += h["min"]; v["vac_pts"] += h["pts"]; v["vac_reb"] += h["reb"]; v["vac_ast"] += h["ast"]
                v["vac_usg"] += 0 if np.isnan(h["usg"]) else h["usg"] * h["min"] / 48
                if h["last_gid"] == PG[tid]:
                    v["vac_min_new"] += h["min"]
                if p in DRm:
                    v["out_def_min"] += h["min"]; v["out_def_w"] += -DRm[p] * h["min"]
                    if h["min"] >= 20 and DRm[p] < 0:
                        v["out_good_def_n"] += 1
            VAC[(tid, cut)] = v

    def row(p, tid):
        g = playing[tid]
        opp = g["a"] if tid == g["h"] else g["h"]
        r = {}
        for cut, suf in (("p", ""), ("w", "_w")):
            rep = INJ.get((d, cut), {}).get(tid)
            st_ = listed[cut].get(p)
            r[f"team_report_in{suf}"] = None if rep is None else rep[1]
            r[f"inj_status{suf}"] = st_[1] if st_ else ("NotListed" if rep and rep[1] else None)
            r[f"inj_reason{suf}"] = st_[2] if st_ else None
            if rep and rep[1]:
                v = VAC[(tid, cut)]
                sub_ = v["players"].get(p)
                for k, key in (("vac_min", "min"), ("vac_pts", "pts"), ("vac_reb", "reb"), ("vac_ast", "ast")):
                    r[f"tm_{k}{suf}"] = v[k] - (sub_[key] if sub_ else 0)
                r[f"tm_out_n{suf}"] = v["out_n"] - (1 if st_ and st_[1] in ("Out", "Doubtful") else 0)
                r[f"tm_q_n{suf}"] = v["q_n"] - (1 if st_ and st_[1] == "Questionable" else 0)
                r[f"tm_out_rot_n{suf}"] = v["out_rot_n"] - (1 if sub_ and sub_["min"] >= 15 else 0)
                r[f"tm_vac_min_new{suf}"] = v["vac_min_new"] - (sub_["min"] if sub_ and sub_["last_gid"] == PG[tid] else 0)
                r[f"tm_vac_usg{suf}"] = v["vac_usg"] - (sub_["usg"] * sub_["min"] / 48 if sub_ and not np.isnan(sub_["usg"]) else 0)
            o = VAC[(opp, cut)]
            orep = INJ.get((d, cut), {}).get(opp)
            if orep and orep[1]:
                r[f"opp_out_n{suf}"] = o["out_n"]; r[f"opp_vac_min{suf}"] = o["vac_min"]
                r[f"opp_out_good_def_n{suf}"] = o["out_good_def_n"] if dr_asof else None
                r[f"opp_out_def_quality{suf}"] = o["out_def_w"] / o["out_def_min"] if o["out_def_min"] else np.nan
        return r

    return row, listed


def same(a, b):
    an = a is None or (isinstance(a, float) and math.isnan(a))
    bn = b is None or (isinstance(b, float) and math.isnan(b))
    if an or bn:
        return an and bn
    if isinstance(a, str) or isinstance(b, str):
        return str(a) == str(b)
    return abs(float(a) - float(b)) <= 1e-3 * max(1.0, abs(float(a)))


def backfill(conn=None):
    import psycopg
    own = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    own.execute("SET statement_timeout='600s'")
    ensure_tables(own)
    ns = load_prefix()
    q, ds = ns["q"], ns["ds"]
    have = q("SELECT column_name FROM information_schema.columns WHERE table_schema='nba_research' AND table_name='x2_signals_player'").column_name.tolist()
    want = ["min_std", "n_season_games", "days_rest"] + [c for c in INJCOLS if c in have]
    S = q(f"SELECT game_date, player_id, season, game_id, team_id, opp_team_id, is_home, {','.join(want)} FROM {TBL}")
    S["d"] = S.game_date.map(ds)
    log("stored rows", len(S), "stored injury columns", len([c for c in INJCOLS if c in have]), "of", len(INJCOLS))
    INJ, injstat = load_injuries(ns)
    out, changed, fidelity = [], defaultdict(lambda: defaultdict(int)), defaultdict(lambda: [0, 0])
    ev = defaultdict(list)
    trans = defaultdict(int)
    anych = defaultdict(int); anych_w = defaultdict(int); newlisted = defaultdict(int)
    mm_chk = defaultdict(lambda: [0, 0])
    nrows = defaultdict(int)
    teamnames = defaultdict(int)
    for d, G_ in S.groupby("d", sort=True):
        playing = {}
        for g in ns["BYDATE"].get(d, []):
            playing[g["h"]] = g; playing[g["a"]] = g
        recs = G_.to_dict("records")
        uni = {r["player_id"]: r["team_id"] for r in recs}
        have_date = d in ns["FIRST_TIP"]
        if have_date:
            row_o, L_o = date_injury(ns, d, uni, playing, INJ["old"])
            row_t, L_t = date_injury(ns, d, uni, playing, INJ["tz"])
            for cut in ("p", "w"):
                newlisted[cut] += len(set(L_t[cut]) - set(uni))
        for r in recs:
            p, season = r["player_id"], r["season"]
            nrows[season] += 1
            u = dict(game_date=d, player_id=p)
            a, i = ns["prior"](p, d)
            if i:
                si = np.where(a["season"][:i] == season)[0]
                mn = a["v"]["min"]
                sm = ns["mean"](mn[si]) if len(si) else np.nan
                u["min_season_mean"] = sm
                u["min_season_sd"] = float(np.std(mn[si], ddof=1)) if len(si) > 1 else np.nan
                w = mn[max(0, i - 10):i]
                u["min_l10_sd"] = float(np.std(w, ddof=1)) if len(w) > 1 else np.nan
                if pd.notna(r["min_std"]) and math.isfinite(sm):
                    mm_chk[season][0] += 1; mm_chk[season][1] += int(abs(float(r["min_std"]) - sm) < 1e-3)
                if len(si) > 1:
                    ev["min_sd"].append((season, d, p, {"min_std": r["min_std"]}, {"min_season_mean": sm, "min_season_sd": u["min_season_sd"], "min_l10_sd": u["min_l10_sd"], "games": len(si)}))
            tid = r["team_id"]
            u.update(team_fix=tid, opp_fix=r["opp_team_id"], game_id_fix=r["game_id"], is_home_fix=None if pd.isna(r["is_home"]) else bool(r["is_home"]), team_changed=False)
            if have_date and tid in playing:
                o, t = row_o(p, tid), row_t(p, tid)
                for c in INJCOLS:
                    u[c + "_tzfix"] = t.get(c)
                diff = [c for c in INJCOLS if not same(o.get(c), t.get(c))]
                for c in diff:
                    changed[season][c] += 1
                if diff:
                    anych[season] += 1
                    ev["tz"].append((season, d, p, {c: o.get(c) for c in diff}, {c: t.get(c) for c in diff}))
                if any(c.endswith("_w") for c in diff):
                    anych_w[season] += 1
                if "inj_status_w" in diff:
                    trans[(season, str(o.get("inj_status_w")), str(t.get("inj_status_w")))] += 1
                for c in ("inj_status_w", "tm_vac_min_w", "tm_vac_usg_w", "opp_vac_min_w"):
                    if c in r:
                        fidelity[(season, c)][0] += 1
                        stored = r[c] if not (isinstance(r[c], float) and math.isnan(r[c])) else None
                        fidelity[(season, c)][1] += int(same(o.get(c), stored))
                rep = L_t["p"].get(p) or L_t["w"].get(p)
                if rep and rep[0] != tid and rep[0] in playing:
                    g = playing[rep[0]]
                    new_opp = g["a"] if rep[0] == g["h"] else g["h"]
                    u.update(team_fix=rep[0], opp_fix=new_opp, game_id_fix=g["game_id"], is_home_fix=rep[0] == g["h"], team_changed=True)
                    T = ns["T_ABBR"]
                    teamnames[(season, p)] += 1
                    old_f, new_f = ns["team_form"](r["opp_team_id"], d), ns["team_form"](new_opp, d)
                    keys = ["def_rtg_std", "def_rtg_l10", "pace_std", "pace_l10", "allow_pts_std", "allow_reb_std", "allow_ast_std"]
                    ev["team"].append((season, d, p, {"team": T.get(tid), "opp": T.get(r["opp_team_id"]), **{k: old_f.get(k) for k in keys}},
                                       {"team": T.get(rep[0]), "opp": T.get(new_opp), "status": rep[1], **{k: new_f.get(k) for k in keys}}))
            if pd.notna(r["days_rest"]) and r["days_rest"] <= 3:
                k = int(r["days_rest"])
                ev["rest"].append((season, d, p, {"days_rest": k, "rest_1d": k == 2, "rest>=2d": k >= 3}, {"rest_b2b": k == 0, "rest_1d": k == 1, "rest>=2d": k >= 2}))
            out.append(u)
    log("computed", len(out))

    # ---- write columns
    adds = ", ".join(f'ADD COLUMN IF NOT EXISTS "{c}" {t}' for c, t in NEWCOLS)
    for attempt in range(8):
        try:
            own.execute("SET lock_timeout='45s'")
            own.execute(f"ALTER TABLE {TBL} {adds}")
            break
        except psycopg.errors.LockNotAvailable:
            log("table busy, retry", attempt); time.sleep(20)
    else:
        raise RuntimeError("could not lock signals table to add columns")
    with own.transaction(), own.cursor() as cur:
        cur.execute("CREATE TEMP TABLE sigfix_stage (game_date date, player_id text, "
                    + ", ".join(f'"{c}" {t}' for c, t in NEWCOLS) + ") ON COMMIT DROP")
        with cur.copy("COPY sigfix_stage (game_date, player_id, " + ", ".join(f'"{c}"' for c, _ in NEWCOLS) + ") FROM STDIN") as cp:
            for u in out:
                vals = [u["game_date"], u["player_id"]]
                for c, t in NEWCOLS:
                    v = u.get(c)
                    if v is None or (isinstance(v, float) and not math.isfinite(v)):
                        vals.append(None)
                    elif t == "smallint":
                        vals.append(int(round(float(v))))
                    elif t == "real":
                        vals.append(float(f"{float(v):.6g}"))
                    elif t == "boolean":
                        vals.append(bool(v))
                    else:
                        vals.append(str(v))
                cp.write_row(vals)
        cur.execute(f"UPDATE {TBL} s SET " + ", ".join(f'"{c}" = x."{c}"' for c, _ in NEWCOLS)
                    + " FROM sigfix_stage x WHERE s.game_date = x.game_date AND s.player_id = x.player_id")
        log("updated rows", cur.rowcount)
    own.execute(f"ANALYZE {TBL}")

    # ---- evidence
    rng = np.random.default_rng(3)
    counts = {}
    with own.cursor() as cur:
        cur.execute(f"DELETE FROM {EVID}")
        with cur.copy(f"COPY {EVID} (fix, season, game_date, player_id, before, after) FROM STDIN") as cp:
            for fix, rows in ev.items():
                by = defaultdict(list)
                for x in rows:
                    by[x[0]].append(x)
                for season, xs in sorted(by.items()):
                    counts[f"{fix} {season}"] = len(xs)
                    cap = len(xs) if fix == "team" else 120
                    for j in sorted(rng.permutation(len(xs))[:cap]):
                        s_, d, p, b, a = xs[j]
                        cp.write_row((fix, s_, d, p, json.dumps(clean(b)), json.dumps(clean(a))))
    size = q(f"SELECT pg_total_relation_size('{TBL}')/1048576.0 m").m[0]
    summ = [dict(k="injury_snapshots", **injstat), dict(k="rows_by_season", **nrows), dict(k="affected_rows", **counts),
            dict(k="signals_table_mb", mb=float(size)), dict(k="listed_only_under_fix_without_a_row", **newlisted),
            dict(k="player_days_any_injury_column_changed", **anych), dict(k="player_days_any_window_column_changed", **anych_w),
            dict(k="distinct_player_seasons_team_changed", n=len(teamnames))]
    summ += [dict(k="min_std_equals_season_mean", season=s, checked=v[0], equal=v[1]) for s, v in mm_chk.items()]
    summ += [dict(k="recompute_matches_stored", season=s, col=c, checked=v[0], match=v[1]) for (s, c), v in sorted(fidelity.items())]
    summ += [dict(k="changed_by_column", season=s, **v) for s, v in changed.items()]
    summ += [dict(k="inj_status_w_transition", season=s, old=a, new=b, n=v) for (s, a, b), v in sorted(trans.items(), key=lambda x: -x[1])]
    save(own, "backfill", "summary", summ)
    for r in summ:
        log(json.dumps(clean(r)))
    own.close()


# ====================================================================== statistics
def cl_diff(x1, d1, x2, d2, nd):
    """mean(x1) - mean(x2) with day-clustered standard error (the two groups may share days)."""
    n1, n2 = len(x1), len(x2)
    if n1 < 30 or n2 < 30:
        return None
    m1, m2 = x1.mean(), x2.mean()
    S1 = np.bincount(d1, x1, nd); C1 = np.bincount(d1, minlength=nd)
    S2 = np.bincount(d2, x2, nd); C2 = np.bincount(d2, minlength=nd)
    u = (S1 - C1 * m1) / n1 - (S2 - C2 * m2) / n2
    k = int(((C1 + C2) > 0).sum())
    if k < 8:
        return None
    se = math.sqrt(float((u * u).sum()) * k / (k - 1))
    if se <= 1e-12:
        return None
    e = float(m1 - m2)
    return dict(est=e, lo=e - 1.96 * se, hi=e + 1.96 * se, z=e / se, n1=n1, n2=n2, days=k)


def cl_mean(x, d, nd):
    n = len(x)
    if n < 30:
        return None
    m = x.mean(); S = np.bincount(d, x, nd); C = np.bincount(d, minlength=nd)
    u = (S - C * m)[C > 0]
    k = len(u)
    if k < 8:
        return None
    se = math.sqrt(float((u * u).sum()) * k / (k - 1)) / n
    return dict(est=float(m), lo=float(m - 1.96 * se), hi=float(m + 1.96 * se), z=float(m / se) if se > 0 else 0.0, n=n, days=k)


def fit_logit(Z, y, off, lam=1e-6, iters=25):
    b = np.zeros(Z.shape[1])
    for _ in range(iters):
        mu = 1 / (1 + np.exp(-(off + Z @ b)))
        H = (Z * (mu * (1 - mu))[:, None]).T @ Z + lam * np.eye(Z.shape[1])
        step = np.linalg.solve(H, Z.T @ (y - mu) - lam * b)
        b += step
        if np.abs(step).max() < 1e-7:
            break
    return b, H


# ====================================================================== tests on layer2's board
def load_board(mode):
    import research_x2_layer2 as L2
    FN = L2.FN
    extra = ["min_season_mean", "min_season_sd", "min_l10_sd", "n_season_games", "team_changed", "team_fix", "opp_fix"]
    extra += [c + "_w_tzfix" for c in BASE_INJ]
    L2.SP += [c for c in extra if c not in L2.SP]
    c = FN.conn()
    B = FN.load_base(c, "game_date BETWEEN '2024-10-01' AND '2026-12-31'"); log("base", len(B["t"]))
    with c.cursor() as cur:
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params'")
        rows = [r[0] for r in cur.fetchall()]
    PAR = {r["month"]: r for r in rows}; PAR["phid"] = rows[-1]["phid"]
    ms = L2.months("2024-10", "2026-06") + L2.months("2026-10", "2026-11" if mode == "dev" else "2026-12")
    stage = "search" if mode == "dev" else "test"
    parts = []
    for m, nxt in ms:
        x = L2.load_month(c, B, PAR, m, nxt, stage)
        if x is not None:
            parts.append(x); log(m, len(x))
    D = pd.concat(parts, ignore_index=True); del parts, B
    D = D[D.won.notna() & (D.d.astype(str) <= "2026-12-22")]
    D = D.sort_values(["d", "app", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
    return L2, c, D


class Board:
    def __init__(s, L2, D, mode):
        s.L2, s.D, s.mode = L2, D, mode
        s.days = np.array(sorted(D.d.astype(str).unique()))
        s.ds = D.d.astype(str).values
        s.day = np.searchsorted(s.days, s.ds); s.nd = len(s.days)
        s.pday = pd.factorize(pd.MultiIndex.from_arrays([D.d, D.pid.fillna(-1), D.app]))[0]
        s.be = D.be.values.astype(float); s.y = D.won.values.astype(float)
        s.roi = s.y / s.be - 1
        s.app = D.app.values.astype(str); s.side = D.side.values.astype(str)
        s.fam = D["prop"].map({p: L2.famof(p) for p in D["prop"].unique()}).values.astype(str)
        new = np.isin(s.app, L2.NEWAPP); d = s.ds
        s.per = {"dev": np.where(new, (d >= "2026-10-01") & (d < "2026-11-10"), d < "2026-02-01"),
                 "val": np.where(new, (d >= "2026-11-10") & (d <= "2026-11-30"), (d >= "2026-02-01") & (d < "2026-07-01")),
                 "test": np.where(new, d >= "2026-12-01", d >= "2026-10-01")}
        s.per = {k: np.asarray(v, bool) for k, v in s.per.items()}
        if mode == "dev":
            s.per.pop("test")
        hp = D.hp.values.astype(float)
        s.keys = {"pb": D.pb.values.astype(float), "hp": hp, "sc": hp / s.be - 1}
        daysw = s.days.astype(str)
        s.wdev = np.where(daysw < "2025-07-01", .5, 1.0)


def mask_rows(B, app, side, fam):
    m = B.app == app
    if side != "B":
        m = m & (B.side == side)
    if fam != "ALL":
        m = m & (B.fam == fam)
    return m


# ---------------------------------------------------------------- A
def test_a(B):
    D = B.D
    num = lambda c: pd.to_numeric(D[c], errors="coerce").values.astype(float)
    games = num("n_season_games")
    sd = np.where(games >= 5, num("min_season_sd"), np.nan)
    meas = {"season_sd": sd, "l10_sd": num("min_l10_sd"), "season_cv": sd / np.maximum(num("min_season_mean"), 5)}
    level = num("min_season_mean"); pm = num("p_mkt")
    cuts = {k: (float(np.nanquantile(v[B.per["dev"]], 1 / 3)), float(np.nanquantile(v[B.per["dev"]], 2 / 3))) for k, v in meas.items()}
    log("A cuts", cuts)
    priced = np.isfinite(pm) & (pm > 0.01) & (pm < 0.99)
    resid = B.y - np.where(priced, pm, 0)
    a1, a2 = [], []
    fams = ["ALL", "points", "rebounds", "assists", "threes", "combo", "defense", "fantasy"]
    for app in B.L2.APPS:
        for sd_ in ("U", "O"):
            for fam in fams:
                base = mask_rows(B, app, sd_, fam)
                if base.sum() < 200:
                    continue
                for mname, v in meas.items():
                    lo, hi = cuts[mname]
                    for pn, pmask in B.per.items():
                        m = base & pmask & np.isfinite(v)
                        h = np.flatnonzero(m & (v >= hi)); l = np.flatnonzero(m & (v <= lo))
                        hp_ = h[priced[h]]; lp_ = l[priced[l]]
                        r = dict(app=app, side=sd_, fam=fam, meas=mname, period=pn)
                        x = cl_diff(resid[hp_], B.day[hp_], resid[lp_], B.day[lp_], B.nd)
                        if x:
                            r.update(res_diff=x["est"], res_lo=x["lo"], res_hi=x["hi"], res_z=x["z"], n_hi=x["n1"], n_lo=x["n2"])
                        for nm, idx in (("hi", h), ("lo", l)):
                            y = cl_mean(B.roi[idx], B.day[idx], B.nd)
                            if y:
                                r.update({f"roi_{nm}": y["est"], f"roi_{nm}_lo": y["lo"], f"roi_{nm}_hi": y["hi"], f"allroi_n_{nm}": y["n"],
                                          f"hit_{nm}": float(B.y[idx].mean()), f"be_{nm}": float(B.be[idx].mean())})
                        a1.append(r)
        # A2 logistic with level held fixed
        for sd_ in ("U", "O"):
            base = mask_rows(B, app, sd_, "ALL") & priced & np.isfinite(level)
            for mname, v in meas.items():
                dev = np.flatnonzero(base & np.isfinite(v) & B.per["dev"])
                if len(dev) < 1000:
                    continue
                mu, s_ = v[dev].mean(), v[dev].std(); lm, ls = level[dev].mean(), level[dev].std()
                if s_ <= 0 or ls <= 0:
                    continue
                off = np.log(np.clip(pm, .01, .99) / (1 - np.clip(pm, .01, .99)))
                Zf = lambda ix: np.column_stack([np.ones(len(ix)), (level[ix] - lm) / ls, (v[ix] - mu) / s_])
                b, H = fit_logit(Zf(dev), B.y[dev], off[dev])
                b0, _ = fit_logit(Zf(dev)[:, :2], B.y[dev], off[dev])
                p_ = 1 / (1 + np.exp(-(off[dev] + Zf(dev) @ b)))
                G = np.zeros((B.nd, 3)); np.add.at(G, B.day[dev], Zf(dev) * (B.y[dev] - p_)[:, None])
                Hi = np.linalg.inv(H); V = Hi @ (G.T @ G) @ Hi
                r = dict(app=app, side=sd_, meas=mname, n_dev=len(dev), coef_vol=float(b[2]), coef_se=float(math.sqrt(max(V[2, 2], 0))),
                         coef_z=float(b[2] / math.sqrt(V[2, 2])) if V[2, 2] > 0 else 0.0, coef_level=float(b[1]))
                for pn, pmask in B.per.items():
                    ix = np.flatnonzero(base & np.isfinite(v) & pmask)
                    if len(ix) < 300:
                        continue
                    ll = lambda p: -(B.y[ix] * np.log(p) + (1 - B.y[ix]) * np.log(1 - p))
                    p1 = 1 / (1 + np.exp(-(off[ix] + Zf(ix) @ b))); p0 = 1 / (1 + np.exp(-(off[ix] + Zf(ix)[:, :2] @ b0)))
                    y = cl_mean((ll(p0) - ll(p1)) * 1e4, B.day[ix], B.nd)
                    if y:
                        r.update({f"{pn}_gain_e4": y["est"], f"{pn}_lo": y["lo"], f"{pn}_hi": y["hi"], f"{pn}_n": y["n"]})
                a2.append(r)
    log("A1/A2 done", len(a1), len(a2))
    # A3 gates on the baseline ranking
    gates = {}
    for mname, v in meas.items():
        lo, hi = cuts[mname]
        gates[f"{mname}_hi"] = np.isfinite(v) & (v >= hi)
        gates[f"{mname}_lo"] = np.isfinite(v) & (v <= lo)
    a3 = []
    L2 = B.L2
    for app in L2.APPS:
        for sd_ in ("U", "O"):
            for fam in fams:
                rows = np.flatnonzero(mask_rows(B, app, sd_, fam))
                if len(rows) < 500:
                    continue
                for key in ("pb", "hp"):
                    pool = L2.make_pool(rows, B.day, B.keys[key])
                    if len(pool) < 300:
                        continue
                    bidx, brk = L2.select(pool, None, B.day, B.pday)
                    for gn, gm in gates.items():
                        sel, rk = L2.select(pool, gm, B.day, B.pday)
                        for N in (3, 5, 10, 20):
                            s = sel[rk < N]; bb = bidx[brk < N]
                            for pn, pmask in B.per.items():
                                sp = s[pmask[s]]; bp = bb[pmask[bb]]
                                x = cl_diff(B.roi[sp], B.day[sp], B.roi[bp], B.day[bp], B.nd)
                                if not x:
                                    continue
                                a3.append(dict(app=app, side=sd_, fam=fam, rk=key, topn=N, gate=gn, period=pn, up=x["est"], lo=x["lo"], hi=x["hi"], z=x["z"],
                                               n=x["n1"], base_n=x["n2"], roi=float(B.roi[sp].mean()), base_roi=float(B.roi[bp].mean()),
                                               hit=float(B.y[sp].mean()), be=float(B.be[sp].mean())))
    log("A3 done", len(a3))
    return a1, a2, a3, cuts


def judge_a(a1, a3):
    """pass rule of the frozen list, in the hypothesised direction and in the opposite one."""
    from scipy.stats import norm
    out = []
    for name, rows, key, zk, ek, sign in (
            ("A1", a1, ("app", "side", "fam", "meas"), "res_z", "res_diff", lambda r: 1 if r["side"] == "U" else -1),
            ("A3", a3, ("app", "side", "fam", "rk", "topn", "gate"), "z", "up", None)):
        T = defaultdict(dict)
        for r in rows:
            if zk in r:
                T[tuple(r[k] for k in key)][r["period"]] = r
        for direction in ("hypothesis", "opposite"):
            items = []
            for k, v in T.items():
                if "dev" not in v:
                    continue
                if name == "A1":
                    s = sign(v["dev"])
                else:
                    want = (k[1] == "U" and k[5].endswith("_hi")) or (k[1] == "O" and k[5].endswith("_lo"))
                    if want != (direction == "hypothesis"):
                        continue
                    s = 1
                if name == "A1" and direction == "opposite":
                    s = -s
                items.append((k, s, v))
            if not items:
                continue
            p = np.array([norm.sf(s * v["dev"][zk]) for k, s, v in items])
            o = np.argsort(p); m = len(p); ok = p[o] <= .10 * np.arange(1, m + 1) / m
            fdr = np.zeros(m, bool)
            if ok.any():
                fdr[o[:np.flatnonzero(ok).max() + 1]] = True
            conf = np.array([("val" in v) and s * v["val"][zk] >= 1 for k, s, v in items])
            passed = fdr & conf
            r = dict(test=name, direction=direction, tested=m, dev_z2=int(sum(s * v["dev"][zk] >= 2 for k, s, v in items)),
                     dev_bh=int(fdr.sum()), passed=int(passed.sum()), expected_dev_z2_by_chance=round(m * 0.02275, 1),
                     dev_right_sign=int(sum(s * v["dev"][ek] > 0 for k, s, v in items)),
                     val_right_sign=int(sum("val" in v and s * v["val"][ek] > 0 for k, s, v in items)),
                     val_n=int(sum("val" in v for k, s, v in items)),
                     test_right_sign=int(sum("test" in v and s * v["test"][ek] > 0 for k, s, v in items)),
                     test_n=int(sum("test" in v for k, s, v in items)))
            out.append(r)
            for i in np.flatnonzero(passed):
                k, s, v = items[i]
                d = dict(test=name + "_pass", direction=direction, cell="|".join(map(str, k)))
                for pn, x in v.items():
                    d.update({f"{pn}_est": x[ek], f"{pn}_z": x[zk], f"{pn}_lo": x.get("res_lo" if name == "A1" else "lo"),
                              f"{pn}_hi": x.get("res_hi" if name == "A1" else "hi")})
                    if name == "A3":
                        d.update({f"{pn}_roi": x["roi"], f"{pn}_n": x["n"]})
                out.append(d)
    return out


# ---------------------------------------------------------------- layer-2 cell grid (B and C1)
def grid(B, gates, K, tag):
    """layer2's single-layer cells for a set of gates: dev/val against K shuffles, test scored for passing cells."""
    L2 = B.L2
    fam = B.fam
    rng = np.random.default_rng(11)
    grp = pd.factorize(pd.MultiIndex.from_arrays([B.D.d, B.D.app, B.D.side, fam, np.round(B.be / .02)]))[0]
    base_order = np.argsort(grp, kind="stable")
    Y = np.empty((len(B.D), K + 1), np.float32); Y[:, 0] = B.y
    for j in range(1, K + 1):
        perm = np.lexsort((rng.random(len(B.D)), grp)); col = np.empty(len(B.D)); col[base_order] = B.y[perm]; Y[:, j] = col
    Y = Y / B.be[:, None].astype(np.float32) - 1
    ds = B.days.astype(str)
    meta, stats, extra = [], [], []
    for app in L2.APPS:
        if app in L2.NEWAPP:
            per = [("dev", ((ds >= "2026-10-01") & (ds < "2026-11-10")) * 1.0, 60, 10), ("val", ((ds >= "2026-11-10") & (ds <= "2026-11-30")) * 1.0, 40, 10)]
            wt = (ds >= "2026-12-01") * 1.0
        else:
            per = [("dev", np.where(ds < "2026-02-01", B.wdev, 0.0), 150, 50), ("val", ((ds >= "2026-02-01") & (ds < "2026-07-01")) * 1.0, 60, 25)]
            wt = (ds >= "2026-10-01") * 1.0
        for side in ("U", "O", "B"):
            for fm in ["ALL"] + L2.FAMN:
                rows = np.flatnonzero(mask_rows(B, app, side, fm))
                if len(rows) < 500:
                    continue
                for key in ("pb", "hp", "sc"):
                    pool = L2.make_pool(rows, B.day, B.keys[key])
                    if len(pool) < 300:
                        continue
                    bidx, brk = L2.select(pool, None, B.day, B.pday)
                    for gn, gm in gates.items():
                        if not gm[pool].any():
                            continue
                        sel, rk = L2.select(pool, gm, B.day, B.pday)
                        for N in L2.NS:
                            s = sel[rk < N]; b = bidx[brk < N]
                            if len(s) < 40 or len(b) < 40:
                                continue
                            Sl, Cl = L2.daysums(s, B.day, Y, B.nd); Sb, Cb = L2.daysums(b, B.day, Y, B.nd)
                            res = []
                            for pn, w, mn, md in per:
                                if Cl[w > 0].sum() < mn or (Cl[w > 0] > 0).sum() < md:
                                    res = None; break
                                Rl, Rb, up, z = L2.compare(Sl, Cl, Sb, Cb, w)
                                res.append((up, z, Rl, Rb, int(Cl[w > 0].sum())))
                            if res is None:
                                continue
                            d, v = res
                            meta.append((app, side, fm, key, N, gn))
                            stats.append(np.stack([d[0], d[1], v[0], v[1], d[2], v[2]]).astype(np.float32))
                            e = dict(d_up=float(d[0][0]), d_z=float(d[1][0]), v_up=float(v[0][0]), v_z=float(v[1][0]),
                                     d_roi=float(d[2][0]), v_roi=float(v[2][0]), d_n=d[4], v_n=v[4])
                            if B.mode == "test" and Cl[wt > 0].sum() >= 20 and Cb[wt > 0].sum() >= 20 and (Cl[wt > 0] > 0).sum() >= 5:
                                Rl, Rb, up, z = L2.compare(Sl[:, :1], Cl, Sb[:, :1], Cb, wt)
                                se = float(up[0] / z[0]) if z[0] != 0 else np.nan
                                e.update(t_up=float(up[0]), t_z=float(z[0]), t_lo=float(up[0] - 1.96 * se), t_hi=float(up[0] + 1.96 * se),
                                         t_roi=float(Rl[0]), t_base=float(Rb[0]), t_n=int(Cl[wt > 0].sum()))
                            extra.append(e)
        log(tag, app, "cells", len(meta))
    if not meta:
        return [], []
    S = np.stack(stats)
    d_up, d_z, v_up, v_z, d_roi, v_roi = (S[:, i, :] for i in range(6))
    R = pd.concat([pd.DataFrame(meta, columns=["app", "side", "fam", "rk", "topn", "gate"]), pd.DataFrame(extra)], axis=1)
    R["variant"] = [g.split(":")[0] for g in R.gate]
    summ, cells = [], []

    def rule(j, direction, mode):
        zd = direction * d_z[:, j].astype(float); valid = np.abs(d_z[:, j]) > 0
        conf = (direction * v_up[:, j] > 0) & (direction * v_z[:, j] >= 1.0) & (direction * d_up[:, j] > 0)
        return (zd >= {"z2": 2.0, "z25": 2.5, "z3": 3.0}[mode]) & valid & conf

    for direction, dn in ((1, "help"), (-1, "hurt")):
        for mode in ("z2", "z25", "z3"):
            real = rule(0, direction, mode); null = [rule(j, direction, mode) for j in range(1, K + 1)]
            for var in sorted(R.variant.unique()):
                for app in L2.APPS + ["ALL"]:
                    am = (R.variant.values == var) & (True if app == "ALL" else R.app.values == app)
                    if not am.any():
                        continue
                    nc = [int((x & am).sum()) for x in null]
                    summ.append(dict(dir=dn, rule=mode, variant=var, app=app, tested=int(am.sum()), passed=int((real & am).sum()),
                                     chance_mean=float(np.mean(nc)), chance_p95=float(np.quantile(nc, .95))))
            if mode == "z25":
                for i in np.flatnonzero(real):
                    x = {k: (v if not isinstance(v, float) or math.isfinite(v) else None) for k, v in R.iloc[i].to_dict().items()}
                    x["dir"] = dn
                    cells.append(x)
    if B.mode == "test":
        for var in sorted(R.variant.unique()):
            for dn, sign in (("help", 1), ("hurt", -1)):
                x = [c for c in cells if c["variant"] == var and c["dir"] == dn and c.get("t_up") is not None and pd.notna(c.get("t_up"))]
                if not x:
                    continue
                summ.append(dict(dir=dn, rule="z25_test", variant=var, app="ALL", tested=len(x), passed=int(sum(sign * c["t_up"] > 0 for c in x)),
                                 interval_excludes_zero_right=int(sum((c["t_lo"] > 0) if sign > 0 else (c["t_hi"] < 0) for c in x)),
                                 interval_excludes_zero_wrong=int(sum((c["t_hi"] < 0) if sign > 0 else (c["t_lo"] > 0) for c in x)),
                                 mean_test_uplift=float(np.mean([c["t_up"] for c in x])), mean_test_roi=float(np.mean([c["t_roi"] for c in x]))))
    return summ, cells


def main_effects(B, gates):
    """all eligible legs: ROI inside the gate minus ROI outside it, per app x side x gate x period."""
    out = []
    for app in B.L2.APPS:
        for side in ("U", "O"):
            base = mask_rows(B, app, side, "ALL")
            for gn, gm in gates.items():
                for pn, pmask in B.per.items():
                    i = np.flatnonzero(base & pmask & gm); o = np.flatnonzero(base & pmask & ~gm)
                    x = cl_diff(B.roi[i], B.day[i], B.roi[o], B.day[o], B.nd)
                    if x:
                        out.append(dict(app=app, side=side, gate=gn, period=pn, diff=x["est"], lo=x["lo"], hi=x["hi"], z=x["z"], n=x["n1"], n_out=x["n2"],
                                        roi_in=float(B.roi[i].mean()), hit_in=float(B.y[i].mean()), be_in=float(B.be[i].mean())))
    return out


INJ_GATES = ["questionable", "not_questionable", "tm_out0", "tm_out>=2", "tm_out>=4", "vac>=20", "vac>=45", "vac<5", "vac_new>=15", "vac_usg_hi",
             "vac_side_fav", "tm_q>=2", "tm_q0", "opp_out>=2", "opp_vac>=30", "opp_vac<5", "opp_gooddef_out"]
MATCH_GATES = ["oppdef_weak", "oppdef_strong", "opppace_fast", "opppace_slow", "opp_dvp_fav", "opp_dvp_unfav", "opp_allow_fav", "opp_allow_unfav",
               "oppform_side", "opppace_side"]


def test_board(mode, conn):
    L2, c, D = load_board(mode)
    thr = L2.thresholds(D)
    B = Board(L2, D, mode)
    log("board rows", len(D))
    a1, a2, a3, cuts = test_a(B)
    save(conn, mode, "a1", a1); save(conn, mode, "a2", a2); save(conn, mode, "a3", a3)
    ja = judge_a(a1, a3)
    save(conn, mode, "a_judge", ja + [dict(test="cuts", **{k: list(v) for k, v in cuts.items()})])
    for r in ja:
        if not r["test"].endswith("_pass"):
            log("A", json.dumps(clean(r)))
    # B rest
    dr = pd.to_numeric(D.days_rest, errors="coerce").values.astype(float)
    rest = {"v2:rest_b2b": dr == 0, "v2:rest_1d": dr == 1, "v2:rest>=2d": dr >= 2, "v1:rest>=2d": dr >= 3, "v1:rest_1d": dr == 2}
    save(conn, mode, "b_main", main_effects(B, rest))
    s, cells = grid(B, rest, 20, "B")
    save(conn, mode, "b_summary", s); save(conn, mode, "b_cells", cells)
    for r in s:
        if r["app"] == "ALL":
            log("B", json.dumps(clean(r)))
    # C1 injury gates
    old, _, _ = L2.features(D, thr)
    swap = {k + "_w": D[k + "_w_tzfix"] for k in BASE_INJ if k + "_w_tzfix" in D.columns and k + "_w" in D.columns}
    new, _, _ = L2.features(D.assign(**swap), thr)
    gates = {}
    flips = []
    for g in INJ_GATES:
        gates["old:" + g] = old[g]; gates["tz:" + g] = new[g]
        for app in L2.APPS:
            m = B.app == app
            flips.append(dict(gate=g, app=app, legs=int(m.sum()), in_old=int((old[g] & m).sum()), in_new=int((new[g] & m).sum()), flipped=int(((old[g] != new[g]) & m).sum())))
    del old, new
    save(conn, mode, "c_flips", flips)
    save(conn, mode, "c_main", main_effects(B, gates))
    s, cells = grid(B, gates, 20, "C1")
    save(conn, mode, "c_summary", s); save(conn, mode, "c_cells", cells)
    for r in s:
        if r["app"] == "ALL":
            log("C1", json.dumps(clean(r)))
    # D team fix
    ch = D.team_changed.astype(str).isin(["t", "True", "true", "1", "1.0"]).values
    d_rows = [dict(k="eligible_graded_legs_on_team_changed_rows", n=int(ch.sum()), legs=int(len(D)))]
    q = L2.FN.q(c, "SELECT l.game_date, l.app, count(*) n, count(*) FILTER (WHERE l.won IS NOT NULL) graded FROM nba_research.x2_legs l "
                   "JOIN nba_research.x2_signals_player s ON s.game_date = l.game_date AND s.player_id = replace(l.player_id::text, 'nba_', '') "
                   "WHERE s.team_changed GROUP BY 1,2")
    d_rows.append(dict(k="all_legs_on_team_changed_rows", rows=int(q.n.sum()) if len(q) else 0, graded=int(q.graded.sum()) if len(q) else 0,
                       player_dates=int(q.game_date.nunique()) if len(q) else 0))
    if len(q):
        d_rows += [dict(k="by_app", app=a, rows=int(x.n.sum()), graded=int(x.graded.sum())) for a, x in q.groupby("app")]
    save(conn, mode, "d", d_rows)
    for r in d_rows:
        log("D", json.dumps(clean(r)))


# ---------------------------------------------------------------- C2 residual walk-forward
def test_resid(mode, conn):
    os.environ["STAGE"] = "all"          # resid picks its date ranges and first fold from STAGE at import
    import research_x2_resid as R
    if mode == "dev":
        R.RANGES = [x for x in R.RANGES if x[0] < "2026-07-01"]
    base_h = ["inj_status_w", "tm_vac_min_w", "tm_vac_pts_w", "tm_vac_reb_w", "tm_vac_ast_w", "tm_vac_usg_w", "tm_vac_min_new_w",
              "tm_out_n_w", "opp_out_n_w", "opp_vac_min_w", "opp_out_def_quality_w"]
    R.PSIG += [c + "_tzfix" for c in base_h] + ["min_season_mean", "min_season_sd", "min_l10_sd", "n_season_games"]
    conn2 = R.psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    d = R.load_legs(conn2)
    ref = R.main_lines(d)
    u0 = R.unique_legs(d)
    del d
    u0 = R.load_signals(conn2, u0)
    conn2.close()
    u0["baseline_hp"] = np.nan; u0["final_hp"] = np.nan
    res = []
    for variant in ("old", "tz"):
        u = u0.copy()
        if variant == "tz":
            for c in base_h:
                u[c] = u[c + "_tzfix"]
        u, X, G = R.build_features(u, ref)
        games = u.n_season_games.values.astype(float)
        sdv = np.where(games >= 5, u.min_season_sd.values.astype(float), np.nan)
        X["vol_season_sd"] = sdv.astype(np.float32)
        X["vol_l10_sd"] = u.min_l10_sd.values.astype(np.float32)
        X["vol_cv"] = (sdv / np.maximum(u.min_season_mean.values.astype(float), 5)).astype(np.float32)
        X["vol_level"] = u.min_season_mean.values.astype(np.float32)
        groups = {"h_teammate_usage": G["h_teammate_usage"]}
        if variant == "old":
            groups["vol_true_sd"] = ["vol_season_sd", "vol_l10_sd", "vol_cv"]
        priced = u.p_mkt.notna().values; ppud = ((u.has_prizepicks + u.has_underdog) > 0).values
        for pname, pm in (("priced", priced), ("unpriced_ppud", ~priced & ppud)):
            v = u[pm].reset_index(drop=True); Xv = X[pm].reset_index(drop=True)
            if v.won.notna().sum() < 3000:
                continue
            Xv["_z"] = R.logit(v.base_p.values.astype(float))
            ref_feats = ["_z"]
            if pname != "priced":
                low = (v.line.values <= 1.5).astype(float)
                for f in R.FAMS:
                    isf = (v.family.values == f).astype(float)
                    for nm, val in [("_f_" + f, isf), ("_low_" + f, isf * low)]:
                        Xv[nm] = val.astype(np.float32); ref_feats.append(nm)
                Xv["_logline"] = np.log(np.maximum(v.line.values, 0.5)).astype(np.float32); ref_feats.append("_logline")
            wf = R.WF(v, Xv)
            y = wf.y
            P = {k: m for k, m in R.periods(v).items() if m.any()}
            P["dev(to 2026-01-31)"] = (v.game_date < pd.Timestamp("2026-02-01")).values
            P["val(2026-02..06)"] = ((v.game_date >= pd.Timestamp("2026-02-01")) & (v.game_date < pd.Timestamp("2026-07-01"))).values
            p_ref = {}
            for gname, feats in groups.items():
                extra = ["vol_level"] if gname == "vol_true_sd" else []
                key = tuple(extra)
                if key not in p_ref:
                    p_ref[key], _ = wf.lr(ref_feats + extra)
                p, coefs = wf.lr(ref_feats + extra + feats)
                for per, m in P.items():
                    c = R.compare(v, y, m, p, p_ref[key], aucR=200)
                    if c:
                        res.append(dict(kind="group", variant=variant, pop=pname, group=gname, period=per, **c))
                if coefs:
                    for f in feats:
                        vals = np.array([c_[f] for c_ in coefs if f in c_])
                        if len(vals):
                            res.append(dict(kind="coef", variant=variant, pop=pname, group=gname, feature=f, folds=len(vals),
                                            same_sign=float((np.sign(vals) == np.sign(np.median(vals))).mean()), median=float(np.median(vals))))
                log("C2", variant, pname, gname)
        del u, X
    save(conn, mode, "c2_resid", res)
    for r in res:
        if r["kind"] == "group":
            log("C2", json.dumps(clean(r)))


def main():
    import psycopg
    signal.alarm(int(os.environ.get("MAX_MIN", "55")) * 60)
    if MODE == "backfill":
        backfill()
        return
    if MODE not in ("dev", "test"):
        raise SystemExit("set MODE=backfill|dev|test")
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    ensure_tables(conn)
    errors = []
    parts = os.environ.get("PARTS", "board,resid").split(",")
    for name, fn in (("board", test_board), ("resid", test_resid)):
        if name not in parts:
            continue
        try:
            fn(MODE, conn)
        except Exception as e:
            import traceback
            traceback.print_exc()
            errors.append(f"{name}: {e!r}")
    if errors:
        raise SystemExit("FAILED " + "; ".join(errors))
    log("done", MODE)


if __name__ == "__main__":
    main()
