"""CONFIDENCE RECALIBRATION research (read-only). Question: after calibration, does ANY data-quality factor predict how wrong final_hp is, at the LEG level?
Leg-level excess squared error  e = (won - p)^2 - p(1-p)   (expectation 0 for a calibrated probability; positive = the stated p is less reliable than a calibrated p)
and signed residual r = won - p. Factors = the ten epistemic factors of build_confidence_v3.confidence_of (attach=True) + two extras (|p-.5|, side).
Outputs (CF| lines): per-factor decile table (mean e, mean r, SE), pooled OLS of e on standardised factors with t-stats, season-split out-of-sample R2 of e (train 2024-25, test later),
and the thermometer check: realised Brier excess by predicted-reliability quintile. Env: CF_SEASONS (default 2024-25,2025-26,2026-27)."""
import os, sys, time, numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if os.environ.get("CF_STORE", "") == "v2":      # read the shadow store (final_hp_v2 / baseline_history_v2), same as the replay
    import store_redirect; store_redirect.activate(); print("CF|store|v2 (shadow)", flush=True)
import build_confidence_v3 as BC
seasons = [s.strip() for s in os.environ.get("CF_SEASONS", "2024-25,2025-26,2026-27").split(",")]
conn = psycopg.connect(os.environ["DATABASE_URL"], application_name="research_confidence_recal_v3")
conn.execute("SET jit = off")
with conn.cursor() as cur:
    cur.execute("DROP TABLE IF EXISTS tmp_graded")
    cur.execute("""CREATE TEMP TABLE tmp_graded AS
        SELECT o.game_date, o.line, o.side, m.player_id, replace(replace(o.market_key,'player_',''),'_alternate','') AS prop,
               lower(regexp_replace(o.player,'[^A-Za-z]','','g')) AS nm,
               CASE WHEN o.side='Over' THEN (o.leg_result='over_win')::int ELSE (o.leg_result='under_win')::int END AS won
        FROM nba_market.board_outcomes o JOIN nba_ref.player_name_map m ON m.norm_name = nba_ref.norm_name(o.player)
        WHERE o.leg_result IN ('over_win','under_win')""")
    cur.execute("CREATE INDEX ON tmp_graded (game_date, player_id, prop, line, side)"); cur.execute("ANALYZE tmp_graded")
conn.commit()
BC.materialise_market(conn)
props = [r[0] for r in conn.execute("SELECT DISTINCT prop FROM nba_score.final_hp WHERE season = ANY(%s) ORDER BY 1", (seasons,)).fetchall()]
print(f"CF|props|{len(props)}", flush=True)
keep = []; t0 = time.time()
for prop in props:
    part = pd.read_sql(BC.PROP_SQL, conn, params=(seasons, prop, prop))
    if part.empty: continue
    BC.confidence_of(part, attach=True)
    p = part.final_hp.astype(float).clip(1e-4, 1 - 1e-4).values; y = part.won.astype(float).values
    out = part[BC.FACTOR_COLS].astype("float32").copy()
    out["pdist"] = np.abs(p - .5).astype("float32"); out["over"] = (part.side == "Over").astype("float32").values
    out["e"] = ((y - p) ** 2 - p * (1 - p)).astype("float32"); out["r"] = (y - p).astype("float32"); out["p"] = p.astype("float32")
    out["season"] = part.season.values; out["prop"] = prop
    keep.append(out); print(f"CF|prop|{prop}|{len(part):,}|{time.time()-t0:.0f}s", flush=True)
d = pd.concat(keep, ignore_index=True); del keep
print(f"CF|legs|{len(d):,}|mean_e={d.e.mean():+.5f}|mean_r={d.r.mean():+.5f}", flush=True)
FE = BC.FACTOR_COLS + ["pdist", "over"]
print("CF|DECILES|factor|decile|n|mean_e|se_e|mean_r|se_r")
for c in FE:
    v = d[c]
    try: b = pd.qcut(v.rank(method="first"), 10, labels=False)
    except Exception: continue
    for k, g in d.groupby(b):
        print(f"CF|DEC|{c}|{k}|{len(g):,}|{g.e.mean():+.5f}|{g.e.std()/np.sqrt(len(g)):.5f}|{g.r.mean():+.5f}|{g.r.std()/np.sqrt(len(g)):.5f}", flush=True)
X = d[FE].values.astype("float64"); mu = X.mean(0); sd = X.std(0); sd[sd < 1e-9] = 1.0
Z = np.c_[np.ones(len(d)), (X - mu) / sd]; y_ = d.e.values.astype("float64")
beta, *_ = np.linalg.lstsq(Z, y_, rcond=None); res = y_ - Z @ beta
se = np.sqrt(np.diag(np.linalg.inv(Z.T @ Z)) * res.var())
for n, b_, s_ in zip(["const"] + FE, beta, se): print(f"CF|OLS|{n}|coef={b_:+.6f}|t={b_/s_:+.1f}", flush=True)
tr = (d.season == seasons[0]).values; te = ~tr
if tr.any() and te.any():
    bt, *_ = np.linalg.lstsq(Z[tr], y_[tr], rcond=None)
    pred = Z[te] @ bt; sse0 = ((y_[te] - y_[tr].mean()) ** 2).sum(); sse1 = ((y_[te] - pred) ** 2).sum()
    print(f"CF|OOS_R2_of_e|train={seasons[0]}|test_n={te.sum():,}|R2={1 - sse1/sse0:+.6f}", flush=True)
    q = pd.qcut(pd.Series(pred).rank(method="first"), 5, labels=False)
    for k, g in pd.DataFrame({"q": q.values, "e": y_[te]}).groupby("q"): print(f"CF|OOS_QUINTILE|{k}|n={len(g):,}|mean_e={g.e.mean():+.5f}|se={g.e.std()/np.sqrt(len(g)):.5f}", flush=True)
for pr, g in d.groupby("prop"): print(f"CF|PROP|{pr}|n={len(g):,}|mean_e={g.e.mean():+.5f}|se={g.e.std()/np.sqrt(len(g)):.5f}|mean_r={g.r.mean():+.5f}", flush=True)
print("CF|DONE", flush=True)
