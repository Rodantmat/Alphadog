"""STRONG-LEG TAIL TEST (read-only). Owner 2026-12-04 19:50 PT: a leg's ROI is its individual POTENTIAL (hit rate x its own multiplier - 1), not a single bet;
the question is whether the legs we call strong really are strong. For every (app, line_type) and each bucket of ESTIMATED MARGIN over the leg's own
break-even (est hit - break-even, in points) it prints n, estimated hit, REAL hit, real margin, realised return at the stored price (basis 0.56 for standard
legs) and at the best-structure price (basis 0.542 = 5/6-pick Flex; PrizePicks / Underdog legs priced off the flat basis only). Also per-day top-K legs
by estimated ROI (K 3, 5, 10, 20) per app. Window RT_FROM..RT_TO (default 2025-04-01..2026-12-02; the fits are as-of, so every day is out-of-sample).
Lines: RT5|MARGIN|app|lt|bucket|n|est|real|margin|ret_stored|ret_best|se_ret   RT5|TOPK|app|K|days|n|est|real|ret_stored|ret_best|se_ret   RT5|DONE
"""
import os, math, time, collections, psycopg
A = os.environ.get("RT_FROM", "2025-04-01"); B = os.environ.get("RT_TO", "2026-12-02")
BEST = float(os.environ.get("RT_BEST", "0.542")); STD = 0.56
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)

def q(sql, args=()):
    for t in range(4):
        try:
            with conn.cursor() as c:
                c.execute(sql, args); return c.fetchall()
        except Exception as e:
            print(f"RT5|retry|{type(e).__name__}", flush=True); time.sleep(10)
            globals()["conn"] = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")

months = [r[0] for r in q("SELECT DISTINCT to_char(game_date,'YYYY-MM') FROM nba_score.board_roi_v2 WHERE game_date BETWEEN %s AND %s ORDER BY 1", (A, B))]
BUCK = [(-1, -0.05, "a<-5"), (-0.05, 0.0, "b-5..0"), (0.0, 0.02, "c0..2"), (0.02, 0.04, "d2..4"), (0.04, 0.06, "e4..6"), (0.06, 0.10, "f6..10"), (0.10, 9, "g>=10")]
# accumulators: [n, sum est, sum won, sum ret_stored, sum ret_stored^2, sum ret_best, sum ret_best^2, sum margin_real]
M = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
T = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, set()])
for mo in months:
    import calendar
    _y, _m = int(mo[:4]), int(mo[5:7])
    lo, hi = f"{mo}-01", f"{mo}-{calendar.monthrange(_y, _m)[1]:02d}"
    rows = q("""SELECT r.game_date, r.app, COALESCE(r.line_type,'na'), r.hit_rate_est::float8, r.breakeven::float8, r.mult::float8, r.roi::float8, t.won::int
                FROM nba_score.board_roi_v2 r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
                WHERE r.game_date BETWEEN %s AND %s AND r.game_date BETWEEN %s AND %s AND r.hit_rate_est IS NOT NULL AND r.mult IS NOT NULL AND r.breakeven IS NOT NULL""", (lo, hi, A, B))
    byday = collections.defaultdict(list)
    for gd, app, lt, est, be, mult, roi, won in rows:
        flat = app in ("prizepicks", "underdog")           # priced off the flat 0.56 basis: re-price at the best structure
        mult_best = mult * (STD / BEST) if flat else mult
        rs, rb = won * mult - 1, won * mult_best - 1
        be_best = be * (BEST / STD) if flat else be
        mg = est - be
        for l, h, name in BUCK:
            if l <= mg < h:
                for key in ((app, lt, name), (app, "ALL", name)):
                    v = M[key]; v[0] += 1; v[1] += est; v[2] += won; v[3] += rs; v[4] += rs * rs; v[5] += rb; v[6] += rb * rb; v[7] += won - be
                break
        byday[(gd, app)].append((roi, est, won, rs, rb))
    for (gd, app), L in byday.items():
        L.sort(key=lambda x: -x[0])
        for K in (3, 5, 10, 20):
            v = T[(app, K)]
            for roi, est, won, rs, rb in L[:K]:
                v[0] += 1; v[1] += est; v[2] += won; v[3] += rs; v[4] += rs * rs; v[5] += rb; v[6] += rb * rb
            v[7].add(gd)
    print(f"RT5|month|{mo}|rows={len(rows):,}", flush=True)

def se(n, s, ss):
    return math.sqrt(max(0.0, ss / n - (s / n) ** 2) / n) if n > 1 else float("nan")
for k in sorted(M):
    v = M[k]; n = v[0]
    if n < 200: continue
    print(f"RT5|MARGIN|{k[0]}|{k[1]}|{k[2]}|n={n:,}|est={v[1]/n:.4f}|real={v[2]/n:.4f}|margin_real={100*v[7]/n:+.2f}pts|ret_stored={100*v[3]/n:+.2f}%|ret_best={100*v[5]/n:+.2f}%|se_ret={100*se(n, v[3], v[4]):.2f}", flush=True)
for k in sorted(T):
    v = T[k]; n = v[0]
    if n < 50: continue
    print(f"RT5|TOPK|{k[0]}|K={k[1]}|days={len(v[7])}|n={n:,}|est={v[1]/n:.4f}|real={v[2]/n:.4f}|ret_stored={100*v[3]/n:+.2f}%|ret_best={100*v[5]/n:+.2f}%|se_ret={100*se(n, v[3], v[4]):.2f}", flush=True)
print("RT5|DONE", flush=True)
