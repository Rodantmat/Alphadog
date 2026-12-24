#!/usr/bin/env python3
"""X2 PPMULT: how wrong are the MODELLED PrizePicks goblin/demon leg multipliers, and what would a corrected estimate do? (research only)
Truth = PrizePicks' own 2-pick quotes, nba_market.pp_mined_leg.factor_mined. Model = what the live board uses:
COALESCE(nba_market.pp_leg_price.factor, pp_hp_factor(prop, final_hp)) (nba/main_ui/board.js).
Reads only; writes ONLY nba_research.x2_ppmult_out. Report: nba/research/X2_PPMULT_R1.md"""
import os, json, itertools
import numpy as np, pandas as pd
from scipy.optimize import isotonic_regression
import psycopg
from research_x2_alt import q, score, LEG2, log
from research_x2_pricing import slip_payout

LEG2["fantasy_score"] = "fantasy"
STATS = {"Points": "points", "Pts+Rebs": "pts_reb", "Pts+Rebs+Asts": "pra", "Rebounds": "rebounds", "Pts+Asts": "pts_ast", "Rebs+Asts": "reb_ast",
         "Assists": "assists", "3-PT Made": "threes_made", "Steals": "steals", "Fantasy Score": "fantasy_score", "Blocked Shots": "blocks",
         "Blks+Stls": "stocks", "Double-Double": "double_double", "FG Attempted": "fga", "Offensive Rebounds": "oreb", "FG Made": "fgm",
         "3-PT Attempted": "fg3a", "Free Throws Made": "ftm", "Turnovers": "turnovers", "Free Throws Attempted": "fta", "Personal Fouls": "personal_fouls",
         "Defensive Rebounds": "dreb", "Quarters with 3+ Points": "quarters_3p_points", "Quarters with 5+ Points": "quarters_5p_points",
         "Triple-Double": "triple_double", "Two Pointers Made": "two_pointers_made", "Two Pointers Attempted": "two_pointers_attempted", "Dunks": "dunks"}
MK = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "points_rebounds": "pts_reb", "points_assists": "pts_ast",
      "rebounds_assists": "reb_ast", "points_rebounds_assists": "pra", "steals": "steals", "blocks": "blocks", "blocks_steals": "stocks",
      "fantasy_points": "fantasy_score", "dunks": "dunks", "fga": "fga", "fgm": "fgm", "fta": "fta", "ftm": "ftm", "oreb": "oreb", "dreb": "dreb",
      "turnovers": "turnovers", "personal_fouls": "personal_fouls", "threes_attempted": "fg3a", "two_pointers_made": "two_pointers_made",
      "two_pointers_attempted": "two_pointers_attempted", "double_double": "double_double", "triple_double": "triple_double"}
FAM = lambda p: {"points": "points", "pra": "combo", "pts_reb": "combo", "pts_ast": "combo", "reb_ast": "combo", "rebounds": "rebounds", "assists": "assists",
                 "threes_made": "threes", "steals": "defense", "blocks": "defense", "stocks": "defense"}.get(p, "other")
OUT = {}


def emit(name, obj):
    if isinstance(obj, pd.DataFrame):
        obj = json.loads(obj.to_json(orient="records", double_precision=4))
    OUT[name] = obj
    print("OUT|" + name + "|" + json.dumps(obj, default=str), flush=True)


def sig(x): return 1 / (1 + np.exp(-np.clip(x, -30, 30)))
def lgt(p, a=1e-4): p = np.clip(p, a, 1 - a); return np.log(p / (1 - p))


