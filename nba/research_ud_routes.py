#!/usr/bin/env python3
"""RESEARCH (owner 2026-12-05, placement page): READ-ONLY. Underdog web app - load the webpack runtime's full chunk map, fetch every
chunk and list URL query parameters the app reads (URLSearchParams / searchParams.get / query-string keys) and route literals, so we
know whether a link can pre-fill a Pick'em entry in the browser. Writes nothing."""
import re, sys, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36", "Accept": "*/*"}
def get(u, t=40):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r: return r.status, r.read(12_000_000).decode("utf-8", "replace")
    except Exception as e: return None, str(e)[:120]
ROOT = "https://app.underdogsports.com/"
st, html = get(ROOT)
srcs = [urllib.parse.urljoin(ROOT, s) for s in re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', html)]
print("entry scripts:", srcs, flush=True)
rt = next((s for s in srcs if "runtime" in s), None)
_, rjs = get(rt)
base = rt.rsplit("/", 1)[0] + "/"
maps = re.findall(r"\{((?:\d+:\"[^\"]+\",?)+)\}", rjs)
names, hashes = {}, {}
for m in maps:
    d = dict(re.findall(r"(\d+):\"([^\"]+)\"", m))
    if all(re.fullmatch(r"[0-9a-f]{16,20}", v) for v in list(d.values())[:20]): hashes.update(d)
    else: names.update(d)
print("chunk names", len(names), "hashes", len(hashes), flush=True)
urls = [base + (names.get(k, k)) + "." + h + ".js" for k, h in hashes.items()] + srcs
print("chunks to scan", len(urls), flush=True)
keys, routes, hits = {}, set(), []
PAT = [re.compile(r"searchParams\.get\(\s*[\"'`]([^\"'`]{2,40})"), re.compile(r"\.get\(\s*[\"'`]([a-z_A-Z]{3,40})[\"'`]\s*\)"),
       re.compile(r"[?&]([a-zA-Z_]{3,40})=\$\{"), re.compile(r"new URLSearchParams\(([^)]{0,80})\)")]
for i, u in enumerate(urls):
    s, js = get(u, 60)
    if s != 200: continue
    nm = u.rsplit("/", 1)[-1]
    for p in PAT:
        for m in p.finditer(js): keys.setdefault(m.group(1), set()).add(nm[:50])
    for m in re.finditer(r"[\"'`](/(?:pick-em|pickem|entry|entries|share|tail|lobby|p/)[^\"'`]{0,100})[\"'`]", js): routes.add(m.group(1))
    for kw in ("selectedOptions", "prefill", "preselect", "addPick", "add_pick", "optionIds", "option_ids", "overUnderOptionId", "shareEntry", "shared_entry", "copyEntry", "tailEntry", "entrySlip", "pickSlip"):
        for m in re.finditer(kw, js):
            hits.append(f"[{kw}] {nm[:40]}: ..." + js[max(0, m.start() - 220): m.end() + 220].replace("\n", " ") + "...")
            break
print("\nQUERY / PARAM KEYS READ BY THE APP:")
for k in sorted(keys): print("  ", k, sorted(keys[k])[:3])
print("\nROUTES:")
for r in sorted(routes): print("  ", r)
print("\nKEYWORD CONTEXTS:")
for h in hits[:80]: print(h[:700])
print("DONE")
