"""READ-ONLY scrutiny battery T4/T5/T6 on the PRODUCTION cmap1 (stored weekly as-of sets, applied exactly as build_final_hp applies them) over every graded
board leg. Same loader rule as the equivalence test (board_scored baseline_hp + board_std_line + cal_truth). No caps, no tuning: it MEASURES.
Env: BT_FROM/BT_TO (default 2024-11-04 .. 2026-11-30 = days that have a set).
Prints BT| lines: BT|month, BT|bin, BT|cell (worst z), BT|bet prop x side, BT|app x side, BT|tier, BT|rare, BT|OVERALL."""
import os, sys, time as _time, datetime as _dt, numpy as np, pandas as pd, psycopg
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib; C = importlib.import_module(os.environ.get("BT_MOD", "calib_map_v1"))
A = os.environ.get("BT_FROM", "2024-11-04"); B = os.environ.get("BT_TO", "2026-11-30")
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT DISTINCT ON (b.game_date, b.app, b.player_id, b.prop, b.line, b.side) b.game_date, b.app, b.tier, b.prop, b.side, b.baseline_hp::float8 hp,
 b.line::float8 line, sl.line::float8 l0, t.won
FROM nba_score.board_scored b JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) AND b.baseline_hp IS NOT NULL
ORDER BY b.game_date, b.app, b.player_id, b.prop, b.line, b.side"""
rows = conn.execute("SELECT as_of_date, level, cell_key, theta, n_train FROM nba_score." + os.environ.get("BT_TAB", "calib_map_v1") + " WHERE formula_version=%s ORDER BY as_of_date, level, cell_key", (C.FORMULA_VERSION,)).fetchall()
by = defaultdict(list)
for a, lv, ck, th, n in rows: by[a].append((lv, ck, th, n))
sets = {a: C.cells_from_rows(v) for a, v in by.items()}
out = []
lo = pd.Timestamp(A).date(); end = pd.Timestamp(B).date()
while lo <= end:
    hi = min(end, lo + _dt.timedelta(days=9))
    for _try in range(4):
        try:
            p_ = pd.read_sql(SQL, conn, params=(lo, hi, list(C.FAM))); break
        except (psycopg.errors.AdminShutdown, psycopg.OperationalError) as e:
            print(f"BT|retry|{lo}|{_try}|{str(e)[:60]}", flush=True); _time.sleep(20 * (_try + 1)); conn = psycopg.connect(os.environ["DATABASE_URL"])
    else:
        raise SystemExit(f"BT|FAILED load {lo}")
    if len(p_):
        p_ = C.prepare(p_)
        p_["pc"] = C.apply_for_dates(sets, p_)
        p_["pr"] = p_.hp.values
        out.append(p_[["game_date", "app", "tier", "prop", "side", "lt", "pr", "pc", "won"]])
    lo = hi + _dt.timedelta(days=1)
df = pd.concat(out, ignore_index=True); del out
df["y"] = df.won.astype(float); df["m"] = pd.to_datetime(df.game_date).dt.strftime("%Y-%m")
print(f"BT|legs={len(df):,}|{df.game_date.min()}..{df.game_date.max()}", flush=True)
E = 1e-6
def ll(p, y): p = np.clip(p, E, 1 - E); return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
def br(p, y): return np.mean((p - y) ** 2)
# T4a monthly
for m, g in df.groupby("m"):
    print(f"BT|month|{m}|n={len(g):,}|ll_raw={ll(g.pr, g.y):.4f}|ll_cal={ll(g.pc, g.y):.4f}|brier_raw={br(g.pr, g.y):.4f}|brier_cal={br(g.pc, g.y):.4f}", flush=True)
print(f"BT|ALL|ll_raw={ll(df.pr, df.y):.5f}|ll_cal={ll(df.pc, df.y):.5f}|brier_raw={br(df.pr, df.y):.5f}|brier_cal={br(df.pc, df.y):.5f}", flush=True)
# T4b reliability + smooth ECE (40 quantile bins)
df["q"] = pd.qcut(df.pc, 40, labels=False, duplicates="drop")
g = df.groupby("q").agg(n=("y", "size"), s=("pc", "mean"), r=("y", "mean"))
ece = float((g.n * (g.s - g.r).abs()).sum() / g.n.sum())
print(f"BT|ECE40_cal={ece:.5f}", flush=True)
for lo_, hi_ in [(.0, .5), (.5, .55), (.55, .6), (.6, .65), (.65, .7), (.7, .75), (.75, .8), (.8, .85), (.85, 1.01)]:
    s = df[(df.pc >= lo_) & (df.pc < hi_)]
    if len(s): print(f"BT|bin|{lo_:.2f}-{hi_:.2f}|n={len(s):,}|stated={s.pc.mean():.4f}|real={s.y.mean():.4f}|gap={100*(s.y.mean()-s.pc.mean()):+.2f}pts|raw_gap={100*(s.y.mean()-s.pr.mean()):+.2f}", flush=True)
# T4c per cell prop x side x lt: |z| after multiplicity (Bonferroni over cells with n>=300)
cs = df.groupby(["prop", "side", "lt"]).apply(lambda g: pd.Series({"n": len(g), "s": g.pc.mean(), "r": g.y.mean(), "v": (g.pc * (1 - g.pc)).sum() / len(g) ** 2}), include_groups=False).reset_index()
cs = cs[cs.n >= 300].copy(); cs["z"] = (cs.r - cs.s) / np.sqrt(cs.v)
from math import erf, sqrt
cs["p"] = [1 - erf(abs(z) / sqrt(2)) for z in cs.z]
thr = 0.001 / len(cs)
bad = cs[cs.p < thr].sort_values("z", key=abs, ascending=False)
print(f"BT|cells n>=300: {len(cs)}|outside Bonferroni 99.9% band: {len(bad)}", flush=True)
for r in bad.head(15).itertuples(): print(f"BT|cell|{r.prop}|{r.side}|{r.lt}|n={int(r.n):,}|stated={r.s:.4f}|real={r.r:.4f}|gap={100*(r.r-r.s):+.2f}pts|z={r.z:+.1f}", flush=True)
# T5 bet population (stated >= .65)
bp = df[df.pc >= .65]
def table(keys, tag, floor=1000):
    for k, g in bp.groupby(keys):
        k = k if isinstance(k, tuple) else (k,)
        gap = 100 * (g.y.mean() - g.pc.mean())
        se = 100 * np.sqrt((g.pc * (1 - g.pc)).sum()) / len(g)
        fl = "rare/thin" if len(g) < floor else ("OK" if abs(gap) <= 1.5 else ("OK(within 2se)" if abs(gap) <= 2 * se else "VIOLATION"))
        print(f"BT|{tag}|{'|'.join(map(str, k))}|n={len(g):,}|stated={g.pc.mean():.4f}|real={g.y.mean():.4f}|gap={gap:+.2f}|se={se:.2f}|{fl}", flush=True)
table(["prop", "side"], "bet")
table(["app", "side"], "app")
table(["app", "prop"], "appprop")
table(["tier"], "tier")
table(["prop", "side", "lt"], "betlt", floor=300)
print("BT|OVERALL|done", flush=True)