# ------------------------------------------------------------------ load
def load(c):
    st = "','".join(STATS)
    Q = q(c, f"""SELECT (b.start_time::timestamptz AT TIME ZONE 'America/Los_Angeles')::date::text d, nba_ref.norm_name(b.player) nm, b.stat, b.line::float8 line,
                   lower(m.side) side, b.odds kind, m.std_line::float8 std_line, m.factor_mined::float8 f_real, m.quoted_at::text quoted_at,
                   extract(epoch from (b.start_time::timestamptz - m.quoted_at))/60 mins
                 FROM nba_market.pp_mined_leg m JOIN nba_market.pp_board_row b ON b.run_file = m.run_file AND b.projection_id::text = m.projection_id::text
                 WHERE b.stat IN ('{st}') AND b.odds IN ('goblin','demon') AND m.factor_mined > 0""")
    Q["prop"] = Q.stat.map(STATS); Q["side"] = np.where(Q.side == "under", "Under", "Over")
    n0 = len(Q); Q = Q[Q.mins > 0]
    Q = Q.sort_values("quoted_at")
    K = ["d", "nm", "prop", "line", "side"]
    rq = Q.groupby(K).f_real.agg(["size", "min", "max"]); rq = rq[rq["size"] > 1]
    emit("quotes_meta", dict(joined=n0, pre_tip=len(Q), legs=int(len(Q.drop_duplicates(K))), requoted=int(len(rq)),
                             requote_changed_share=float((rq["max"] / rq["min"] > 1.005).mean()), requote_changed_gt5pct=float((rq["max"] / rq["min"] > 1.05).mean())))
    Q = Q.drop_duplicates(K, keep="last").reset_index(drop=True)
    d0, d1 = Q.d.min(), Q.d.max(); log("quotes", len(Q), d0, d1)
    parts = []
    for mo in pd.period_range(d0[:7], d1[:7], freq="M"):
        a = max(str(mo.start_time.date()), d0); b = min(str(mo.end_time.date()), d1)
        parts.append(q(c, f"""SELECT game_date::text d, nba_ref.norm_name(player) nm, base_market, side, line::float8 line, kind tkind, anchor_line::float8 anchor,
                       tier, factor::float8 f_tbl, implied_p::float8 imp, price_source, price_reason, snapshot_label snap
                     FROM nba_market.pp_leg_price WHERE game_date BETWEEN '{a}' AND '{b}' AND snapshot_label IN ('window','morning','close')"""))
        log("pp_leg_price", str(mo), len(parts[-1]))
    M = pd.concat(parts, ignore_index=True)
    M["prop"] = M.base_market.astype(str).str.replace("^player_", "", regex=True).str.replace("_(alternate|promo)$", "", regex=True).map(MK)
    M["side"] = np.where(M.side.astype(str).str.lower().isin(["under", "less"]), "Under", "Over")
    M["o"] = M.snap.map({"window": 0, "morning": 1, "close": 2}).astype(float).fillna(3) + np.where(M.f_tbl.notna(), 0, 10)
    M = M.dropna(subset=["prop"]).sort_values("o").drop_duplicates(K).reset_index(drop=True)
    N = q(c, "SELECT norm_name nm, player_id::text pid FROM nba_ref.player_name_map").drop_duplicates("nm")
    S = q(c, f"""SELECT game_date::text d, player_id::text pid, prop, line::float8 line, side, final_hp::float8 final_hp, game_id::text gid
                 FROM nba_score.board_scored WHERE app = 'prizepicks' AND game_date BETWEEN '{d0}' AND '{d1}'""")
    S["pid"] = pidnorm(S.pid); N["pid"] = pidnorm(N.pid)
    S = S.drop_duplicates(["d", "pid", "prop", "line", "side"])
    H = q(c, "SELECT prop, a, b FROM nba_market.pp_hp_price_fit").set_index("prop")
    log("model rows", len(M), "board_scored", len(S))
    return Q, M, N, S, H


def pidnorm(s):
    return s.map(lambda v: None if pd.isna(v) else str(v).replace("nba_", "").split(".")[0]).astype(object)


def attach(c, X, N, S, H):
    """X: d, nm, prop, line, side, kind, std, f_tbl -> pid, live factor, baseline probabilities, features"""
    X = X.merge(N, on="nm", how="left").merge(S, on=["d", "pid", "prop", "line", "side"], how="left").reset_index(drop=True)
    a = X.prop.map(H.a).astype(float); b = X.prop.map(H.b).astype(float)
    hpf = np.maximum(0.6333, 0.5 / np.maximum(0.072, np.minimum(0.99, a + b * X.final_hp)))
    hpf = np.where((X.side == "Over") & X.final_hp.notna() & a.notna(), hpf, np.nan)
    X["f_live"] = np.where(X.f_tbl.notna(), X.f_tbl, hpf)
    X["src"] = np.where(X.f_tbl.notna(), np.where(np.abs(X.f_tbl - 1) < 1e-9, "tbl_as_standard", "pp_leg_price"), np.where(np.isfinite(hpf), "hp_fallback", "none"))
    base = X[["d", "pid", "prop", "line", "side", "std", "gid"]].copy(); base["i"] = np.arange(len(base))
    B = pd.concat([base.assign(which="alt"), base.assign(which="std", line=base["std"])], ignore_index=True)
    B["pid"] = pd.to_numeric(B.pid, errors="coerce"); B["gid"] = pd.to_numeric(B.gid, errors="coerce")
    B = B[B.pid.notna() & B.line.notna() & B.prop.isin(list(LEG2))].copy()
    B["side"] = np.where(B.side == "Under", "U", "O")
    R = score(c, B.reset_index(drop=True))
    E = q(c, "SELECT game_date::text d, player_id::float8 pidn, max(exp_min)::float8 exp_min FROM nba_research.x2_base2 WHERE game_date >= '2026-09-01' GROUP BY 1,2")
    for w, col in (("alt", "pb"), ("std", "pb_std")):
        r = R[R.which == w].drop_duplicates("i").set_index("i").pb_raw
        X[col] = r.reindex(np.arange(len(X))).values
    X["pidn"] = pd.to_numeric(X.pid, errors="coerce").astype(float)
    X = X.merge(E, on=["d", "pidn"], how="left")
    st = X["std"].where(X["std"] > 0)
    X["z"] = (X.line - st) / np.sqrt(np.maximum(st, .5))
    X["s"] = np.where(X.side == "Over", 1, -1) * X.z          # >0 = harder than the standard line
    X["gap"] = X.pb_std - X.pb                                # >0 = baseline says harder than the standard line
    X["fam"] = X.prop.map(FAM)
    return X


