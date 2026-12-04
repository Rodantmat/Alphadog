"""SCORE_ROI blend research (read-only, shadow store). The display score score_roi = (1-w) x certified + w x profit, profit = clip(base + slope x (0.7 x roi + 0.3 x roi_floor)), with fixed w .45, base 60, slope 300,
floor_share .3. Question (owner: no hand constants): does the blend pick better legs than its ingredients? Per (game_date, app) the legs are ranked by each KEY and the top q share is taken (q = .05 / .10 / .20):
   hp = hit_prob (final_hp), cert = score_certified, est = hit_rate_est (layer D), roi = est x mult - 1, floor = roi_floor, blend = score_roi.
Reported per app and key: legs, hit rate, mean realised return (won x mult - 1). Labels: cal_truth.won. Also: Spearman rank correlation of each key with the realised return per app.
Env: RS_FROM (default 2025-01-06: first as-of coefficient week), RS_TO."""
import os, time, numpy as np, pandas as pd, psycopg
A = os.environ.get("RS_FROM", "2025-01-06"); B = os.environ.get("RS_TO", "2026-12-01")
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT r.game_date, r.app, r.line_type, r.hit_prob::float8 hp, r.score_certified::float8 cert, r.hit_rate_est::float8 est, r.roi::float8 roi, r.roi_floor::float8 fl, r.score_roi::float8 blend, r.mult::float8 mult, t.won
FROM nba_score.board_roi_v2 r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
WHERE r.game_date BETWEEN %s AND %s AND r.hit_rate_est IS NOT NULL AND r.score_roi IS NOT NULL AND r.breakeven > 0 AND r.breakeven < 1"""
parts = []
for s in pd.date_range(A, B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date()
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(SQL, (lo, hi)); parts.append(pd.DataFrame(c.fetchall(), columns=["gd", "app", "lt", "hp", "cert", "est", "roi", "fl", "blend", "mult", "won"])); break
        except Exception as e:
            print(f"RS|retry|{lo}|{type(e).__name__}", flush=True); time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"])
    else: raise SystemExit("load failed")
df = pd.concat(parts, ignore_index=True); del parts
df["won"] = df.won.astype("float64"); df["ret"] = df.won * df.mult - 1.0
print(f"RS|data|{len(df):,}|{df.gd.min()}..{df.gd.max()}", flush=True)
KEYS = ["hp", "cert", "est", "roi", "fl", "blend"]
Q = [0.05, 0.10, 0.20]
for app, g in list(df.groupby("app")) + [("ALL", df)]:
    for k in KEYS:
        pct = g.groupby(["gd", "app"])[k].rank(pct=True, method="average")
        out = [f"RS|TOP|{app}|{k}"]
        for q in Q:
            m = pct >= 1 - q
            out.append(f"q{int(q*100)}: n={int(m.sum()):,} hit={g.won[m].mean():.4f} ret={100*g.ret[m].mean():+.2f}%")
        sp = pd.Series(g[k].rank(method="average")).corr(pd.Series(g.ret.rank(method="average")))
        out.append(f"spearman_ret={sp:+.4f}")
        print("|".join(out), flush=True)
print("RS|DONE", flush=True)
