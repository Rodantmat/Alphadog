#!/usr/bin/env python3
"""RESEARCH round 6 (writes ONLY nba_research.x_online_inj_live and nba_research.x_online_inj_t, insert-only; reads nba_daily.injury_report_snapshots read-only).
MODE=live   fetch the LATEST official NBA injury-report PDF (ak-static.cms.nba.com) available now, parse it (parser reused from research_online5_inj.py) and append it as one
            snapshot (snapshot_ts = the report's own publication time) to nba_research.x_online_inj_live. Skips when that report file is already stored. Cheap: 1 HTTP file + 1 insert.
MODE=derive for game dates START..END (default today-3..today PT; anchors are only written once the archive covers them): from the production 15-minute archive nba_daily.injury_report_snapshots take, per date, the last report at or before
            first_tip-120 / -60 / -30 min (anchors T120 / T60 / T30) and the build moment (BUILD = 22:20 UTC, or BUILD_TS) and store them in nba_research.x_online_inj_t
            (game_date, anchor, asof_ts, snapshot_ts, team, player_name, status, reason, reason_class, first_tip_ts). This is the retroactive T-120/-60/-30 record, needs no cron timing.
MODE=both   live then derive.   Env: DRY=1 (print only), START/END (derive), BUILD_TS, TRIGGER (label)."""
import os, re, io, sys, subprocess, datetime as dt, urllib.request
from zoneinfo import ZoneInfo
ET = ZoneInfo("America/New_York"); UTC = dt.timezone.utc
MODE = os.environ.get("MODE", "both"); DRY = os.environ.get("DRY") == "1"
TEAMS = ["Atlanta Hawks", "Boston Celtics", "Brooklyn Nets", "Charlotte Hornets", "Chicago Bulls", "Cleveland Cavaliers", "Dallas Mavericks", "Denver Nuggets", "Detroit Pistons", "Golden State Warriors", "Houston Rockets", "Indiana Pacers", "LA Clippers", "Los Angeles Clippers", "Los Angeles Lakers", "Memphis Grizzlies", "Miami Heat", "Milwaukee Bucks", "Minnesota Timberwolves", "New Orleans Pelicans", "New York Knicks", "Oklahoma City Thunder", "Orlando Magic", "Philadelphia 76ers", "Phoenix Suns", "Portland Trail Blazers", "Sacramento Kings", "San Antonio Spurs", "Toronto Raptors", "Utah Jazz", "Washington Wizards"]
TNS = {t.replace(" ", ""): t for t in TEAMS}
ST = r"(Out|Questionable|Doubtful|Probable|Available)"
B = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_%s_%s.pdf"


def parse(b):
    import pdfplumber
    rows = []; gdate = None; mu = None; team = None; tm_time = None
    with pdfplumber.open(io.BytesIO(b)) as pdf:
        for pg in pdf.pages:
            for ln in (pg.extract_text() or "").splitlines():
                s = ln.strip()
                m = re.match(r"^(\d\d/\d\d/\d{4})\s*", s)
                if m: gdate = dt.datetime.strptime(m.group(1), "%m/%d/%Y").date(); s = s[m.end():]
                m = re.match(r"^(\d\d:\d\d)\s*\(ET\)\s*", s)
                if m: tm_time = m.group(1); s = s[m.end():]
                m = re.match(r"^([A-Z]{2,3}@[A-Z]{2,3})\s*", s)
                if m: mu = m.group(1); s = s[m.end():]
                for k, t in TNS.items():
                    if s.startswith(k): team = t; s = s[len(k):].strip(); break
                m = re.match(r"^(?P<n>[^\s,]+,\s?[^\s,]+)\s+" + ST + r"\s*(?P<r>.*)$", s)
                if m and team and gdate:
                    rows.append((gdate, tm_time, mu, team, m.group("n").replace(" ", ""), m.group(2), m.group("r")[:200]))
    return rows


def fetch(url):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
    except Exception:
        return None


def conn_():
    try: import psycopg
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "psycopg[binary]"]); import psycopg
    return psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)


