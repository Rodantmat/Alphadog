"""CALIBRATION DIAGNOSIS 2 (read-only): the BOARD population (board_scored = what the apps actually offer) vs real results.
Per cell: gap, and a logistic recalibration fit logit(real) = a + b*logit(hp) (b<1 = overconfident). Prints CAL2| lines."""
import os, numpy as np, pandas as pd, psycopg
A = os.environ.get("CD_FROM", "2024-10-22"); B = os.environ.get("CD_TO", "2026-06-30")
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT b.season, to_char(b.game_date,'YYYY-MM') mon, b.app, b.prop, b.side, b.kind, b.tier, b.final_hp::float8 hp, b.baseline_hp::float8 bhp, b.line::float8 line, t.won
FROM nba_score.board_scored b JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s"""
df = pd.read_sql(SQL, conn, params=(A, B))
print(f"CAL2|rows|{len(df):,}|apps={df.app.nunique()}|kinds={sorted(df.kind.dropna().unique())[:12]}", flush=True)
E = 1e-4
df["hp"] = df.hp.clip(E, 1 - E); df["z"] = np.log(df.hp / (1 - df.hp))
df["ll"] = -(df.won * np.log(df.hp) + (1 - df.won) * np.log(1 - df.hp))
df["bin"] = (df.hp * 10).clip(0, 9.999).astype(int) / 10
def fit_ab(z, y):
    X = np.c_[np.ones(len(z)), z]; b = np.zeros(2)
    for _ in range(40):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30))); g = X.T @ (y - p); H = -(X.T * (p * (1 - p))) @ X - 1e-6 * np.eye(2)
        s = np.linalg.solve(H, g); b -= s
        if abs(s).max() < 1e-8: break
    return b
def cells(keys, minn=2000, tag=""):
    for k, d in df.groupby(keys):
        if len(d) < minn: continue
        a, b = fit_ab(d.z.values, d.won.values)
        k = k if isinstance(k, tuple) else (k,)
        print(f"CAL2|{tag}|{'|'.join(f'{x}={y}' for x, y in zip(keys, k))}|n={len(d)}|hp={d.hp.mean():.4f}|real={d.won.mean():.4f}|gap={d.won.mean()-d.hp.mean():+.4f}|ll={d.ll.mean():.4f}|a={a:+.3f}|b={b:.3f}", flush=True)
print(f"CAL2|total|n={len(df):,}|hp={df.hp.mean():.4f}|real={df.won.mean():.4f}|ll={df.ll.mean():.5f}")
for tag, keys in (("all", ["season"]), ("side", ["side"]), ("app", ["app"]), ("kind", ["kind"]), ("tier", ["tier"]), ("prop", ["prop"]),
                  ("prop_side", ["prop", "side"]), ("kind_side", ["kind", "side"]), ("app_kind_side", ["app", "kind", "side"]),
                  ("prop_kind_side", ["prop", "kind", "side"]), ("bin_side", ["side", "bin"])):
    cells(keys, 2000, tag)
# top-fifth (what he bets): hp>=0.65 by side/kind
top = df[df.hp >= 0.65]
for k, d in top.groupby(["side", "kind"]):
    if len(d) >= 2000: print(f"CAL2|TOP65|side={k[0]}|kind={k[1]}|n={len(d)}|hp={d.hp.mean():.4f}|real={d.won.mean():.4f}|gap={d.won.mean()-d.hp.mean():+.4f}")
for k, d in top.groupby(["prop", "side"]):
    if len(d) >= 2000: print(f"CAL2|TOP65ps|prop={k[0]}|side={k[1]}|n={len(d)}|hp={d.hp.mean():.4f}|real={d.won.mean():.4f}|gap={d.won.mean()-d.hp.mean():+.4f}")
print("CAL2|DONE")
