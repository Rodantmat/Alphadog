"""DAILY HEALTH CHECKS for the live final slips (round 6, extra-methods agent). Read-only on production tables; writes ONE row per (check_date, mode) to
nba_research.x_extra_health (own table, upsert). Never prints credentials. Modes:
  MODE=evening  (default; run after the 22:20Z builder + first re-check, e.g. 23:20Z): checks TODAY's slate (PT date): board, P3, builder rows, hygiene, duplicates, timing.
  MODE=morning  (run after the 15:05Z grade and the 15:35Z tracker, e.g. 15:50Z): checks YESTERDAY: grading, game-log completeness, stuck pending, tracker freshness.
Env: DATE=YYYY-MM-DD override, MODE, DRY=1 (print only).
Status per check: OK / WARN / FAIL; row status = worst. details jsonb = {check: [status, text]}.
"""
import os, sys, json, datetime, collections
import psycopg

MODE = os.environ.get("MODE", "evening")
DRY = bool(os.environ.get("DRY"))
CAND_RE = r"^(UD2|UD4|PP5|SL5|FL5)_[0-9]+$"
EXPECT = {"UD4": 3, "UD2": 3, "PP5": 3, "SL5": 1, "FL5": 1}   # slips per set the builder normally yields (SL5/FL5 may be fewer: derived pools)
APPS = ("underdog", "prizepicks", "sleeper", "fliff")
MIN_BOARD_ROWS = {"underdog": 500, "prizepicks": 500, "sleeper": 300, "fliff": 300}
RES = {}


def chk(name, fn, c):
    try:
        st, txt = fn(c)
    except Exception as e:  # a failing check is itself a finding, never a crash
        st, txt = "FAIL", f"check crashed: {type(e).__name__}: {str(e)[:160]}"
    RES[name] = [st, txt]
    print(f"HEALTH|{st}|{name}|{txt}")


def tip_of(c, d):
    return c.execute("select min(game_datetime_utc) from nba_calendar.games where game_date=%s", (d,)).fetchone()[0]


def slips(c, d):
    return c.execute("select app, cand, legs, built_at, payout_note, board_built_at, status, voids, hits, profit from nba_score.final_slips where game_date=%s and cand ~ %s order by 1,2", (d, CAND_RE)).fetchall()


# ---------------- evening checks (today's slate) ----------------
def c_calendar(c, d):
    n = c.execute("select count(*) from nba_calendar.games where game_date=%s", (d,)).fetchone()[0]
    bad = c.execute("""select count(*) from nba_calendar.games where game_date=%s and (game_datetime_utc at time zone 'America/New_York')::date <> game_date
        and (game_datetime_utc at time zone 'America/New_York')::time >= time '04:00'""", (d,)).fetchone()[0]
    if n == 0: return "WARN", "no games on the calendar for the slate date (off day?)"
    return ("WARN", f"{bad} of {n} games whose ET date != game_date (date-boundary risk)") if bad else ("OK", f"{n} games, game_date == ET date of tip")


def c_p3(c, d):
    r = c.execute("select status, claimed_at, finished_at from nba_control.pipeline_runs where pipeline='P3' and run_key=%s order by claimed_at desc limit 1", (d,)).fetchone()
    if not r: return "FAIL", "no P3 claim for the slate"
    if r[0] != "success": return "WARN", f"P3 status={r[0]} claimed={r[1]:%H:%M}Z finished={r[2]}"
    return "OK", f"P3 success claimed {r[1]:%H:%M}Z finished {r[2]:%H:%M}Z"


def c_boards(c, d):
    rows = dict((a, (n, mx)) for a, n, mx in c.execute("select app, count(*), max(built_at) from nba_score.board_roi where game_date=%s group by 1", (d,)).fetchall())
    miss = [a for a in APPS if rows.get(a, (0,))[0] < MIN_BOARD_ROWS[a]]
    txt = ", ".join(f"{a}={rows.get(a, (0,))[0]}" for a in APPS)
    return ("FAIL", f"missing/thin app boards {miss}: {txt}") if miss else ("OK", txt)


def c_stale(c, d):
    bt = c.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0]
    if bt is None: return "FAIL", "no board"
    ft = tip_of(c, d); now = c.execute("select now()").fetchone()[0]
    bpt = c.execute("select (%s at time zone 'America/Los_Angeles')::date", (bt,)).fetchone()[0]
    inj = c.execute("select max(snapshot_ts) from nba_daily.injury_report_snapshots where game_date=%s and snapshot_ts<=%s", (d, bt)).fetchone()[0]
    probs = []
    if bpt != d: probs.append(f"board built on PT date {bpt}")
    if inj is None: probs.append("no injury snapshot before the board")
    elif (bt - inj).total_seconds() > 3 * 3600: probs.append(f"newest injury snapshot {(bt - inj).total_seconds()/3600:.1f}h before board")
    if ft is not None and (ft - bt).total_seconds() > 8 * 3600: probs.append(f"board {(ft-bt).total_seconds()/3600:.1f}h before tip")
    if ft is not None and bt > ft: probs.append(f"board built {(bt-ft).total_seconds()/60:.0f} min AFTER first tip (early-tip slate)")
    return ("WARN", "; ".join(probs)) if probs else ("OK", f"board {bt:%H:%M}Z, injury snap {inj:%H:%M}Z, first tip {ft:%H:%MZ}" if ft else f"board {bt:%H:%M}Z")


