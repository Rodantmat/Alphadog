"""READ-ONLY diagnosis of the Under-side app gaps seen in the battery (bet population pc>=.65). Same loader/apply as research_calib_battery_v1.
Prints DG| lines: Under by app x signed deviation bucket d, by app x prop, by month, and by pc bin; Over for contrast."""
import os, sys, time as _time, datetime as _dt, numpy as np, pandas as pd, psycopg
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_map_v1 as C
A = os.environ.get("BT_FROM", "2024-11-04"); B = os.environ.get("BT_TO", "2026-11-30")
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT DISTINCT ON (b.game_date, b.app, b.player_id, b.prop, b.line, b.side) b.game_date, b.app, b.tier, b.prop, b.side, b.baseline_hp::float8 hp,
 b.line::float8 line, sl.line::float8 l0, t.won
FROM nba_score.board_scored b JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) AND b.baseline_hp IS NOT NULL
ORDER BY b.game_date, b.app, b.player_id, b.prop, b.line, b.side"""
rows = conn.execute("SELECT as_of_date, level, cell_key, theta, n_train FROM nba_score.calib_map_v1 WHERE formula_version=%s ORDER BY as_of_date, level, cell_key", (C.FORMULA_VERSION,)).fetchall()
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
            print(f"DG|retry|{lo}|{_try}", flush=True); _time.sleep(20 * (_try + 1)); conn = psycopg.connect(os.environ["DATABASE_URL"])
    else:
        raise SystemExit(f"DG|FAILED load {lo}")
    if len(p_):
        p_ = C.prepare(p_)
        p_["pc"] = C.apply_for_dates(sets, p_)
        p_["pr"] = p_.hp.values
        p_["dd"] = (p_.line.values - p_.l0.values) / np.sqrt(np.maximum(p_.l0.values, 1))
        out.append(p_[["game_date", "app", "tier", "prop", "side", "pr", "pc", "won", "dd", "line", "l0"]])
    lo = hi + _dt.timedelta(days=1)
df = pd.concat(out, ignore_index=True); del out
df["y"] = df.won.astype(float); df["m"] = pd.to_datetime(df.game_date).dt.strftime("%Y-%m")
bp = df[df.pc >= .65].copy()
bp["db"] = pd.cut(bp.dd, [-99, -1, -.25, .25, 1, 99], labels=["d<-1", "-1..-.25", "~0", ".25..1", "d>1"])
def row(tag, k, g, floor=300):
    if len(g) < floor: return
    gap = 100 * (g.y.mean() - g.pc.mean()); se = 100 * np.sqrt((g.pc * (1 - g.pc)).sum()) / len(g)
    print(f"DG|{tag}|{'|'.join(map(str, k))}|n={len(g):,}|stated={g.pc.mean():.4f}|real={g.y.mean():.4f}|gap={gap:+.2f}|se={se:.2f}|rawgap={100*(g.y.mean()-g.pr.mean()):+.2f}", flush=True)
big = ["fanduel", "bovada", "betrivers", "underdog", "novig", "williamhill_us", "prizepicks", "fanatics", "betmgm", "sleeper"]
print(f"DG|legs={len(df):,}|bet_pop={len(bp):,}", flush=True)
for side in ["Under", "Over"]:
    s = bp[bp.side == side]
    for (app, db), g in s[s.app.isin(big)].groupby(["app", "db"], observed=True): row("app_d_" + side, (app, db), g)
for (app, prop), g in bp[(bp.side == "Under") & bp.app.isin(["bovada", "betrivers", "underdog", "novig", "williamhill_us", "fanduel"])].groupby(["app", "prop"]): row("app_prop_Under", (app, prop), g, 500)
for (app, m), g in bp[(bp.side == "Under") & bp.app.isin(["bovada", "underdog", "fanduel"])].groupby(["app", "m"]): row("app_month_Under", (app, m), g, 300)
bp["pb"] = pd.cut(bp.pc, [.65, .7, .75, .8, .85, .9, 1.01])
for (side, pb), g in bp.groupby(["side", "pb"], observed=True): row("pcbin", (side, pb), g, 300)
for (tier, side), g in bp.groupby(["tier", "side"]): row("tier_side", (tier, side), g, 300)
print("DG|done", flush=True)
