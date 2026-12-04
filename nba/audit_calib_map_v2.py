"""AUDIT of nba/calib_map_v2.py (read-only). Prints CM2| lines with PASS/FAIL. Same three tests as audit_calib_map_v1.py, on the cmap2 module.
T1 DETERMINISM   for each sampled as-of date D: fit the set twice, the second time on a shuffled copy of the input rows -> theta identical; apply to D's own legs twice -> identical.
T2 AS-OF LEAK    permute the labels of every row with game_date >= D, refit through fit_asof -> theta must not change.
T3 MONOTONICITY  every cell's map must be non-decreasing in z over [-6, 6] at d in {-1, 0, +1} (cmap2 also at d in {-2, +2}: the hinge terms act beyond |d|=1).
T9 COVERAGE      number of cells per level and the n of the thinnest/fattest cell.
Env: CM_FROM, CM_TO (data range), CM_DATES (comma list of as-of dates; default 12 dates spread over the range)."""
import os, sys, numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_map_v2 as C
A = os.environ.get("CM_FROM", "2024-10-22"); B = os.environ.get("CM_TO", "2026-12-02")
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT DISTINCT ON (b.game_date, b.player_id, b.prop, b.line, b.side) b.game_date, b.prop, b.side, b.baseline_hp::float8 hp, b.line::float8 line, sl.line::float8 l0, t.won
FROM nba_score.board_scored b
JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) ORDER BY b.game_date, b.player_id, b.prop, b.line, b.side"""
parts = []
_wins = []
for _s in pd.date_range(A, B, freq="5D"):
    _wins.append((_s.date(), min(_s + pd.Timedelta(days=4), pd.Timestamp(B)).date()))
for per in _wins:
    lo, hi = per
    p_ = None
    for _try in range(6):
        try:
            p_ = pd.read_sql(SQL, conn, params=(lo, hi, list(C.FAM))); break
        except Exception as e:
            print(f"CM2|retry|{per}|{_try}|{type(e).__name__}", flush=True)
            try: conn.close()
            except Exception: pass
            conn = psycopg.connect(os.environ["DATABASE_URL"])
    if p_ is None: raise SystemExit("load failed")
    if len(p_): parts.append(p_)
    print(f"CM2|load|{per}|{len(p_):,}", flush=True)
df = C.prepare(pd.concat(parts, ignore_index=True)); del parts
df["gd"] = pd.to_datetime(df.game_date)
days = sorted(df.gd.unique())
if os.environ.get("CM_DATES"):
    dates = [pd.Timestamp(x) for x in os.environ["CM_DATES"].split(",")]
else:
    pick = np.linspace(len(days) * 0.12, len(days) - 3, 12).astype(int); dates = [pd.Timestamp(days[i]) for i in pick]
print(f"CM2|rows|{len(df):,}|dates={[str(d.date()) for d in dates]}", flush=True)
ok_all = True
zs = np.linspace(-6, 6, 241)
for D in dates:
    tr = df[df.gd < D]
    a = C.fit_set(tr)
    b = C.fit_set(tr.sample(frac=1.0, random_state=11))
    keys = sorted(a, key=str)
    t1 = max(float(np.abs(a[k][0] - b[k][0]).max()) for k in keys) if set(a) == set(b) else float("inf")
    te = df[df.gd == D].head(5000)
    p1 = C.apply_set(a, te); p2 = C.apply_set(b, te); t1b = float(np.abs(p1 - p2).max()) if len(te) else 0.0
    f1 = t1 == 0.0 and t1b == 0.0
    dd = df.copy(); m = dd.gd >= D
    rng = np.random.default_rng(5); dd.loc[m, "won"] = rng.permutation(dd.loc[m, "won"].values)
    c = C.fit_asof(dd, D)
    t2 = max(float(np.abs(a[k][0] - c[k][0]).max()) for k in keys) if set(a) == set(c) else float("inf")
    f2 = t2 == 0.0
    viol = 0; worst = 0.0
    for k in keys:
        th = a[k][0]
        for dv in (-2.0, -1.0, 0.0, 1.0, 2.0):
            p = C.mono_prob(np.tile(th, (len(zs), 1)), zs, np.full_like(zs, dv))
            dn = np.diff(p).min()
            if dn < -1e-12: viol += 1; worst = min(worst, float(dn))
    ns = sorted(v[1] for v in a.values())
    lv = pd.Series([k[0] for k in a]).value_counts().sort_index().to_dict()
    print(f"CM2|D={D.date()}|train={len(tr):,}|cells={len(a)}|per_level={lv}|n_min={ns[0]}|n_max={ns[-1]}|T1_theta_diff={t1:.1e}|T1_pred_diff={t1b:.1e}|T1={'PASS' if f1 else 'FAIL'}|T2_leak_diff={t2:.1e}|T2={'PASS' if f2 else 'FAIL'}|T3_violations={viol}|worst_dp={worst:.2e}", flush=True)
    ok_all &= f1 and f2 and viol == 0
print(f"CM2|OVERALL|{'PASS' if ok_all else 'FAIL'}|T1 determinism, T2 as-of leak, T3 monotone (projected map)")
