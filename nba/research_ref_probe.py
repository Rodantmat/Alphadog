#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) probe: does official.nba.com get-game-officials return past-season dates? Prints RP| lines only; writes nothing."""
import urllib.request, json
for d in ["2025-12-20", "2025-03-15", "2025-01-10", "2024-12-20", "2024-11-15"]:
    u = "https://official.nba.com/wp-json/api/v1/get-game-officials?date=" + d
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=30).read().decode()
        print("RP|%s|len=%d|%s" % (d, len(raw), raw[:300].replace("\n", " ")), flush=True)
    except Exception as e:
        print("RP|%s|ERR|%s" % (d, e), flush=True)
