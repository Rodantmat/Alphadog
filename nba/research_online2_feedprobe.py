#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - probe free public feeds from a GitHub Actions runner: status, size, latency, and a few key fields.
Never prints any key. Used by AGENT_ONLINE_LOG round 2 (feed proposal for blowout/pace and late lineup/injury checks)."""
import os, time, json, urllib.request, urllib.error
UA = {"User-Agent": "Mozilla/5.0 (research probe)", "Accept": "application/json,text/html,*/*"}
def get(url, n=300):
    t = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25)
        b = r.read(); return r.status, len(b), time.time() - t, b, dict(r.headers)
    except urllib.error.HTTPError as e: return e.code, 0, time.time() - t, b"", {}
    except Exception as e: return str(e)[:80], 0, time.time() - t, b"", {}
def show(name, url, fn=None):
    st, n, dt, b, h = get(url)
    extra = ""
    if fn and n:
        try: extra = fn(b, h)
        except Exception as e: extra = "parse_err " + str(e)[:80]
    print(f"FEED|{name}|status={st}|bytes={n}|sec={dt:.1f}|{extra}", flush=True)
def espn_sb(b, h):
    j = json.loads(b); ev = j.get("events", []); o = []
    for e in ev[:3]:
        c = e["competitions"][0]; od = (c.get("odds") or [{}])[0]
        o.append(f"{e['shortName']} spread={od.get('details')} ou={od.get('overUnder')} status={e['status']['type']['name']}")
    return f"events={len(ev)}; " + " | ".join(o)
def espn_inj(b, h):
    j = json.loads(b); t = j.get("injuries", []); n = sum(len(x.get("injuries", [])) for x in t)
    s = ""
    for x in t[:1]:
        for i in x.get("injuries", [])[:2]: s += f"{i['athlete']['displayName']}:{i['status']}:{i.get('date')} "
    return f"teams={len(t)} injuries={n} sample={s}"
def nba_odds(b, h):
    j = json.loads(b); g = j.get("games", []); return f"games={len(g)} keys={list(g[0].keys())[:6] if g else ''}"
def nba_sb(b, h):
    j = json.loads(b); g = j["scoreboard"]["games"]; return f"date={j['scoreboard']['gameDate']} games={len(g)} sample={g[0]['gameStatusText'] if g else ''}"
def txt(b, h): return b[:120].decode("utf8", "ignore").replace("\n", " ")
show("espn_scoreboard", "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard", espn_sb)
show("espn_injuries", "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries", espn_inj)
show("nba_cdn_odds", "https://cdn.nba.com/static/json/liveData/odds/odds_todaysGames.json", nba_odds)
show("nba_cdn_scoreboard", "https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json", nba_sb)
show("nba_official_injury_page", "https://official.nba.com/nba-injury-report-2025-26-season/", lambda b, h: f"has_pdf_links={b.count(b'Injury-Report_')}")
show("nba_injury_pdf_sample", "https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-21_05_00PM.pdf", lambda b, h: f"magic={b[:5]}")
show("rotowire_lineups", "https://www.rotowire.com/basketball/nba-lineups.php", lambda b, h: f"has_lineup_marker={b.count(b'lineup__')}")
show("covers_matchups", "https://www.covers.com/sports/nba/matchups", lambda b, h: f"has_spread={b.count(b'spread')}")
show("fantasypros_inj", "https://www.fantasypros.com/nba/injury-news.php", lambda b, h: f"len={len(b)}")
key = os.environ.get("ODDS_API_KEY")
if key:
    st, n, dt, b, h = get(f"https://api.the-odds-api.com/v4/sports/basketball_nba/events?apiKey={key}")
    try: ev = json.loads(b); print(f"FEED|the_odds_api_events(free call)|status={st}|events={len(ev)}|first_commence={ev[0]['commence_time'] if ev else None}|remaining={h.get('x-requests-remaining')}|used={h.get('x-requests-used')}", flush=True)
    except Exception as e: print("FEED|the_odds_api_events|err", str(e)[:60])
else: print("FEED|the_odds_api|no key in env")
