#!/usr/bin/env python3
"""One day, three predictions of the same legs: (a) fitted fresh the replay way (month fit on the whole-history frame), (b) fitted the live way (set_live + predict), (c) stored in
nba_score.frame_legs_p. Read-only. Env: FL_APP, FL_DATES (one date). Prefix FC|"""
import os
os.environ["LM_SRC"] = "frame"; os.environ["FL_BS"] = "v2"
import sys
import numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import final_live as FL
import research_leg_model_h as LM
import lightgbm as lgb
from research_frame_xdiff import key

def main():
    import re; ci = open("/proc/cpuinfo").read(); FL.log("FC|cpu " + re.findall(r"model name\s*: (.*)", ci)[0] + f" x{os.cpu_count()}")
    gd = os.environ["FL_DATES"].split(",")[0]; mth = gd[:7]; nm = "gbm" if FL.APP in ("prizepicks", "underdog") else "gbm_s"
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    LM.LIVE = None
    dfr, Xr = LM.load(conn); dfr = dfr.reset_index(drop=True); Xr = Xr.reset_index(drop=True); Xt = LM.train_view(Xr, dfr)
    y = dfr["hit"].values.astype(float); ym = dfr["gd"].str[:7].values; sidx = dfr["season"].map({s: i for i, s in enumerate(LM.SEAS)}).values
    tr = (ym < mth) & ~np.isnan(y); te = dfr["gd"].values == gd
    cur = sidx[te][0]; w = np.array([LM.SW.get(int(cur - s), 0.35) for s in sidx[tr]]); off = LM.lg(Xr["be"].values.astype(float))
    par = dict(objective="binary", learning_rate=0.05, num_leaves=31, min_data_in_leaf=400, feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, verbose=-1, num_threads=LM.THREADS, seed=7, deterministic=True, force_row_wise=True)
    if nm == "gbm_s":
        par = dict(par, num_leaves=7, min_data_in_leaf=2000, lambda_l2=20.0); rounds = max(100, LM.ROUNDS // 2)
    else:
        rounds = LM.ROUNDS
    m_ = lgb.train(par, lgb.Dataset(Xt[tr], label=y[tr], weight=w, categorical_feature=["prop", "kind"], free_raw_data=False, init_score=off[tr]), num_boost_round=rounds)
    pa = pd.Series(1 / (1 + np.exp(-(m_.predict(Xr[te], raw_score=True) + off[te]))), index=key(dfr[te]).values); pa = pa[~pa.index.duplicated()]
    FL.log(f"FC|replay-style fit on {int(tr.sum()):,} legs, {int(te.sum())} legs of {gd}")
    legs = FL.set_live(conn, gd, "v2")
    dfl, Xl = LM.load(conn)
    P = FL.predict(dfl, Xl, {"prizepicks": {"gbm"}, "underdog": {"gbm"}, "sleeper": {"gbm_s"}, "fliff": {"gbm_s"}}[FL.APP])
    tl = (dfl["gd"].values == gd); pb = pd.Series(P[nm][tl], index=key(dfl[tl]).values); pb = pb[~pb.index.duplicated()]
    sp = pd.read_sql("SELECT game_date::text gd, player_id, prop, side, line::float8 line, kind, p_gbm::float8 sg, p_gbm_s::float8 sgs FROM nba_score.frame_legs_p WHERE app = %s AND game_date = %s", conn, params=(FL.APP, gd))
    pc = pd.Series(sp["sg" if nm == "gbm" else "sgs"].values, index=key(sp).values); pc = pc[~pc.index.duplicated()]
    for lab, a, b in (("replay-fit vs stored", pa, pc), ("live vs replay-fit", pb, pa), ("live vs stored", pb, pc)):
        c = a.index.intersection(b.index); d = (a.loc[c] - b.loc[c]).abs()
        FL.log(f"FC|{FL.APP} {gd} {lab}: {len(c)} legs, max {d.max():.4f}, > 0.005 on {100 * (d > .005).mean():.1f}%")
    # the blend row of the fit: are the training sets the same size / same weights?
    FL.log(f"FC|train legs replay {int(tr.sum())}, weight sum {w.sum():.3f}")

if __name__ == "__main__":
    main()
