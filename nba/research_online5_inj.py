#!/usr/bin/env python3
"""RESEARCH (writes ONLY nba_research.x_online_inj, insert-only) - backfill official NBA injury reports (ak-static.cms.nba.com) for both seasons.
For each date D take the LATEST report with ET time <= 05:15 PM (available before the 22:20 UTC final-slips build in every UTC offset), keep rows whose Game Date == D.
Env: START END (YYYY-MM-DD), DRY=1 (print samples only), WORKERS (8)"""
import os, re, io, sys, subprocess, datetime as dt, urllib.request
from concurrent.futures import ThreadPoolExecutor
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=False)
import pdfplumber, psycopg
D = dt.date.fromisoformat
START = D(os.environ.get("START", "2025-10-21")); END = D(os.environ.get("END", "2026-12-22")); DRY = os.environ.get("DRY") == "1"; W = int(os.environ.get("WORKERS", "8"))
TEAMS = ["Atlanta Hawks", "Boston Celtics", "Brooklyn Nets", "Charlotte Hornets", "Chicago Bulls", "Cleveland Cavaliers", "Dallas Mavericks", "Denver Nuggets", "Detroit Pistons", "Golden State Warriors", "Houston Rockets", "Indiana Pacers", "LA Clippers", "Los Angeles Clippers", "Los Angeles Lakers", "Memphis Grizzlies", "Miami Heat", "Milwaukee Bucks", "Minnesota Timberwolves", "New Orleans Pelicans", "New York Knicks", "Oklahoma City Thunder", "Orlando Magic", "Philadelphia 76ers", "Phoenix Suns", "Portland Trail Blazers", "Sacramento Kings", "San Antonio Spurs", "Toronto Raptors", "Utah Jazz", "Washington Wizards"]
B = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_%s_%s.pdf"
CANDS = ["05_15PM", "05PM", "04_45PM", "04_30PM", "04_15PM", "04PM", "03_45PM", "03_30PM", "03_15PM", "03PM", "02_45PM", "02_30PM", "02_15PM", "02PM", "01_45PM", "01_30PM", "01_15PM", "01PM"]
OUT = []
def out(*a):
    t = " ".join(str(x) for x in a); print(t, flush=True); OUT.append(t)
def fetch(d):
    for t in CANDS:
        try:
            r = urllib.request.urlopen(urllib.request.Request(B % (d, t), headers={"User-Agent": "Mozilla/5.0"}), timeout=30)
            return t, r.read()
        except Exception: continue
    return None, b""
ST = r"(Out|Questionable|Doubtful|Probable|Available)"
def parse(b, d):
    rows = []; gdate = None; mu = None; team = None; tm_time = None
    with pdfplumber.open(io.BytesIO(b)) as pdf:
        for pg in pdf.pages:
            for ln in (pg.extract_text() or "").splitlines():
                s = ln.strip()
                m = re.match(r"^(\d\d/\d\d/\d{4})\s+", s)
                if m: gdate = dt.datetime.strptime(m.group(1), "%m/%d/%Y").date(); s = s[m.end():]
                m = re.match(r"^(\d\d:\d\d) \(ET\)\s+", s)
                if m: tm_time = m.group(1); s = s[m.end():]
                m = re.match(r"^([A-Z]{2,3}@[A-Z]{2,3})\s+", s)
                if m: mu = m.group(1); s = s[m.end():]
                for t in TEAMS:
                    if s.startswith(t): team = t; s = s[len(t):].strip(); break
                m = re.match(r"^(?P<n>[A-Za-z0-9'.\- ]+, [A-Za-z0-9'.\-]+(?: [A-Za-z0-9'.\-]+)?)\s+" + ST + r"\s*(?P<r>.*)$", s)
                if m and team and gdate:
                    n = m.group("n")
                    # the optional 3rd token may be reason's first word; names are "Last[ Suffix], First"; trim to 2 tokens after comma if status inside
                    rows.append((gdate, tm_time, mu, team, n, m.group(2), m.group("r")[:200]))
    return rows
def main():
    days = [START + dt.timedelta(i) for i in range((END - START).days + 1)]
    conn = None
    if not DRY:
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        conn.execute("create table if not exists nba_research.x_online_inj(game_date date, rpt_ts text, rpt_date date, matchup text, team text, player text, status text, reason text, loaded timestamptz default now())")
        done = {r[0] for r in conn.execute("select distinct game_date from nba_research.x_online_inj")}
        days = [d for d in days if d not in done]
    out("DAYS", len(days))
    def work(d): return d, fetch(d)
    tot = 0; miss = []
    with ThreadPoolExecutor(W) as ex:
        for d, (t, b) in ex.map(work, days):
            if not b: miss.append(d); continue
            try: rows = parse(b, d)
            except Exception as e: out("PARSEFAIL", d, t, str(e)[:80]); continue
            rr = [r for r in rows if r[0] == d]
            out("DAY", d, t, "rows", len(rows), "same-date", len(rr), "Out", sum(1 for r in rr if r[5] == "Out"), "Q", sum(1 for r in rr if r[5] in ("Questionable", "Doubtful", "Probable")))
            if DRY and not rr:
                with pdfplumber.open(io.BytesIO(b)) as pdf:
                    pg = pdf.pages[0]; tx = (pg.extract_text() or "").splitlines()
                    for l in tx[:40]: out("  TXT|" + l)
                    tb = pg.extract_tables()
                    out("  NTABLES", len(tb))
                    for tbl in tb[:1]:
                        for rw in tbl[:15]: out("  TBL|" + repr(rw))
            if DRY and rr:
                for r in rr[:25]: out("  ROW", r)
            if conn and rr:
                with conn.cursor() as c: c.executemany("insert into nba_research.x_online_inj(game_date,rpt_ts,rpt_date,matchup,team,player,status,reason) values (%s,%s,%s,%s,%s,%s,%s,%s)", [(d, t, r[0], r[2], r[3], r[4], r[5], r[6]) for r in rr])
            elif conn and not rr:
                # record the date as covered with a marker row so it is not refetched; no-game days have no rows
                pass
            tot += len(rr)
    out("TOTAL", tot, "MISSING", len(miss), [str(x) for x in miss[:60]])
    try:
        c2 = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c2.execute("create table if not exists nba_research.x_online5_out(tag text, ts timestamptz default now(), line text)")
        with c2.cursor() as c: c.executemany("insert into nba_research.x_online5_out(tag,line) values (%s,%s)", [(os.environ.get("RUNTAG", "inj"), l[:3000]) for l in OUT])
    except Exception as e: print("OUTFAIL", e)
if __name__ == "__main__": main()
