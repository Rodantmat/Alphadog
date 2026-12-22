#!/usr/bin/env python3
"""RESEARCH - ONLINE front round 3: timestamped status snapshots (insert-only) into the NEW table nba_research.x_online_status.
Sources (free, no key, reachable from Actions): ESPN site.api NBA injuries + scoreboard (spread, over/under, tip time, game status).
One run = one snapshot_ts. Run manually via nba-research-run.yml (no cron). Schedule by dispatching ~T-120/T-60/T-30 min before tips.
kind='injury': team, player, status, detail (ESPN comment), src_ts (ESPN item date). kind='line': event_id, team=home abbr, player=away abbr,
spread (home spread as ESPN gives it, negative = home favourite), total, tip_ts, status=game state.
Never writes any other table. Env: DRY=1 prints only; GATE=<minutes> (cron mode) writes only if a not-yet-started game tips within 0..GATE minutes (else exits before any DB/pip work); FORCE=1 ignores the gate."""
import os, sys, json, time, subprocess, datetime as dt, urllib.request, urllib.error
UA = {"User-Agent": "Mozilla/5.0 (research snapshot)", "Accept": "application/json"}
def get(url):
    for i in range(3):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read())
        except Exception as e:
            err = str(e)[:100]; time.sleep(2)
    print("FETCHFAIL|", url, err); return None
DDL = """create table if not exists nba_research.x_online_status (
 id bigserial primary key, snapshot_ts timestamptz not null, source text not null, kind text not null, game_date date, event_id text,
 team text, player text, status text, detail text, spread numeric, total numeric, tip_ts timestamptz, src_ts text)"""
def main():
    ts = dt.datetime.now(dt.timezone.utc); rows = []
    inj = get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries")
    sb = get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard")
    # team name -> abbreviation (from scoreboard) so injury rows carry an abbr
    abbr = {}; gdate = {}
    if sb:
        for e in sb.get("events", []):
            c = e["competitions"][0]; tip = e.get("date")
            tipd = dt.datetime.fromisoformat(tip.replace("Z", "+00:00")) if tip else None
            gd = (tipd - dt.timedelta(hours=8)).date() if tipd else None     # US evening games: PT calendar date
            home = next(x for x in c["competitors"] if x["homeAway"] == "home"); away = next(x for x in c["competitors"] if x["homeAway"] == "away")
            for x in (home, away):
                abbr[x["team"].get("displayName")] = x["team"].get("abbreviation"); gdate[x["team"].get("abbreviation")] = gd
            od = (c.get("odds") or [{}])[0]
            sp = od.get("spread"); tot = od.get("overUnder")
            rows.append((ts, "espn_scoreboard", "line", gd, e.get("id"), home["team"]["abbreviation"], away["team"]["abbreviation"], e["status"]["type"]["name"], od.get("details"), sp, tot, tipd, None))
    if inj:
        for t in inj.get("injuries", []):
            tn = t.get("displayName"); ab = abbr.get(tn, tn)
            for i in t.get("injuries", []):
                a = i.get("athlete", {})
                rows.append((ts, "espn_injuries", "injury", gdate.get(ab), None, ab, a.get("displayName"), i.get("status"), (i.get("shortComment") or "")[:300], None, None, None, i.get("date")))
    gate = int(os.environ.get("GATE", "0") or 0)
    pre = [r for r in rows if r[2] == "line" and r[7] == "STATUS_SCHEDULED" and r[11]]
    mins = min(((r[11] - ts).total_seconds() / 60 for r in pre), default=None)
    if gate and not os.environ.get("FORCE") and (mins is None or not (0 < mins <= gate)):
        print(f"SKIP|no scheduled tip within {gate} min (min_to_first_tip={mins})", flush=True); return
    trig = os.environ.get("TRIGGER", "") or "unknown"   # round 6: which trigger fired this run (schedule slot / workflow_run name / dispatch)
    if os.environ.get("GITHUB_OUTPUT"):                 # lets the next workflow step (official injury report) run only when a snapshot is written
        with open(os.environ["GITHUB_OUTPUT"], "a") as fo: fo.write("wrote=1\n")
    rows.append((ts, "espn_scoreboard", "meta", None, None, None, None, "min_to_first_tip", None if mins is None else f"{mins:.0f}", None, None, None, None))
    rows.append((ts, "espn_scoreboard", "meta", None, None, None, None, "trigger", trig[:200], None, None, None, None))
    print(f"SNAP|ts={ts.isoformat()}|lines={sum(1 for r in rows if r[2]=='line')}|injuries={sum(1 for r in rows if r[2]=='injury')}", flush=True)
    for r in rows[:6]: print("SAMPLE|", r[1:9], r[9:12])
    if os.environ.get("DRY"): return
    try: import psycopg
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "psycopg[binary]"]); import psycopg
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.autocommit = True
    conn.execute(DDL)
    # round 6 spacing guard: several event triggers (P3 / builder / re-check completions) can land within minutes of each other; one snapshot per >= SPACING min
    sp = float(os.environ.get("SPACING", "12") or 0)
    if sp and not os.environ.get("FORCE"):
        last = conn.execute("select max(snapshot_ts) from nba_research.x_online_status where kind='meta'").fetchone()[0]
        if last is not None and (ts - last).total_seconds() / 60 < sp:
            print(f"SKIP|last snapshot {last.isoformat()} is < {sp:g} min old", flush=True)
            if os.environ.get("GITHUB_OUTPUT"):
                with open(os.environ["GITHUB_OUTPUT"], "a") as fo: fo.write("wrote=0\n")
            return
    with conn.cursor() as cur:
        cur.executemany("""insert into nba_research.x_online_status (snapshot_ts, source, kind, game_date, event_id, team, player, status, detail, spread, total, tip_ts, src_ts)
            values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", [(a, b, c, d, e, f, g, h, i, (sp if isinstance(sp, (int, float)) else None), (to if isinstance(to, (int, float)) else None), tp, st) for (a, b, c, d, e, f, g, h, i, sp, to, tp, st) in rows])
    n = conn.execute("select count(*), count(distinct snapshot_ts) from nba_research.x_online_status").fetchone()
    print(f"TABLE|nba_research.x_online_status rows={n[0]} snapshots={n[1]}", flush=True)
if __name__ == "__main__": main()
