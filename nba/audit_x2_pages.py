#!/usr/bin/env python3
"""READ-ONLY check of the three live pages with the X2 switch (NBA). Prints status, versions, counts and errors only: never a link or a name.
Jon and Jessi are opened with ?nosave, so nothing is recorded as seen."""
import json, os, re, urllib.error, urllib.request
import psycopg
BASE = "https://%s.rodolfoaamattos.workers.dev"
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0"}), timeout=90) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return 0, type(e).__name__
def count(slips, k):
    out = {}
    for s in slips or []:
        out[s.get(k)] = out.get(s.get(k), 0) + 1
    return out
with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c:
    c.execute("SET default_transaction_read_only = on")
    print("R|SWITCH|", c.execute("SELECT config_json FROM nba_config.classification_config WHERE config_key='x2_live'").fetchone())
    toks = {}
    for w, k in (("jstacks", "friend_page"), ("jessiquinha", "jessi_page")):
        v = c.execute("SELECT config_json FROM nba_config.classification_config WHERE config_key=%s", (k,)).fetchone()[0]
        toks[w] = str((json.loads(v) if isinstance(v, str) else v)["token"])
        print("::add-mask::" + toks[w])
st, b = get(BASE % "alphadog-v2-nba-main-ui" + "/api/slips/high-hit")
d = json.loads(b) if st == 200 else {}
print("R|OWNER|", st, d.get("ok"), d.get("error"), "slips", count(d.get("generated_slips"), "source_key"), "cands", sorted({re.sub(r"_\d+.*$", "", str((s.get("final_slip") or {}).get("cand"))) for s in d.get("generated_slips") or []}))
for w, t in toks.items():
    st, b = get((BASE % w) + "/" + t)
    print("R|PAGE|", w, st, "x2 card in page", "x2Card" in b, "bytes", len(b))
    st, b = get((BASE % w) + "/" + t + "/data?nosave=1")
    try: d = json.loads(b)
    except Exception: d = {}
    print("R|DATA|", w, st, d.get("ok"), d.get("error"), d.get("version"), "date", d.get("date"), "slips", count(d.get("slips"), "app"), "x2", all(s.get("x2") for s in d.get("slips") or []),
          "save_on", d.get("save_on"), "history days", len(d.get("history") or []), "roi", (d.get("roi") or {}).get("total"), "units", {k: v.get("unit") for k, v in (d.get("units") or {}).items()})
    if w == "jstacks":
        st, b = get((BASE % w) + "/" + t + "/report-data"); d = json.loads(b) if st == 200 else {}
        print("R|REPORT|", st, d.get("ok"), d.get("error"), "rows", len(d.get("rows") or []))
