"""T4 WALK-FORWARD of the PRODUCTION calibrator (nba/calib_map_v1.py: fit_asof + apply_set incl. the monotone projection), monthly, as-of the month start.
Same data/SQL as proto6. Prints CW1| lines: per-month ll, ALL, calibration bins, prop x side top-bin gaps, line-type gaps, per-prop ll. Read-only."""
import os, sys, numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_map_v1 as C
A = os.environ.get("CP_FROM", "2024-10-22"); B = os.environ.get("CP_TO", "2026-06-30")
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT DISTINCT ON (b.game_date, b.player_id, b.prop, b.line, b.side) b.game_date, b.prop, b.side, b.baseline_hp::float8 hp, b.line::float8 line, sl.line::float8 l0, t.won
FROM nba_score.board_scored b JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) ORDER BY b.game_date, b.player_id, b.prop, b.line, b.side"""
parts = []
for per in pd.period_range(A, B, freq="M"):
    lo = max(pd.Timestamp(A), per.start_time).date(); hi = min(pd.Timestamp(B), per.end_time).date()
    p_ = pd.read_sql(SQL, conn, params=(lo, hi, list(C.FAM)))
    if len(p_):
        for c in ("hp", "line", "l0"): p_[c] = p_[c].astype("float32")
        parts.append(p_)
    print(f"CW1|load|{per}|{len(p_):,}", flush=True)
df = C.prepare(pd.concat(parts, ignore_index=True)); del parts
df["mon"] = pd.to_datetime(df.game_date).dt.to_period("M")
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
out = []
for m in sorted(df.mon.unique())[1:]:
    te = df[df.mon == m].copy()
    if (df.mon < m).sum() < 100000: continue
    cells = C.fit_asof(df, m.start_time.date())
    te["pc"] = C.apply_set(cells, te); out.append(te)
    print(f"CW1|month={m}|test={len(te):,}|cells={len(cells)}|ll_raw={ll(te.hp.values, te.won.values):.5f}|ll_cal={ll(te.pc.values, te.won.values):.5f}", flush=True)
r = pd.concat(out)
print(f"CW1|ALL|n={len(r):,}|ll_raw={ll(r.hp.values, r.won.values):.5f}|ll_cal={ll(r.pc.values, r.won.values):.5f}|brier_cal={np.mean((r.pc-r.won)**2):.5f}", flush=True)
for lab, col in (("raw", "hp"), ("cal", "pc")):
    for lo, hi in ((0.0, 0.4), (0.4, 0.5), (0.5, 0.55), (0.55, 0.6), (0.6, 0.65), (0.65, 0.7), (0.7, 0.8), (0.8, 1.01)):
        d = r[(r[col] >= lo) & (r[col] < hi)]
        if len(d): print(f"CW1|{lab}_bin|{lo}-{hi}|n={len(d):,}|stated={d[col].mean():.4f}|real={d.won.mean():.4f}|gap={d.won.mean()-d[col].mean():+.4f}")
for (p, s), d in r.groupby(["prop", "side"]):
    dc = d[d.pc >= .65]
    print(f"CW1|PS|{p}|{s}|n={len(d):,}|n_top={len(dc)}|gap_top={(dc.won.mean()-dc.pc.mean()) if len(dc) else float('nan'):+.4f}|ll_cal={ll(d.pc.values,d.won.values):.4f}|ll_raw={ll(d.hp.values,d.won.values):.4f}")
for k, d in r.groupby("lt"):
    dc = d[d.pc >= .65]; print(f"CW1|lt|{k}|n={len(d):,}|n_top={len(dc)}|gap_top={(dc.won.mean()-dc.pc.mean()) if len(dc) else float('nan'):+.4f}|ll_cal={ll(d.pc.values,d.won.values):.4f}")
print("CW1|DONE")
