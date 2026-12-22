"""ADAPTIVE TRIGGER for the final slips builder (round 6, extra-methods agent). Does NOT import or edit nba/final_slips_build.py.
Two phases (called by .github/workflows/nba-final-slips-adaptive.yml):
  gate : decide whether to run the builder (MODE=snapshot) NOW. Writes GITHUB_OUTPUT run=0|1 and one row to nba_research.x_extra_adaptive.
  post : after the builder step, log how many builder-set rows exist for the date (nba_research.x_extra_adaptive.inserted).
Gate rules (all must hold to run):
  (a) nba_score.board_roi has a board for the slate date, settled (latest built_at >= SETTLE_S seconds old) and P3 (nba_control.pipeline_runs) is not 'claimed' any more;
      the board was built after an official injury-report snapshot of that slate (same window as the builder's own guard: INJLAGH h);
  (b) first tip (nba_calendar.games) is within EARLY_N minutes of now, or now is past the 22:20Z builder slot (cron dropped/late);
  (c) nba_score.final_slips has NO row of the builder's own sets (UD2_/UD4_/PP5_/SL5_/FL5_) for that date (first snapshot wins; rows of other
      writers, e.g. U4/P2/UV*/BT4, are ignored).
Env: DATE (default today PT), EARLY_N (240; r9: was 110), SETTLE_S (60), INJLAGH (3), TEST=1 (ignore (c), force DRY run, log decision with test=true), PHASE via argv.
"""
import os, sys, datetime, json
import psycopg

CAND_RE = r"^(UDBR|UDHR|UD4X2|UD4|UD2X6|UD2|UDTH|SHXH|SHXN|PP5F57|PP4F57|PP5|SL5|FL5)(_(S2|F4|F5))?_[0-9]+$"   # r9: every v3.7 builder set (primary UDBR/UDHR included)
EARLY_N = float(os.environ.get("EARLY_N", "240"))   # r9: was 110 -> on normal 00:00Z-tip slates P3 ends 21:34-21:46Z (134-146 min before tip) so the gate skipped and left the build to a GitHub cron that fires 2.6-13 h late (12-16..12-22 measurement)
SETTLE_S = float(os.environ.get("SETTLE_S", "60"))
INJLAGH = float(os.environ.get("INJLAGH", "3"))
TEST = bool(os.environ.get("TEST"))


def out(k, v):
    p = os.environ.get("GITHUB_OUTPUT")
    if p:
        with open(p, "a") as f: f.write(f"{k}={v}\n")
    print(f"ADAPT|output {k}={v}")


def ensure(c):
    c.execute("""create table if not exists nba_research.x_extra_adaptive(ts timestamptz not null default now(), game_date date, decision text,
        reason text, first_tip timestamptz, mins_to_tip double precision, board_built_at timestamptz, p3_status text, event text,
        test boolean default false, inserted int)""")


def decide(c, d, now):
    r = dict(decision="skip", reason="", ft=None, mins=None, bt=None, p3=None)
    bt = c.execute("select max(built_at) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0]
    r["bt"] = bt
    if bt is None: r["reason"] = "no board_roi for date"; return r
    age = (now - bt).total_seconds()
    p3 = c.execute("select status, finished_at from nba_control.pipeline_runs where pipeline='P3' and run_key=%s order by claimed_at desc limit 1", (d,)).fetchone()
    r["p3"] = p3[0] if p3 else None
    if p3 and p3[0] == "claimed": r["reason"] = "P3 still claimed (running)"; return r
    slot0 = datetime.datetime.combine(d, datetime.time(22, 20), tzinfo=datetime.timezone.utc)
    # r7: a FAILED/CANCELLED P3 may have left a partial board_roi: do not build early from it, leave it to the 22:20Z cron (old behaviour)
    if p3 and p3[0] in ("failure", "cancelled") and now < slot0 and not TEST: r["reason"] = f"P3 status {p3[0]}: partial board possible, leave to the 22:20Z cron"; return r
    if age < SETTLE_S: r["reason"] = f"board too fresh age_s={age:.0f}"; return r
    n = c.execute("""select count(*) from nba_daily.injury_report_snapshots where game_date=%s and snapshot_ts<=%s and snapshot_ts>=%s - %s * interval '1 hour'""",
                  (d, bt, bt, INJLAGH)).fetchone()[0]
    if not n: r["reason"] = f"no injury snapshot within {INJLAGH:g}h before board {bt}"; return r
    ft = c.execute("select min(game_datetime_utc) from nba_calendar.games where game_date=%s", (d,)).fetchone()[0]
    r["ft"] = ft
    if ft is None: r["reason"] = "no games in calendar"; return r
    mins = (ft - now).total_seconds() / 60.0; r["mins"] = mins
    slot = datetime.datetime.combine(d, datetime.time(22, 20), tzinfo=datetime.timezone.utc)
    if not (mins <= EARLY_N or now >= slot):
        r["reason"] = f"first tip in {mins:.0f} min > EARLY_N={EARLY_N:g} and 22:20Z slot not reached: leave to the cron"; return r
    have = c.execute("select count(*) from nba_score.final_slips where game_date=%s and cand ~ %s", (d, CAND_RE)).fetchone()[0]
    if have and not TEST: r["reason"] = f"final_slips already has {have} builder rows (first snapshot wins)"; return r
    r["decision"] = "run"
    r["reason"] = f"board {bt} settled, injury ok, first tip in {mins:.0f} min" + (" (22:20Z slot passed)" if now >= slot else "") + (" TEST dry" if TEST else "")
    return r


def main():
    phase = sys.argv[1] if len(sys.argv) > 1 else "gate"
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    ensure(c)
    today = c.execute("select (now() at time zone 'America/Los_Angeles')::date").fetchone()[0]
    d = datetime.date.fromisoformat(os.environ["DATE"]) if os.environ.get("DATE") else today
    now = c.execute("select now()").fetchone()[0]
    ev = os.environ.get("GITHUB_EVENT_NAME", "")
    if phase == "gate":
        r = decide(c, d, now)
        print(f"ADAPT|{d}|{r['decision']}|{r['reason']}|p3={r['p3']}|ft={r['ft']}")
        c.execute("insert into nba_research.x_extra_adaptive(game_date,decision,reason,first_tip,mins_to_tip,board_built_at,p3_status,event,test) values(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (d, r["decision"], r["reason"], r["ft"], r["mins"], r["bt"], r["p3"], ev, TEST))
        out("run", "1" if r["decision"] == "run" else "0")
        out("date", str(d))
    else:
        n = c.execute("select count(*) from nba_score.final_slips where game_date=%s and cand ~ %s", (d, CAND_RE)).fetchone()[0]
        print(f"ADAPT|post|{d}|builder rows now={n}")
        c.execute("""update nba_research.x_extra_adaptive set inserted=%s where ts=(select max(ts) from nba_research.x_extra_adaptive where game_date=%s and decision='run' and test=%s) and game_date=%s and decision='run' and test=%s""",
                  (n, d, TEST, d, TEST))


if __name__ == "__main__":
    main()

