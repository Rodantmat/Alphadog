"""DIRECTIONAL residual test (read-only, shadow store). The PIT confidence study showed excess squared error is predictable (player prior excess error t=+13).
Excess error is direction-less; the useful question is whether the SIGNED residual r = won - p is predictable from point-in-time history, i.e. whether a
player-level (and player x prop-side) shrunk offset on the logit improves out-of-sample Brier / log loss. Features per leg, strictly earlier dates only:
  pr_p  = sum(r) / (n + K)  for the player (all props, same side),   pr_ps = same for player x prop x side,   pr_g = prop x side prior mean r.
Model: logit(p') = logit(p) + b0 + b1*pr_p + b2*pr_ps + b3*pr_g  (ridge/logit Newton on the training span), tested OOS.
Splits: S1 train 2024-25 -> test 2025-26+; S2 train < 2026-04-01 -> test >= 2026-04-01. Prints PR| lines: coefficients, OOS Brier/logloss delta vs p, by side.
Env: CF_STORE (v2 default), CF_SEASONS, PR_K (default 300)."""
import os, sys, time, numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if os.environ.get("CF_STORE", "v2") == "v2":
    import store_redirect; store_redirect.activate(); print("PR|store|v2 (shadow)", flush=True)
import build_confidence_v3 as BC
seasons = [s.strip() for s in os.environ.get("CF_SEASONS", "2024-25,2025-26,2026-27").split(",")]
K = float(os.environ.get("PR_K", "300"))
conn = psycopg.connect(os.environ["DATABASE_URL"], application_name="research_player_resid_v3"); conn.execute("SET jit = off")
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
keep = []; t0 = time.time()
for prop in props:
    part = pd.read_sql(BC.PROP_SQL, conn, params=(seasons, prop, prop))
    if part.empty: continue
    p = part.final_hp.astype(float).clip(1e-4, 1 - 1e-4).values
    o = pd.DataFrame({"gd": pd.to_datetime(part.game_date).values, "player_id": part.player_id.values, "prop": prop, "side": part.side.values,
                      "season": part.season.values, "y": part.won.astype("float32").values, "p": p.astype("float32")})
    keep.append(o); print(f"PR|prop|{prop}|{len(o):,}|{time.time()-t0:.0f}s", flush=True)
d = pd.concat(keep, ignore_index=True); del keep
d["r"] = (d.y - d.p).astype("float32")


def reliab(mask, name):
    x = d[mask]; b = pd.cut(x.p.astype(float), [0, .2, .3, .4, .45, .5, .55, .6, .7, .8, 1.0])
    for s in ("Over", "Under"):
        xs = x[x.side == s]
        for k, g in xs.groupby(b[xs.index], observed=True):
            print(f"PR|REL|{name}|{s}|p_bin={k}|n={len(g):,}|mean_p={g.p.mean():.4f}|hit={g.y.mean():.4f}|gap={g.r.mean():+.4f}|se={g.r.std()/np.sqrt(len(g)):.4f}", flush=True)


reliab((d.season != seasons[0]).values, "2025-26+")
reliab((d.gd >= "2026-04-01").values, "post-2026-04")
if os.environ.get("PR_RELIAB_ONLY") == "1":
    print("PR|DONE", flush=True); sys.exit(0)


def pit(keys, name):
    global d
    g = d.groupby(keys + ["gd"], sort=True).agg(n=("r", "size"), s=("r", "sum")).reset_index().sort_values(keys + ["gd"])
    g["cn"] = g.groupby(keys).n.cumsum() - g.n; g["cs"] = g.groupby(keys).s.cumsum() - g.s
    g[name] = (g.cs / (g.cn + K)).astype("float32")
    d = d.merge(g[keys + ["gd", name]], on=keys + ["gd"], how="left")


pit(["player_id", "side"], "pr_p"); pit(["player_id", "prop", "side"], "pr_ps"); pit(["prop", "side"], "pr_g")
print(f"PR|legs|{len(d):,}|mean_r={d.r.mean():+.5f}", flush=True)
FE = ["pr_p", "pr_ps", "pr_g"]
lg = lambda x: np.log(x / (1 - x))


def newton(Z, off, y, lam=1.0, it=25):
    b = np.zeros(Z.shape[1])
    for _ in range(it):
        q = 1 / (1 + np.exp(-(off + Z @ b))); W = q * (1 - q)
        g = Z.T @ (y - q) - lam * np.r_[0, b[1:]]; H = (Z * W[:, None]).T @ Z + lam * np.diag([0.0] + [1.0] * (Z.shape[1] - 1))
        b = b + np.linalg.solve(H, g)
    return b


def evalsplit(tr, te, name):
    Xs = d.loc[tr, FE].values.astype("float64"); Z = np.c_[np.ones(len(Xs)), Xs * 10]
    p = d.loc[tr, "p"].values.astype("float64"); y = d.loc[tr, "y"].values.astype("float64")
    b = newton(Z, lg(p), y)
    print(f"PR|{name}|coef|" + "|".join(f"{n}={v:+.4f}" for n, v in zip(["b0"] + FE, b)), flush=True)
    Xt = d.loc[te, FE].values.astype("float64"); Zt = np.c_[np.ones(len(Xt)), Xt * 10]
    pt = d.loc[te, "p"].values.astype("float64"); yt = d.loc[te, "y"].values.astype("float64")
    q = 1 / (1 + np.exp(-(lg(pt) + Zt @ b)))
    br0 = ((yt - pt) ** 2).mean(); br1 = ((yt - q) ** 2).mean()
    ll0 = -(yt * np.log(pt) + (1 - yt) * np.log(1 - pt)).mean(); ll1 = -(yt * np.log(q) + (1 - yt) * np.log(1 - q)).mean()
    print(f"PR|{name}|OOS|n={len(yt):,}|brier {br0:.6f}->{br1:.6f} ({br1-br0:+.6f})|logloss {ll0:.6f}->{ll1:.6f} ({ll1-ll0:+.6f})", flush=True)
    sd = d.loc[te, "side"].values
    for s in ("Over", "Under"):
        m = sd == s
        print(f"PR|{name}|side|{s}|n={m.sum():,}|brier_delta={((yt[m]-q[m])**2).mean()-((yt[m]-pt[m])**2).mean():+.6f}|gap_before={(yt[m]-pt[m]).mean():+.4f}|gap_after={(yt[m]-q[m]).mean():+.4f}", flush=True)
    # decile of the adjustment: realised residual by adjustment bucket
    adj = q - pt; bk = pd.qcut(pd.Series(adj).rank(method="first"), 10, labels=False)
    for k, gq in pd.DataFrame({"k": bk.values, "adj": adj, "r": yt - pt}).groupby("k"):
        print(f"PR|{name}|DECILE|{k}|adj={gq.adj.mean():+.4f}|real_r={gq.r.mean():+.4f}|se={gq.r.std()/np.sqrt(len(gq)):.4f}", flush=True)


evalsplit((d.season == seasons[0]).values, (d.season != seasons[0]).values, "S1")
evalsplit((d.gd < "2026-04-01").values, (d.gd >= "2026-04-01").values, "S2")
print("PR|DONE", flush=True)
