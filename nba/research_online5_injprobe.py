#!/usr/bin/env python3
"""RESEARCH probe: can official NBA injury-report PDFs be fetched from Actions (and for which timestamps)? Read-only, no DB."""
import subprocess, sys, urllib.request, io
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pypdf"], check=False)
from pypdf import PdfReader
B = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_%s_%s.pdf"
def get(d, t):
    try:
        r = urllib.request.urlopen(urllib.request.Request(B % (d, t), headers={"User-Agent": "Mozilla/5.0"}), timeout=30)
        return r.status, r.read()
    except Exception as e: return str(e)[:60], b""
tests = [("2026-12-20", "05PM"), ("2026-12-20", "05_30PM"), ("2026-11-10", "05PM"), ("2026-10-25", "05PM"), ("2026-12-21", "04PM"), ("2026-12-21", "06PM"),
         ("2025-12-04", "05PM"), ("2025-11-10", "05PM"), ("2026-04-10", "05PM"), ("2025-10-28", "05PM")]
first = True
for d, t in tests:
    s, b = get(d, t); print("PROBE", d, t, s, len(b), flush=True)
    if b and first:
        first = False
        txt = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages)
        print("PAGES", len(PdfReader(io.BytesIO(b)).pages)); print("\n".join("TXT|" + l for l in txt.splitlines()[:60]))
d = "2026-12-20"; ok = []
for h in range(1, 13):
    for m in ("", "_15", "_30", "_45"):
        for ap in ("AM", "PM"):
            t = "%02d%s%s" % (h, m, ap); s, b = get(d, t)
            if b: ok.append(t)
print("GRID", d, ok)
