"""CONFIDENCE, POINT-IN-TIME features only (read-only). The first leg-level study (research_confidence_recal_v3.py) used two factors that are NOT point-in-time
(f_vol = per-player outcome volatility over ALL legs, f_exp = per-player leg count over ALL legs) - the live scorer cannot see them (it sets both to 0.75).
This script rebuilds every feature as of the leg's own date and tests, out of sample, whether any of them predicts the excess squared error
e = (won-p)^2 - p(1-p) of final_hp (default: the shadow store, cmap3).
Features: completeness (anchor / proj_min / rate36 present), used_emp, unresolved availability, |ladder_offset|, role rank, book count, |p - p_book| (+ no-book flag), |p-.5|, Over,
phase dummies, PIT player history: log(1+n prior graded legs), prior shrunk mean excess error of the player (sum e / (n + K), K=300), PIT prop-side prior mean e.
Splits: S1 train 2024-25 -> test 2025-26+2026-27;  S2 train up to 2026-03-31 -> test 2026-04-01 on.  Ridge (lam 1.0 on standardised features).
Env: CF_STORE (v2 default), CF_SEASONS."""
import os, sys, time, numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if os.environ.get("CF_STORE", "v2") == "v2":
    import store_redirect; store_redirect.activate(); print("CFP|store|v2 (shadow)", flush=True)
import build_confidence_v3 as BC
seasons = [s.strip() for s in os.environ.get("CF_SEASONS", "2024-25,2025-26,2026-27").split(",")]
K = 300.0
conn = psycopg.connect(os.environ["DATABASE_URL"], application_name="research_confidence_pit_v3"); conn.execute("SET jit = off")
with conn.cursor() as cur:
    cur.execute("DROP TABLE IF EXISTS tmp_graded")
    cur.execute("""CREATE TEMP TABLE tmp_graded AS
        SELECT o.game_date, o.line, o.side, m.player_id, replace(replace(o.market_key,'player_',''),'_alternate','') AS prop,
               lower(regexp_replace(o.player,'[^A-Za-z]','','g')) AS nm,
               CASE WHEN o.side='Over' THEN (o.leg_result='over_win')::int ELSE (o.leg_result='under_win')::int END AS won
        FROM nba_market.board_outcomes o JOIN nba_ref.player_name_map m ON m.norm_name = nba_ref.norm_name(o.player)
        WHERE o.leg_result IN ('over_win','under_win')""")
    cur.execute("CREATE INDEX ON tmp_graded (game_date, player_id, prop, line, side)"); cur.execute("ANALYZE tmp_graded")
conn.commit(); BC.materialise_market(conn)
props = [r[0] for r in conn.execute("SELECT DISTINCT prop FROM nba_score.final_hp WHERE season = ANY(%s) ORDER BY 1", (seasons,)).fetchall()]
role_rank = {"IRON_MAN": 1.0, "HIGH_USAGE_STARTER": 0.97, "STARTER": 0.93, "ROTATION": 0.85, "BENCH": 0.70, "FRINGE": 0.50}
keep = []; t0 = time.time()
for prop in props:
    part = pd.read_sql(BC.PROP_SQL, conn, params=(seasons, prop, prop))
    if part.empty: continue
    p = part.final_hp.astype(float).clip(1e-4, 1 - 1e-4).values; y = part.won.astype(float).values
    o = pd.DataFrame({"gd": pd.to_datetime(part.game_date).values, "player_id": part.player_id.values, "prop": prop, "side": part.side.values, "season": part.season.values})
    o["c_anchor"] = part.anchor.notna().astype("float32").values; o["c_proj"] = part.proj_min.notna().astype("float32").values; o["c_rate"] = part.rate36.notna().astype("float32").values
    o["used_emp"] = part.used_emp.fillna(False).astype("float32").values; o["unc"] = (part.n_uncertain.fillna(0) > 0).astype("float32").values
    o["ladder"] = part.ladder_offset.fillna(0).abs().astype("float32").values; o["role"] = part.role_tier.map(role_rank).fillna(0.75).astype("float32").values
    o["books"] = part.books.fillna(0).clip(0, 8).astype("float32").values; nb = part.p_over_book.isna().values
    o["nobook"] = nb.astype("float32"); o["agree"] = np.where(nb, 0.0, np.abs(part.p_over_book.astype(float).values - p)).astype("float32")
    o["pdist"] = np.abs(p - .5).astype("float32"); o["over"] = (part.side == "Over").astype("float32").values
    for ph in ("1_oct_nov", "2_dec_asb", "3_post_asb"): o["ph_" + ph[:1]] = (part.phase == ph).astype("float32").values
    o["e"] = ((y - p) ** 2 - p * (1 - p)).astype("float32"); o["p"] = p.astype("float32")
    keep.append(o); print(f"CFP|prop|{prop}|{len(o):,}|{time.time()-t0:.0f}s", flush=True)
