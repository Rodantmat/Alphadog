#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on nba_score): leg-by-leg parity of nba/final_books.py. One engine reference run (all history to max(DATES)),
then one as-of run per date (history strictly before the date + that date's live board only). Env: DATES."""
import os, sys, json, subprocess, collections, time
HERE = os.path.dirname(os.path.abspath(__file__))
DATES = os.environ.get("DATES", "2026-12-21").split(",")


def run(env):
    e = dict(os.environ); e.update(env); t = time.time()
    r = subprocess.run([sys.executable, "-u", os.path.join(HERE, "final_books.py")], env=e, capture_output=True, text=True, timeout=1500)
    print(f"PAR|run {env} rc {r.returncode} {time.time()-t:.0f}s", flush=True)
    if r.returncode: print(r.stderr[-3000:], flush=True); sys.exit(1)
    S = collections.defaultdict(list)
    for ln in r.stdout.splitlines():
        if ln.startswith("BOOK|"):
            j = json.loads(ln[5:]); S[(j["d"], j["book"])].append((j["src"], tuple(sorted((l["pid"], l["prop"], l["side"], float(l["line"])) for l in j["legs"]))))
        if ln.startswith("BOOKINFO"): print(ln)
    return S


ref = run(dict(REF="1", DATES=",".join(DATES)))
ok = True
for d in DATES:
    a = run(dict(D=d))
    for b in ("P4", "CAP6", "CAP10", "PPCORE"):
        R = ref.get((d, b), []); A = a.get((d, b), [])
        same = [x for x in A if x in R]
        legR = collections.Counter(l for _, ls in R for l in ls); legA = collections.Counter(l for _, ls in A for l in ls)
        inter = sum((legR & legA).values())
        exact = R == A
        ok &= exact
        print(f"PAR|{d}|{b}|ref {len(R)} asof {len(A)} identical slips {len(same)} | legs ref {sum(legR.values())} asof {sum(legA.values())} common {inter} | {'EXACT' if exact else 'MISMATCH'}", flush=True)
        if not exact:
            for x in [x for x in R if x not in A][:3]: print(f"PAR|{d}|{b}|only ref {x}")
            for x in [x for x in A if x not in R][:3]: print(f"PAR|{d}|{b}|only asof {x}")
print("PAR|RESULT|" + ("ALL EXACT" if ok else "MISMATCH"))
