"""CALIBRATION DIAGNOSIS (read-only). Where does final_hp disagree with reality on the rebuilt back data?
Truth = nba_market.board_outcomes (deduped per game_date, player, prop, line, side). Prints CALD| lines:
 total, by prop, side, cal_chain, phase-month, hp bin; worst cells by z; logloss gain available from per-cell recalibration (in-sample ceiling)."""
import os, numpy as np, pandas as pd, psycopg
A = os.environ.get("CD_FROM", "2024-10-22"); B = os.environ.get("CD_TO", "2026-06-30")
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT f.season, to_char(f.game_date,'YYYY-MM') mon, f.prop, f.side, f.cal_chain, f.final_hp::float8 hp, f.baseline_hp::float8 bhp, f.line::float8 line, t.won
FROM nba_score.final_hp f JOIN nba_score.cal_truth t ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
WHERE f.game_date BETWEEN %s AND %s"""
df = pd.read_sql(SQL, conn, params=(A, B))
print(f"CALD|rows|{len(df):,}", flush=True)
EPS = 1e-4
df["hp"] = df["hp"].clip(EPS, 1 - EPS)
df["ll"] = -(df.won * np.log(df.hp) + (1 - df.won) * np.log(1 - df.hp))
df["br"] = (df.hp - df.won) ** 2
df["bin"] = (df.hp * 20).clip(0, 19.999).astype(int) / 20
def summ(keys, minn=3000, top=None):
    g = df.groupby(keys).agg(n=("won", "size"), hp=("hp", "mean"), real=("won", "mean"), ll=("ll", "mean"), br=("br", "mean")).reset_index()
    g["gap"] = g.real - g.hp
    g["se"] = np.sqrt(np.maximum(g.hp * (1 - g.hp), 1e-6) / g.n)
    g["z"] = g.gap / g.se
    g = g[g.n >= minn]
    if top: g = g.reindex(g.z.abs().sort_values(ascending=False).index).head(top)
    return g
def emit(tag, g):
    for r in g.itertuples(index=False):
        print(f"CALD|{tag}|" + "|".join(f"{c}={getattr(r, c):.4f}" if isinstance(getattr(r, c), float) else f"{c}={getattr(r, c)}" for c in g.columns), flush=True)
t = df.agg({"ll": "mean", "br": "mean"}); print(f"CALD|total|n={len(df):,}|logloss={t.ll:.5f}|brier={t.br:.5f}|hp={df.hp.mean():.4f}|real={df.won.mean():.4f}")
for tag, keys in (("season", ["season"]), ("side", ["season", "side"]), ("chain", ["season", "cal_chain"]), ("prop", ["prop"]),
                  ("prop_side", ["prop", "side"]), ("bin", ["bin"]), ("month", ["mon"]), ("bin_side", ["side", "bin"])):
    emit(tag, summ(keys, 1000))
emit("WORST_prop_side_chain_bin", summ(["prop", "side", "cal_chain", "bin"], 2000, 40))
emit("WORST_prop_month", summ(["prop", "mon"], 2000, 30))
# in-sample ceiling: per (prop, side, chain, bin) cell recalibration -> logloss floor of that granularity (optimistic)
for keys in (["bin"], ["side", "bin"], ["prop", "side", "bin"], ["prop", "side", "cal_chain", "bin"], ["prop", "side", "cal_chain", "bin", "season"]):
    m = df.groupby(keys)["won"].transform("mean").clip(EPS, 1 - EPS)
    l = -(df.won * np.log(m) + (1 - df.won) * np.log(1 - m)).mean()
    print(f"CALD|ceiling_insample|{'+'.join(keys)}|logloss={l:.5f}|gain_vs_now={t.ll - l:+.5f}", flush=True)
print("CALD|DONE")