d = pd.concat(keep, ignore_index=True); del keep
d = d.sort_values(["gd", "player_id", "prop", "side"], kind="mergesort").reset_index(drop=True)
# point-in-time player history: strictly earlier dates only
g = d.groupby(["player_id", "gd"], sort=True).agg(n=("e", "size"), se=("e", "sum")).reset_index().sort_values(["player_id", "gd"])
g["cn"] = g.groupby("player_id").n.cumsum() - g.n; g["cse"] = g.groupby("player_id").se.cumsum() - g.se
d = d.merge(g[["player_id", "gd", "cn", "cse"]], on=["player_id", "gd"], how="left")
d["pit_n"] = np.log1p(d.cn).astype("float32"); d["pit_e"] = (d.cse / (d.cn + K)).astype("float32")
h = d.groupby(["prop", "side", "gd"]).agg(n=("e", "size"), se=("e", "sum")).reset_index().sort_values(["prop", "side", "gd"])
h["cn"] = h.groupby(["prop", "side"]).n.cumsum() - h.n; h["cse"] = h.groupby(["prop", "side"]).se.cumsum() - h.se
d = d.merge(h[["prop", "side", "gd", "cn", "cse"]].rename(columns={"cn": "pcn", "cse": "pcse"}), on=["prop", "side", "gd"], how="left")
d["pit_pe"] = (d.pcse / (d.pcn + K)).astype("float32")
FE = ["c_anchor", "c_proj", "c_rate", "used_emp", "unc", "ladder", "role", "books", "nobook", "agree", "pdist", "over", "ph_1", "ph_2", "ph_3", "pit_n", "pit_e", "pit_pe"]
print(f"CFP|legs|{len(d):,}|mean_e={d.e.mean():+.5f}", flush=True)


def fit_eval(tr, te, name):
    X = d.loc[tr, FE].values.astype("float64"); mu = X.mean(0); sd = X.std(0); sd[sd < 1e-9] = 1.0
    Z = np.c_[np.ones(len(X)), (X - mu) / sd]; y = d.loc[tr, "e"].values.astype("float64")
    A = Z.T @ Z + np.diag([0.0] + [1.0] * len(FE)); b = np.linalg.solve(A, Z.T @ y)
    res = y - Z @ b; se = np.sqrt(np.diag(np.linalg.inv(A)) * res.var())
    for n_, c_, s_ in zip(["const"] + FE, b, se): print(f"CFP|{name}|coef|{n_}|{c_:+.6f}|t={c_/s_:+.1f}", flush=True)
    Xt = d.loc[te, FE].values.astype("float64"); Zt = np.c_[np.ones(len(Xt)), (Xt - mu) / sd]; pr = Zt @ b; yt = d.loc[te, "e"].values.astype("float64")
    r2 = 1 - ((yt - pr) ** 2).sum() / ((yt - y.mean()) ** 2).sum()
    print(f"CFP|{name}|OOS|train_n={tr.sum():,}|test_n={te.sum():,}|R2={r2:+.6f}|corr={np.corrcoef(pr, yt)[0,1]:+.4f}", flush=True)
    q = pd.qcut(pd.Series(pr).rank(method="first"), 5, labels=False)
    for k, gq in pd.DataFrame({"q": q.values, "e": yt, "pr": pr}).groupby("q"):
        print(f"CFP|{name}|QUINTILE|{k}|n={len(gq):,}|pred={gq.pr.mean():+.5f}|real_e={gq.e.mean():+.5f}|se={gq.e.std()/np.sqrt(len(gq)):.5f}", flush=True)
    return b, mu, sd


fit_eval((d.season == seasons[0]).values, (d.season != seasons[0]).values, "S1")
fit_eval((d.gd < "2026-04-01").values, (d.gd >= "2026-04-01").values, "S2")
print("CFP|DONE", flush=True)