def c_builder(c, d):
    S = slips(c, d)
    if not S: return "FAIL", "no builder rows for the slate"
    cnt = collections.Counter(cand.rsplit("_", 1)[0] for _, cand, *_ in S)
    low = {k: (cnt.get(k, 0), v) for k, v in EXPECT.items() if cnt.get(k, 0) < v}
    txt = ", ".join(f"{k}={cnt.get(k, 0)}" for k in EXPECT)
    return ("WARN", f"fewer slips than normal {low}: {txt}") if low else ("OK", txt)


def c_timing(c, d):
    S = slips(c, d)
    if not S: return "WARN", "no rows"
    ft = tip_of(c, d); bad = [cand for _, cand, _, bat, note, *_ in S if ft and bat > ft]
    bf = [cand for _, cand, _, bat, note, *_ in S if str(note or "").startswith("BACKFILL/")]
    first = min(r[3] for r in S)
    probs = []
    if bad: probs.append(f"{len(bad)} slips built after first tip")
    if bf: probs.append(f"{len(bf)} flagged BACKFILL")
    return ("WARN", "; ".join(probs) + f"; first build {first:%H:%M}Z") if probs else ("OK", f"all built before first tip, first build {first:%H:%M}Z, lead {(ft-first).total_seconds()/60:.0f} min" if ft else "ok")


def c_dups(c, d):
    S = slips(c, d); bad = []
    byapp = collections.defaultdict(list)
    for app, cand, legs, *_ in S:
        pids = [l["pid"] for l in legs]; teams = [l.get("team") for l in legs]
        if len(set(pids)) != len(pids): bad.append(f"{cand}: duplicate player in slip")
        if len(set(teams)) != len(teams): bad.append(f"{cand}: duplicate team in slip")
        byapp[app].append((cand, set(pids)))
    for app, L in byapp.items():
        cnt = collections.Counter(p for _, s in L for p in s)
        for p, n in cnt.items():
            if n > 2: bad.append(f"{app}: player {p} in {n} slips (cap 2)")
        for i in range(len(L)):
            for j in range(i + 1, len(L)):
                if len(L[i][1] & L[j][1]) > 1: bad.append(f"{app}: {L[i][0]} and {L[j][0]} share {len(L[i][1] & L[j][1])} players")
    allp = collections.Counter(l["pid"] for _, _, legs, *_ in S for l in legs)
    top = allp.most_common(1)
    exp = f"max exposure: player {top[0][0]} in {top[0][1]} slips across apps (informational)" if top else "no legs"
    return ("FAIL", "; ".join(bad[:5])) if bad else ("OK", "no in-slip/in-app duplicate violations; " + exp)


def c_fields(c, d):
    S = slips(c, d); miss = collections.Counter()
    for app, cand, legs, *_ in S:
        for l in legs:
            for k in ("player", "tier", "factor", "line_type"):
                if l.get(k) in (None, ""): miss[k] += 1
    return ("WARN", f"legs missing fields {dict(miss)}") if miss else ("OK", "all legs carry player/tier/factor/line_type")


def c_adaptive(c, d):
    r = c.execute("select decision, count(*) from nba_research.x_extra_adaptive where game_date=%s and not test group by 1", (d,)).fetchall()
    return "OK", "adaptive decisions " + (", ".join(f"{a}={b}" for a, b in r) if r else "none (workflow_run has not fired yet or slate not P3'd)")


def c_recheck(c, d):
    n, k = c.execute("select count(*), count(*) filter (where recheck is not null) from nba_score.final_slips where game_date=%s and cand ~ %s", (d, CAND_RE)).fetchone()
    ft = tip_of(c, d); now = c.execute("select now()").fetchone()[0]
    if n and k == 0 and ft is not None and d == c.execute("select (now() at time zone 'America/Los_Angeles')::date").fetchone()[0] and now > ft - datetime.timedelta(minutes=45):
        return "WARN", f"0 of {n} slips re-checked although first tip is in {(ft-now).total_seconds()/60:.0f} min (recheck crons dropped/late? GitHub crons run hours late on this repo)"
    return "OK", f"{k} of {n} slips carry a recheck log"


def c_dst(c, d):
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("America/Los_Angeles")
    today = c.execute("select (now() at time zone 'America/Los_Angeles')::date").fetchone()[0]
    nxt = None
    for i in range(0, 61):
        a = datetime.datetime.combine(today + datetime.timedelta(days=i), datetime.time(12), tzinfo=tz).utcoffset()
        b = datetime.datetime.combine(today + datetime.timedelta(days=i + 1), datetime.time(12), tzinfo=tz).utcoffset()
        if a != b: nxt = today + datetime.timedelta(days=i + 1); break
    if nxt is None: return "OK", "no DST switch in the next 60 days"
    days = (nxt - today).days
    return ("WARN", f"DST switch on {nxt} ({days} d): fixed UTC crons (P3 21:16Z, builder 22:20Z, tracker 15:35Z) shift 1 h in PT; re-check the P3 cutoff and 'today PT' guards") if days <= 7 else ("OK", f"next DST switch {nxt} in {days} d")


