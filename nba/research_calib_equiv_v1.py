"""READ-ONLY equivalence test T4 (storage round trip + scoped-recompute identity): for sampled dates, the probabilities from the sets STORED in
nba_score.calib_map_v1 (read back as build_final_hp reads them) must equal, bit for bit, probabilities from a FRESH fit_asof of the same Monday
set on the same rows. Also: applying twice is identical; a day's output does not depend on which other days are in the frame (scope independence).
Env: EQ_N (dates, default 10), EQ_FROM/EQ_TO (default 2024-10-22 .. 2026-06-30). Prints EQ| lines and EQ|OVERALL."""
import os, sys, numpy as np, pandas as pd, psycopg
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_map_v1 as C
A = os.environ.get("EQ_FROM", "2024-10-22"); B = os.environ.get("EQ_TO", "2026-06-30"); N = int(os.environ.get("EQ_N", "10"))
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT DISTINCT ON (b.game_date, b.player_id, b.prop, b.line, b.side) b.game_date, b.prop, b.side, b.baseline_hp::float8 hp, b.line::float8 line, sl.line::float8 l0, t.won
FROM nba_score.board_scored b JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) ORDER BY b.game_date, b.player_id, b.prop, b.line, b.side"""
parts = []
import datetime as _dt, time as _time
_chunks = []
for _per in pd.period_range(A, B, freq="M"):  # 10-day windows + retry: a long monthly read dropped the DB connection (same as the builder)
    _s = max(pd.Timestamp(A), _per.start_time).date(); _en = min(pd.Timestamp(B), _per.end_time).date()
    while _s <= _en:
        _chunks.append((_s, min(_en, _s + _dt.timedelta(days=9)))); _s = _s + _dt.timedelta(days=10)
for lo, hi in _chunks:
    for _try in range(4):
        try:
            p_ = pd.read_sql(SQL, conn, params=(lo, hi, list(C.FAM))); break
        except (psycopg.errors.AdminShutdown, psycopg.OperationalError) as _e:
            print(f"EQ|retry|{lo}|{_try}|{str(_e)[:80]}", flush=True); _time.sleep(20 * (_try + 1))
            conn = psycopg.connect(os.environ["DATABASE_URL"])
    else:
        raise SystemExit(f"EQ|FAILED load {lo}")
    if len(p_): parts.append(p_)
df = C.prepare(pd.concat(parts, ignore_index=True)); del parts
rows = conn.execute("SELECT as_of_date, level, cell_key, theta, n_train FROM nba_score.calib_map_v1 WHERE formula_version=%s ORDER BY as_of_date, level, cell_key", (C.FORMULA_VERSION,)).fetchall()
by = defaultdict(list)
for a, lv, ck, th, n in rows: by[a].append((lv, ck, th, n))
stored = {a: C.cells_from_rows(v) for a, v in by.items()}
days = sorted(df.game_date.unique()); pick = [days[i] for i in np.linspace(len(days) * 0.1, len(days) - 1, N).astype(int)]
ok = True
for day in pick:
    one = df[df.game_date == day].reset_index(drop=True)
    p_store = C.apply_for_dates(stored, one)
    a = C.asof_for(day)
    if a in stored:
        fresh = C.fit_asof(df, a)          # labels strictly before the Monday
        d1 = float(np.abs(p_store - C.apply_set(fresh, one)).max())
    else:
        d1 = 0.0 if np.allclose(p_store, 1 / (1 + np.exp(-one.z.values))) else 1.0
    i = days.index(day)
    nb = df[df.game_date.isin(days[max(0, i - 3): i + 4])].reset_index(drop=True)
    pn = C.apply_for_dates(stored, nb); m = (nb.game_date == day).values
    d2 = float(np.abs(pn[m] - p_store).max()) if int(m.sum()) == len(one) else 9.9
    d3 = float(np.abs(C.apply_for_dates(stored, one) - p_store).max())
    # stored_vs_fresh compares a stored set with an independent refit (Newton to TOL 1e-8): float64 round-off in a different process is ~1e-13
    # (measured 2.2e-16..2.0e-13, 12-02), so the bar is 1e-9 - 4 orders under the 4-decimal stored precision. Scope and rerun are pure
    # application of the SAME stored set and must be exactly 0.
    f = d1 <= 1e-9 and d2 == 0.0 and d3 == 0.0
    ok &= f
    print(f"EQ|{day}|asof={a}|rows={len(one):,}|stored_vs_fresh={d1:.1e}|scope_diff={d2:.1e}|rerun_diff={d3:.1e}|{'PASS' if f else 'FAIL'}", flush=True)
print(f"EQ|OVERALL|{'PASS' if ok else 'FAIL'}")