# ------------------------------------------------------------------ corrected estimators (all fitted on earlier quotes only)
class Iso:
    def __init__(s, x, y, inc):
        u, inv = np.unique(x, return_inverse=True); n = np.bincount(inv); m = np.bincount(inv, y) / n
        s.x = u; s.y = isotonic_regression(m, weights=n.astype(float), increasing=inc).x
    def __call__(s, x): return np.interp(x, s.x, s.y)


def iso_fit(tr, te, xcol, groups_list, inc):
    out = np.full(len(te), np.nan)
    xv = te[xcol].values.astype(float)
    for groups in groups_list:
        t = tr.dropna(subset=[xcol] + groups); G = {k: g for k, g in t.groupby(groups)}
        for k, g in te.groupby(groups):
            idx = g.index.values; need = np.isnan(out[idx]) & np.isfinite(xv[idx])
            h = G.get(k)
            if h is None or len(h) < 80 or not need.any(): continue
            out[idx[need]] = Iso(h[xcol].values.astype(float), h.y.values, inc)(xv[idx[need]])
    return np.exp(out)


def design(X, props, fill):
    lm = np.log(X.f_live.values.astype(float)); hasm = np.isfinite(lm) & (np.abs(lm) > 1e-9); lm = np.where(hasm, lm, 0)
    s = X.s.values.astype(float); hs = np.isfinite(s); s = np.clip(np.where(hs, s, 0), -6, 6)
    pa = X.pb.values.astype(float); ps = X.pb_std.values.astype(float); hp = np.isfinite(pa) & np.isfinite(ps)
    la = np.where(hp, lgt(np.where(hp, pa, .5), .003), 0); dl = np.where(hp, la - lgt(np.where(hp, ps, .5), .003), 0)
    sv = X["std"].values.astype(float); lst = np.log(np.maximum(np.where(np.isfinite(sv), sv, fill), .5))
    dm = (X.kind == "demon").values.astype(float); un = (X.side == "Under").values.astype(float)
    cols = [np.ones(len(X)), dm, un, dm * un, lm, lm * dm, ~hasm, s, s * s, s * dm, s * s * dm, np.abs(s), ~hs, lst, s * lst, la, la * dm, dl, dl * dm, ~hp, np.where(hp, pa, 0)]
    for p in props:
        ip = (X.prop == p).values.astype(float)
        cols += [ip, ip * s, ip * dm, ip * dm * s, ip * lst]
    return np.column_stack([np.asarray(v, float) for v in cols])


def ridge(tr, te, props, lam=1.0):
    fill = float(tr["std"].median()); A = design(tr, props, fill); y = tr.y.values
    pen = lam * np.eye(A.shape[1]); pen[0, 0] = 0
    w = np.ones(len(y))
    for _ in range(4):           # Huber-style reweighting
        beta = np.linalg.solve(A.T @ (A * w[:, None]) + pen, A.T @ (w * y))
        w = np.minimum(1, .08 / np.maximum(np.abs(y - A @ beta), 1e-9))
    return A @ beta, design(te, props, fill) @ beta