# ---------------- morning checks (yesterday) ----------------
def c_log(c, d):
    teams = c.execute("select count(distinct team_id), count(*) from nba_stats.player_game_log where game_date=%s", (d,)).fetchone()
    g = c.execute("select count(*) from nba_calendar.games where game_date=%s", (d,)).fetchone()[0]
    if g == 0: return "OK", "no games"
    if teams[0] < 2 * g: return "FAIL", f"game log incomplete: {teams[0]} teams for {g} games (need {2*g}); grading would void legs"
    return "OK", f"game log complete: {teams[0]} teams / {teams[1]} rows for {g} games"


def c_grade(c, d):
    r = c.execute("select status, count(*), sum(voids) from nba_score.final_slips where game_date=%s and cand ~ %s group by 1", (d, CAND_RE)).fetchall()
    if not r: return "WARN", "no builder rows that day"
    st = {a: b for a, b, _ in r}
    if st.get("pending"): return "FAIL", f"{st['pending']} slips still pending after the grade slot ({st})"
    allv = c.execute("select count(*) from nba_score.final_slips where game_date=%s and cand ~ %s and status='graded' and voids>=array_length(array(select 1 from jsonb_array_elements(legs)),1)", (d, CAND_RE)).fetchone()[0]
    return ("FAIL", f"{allv} graded slips with ALL legs void (log not loaded when grading?)") if allv else ("OK", f"{st}, voids={sum(v or 0 for _, _, v in r)}")


def c_stuck(c, d):
    n = c.execute("select count(*) from nba_score.final_slips where status='pending' and cand ~ %s and game_date < (now() at time zone 'America/Los_Angeles')::date - 1", (CAND_RE,)).fetchone()[0]
    return ("FAIL", f"{n} builder slips pending for more than 1 day") if n else ("OK", "no stuck pending slips")


def c_tracker(c, d):
    r = c.execute("select max(computed_at), count(*) filter (where kind='summary') from nba_research.x_tracker").fetchone()
    if r[0] is None: return "FAIL", "x_tracker empty"
    age = (c.execute("select now()").fetchone()[0] - r[0]).total_seconds() / 3600
    return ("WARN", f"x_tracker is {age:.0f} h old") if age > 36 else ("OK", f"x_tracker {age:.1f} h old, {r[1]} summary rows")


def main():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout = 0")
    today = c.execute("select (now() at time zone 'America/Los_Angeles')::date").fetchone()[0]
    d = datetime.date.fromisoformat(os.environ["DATE"]) if os.environ.get("DATE") else (today if MODE == "evening" else today - datetime.timedelta(days=1))
    print(f"HEALTH|mode={MODE}|check_date={d}|today_pt={today}")
    if MODE == "evening":
        for name, fn in [("calendar", c_calendar), ("p3", c_p3), ("boards", c_boards), ("stale_board", c_stale), ("builder_rows", c_builder), ("timing", c_timing),
                         ("duplicates", c_dups), ("leg_fields", c_fields), ("adaptive", c_adaptive), ("recheck", c_recheck), ("dst", c_dst)]:
            chk(name, lambda cc, f=fn: f(cc, d), c)
    else:
        for name, fn in [("game_log", c_log), ("grade", c_grade), ("stuck_pending", c_stuck), ("tracker", c_tracker), ("dst", c_dst)]:
            chk(name, lambda cc, f=fn: f(cc, d), c)
    worst = "FAIL" if any(v[0] == "FAIL" for v in RES.values()) else ("WARN" if any(v[0] == "WARN" for v in RES.values()) else "OK")
    nf = sum(v[0] == "FAIL" for v in RES.values()); nw = sum(v[0] == "WARN" for v in RES.values())
    print(f"HEALTH|ROW|{d}|{MODE}|{worst}|fails={nf}|warns={nw}")
    if DRY: return
    c.execute("""create table if not exists nba_research.x_extra_health(check_date date not null, mode text not null, status text, n_fail int, n_warn int, details jsonb,
        ts timestamptz default now(), primary key (check_date, mode))""")
    c.execute("""insert into nba_research.x_extra_health(check_date, mode, status, n_fail, n_warn, details) values(%s,%s,%s,%s,%s,%s)
        on conflict (check_date, mode) do update set status=excluded.status, n_fail=excluded.n_fail, n_warn=excluded.n_warn, details=excluded.details, ts=now()""",
              (d, MODE, worst, nf, nw, json.dumps(RES)))
    # nonzero exit on FAIL makes the Actions run red (visible); WARN stays green
    sys.exit(1 if nf else 0)


if __name__ == "__main__":
    main()
