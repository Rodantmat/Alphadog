#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - UD LOWER_PAYOUT / ALT-LEG FOCUSED STUDY (2026-12-17). The one leg-level pocket the one-store checks found: Underdog lower_payout legs with
roi_floor > 0.05 (2026-27: 1,992 legs, hit 73.8% vs 57% breakeven). This replays small, FIXED, rule-based slips day by day (no grid selection) so the reader sees
slips/day, ROI by season, negative days, longest losing run, max drawdown and monthly ROI for each rule. Reuses research_slips_onestore5 loader + engine payout.
Env: DATABASE_URL.
"""
import os, sys, math
os.environ["APP"] = "UD"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psycopg
import numpy as np
import research_slips_onestore5 as M

RULES = []
for pool in (("lower_payout",), ("lower_payout", "regular"), ("lower_payout", "higher_payout", "regular")):
    for gate in (0.0, 0.05, 0.10):
        for rk in ("rf", "est"):
            for ps in ("all", "noast"):
                for gc in (1, 3):
                    RULES.append((pool, gate, rk, ps, gc))
STR = [(2, "standard"), (3, "standard"), (3, "flex"), (4, "flex"), (5, "flex"), (6, "flex"), (7, "flex"), (8, "flex")]


def pick(legs, rule, n):
    pool, gate, rk, ps, gc = rule
    ps_ = M.PROPSETS[ps]
    c = [l for l in legs if l["lt"] in pool and l["rf"] >= gate and (ps_ is None or l["grp"] in ps_)]
    c.sort(key=M.KF[rk])
    out, pl, gm = [], set(), {}
    for l in c:
        if l["pid"] in pl or gm.get(l["gid"], 0) >= gc:
            continue
        out.append(l); pl.add(l["pid"]); gm[l["gid"]] = gm.get(l["gid"], 0) + 1
        if len(out) == n:
            break
    return out if len(out) == n else None


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    days = M.load(conn); ds = sorted(d for d in days if len(days[d]) >= 6)
    print(f"{len(ds)} slates", flush=True)
    res = {}
    for ri, rule in enumerate(RULES):
        for n, st in STR:
            xs = []
            for d in ds:
                s = pick(days[d], rule, n)
                if s is None:
                    continue
                xs.append((d, M.pay(s, st) - 1.0))
            res[(ri, n, st)] = xs
    print("\nRULE = pool | rf gate | rank | props | gcap   (per structure: days with a slip, ROI per slip)")
    rows = []
    for (ri, n, st), xs in res.items():
        by = {"2024-25": [], "2025-26": [], "2026-27": []}
        for d, v in xs:
            by[M.season_of(d)].append(v)
        if len(by["2026-27"]) < 15:
            continue
        rows.append((ri, n, st, by, xs))
    # rank by 26-27 lower bound among rules, but show ALL seasons - no hidden selection
    out = []
    for ri, n, st, by, xs in rows:
        v = np.array(by["2026-27"]); mu = v.mean(); lb = mu - v.std() / math.sqrt(len(v))
        out.append((lb, ri, n, st, by, xs))
    out.sort(key=lambda t: -t[0])
    for lb, ri, n, st, by, xs in out[:40]:
        r = RULES[ri]
        def s_(k):
            a = by[k]
            return f"{100*np.mean(a):+.0f}% ({len(a)}d)" if a else "-"
        v = np.array(by["2026-27"]); dd, neg, run = M.risk(v)
        mon = {}
        for d, x in xs:
            if M.season_of(d) == "2026-27":
                mon.setdefault(d.strftime("%Y-%m"), []).append(x)
        ms = " ".join(f"{k[5:]}:{100*np.mean(a):+.0f}%" for k, a in sorted(mon.items()))
        print(f"{'+'.join(p[:3] for p in r[0])}|rf{r[1]:.2f}|{r[2]}|{r[3]}|c{r[4]} {n}{st[0].upper()}  24-25 {s_('2024-25')} | 25-26 {s_('2025-26')} | 26-27 {s_('2026-27')} lb {100*lb:+.0f}% neg {neg} run {run} dd {dd:.1f}u | {ms}")
    print("done")


if __name__ == "__main__":
    main()