def live():
    now = dt.datetime.now(UTC); net = now.astimezone(ET)
    t = net.replace(minute=(net.minute // 15) * 15, second=0, microsecond=0)
    found = None
    for k in range(0, 40):      # up to 10 h back
        c = t - dt.timedelta(minutes=15 * k)
        for tag in (c.strftime("%I_%M%p"), c.strftime("%I%p")):
            u = B % (c.strftime("%Y-%m-%d"), tag)
            b = fetch(u)
            if b and b[:4] == b"%PDF": found = (c, u, b); break
        if found: break
    if not found: print("LIVE|no report found in the last 10 h"); return
    c, u, b = found
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=False)
    rows = parse(b); snap = c.astimezone(UTC)
    print(f"LIVE|report={u}|snapshot_ts={snap.isoformat()}|age_min={(now - snap).total_seconds() / 60:.0f}|rows={len(rows)}|dates={sorted({str(r[0]) for r in rows})}", flush=True)
    for r in rows[:5]: print("SAMPLE|", r)
    if DRY or not rows: return
    cn = conn_()
    cn.execute("""create table if not exists nba_research.x_online_inj_live(snapshot_ts timestamptz not null, fetched_at timestamptz not null default now(), src text, game_date date,
        game_time_et text, matchup text, team text, player text, status text, reason text, trigger_label text)""")
    if cn.execute("select 1 from nba_research.x_online_inj_live where src=%s limit 1", (u,)).fetchone():
        print("LIVE|already stored", u); return
    with cn.cursor() as cur:
        cur.executemany("insert into nba_research.x_online_inj_live(snapshot_ts,src,game_date,game_time_et,matchup,team,player,status,reason,trigger_label) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                        [(snap, u, r[0], r[1], r[2], r[3], r[4], r[5], r[6], os.environ.get("TRIGGER", "")[:100]) for r in rows])
    n = cn.execute("select count(*), count(distinct snapshot_ts) from nba_research.x_online_inj_live").fetchone()
    print(f"TABLE|x_online_inj_live rows={n[0]} snapshots={n[1]}", flush=True)


def et_to_utc(d, hhmm):
    h, m = [int(x) for x in hhmm.split(":")]
    if h <= 11: h += 12      # report game times are ET with no am/pm; every NBA game is >= noon ET
    return dt.datetime(d.year, d.month, d.day, h, m, tzinfo=ET).astimezone(UTC)


def derive():
    cn = conn_()
    cn.execute("""create table if not exists nba_research.x_online_inj_t(game_date date not null, anchor text not null, asof_ts timestamptz, snapshot_ts timestamptz, first_tip_ts timestamptz,
        team text, player_name text, status text, reason text, reason_class text, matchup text, loaded timestamptz default now())""")
    today = cn.execute("select (now() at time zone 'America/Los_Angeles')::date").fetchone()[0]
    start = dt.date.fromisoformat(os.environ["START"]) if os.environ.get("START") else today - dt.timedelta(days=3)
    end = dt.date.fromisoformat(os.environ["END"]) if os.environ.get("END") else today
    d = start; tot = 0
    while d <= end:
        gt = cn.execute("select min(game_time) filter (where game_time ~ '^[0-9]+:[0-9]+$'), count(*) from nba_daily.injury_report_snapshots where game_date=%s", (d,)).fetchone()
        if not gt[1]: d += dt.timedelta(days=1); continue
        tms = [r[0] for r in cn.execute("select distinct game_time from nba_daily.injury_report_snapshots where game_date=%s and game_time ~ '^[0-9]+:[0-9]+$'", (d,))]
        ft = min(et_to_utc(d, x) for x in tms)
        build = dt.datetime.fromisoformat(os.environ["BUILD_TS"]) if os.environ.get("BUILD_TS") else dt.datetime(d.year, d.month, d.day, 22, 20, tzinfo=UTC)
        anchors = {"T120": ft - dt.timedelta(minutes=120), "T60": ft - dt.timedelta(minutes=60), "T30": ft - dt.timedelta(minutes=30), "BUILD": build, "P3": dt.datetime(d.year, d.month, d.day, 21, 20, tzinfo=UTC)}
        have = {r[0] for r in cn.execute("select distinct anchor from nba_research.x_online_inj_t where game_date=%s", (d,))}
        for a, asof in anchors.items():
            if a in have: continue
            s = cn.execute("select max(snapshot_ts) from nba_daily.injury_report_snapshots where game_date=%s and snapshot_ts<=%s", (d, asof)).fetchone()[0]
            if s is None or s < asof - dt.timedelta(minutes=15): continue   # archive not loaded up to this anchor yet: retry on a later run
            rows = cn.execute("select team, player_name, status, reason, reason_class, matchup from nba_daily.injury_report_snapshots where game_date=%s and snapshot_ts=%s", (d, s)).fetchall()
            tot += len(rows)
            if DRY: print(f"DERIVE|{d}|{a}|asof={asof.isoformat()}|snap={s.isoformat()}|rows={len(rows)}"); continue
            with cn.cursor() as cur:
                cur.executemany("insert into nba_research.x_online_inj_t(game_date,anchor,asof_ts,snapshot_ts,first_tip_ts,team,player_name,status,reason,reason_class,matchup) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                                [(d, a, asof, s, ft, *r) for r in rows])
        d += dt.timedelta(days=1)
    print(f"DERIVE|rows inserted={tot}", flush=True)


if __name__ == "__main__":
    if MODE in ("live", "both"): live()
    if MODE in ("derive", "both"): derive()