def predict(tr, te):
    """tr: earlier captured quotes (y = log real factor); te: legs to price. -> dict of factor predictions"""
    tr = tr.reset_index(drop=True); te = te.reset_index(drop=True)
    tr["lm"] = np.log(tr.f_live.astype(float)); te["lm"] = np.log(te.f_live.astype(float))
    vc = tr.prop.value_counts(); props = sorted(vc[vc >= 50].index)
    out = {}
    out["iso_model"] = iso_fit(tr, te, "lm", [["prop", "kind", "side"], ["kind", "side"], ["kind"]], True)
    out["iso_baseline"] = iso_fit(tr, te, "pb", [["prop", "kind", "side"], ["fam", "kind", "side"], ["kind", "side"], ["kind"]], False)
    out["iso_distance"] = iso_fit(tr, te, "s", [["prop", "kind", "side"], ["fam", "kind", "side"], ["kind", "side"], ["kind"]], True)
    a, b = ridge(tr, te, props)
    out["ridge"] = np.exp(b)
    key = ["prop", "kind", "side", "std", "line"]
    res = tr[key].copy(); res["r"] = tr.y.values - a
    g = res.groupby(key).r.agg(["median", "size"])
    j = te[key].join(g, on=key)
    adj = np.nan_to_num(j["median"].values.astype(float) * j["size"].values.astype(float) / (j["size"].values.astype(float) + .5))
    out["ridge_key"] = np.exp(b + adj)
    ga = tr[key].join(g, on=key)
    trp = a + np.nan_to_num(ga["median"].values.astype(float) * ga["size"].values.astype(float) / (ga["size"].values.astype(float) + .5))
    out["ridge_key_cons"] = out["ridge_key"] * np.exp(np.quantile(tr.y.values - trp, .2))
    lr = tr.y.values - np.log(tr.f_live.values.astype(float)); m = np.isfinite(lr)
    cons = {k: float(np.exp(np.quantile(lr[m & (tr.kind == k).values], .2))) for k in ("goblin", "demon") if (m & (tr.kind == k).values).any()}
    out["live_times_q20"] = te.f_live.values.astype(float) * te.kind.map(cons).values.astype(float)
    return out


MODELS = ["iso_model", "iso_baseline", "iso_distance", "ridge", "ridge_key", "ridge_key_cons", "live_times_q20"]


def walk(Q, targets, min_train=800):
    """weekly walk-forward: a leg of week w is priced from quotes of game dates before w's Monday"""
    wk = lambda d: str((pd.Timestamp(d) - pd.Timedelta(days=pd.Timestamp(d).weekday())).date())
    T = targets.copy().reset_index(drop=True); T["wk"] = [wk(d) for d in T.d]
    for m in MODELS: T[m] = np.nan
    for w, g in T.groupby("wk"):
        tr = Q[Q.d < w]
        if len(tr) < min_train: continue
        P = predict(tr, g)
        for m in MODELS: T.loc[g.index, m] = P[m]
    return T


def errstat(g, col):
    r = g.f_real.values.astype(float); p = g[col].values.astype(float); ok = np.isfinite(p) & np.isfinite(r)
    r, p = r[ok], p[ok]
    if not len(r): return dict(n=0)
    rel = p / r - 1
    return dict(n=int(len(r)), real=float(r.mean()), pred=float(p.mean()), mae=float(np.abs(p - r).mean()), med_abs_pct=float(np.median(np.abs(rel))),
                bias_pct=float(rel.mean()), med_pct=float(np.median(rel)), over5=float((rel > .05).mean()), over15=float((rel > .15).mean()),
                under5=float((rel < -.05).mean()), within3=float((np.abs(rel) <= .03).mean()), p10=float(np.quantile(rel, .1)), p90=float(np.quantile(rel, .9)))


def table(T, by, col="f_live", minn=30):
    rows = []
    for k, g in T.groupby(by, observed=True):
        s = errstat(g, col)
        if s["n"] >= minn:
            k = k if isinstance(k, tuple) else (k,)
            rows.append(dict(zip(by, [str(x) for x in k]), **s))
    return pd.DataFrame(rows)


def selection(T, cols, pcol="pb", tops=(5, 10, 20, 50)):
    rows = []
    for col in cols:
        E = T.dropna(subset=[col, pcol]).copy()
        E["v"] = E[pcol] * E[col] * 1.7857 - 1
        for n in tops:
            for kind in ("all", "demon", "goblin"):
                g = E if kind == "all" else E[E.kind == kind]
                g = g.assign(rk=g.groupby("d").v.rank(ascending=False, method="first"))
                g = g[g.rk <= n]
                s = errstat(g, col)
                if s["n"]:
                    rows.append(dict(rank_by=col, top=n, kind=kind, days=int(g.d.nunique()), shown_ev=float(g.v.mean()),
                                     real_price_ev=float((g[pcol] * g.f_real * 1.7857 - 1).mean()), **s))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ main
