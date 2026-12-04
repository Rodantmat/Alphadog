"""AUDIT T3 for calib_map_v2 on EVERY stored weekly set (read-only, DB table only, no label load).
Monotonicity of the production apply (calib_map_v2.mono_prob) in z, for every cell, d in -3..3 step .5, z grid step .05 over [-6,6].
Reports violations separately for the data-supported range |z|<=4 (p .018-.982) and the unobserved tails |z|>4."""
import os, sys, json, numpy as np, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_map_v2 as C
conn = psycopg.connect(os.environ["DATABASE_URL"])
cur = conn.cursor()
cur.execute("SELECT DISTINCT as_of_date FROM nba_score.calib_map_v2 ORDER BY 1")
dates = [r[0] for r in cur.fetchall()]
zs = np.round(np.arange(-6, 6.0001, 0.05), 4)
ds = np.arange(-3, 3.0001, 0.5)
tot_in = tot_out = 0; worst_in = 0.0; worst_out = 0.0; cells_n = 0; bad_dates_in = 0
for D in dates:
    cur.execute("SELECT level, cell_key, theta, n_train FROM nba_score.calib_map_v2 WHERE as_of_date=%s", (D,))
    cells = C.cells_from_rows(cur.fetchall())
    v_in = v_out = 0
    for k, (th, n) in cells.items():
        cells_n += 1
        for dv in ds:
            p = C.mono_prob(np.tile(th, (len(zs), 1)), zs, np.full_like(zs, dv))
            dp = np.diff(p); mid = (zs[:-1] + zs[1:]) / 2
            ins = np.abs(mid) <= 4.0
            bi = dp[ins].min() if ins.any() else 0.0; bo = dp[~ins].min() if (~ins).any() else 0.0
            if bi < -1e-12: v_in += 1; worst_in = min(worst_in, float(bi))
            if bo < -1e-12: v_out += 1; worst_out = min(worst_out, float(bo))
    tot_in += v_in; tot_out += v_out; bad_dates_in += v_in > 0
    print(f"CM2T3|{D}|cells={len(cells)}|viol_in={v_in}|viol_out={v_out}", flush=True)
print(f"CM2T3|TOTAL|sets={len(dates)}|cells={cells_n}|viol_in(|z|<=4)={tot_in}|worst_in={worst_in:.2e}|viol_out(|z|>4)={tot_out}|worst_out={worst_out:.2e}|sets_with_in_viol={bad_dates_in}")
print(f"CM2T3|OVERALL_IN_RANGE|{'PASS' if tot_in == 0 else 'FAIL'}")
