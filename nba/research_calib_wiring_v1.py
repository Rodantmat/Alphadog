"""WIRING CHECK (read-only): the cmap1 values build_final_hp WROTE into nba_score.final_hp_v2 for the given days equal an independent application of the
stored calib_map_v1 set (calib_map_v1.apply_for_dates on board_scored baseline_hp + board_std_line) - and print a content hash per day so two replays of the
same day can be compared (rerun identity). Env: WC_DATES comma list. Prints WC| lines and WC|OVERALL."""
import os, sys, hashlib, numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_map_v1 as C
import final_hp_board_cal as BC
from collections import defaultdict
days = [d for d in os.environ.get("WC_DATES", "").split(",") if d]
conn = psycopg.connect(os.environ["DATABASE_URL"])
rows = conn.execute("SELECT as_of_date, level, cell_key, theta, n_train FROM nba_score.calib_map_v1 WHERE formula_version=%s", (C.FORMULA_VERSION,)).fetchall()
by = defaultdict(list)
for a, lv, ck, th, n in rows: by[a].append((lv, ck, th, n))
sets = {a: C.cells_from_rows(v) for a, v in by.items()}
ok = True
for day in days:
    f = pd.read_sql("""SELECT f.player_id::text player_id, f.prop, f.side, f.line::float8 line, f.baseline_hp::float8 baseline_hp, f.final_hp::float8 final_hp, f.cal_chain
                       FROM nba_score.final_hp_v2 f WHERE f.game_date=%s AND f.prop = ANY(%s)""", conn, params=(day, list(C.FAM)))
    sl = pd.read_sql("SELECT player_id::text player_id, prop, line::float8 l0 FROM nba_score.board_std_line WHERE game_date=%s", conn, params=(day,))
    f = f.merge(sl, on=["player_id", "prop"], how="left")
    nostd = f.l0.isna().values; f.loc[nostd, "l0"] = f.loc[nostd, "line"]
    cm = pd.DataFrame({"game_date": pd.Timestamp(day).date(), "prop": f.prop.values, "side": f.side.values, "line": f.line.values, "hp": f.baseline_hp.values, "l0": f.l0.values})
    cm = C.prepare(cm)
    exp = C.apply_for_dates(sets, cm)
    has = C.asof_for(pd.Timestamp(day).date()) in sets
    cmap = f.cal_chain.astype(str).str.startswith("cmap1").values
    d = float(np.abs(exp[cmap] - f.final_hp.values[cmap]).max()) if cmap.any() else float("nan")
    ex = np.abs(exp - f.final_hp.values)
    bad = ex > 1e-5
    ps = pd.DataFrame({"prop": f.prop.values, "bad": bad, "ex": ex}).groupby("prop").agg(n=("bad", "size"), bad=("bad", "sum"), mx=("ex", "max"))
    print("WC|detail|" + day + "|" + "; ".join(f"{p}:{int(r.bad)}/{int(r.n)} mx={r.mx:.1e}" for p, r in ps.iterrows() if r.bad), flush=True)
    try:
        live = BC.std_lines(conn, date=pd.Timestamp(day).date())
        lv = np.array([live.get((pd.Timestamp(day).date(), p, pr), (np.nan,))[0] for p, pr in zip(f.player_id.values, f.prop.values)], dtype=float)
        if np.isnan(lv).all():
            lv = np.array([live.get((p, pr), (np.nan,))[0] for p, pr in zip(f.player_id.values, f.prop.values)], dtype=float)
        okl = ~np.isnan(lv) & ~nostd
        print(f"WC|l0cmp|{day}|table_vs_live_diff_rows={int((np.abs(lv[okl]-f.l0.values[okl])>1e-9).sum())}/{int(okl.sum())}|live_keys={len(live)}", flush=True)
    except Exception as e:
        print(f"WC|l0cmp|{day}|error {e!r}", flush=True)
    h = hashlib.md5(np.round(np.sort(f.final_hp.values), 12).tobytes()).hexdigest()[:12]
    fl = (has and cmap.all() and d <= 1e-5)
    ok &= fl
    print(f"WC|{day}|rows={len(f):,}|asof_set={has}|cmap1_rows={int(cmap.sum()):,}|other_chain={int((~cmap).sum()):,}|max_diff={d:.1e}|hash={h}|{'PASS' if fl else 'FAIL'}", flush=True)
print(f"WC|OVERALL|{'PASS' if ok else 'FAIL'}")