def main():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout='600s'")
    Q, M, N, S, H = load(c)
    K = ["d", "nm", "prop", "line", "side"]
    Q = Q.merge(M[K + ["anchor", "tier", "f_tbl", "tkind", "price_reason", "snap"]], on=K, how="left")
    Q["std"] = Q.std_line.fillna(Q.anchor)
    Q = attach(c, Q, N, S, H)
    Q["y"] = np.log(Q.f_real.astype(float)); Q["month"] = Q.d.astype(str).str[:7]
    emit("coverage", Q.groupby(["month", "src"]).size().rename("n").reset_index())
    emit("tier_kind_mismatch", Q.assign(tk=Q.tkind.astype(object).fillna("no_row")).groupby(["kind", "tk"]).size().rename("n").reset_index())
    T = walk(Q, Q); log("walk-forward done")

    T["dist_bin"] = pd.cut(T.s, [-99, -2, -1.25, -.75, -.25, .25, .75, 1.25, 2, 99], labels=["<-2", "-2..-1.25", "-1.25..-.75", "-.75..-.25", "-.25...25", ".25...75", ".75..1.25", "1.25..2", ">2"])
    T["gap_bin"] = pd.cut(T.gap, [-2, -.35, -.2, -.1, 0, .1, .2, .3, .4, 2], labels=["<-.35", "-.35..-.2", "-.2..-.1", "-.1..0", "0...1", ".1...2", ".2...3", ".3...4", ">.4"])
    T["units"] = pd.cut(np.abs(T.line - T["std"]), [-1, 1, 2, 3, 5, 8, 99], labels=["<=1", "1..2", "2..3", "3..5", "5..8", ">8"])
    T["pred_bin"] = pd.cut(T.f_live, [0, .7, .85, .999, 1.001, 1.25, 1.5, 2, 3, 99], labels=["<.7", ".7-.85", ".85-1", "1 (as standard)", "1-1.25", "1.25-1.5", "1.5-2", "2-3", "3+"])
    T["minutes"] = pd.cut(T.exp_min, [-1, 18, 24, 30, 99], labels=["<18", "18-24", "24-30", "30+"])
    T["std_level"] = np.ceil(T.groupby("prop")["std"].rank(pct=True) * 3).map({1.0: "low", 2.0: "mid", 3.0: "high"})
    T["ptier"] = T.tier.abs()
    emit("acc_overall", table(T.assign(a="all"), ["a"]))
    emit("acc_month", table(T, ["month", "kind"]))
    emit("acc_kind_side_src", table(T, ["kind", "side", "src"]))
    emit("acc_prop", table(T, ["prop", "kind"], minn=80))
    emit("acc_dist", table(T, ["kind", "dist_bin"]))
    emit("acc_units", table(T, ["kind", "units"]))
    emit("acc_gap", table(T, ["kind", "gap_bin"]))
    emit("acc_pred", table(T, ["kind", "pred_bin"]))
    emit("acc_minutes", table(T, ["kind", "minutes"]))
    emit("acc_stdlevel", table(T, ["kind", "std_level"]))
    emit("acc_ladder_tier", table(T, ["kind", "ptier"]))
    emit("sel_live", selection(T, ["f_live"]))

    E = T.dropna(subset=MODELS + ["f_live"]).copy()
    emit("oos_overall", pd.DataFrame([dict(model=m, **errstat(E, m)) for m in ["f_live"] + MODELS]))
    emit("oos_kind", pd.concat([table(E, ["kind"], m).assign(model=m) for m in ["f_live", "ridge_key", "iso_distance", "ridge_key_cons"]]))
    emit("oos_month", pd.concat([table(E, ["month", "kind"], m).assign(model=m) for m in ["f_live", "ridge_key"]]))
    emit("oos_side", pd.concat([table(E, ["side", "kind"], m).assign(model=m) for m in ["f_live", "ridge_key"]]))
    emit("oos_prop", table(E, ["prop", "kind"], "ridge_key", 100))
    pb_ = lambda m: pd.cut(E[m], [0, .7, .85, 1, 1.25, 1.5, 2, 3, 99]).astype(str)
    emit("oos_pred", pd.concat([table(E.assign(pbin=pb_(m)), ["kind", "pbin"], m).assign(model=m) for m in ["f_live", "ridge_key"]]))
    emit("oos_sel", selection(E, ["f_live", "iso_model", "iso_distance", "ridge", "ridge_key", "ridge_key_cons", "live_times_q20"]))

    # ---- representativeness: captured against every window-board alternate on quoted dates
    B = M[(M.snap == "window") & (M.tkind.isin(["goblin", "demon"]))].copy()
    B = B[B.d.isin(list(Q.d.unique())) & (B.d >= "2026-11-01")].rename(columns={"tkind": "kind"}); B["std"] = B.anchor
    B = attach(c, B.reset_index(drop=True), N, S, H); log("board alternates", len(B))
    B["cap"] = B.set_index(K).index.isin(Q.set_index(K).index)
    day = B.groupby("d").cap.agg(["size", "sum", "mean"])
    emit("rep_daily", dict(days=int(len(day)), board_legs_per_day=float(day["size"].mean()), captured_on_board_per_day=float(day["sum"].mean()), share=float(B.cap.mean()),
                           share_nov=float(B[B.d < "2026-12-01"].cap.mean()), share_dec=float(B[B.d >= "2026-12-01"].cap.mean()), min_day=float(day["mean"].min()), max_day=float(day["mean"].max())))
    D = B[B.d >= "2026-12-01"].assign(abs_s=lambda x: x.s.abs(), under=lambda x: (x.side == "Under").astype(float))
    emit("rep_compare_dec", D.groupby(["kind", "cap"])[["s", "abs_s", "pb", "gap", "f_live", "exp_min", "std", "under"]].mean().reset_index()
         .merge(D.groupby(["kind", "cap"]).size().rename("n").reset_index(), on=["kind", "cap"]))
    mix = D.groupby("prop").agg(board=("cap", "size"), captured=("cap", "sum"), share=("cap", "mean")).reset_index()
    emit("rep_prop_dec", mix.sort_values("board", ascending=False))

    # ---- the live numbers, 2026-12-17 onward
    W = walk(Q, B[B.d >= "2026-12-17"]); log("priced live board", len(W))
    W = W.merge(Q[K + ["f_real"]], on=K, how="left")
    R = q(c, """SELECT game_date::text d, player_id::text pid, prop, line::float8 line, side, line_type kind, hit_prob::float8 hp, hit_rate_est::float8 est, roi::float8 roi,
                  breakeven::float8 be, built_at::text built FROM nba_score.board_roi WHERE app='prizepicks' AND game_date >= '2026-12-17'""")
    R["pid"] = pidnorm(R.pid); R["side"] = np.where(R.side.astype(str).str.lower().isin(["under", "less"]), "Under", "Over")
    C = q(c, "SELECT asof::text asof, lt, side, a::float8 a, b::float8 b, c::float8 c FROM nba_score.roi_coef WHERE app='prizepicks' AND asof >= '2026-11-01'")
    def coef(d, lt, side):
        x = C[(C["lt"] == lt) & (C["side"].astype(str).str.lower() == side.lower()) & (C["asof"] <= d)].sort_values("asof")
        return (np.nan,) * 3 if not len(x) else (x.a.iloc[-1], x.b.iloc[-1], x.c.iloc[-1])
    cc = {k: coef(*k) for k in set(zip(R.d, R.kind, R.side))}
    coefs = lambda X_: np.array([cc[k] for k in zip(X_.d, X_.kind, X_.side)], float)
    def roi_at(f, X_, abc_):
        be = np.minimum(.99, .56 / f)
        p = np.where(np.isfinite(abc_[:, 0]), sig(abc_[:, 0] + abc_[:, 1] * lgt(X_.hp.values.astype(float)) + abc_[:, 2] * lgt(be)), X_.hp.values.astype(float))
        p = np.clip(p, .005, .995)
        return np.where(np.isfinite(be), p / be - 1, np.nan), p
    A = R.kind.isin(["goblin", "demon"]).values
    rr, _ = roi_at(.56 / R.be.values, R, coefs(R))
    ad = np.abs(rr - R.roi.values)
    emit("reproduce_stored_roi", [dict(d=d_, n=int(m_.sum()), mean_abs_diff=float(np.nanmean(ad[m_])), share_within_001=float((ad[m_] < .001).mean()))
                                  for d_ in sorted(R.d.unique()) for m_ in [A & (R.d == d_).values]])
    # days before 12-23 were written by an older leg estimate, so the damage comparison keeps each stored estimate and moves it ONLY by the
    # price term: logit(p_new) = logit(stored est) + c * (logit(be_new) - logit(be_stored)); at the shown factor it returns the stored ROI exactly
    def roi_at(f, X_, abc_):
        be = np.minimum(.99, .56 / f)
        est = X_.est.values.astype(float)
        p = np.where(np.isfinite(abc_[:, 2]), sig(lgt(est) + abc_[:, 2] * (lgt(be) - lgt(X_.be.values.astype(float)))), est)
        p = np.clip(p, .005, .995)
        return np.where(np.isfinite(be), p / be - 1, np.nan), p
    PK = ["d", "pid", "prop", "line", "side"]
    J = R[A].merge(W[PK + ["f_real", "ridge_key", "ridge_key_cons", "src"]].drop_duplicates(PK), on=PK, how="left").reset_index(drop=True)
    abcj = coefs(J); J["f_shown"] = .56 / J.be
    for name, col in (("roi_real", "f_real"), ("roi_corr", "ridge_key"), ("roi_cons", "ridge_key_cons")):
        J[name], _ = roi_at(J[col].values.astype(float), J, abcj)
        J.loc[J[col].isna(), name] = np.nan
    def dmg(g):
        a = g.dropna(subset=["roi_real"]); b = g.dropna(subset=["roi_corr"])
        return dict(n=len(g), pos_shown=int((g.roi > 0).sum()),
                    n_cap=len(a), cap_factor_shown=a.f_shown.mean(), cap_factor_real=a.f_real.mean(), cap_factor_over_pct=(a.f_shown / a.f_real - 1).mean(),
                    cap_roi_shown=a.roi.mean(), cap_roi_real=a.roi_real.mean(), cap_pos_shown=int((a.roi > 0).sum()), cap_pos_to_neg=int(((a.roi > 0) & (a.roi_real <= 0)).sum()),
                    cap_neg_to_pos=int(((a.roi <= 0) & (a.roi_real > 0)).sum()),
                    n_corr=len(b), corr_factor_shown=b.f_shown.mean(), corr_factor=b.ridge_key.mean(), corr_over_pct=(b.f_shown / b.ridge_key - 1).mean(),
                    corr_roi_shown=b.roi.mean(), corr_roi=b.roi_corr.mean(), corr_pos_shown=int((b.roi > 0).sum()), corr_pos_to_neg=int(((b.roi > 0) & (b.roi_corr <= 0)).sum()),
                    corr_neg_to_pos=int(((b.roi <= 0) & (b.roi_corr > 0)).sum()), cons_pos_to_neg=int(((b.roi > 0) & (b.roi_cons <= 0)).sum()))
    top = J.assign(rk=J.groupby(["d", "kind"]).roi.rank(ascending=False, method="first"))
    rows = [dict(set="all", kind=k, **dmg(g)) for k, g in J.groupby("kind")] + [dict(set="top20_per_day_by_shown_roi", kind=k, **dmg(g)) for k, g in top[top.rk <= 20].groupby("kind")] \
        + [dict(set="shown_positive", kind=k, **dmg(g)) for k, g in J[J.roi > 0].groupby("kind")]
    emit("board_damage", pd.DataFrame(rows))
    emit("board_damage_day", pd.DataFrame([dict(d=k, **dmg(g)) for k, g in J.groupby("d")]))

    # ---- graded outcomes of shown-positive alternates, paid at each price (small sample; descriptive)
    X = q(c, """SELECT game_date::text d, player_id::text pid, prop, line::float8 line, side, won::int won FROM nba_research.x2_legs
                WHERE app='prizepicks' AND game_date >= '2026-12-17' AND won IS NOT NULL AND line_type IN ('goblin','demon')""")
    X["pid"] = pidnorm(X.pid); X["side"] = np.where(X.side == "U", "Under", "Over")
    Z = J.merge(X.drop_duplicates(PK), on=PK, how="inner")
    out = []
    for nm, g in (("shown_positive", Z[Z.roi > 0]), ("top20", Z.assign(rk=Z.groupby(["d", "kind"]).roi.rank(ascending=False, method="first")).query("rk<=20"))):
        h = g.dropna(subset=["f_real"])
        out.append(dict(set=nm, n=len(g), days=g.d.nunique(), hit=g.won.mean(), roi_at_shown_factor=(g.won * g.f_shown / .56 - 1).mean(), roi_at_corrected=(g.won * g.ridge_key / .56 - 1).mean(),
                        n_captured=len(h), hit_captured=h.won.mean(), cap_roi_at_shown=(h.won * h.f_shown / .56 - 1).mean(), cap_roi_at_real=(h.won * h.f_real / .56 - 1).mean()))
    emit("outcomes", pd.DataFrame(out))

    # ---- live slips with a goblin / demon leg
    L = q(c, "SELECT game_date::text d, strategy, k, size, structure, status, legs_json::text legs FROM nba_score.live_slips WHERE game_date >= '2026-12-17'")
    LQ = q(c, "SELECT game_date::text d, strategy, k, power::text power, flex::text flex, legs::text legs, quoted_at::text AS qat FROM nba_score.live_slip_quotes WHERE game_date >= '2026-12-17' AND status = 200")
    LQ = LQ.sort_values("qat").drop_duplicates(["d", "strategy", "k"], keep="last").set_index(["d", "strategy", "k"])
    pm = {(r.d, r.pid, r.prop, r.line, r.side): r.est for r in R.itertuples()}
    fr = {(r.d, r.pid, r.prop, r.line, r.side): r.f_real for r in W.itertuples() if pd.notna(r.f_real)}
    fc = {(r.d, r.pid, r.prop, r.line, r.side): r.ridge_key for r in W.itertuples() if pd.notna(r.ridge_key)}
    slips = []
    for s in L.itertuples():
        legs = json.loads(s.legs)
        if not isinstance(legs, list) or not any(str(l.get("tier", "R"))[:1] in "DG" for l in legs): continue
        ls, keys, p = [], [], []
        for l in legs:
            t = str(l.get("tier", "R"))[:1]
            key = (s.d, str(l.get("player_id")).replace("nba_", ""), l.get("prop"), float(l.get("line")), "Under" if str(l.get("side")).lower() in ("under", "less") else "Over")
            keys.append((t, key, float(l.get("factor") or 1.0)))
            ls.append({"line_type": {"D": "demon", "G": "goblin"}.get(t, "standard"), "side": "less" if key[4] == "Under" else "more", "game_id": l.get("event_id"), "player": l.get("player"), "mult": float(l.get("factor") or 1.0)})
            p.append(pm.get(key))
        rec = dict(d=s.d, strategy=s.strategy, k=s.k, status=s.status, n=len(ls), structure=s.structure)
        fsets = {"model": [f for _, _, f in keys], "corr": [f if t == "R" else fc.get(key) for t, key, f in keys], "real_or_corr": [f if t == "R" else fr.get(key, fc.get(key)) for t, key, f in keys]}
        rec["alt_legs"] = sum(t != "R" for t, _, _ in keys); rec["alt_captured"] = sum(t != "R" and key in fr for t, key, _ in keys)
        try:
            for nm, fv in fsets.items():
                if any(v is None or not np.isfinite(v) for v in fv): continue
                lx = [dict(l, mult=float(v)) for l, v in zip(ls, fv)]
                for mode in ("conservative", "central"):
                    rec[f"all_{nm}_{mode}"] = slip_payout("prizepicks", s.structure, lx, ["hit"] * len(lx), mode=mode)
                    if all(v is not None and np.isfinite(v) for v in p):
                        ev = -1.0
                        for res in itertools.product((1, 0), repeat=len(lx)):
                            pr = np.prod([pp if h else 1 - pp for pp, h in zip(p, res)])
                            ev += pr * slip_payout("prizepicks", s.structure, lx, ["hit" if h else "miss" for h in res], mode=mode)
                        rec[f"ev_{nm}_{mode}"] = ev
        except Exception as e:
            rec["error"] = str(e)[:80]
        k = (s.d, s.strategy, s.k)
        if k in LQ.index:
            z = LQ.loc[k]; raw = z.power if str(s.structure).lower().startswith("p") else z.flex
            tab = json.loads(raw) if pd.notna(raw) else None
            ql = json.loads(z.legs)
            same = sorted((round(float(x["line"]), 1), str(x.get("name"))) for x in ql) == sorted((round(float(l["line"]), 1), str(l.get("player"))) for l in legs)
            if tab and same and str(s.size) in tab: rec["quoted_all_hit"] = float(tab[str(s.size)].get(str(s.size), np.nan))
        slips.append(rec)
    SL = pd.DataFrame(slips)
    log("alt slips", len(SL))
    if len(SL):
        summ = dict(slips=len(SL), days=int(SL.d.nunique()), alt_legs=int(SL.alt_legs.sum()), alt_legs_captured=int(SL.alt_captured.sum()),
                    errors=int(SL.error.notna().sum()) if "error" in SL else 0)
        for mode in ("conservative", "central"):
            for other in ("corr", "real_or_corr"):
                a, b = f"ev_model_{mode}", f"ev_{other}_{mode}"
                if a in SL and b in SL:
                    h = SL.dropna(subset=[a, b])
                    summ[f"{mode}_{other}"] = dict(n=len(h), payout_model=float(h[f"all_model_{mode}"].mean()), payout_other=float(h[f"all_{other}_{mode}"].mean()),
                                                  median_payout_ratio=float((h[f"all_model_{mode}"] / h[f"all_{other}_{mode}"]).median()), ev_model=float(h[a].mean()), ev_other=float(h[b].mean()),
                                                  pos_model=int((h[a] > 0).sum()), pos_to_neg=int(((h[a] > 0) & (h[b] <= 0)).sum()), neg_to_pos=int(((h[a] <= 0) & (h[b] > 0)).sum()))
        if "quoted_all_hit" in SL:
            h = SL.dropna(subset=["quoted_all_hit"])
            summ["quoted"] = dict(n=len(h), pp_quote=float(h.quoted_all_hit.mean()),
                                  **{m: dict(payout=float(h[f"all_model_{m}"].mean()), median_ratio_to_quote=float((h[f"all_model_{m}"] / h.quoted_all_hit).median()),
                                             over_5pct=float((h[f"all_model_{m}"] / h.quoted_all_hit > 1.05).mean())) for m in ("conservative", "central") if f"all_model_{m}" in h})
        emit("slip_damage", summ)

    c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_ppmult_out (section text PRIMARY KEY, payload jsonb, built_at timestamptz DEFAULT now())")
    for k, v in OUT.items():
        c.execute("INSERT INTO nba_research.x2_ppmult_out (section, payload) VALUES (%s, %s) ON CONFLICT (section) DO UPDATE SET payload = EXCLUDED.payload, built_at = now()",
                  (k, json.dumps(v, default=str).replace("NaN", "null")))
    log("done")


if __name__ == "__main__":
    main()
