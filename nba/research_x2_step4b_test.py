#!/usr/bin/env python3
"""
X2 STEP-4B TEST (read-only). Does carrying the day-of availability adjustment into final_hp help on graded legs?
Recomputes final_hp for the whole 2026-27 season with build_final_hp.py's OWN code, twice: (a) stored baseline, as the pipeline
does today; (b) baseline with nba_score.availability_delta applied first (same filter as score_board_legs.py step 3).
Nothing in production is written: every connection made by imported pipeline code goes through a guard cursor that refuses writes
(availability_delta writes are captured in memory instead). The only table written is nba_research.x2_step4b_out.
Run: nba-research-run.yml, script=research_x2_step4b_test.py
"""
import contextlib
import datetime as dt
import io
import json
import os
import re
import sys

import numpy as np
import pandas as pd
import psycopg

sys.path.insert(0, "nba")
sys.path.insert(0, "nba/baseline")

URL = os.environ["DATABASE_URL"]
LIVE_FROM = dt.date(2026, 12, 17)        # first slate whose delta + board were built before first tip
SEASON = "2026-27"
ENV = {"FE_CMAP_VER": "3", "FE_SCORE_MODE": "pure", "FE_CONF_CUTS": "0.913,0.9253,0.9396", "FE_PROP_LAYER": "1",
       "FE_BIN_LAYER": "1", "FE_TIER_LAYER": "1", "FE_PLAYER_LAYER": "1", "FE_FINAL_BIN_LAYER": "1",
       "FE_PL1_SKIP": "double_double,two_pointers_made", "FE_SEASONS": SEASON, "FE_WRITE": "0", "FE_DATE": ""}
_real_connect = psycopg.connect
CAPTURE = []


def _norm_sql(q):
    s = q if isinstance(q, str) else str(q)
    s = re.sub(r"--[^\n]*", " ", s)
    s = re.sub(r"/\*.*?\*/", " ", s, flags=re.S)
    return re.sub(r"\s+", " ", s).strip().lower()


class GuardCursor(psycopg.Cursor):
    def execute(self, query, params=None, **kw):
        s = _norm_sql(query)
        if s.startswith(("delete from nba_score.availability_delta", "create table if not exists nba_score.availability_delta",
                         "create unique index availability_delta_uidx")):
            return super().execute("SELECT 1")
        ok = (s.startswith(("select", "set ", "show ", "create temp table _fe_", "create index on _fe_", "analyze _fe_",
                            "drop table if exists _fe_"))
              or (s.startswith(("with", "(")) and not re.search(r"\b(insert into|delete from|update [a-z_.]+ set)\b", s)))
        if not ok:
            raise RuntimeError("GUARD refused: " + s[:120])
        return super().execute(query, params, **kw)

    def executemany(self, query, params_seq, **kw):
        if _norm_sql(query).startswith("insert into nba_score.availability_delta"):
            CAPTURE.extend(list(params_seq))
            return None
        raise RuntimeError("GUARD refused executemany: " + _norm_sql(query)[:120])


def guarded_connect(*a, **kw):
    kw["autocommit"] = True
    kw["cursor_factory"] = GuardCursor
    return _real_connect(*a, **kw)


psycopg.connect = guarded_connect

import build_availability_delta as BAD      # noqa: E402
import build_final_hp as BFH                # noqa: E402
import final_hp_board_cal as BC             # noqa: E402
from nba_names import norm_name             # noqa: E402

BC.ensure_std_lines = lambda conn, day: 0

OUT_KEY = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "points_rebounds_assists": "pra",
           "points_rebounds": "pts_reb", "points_assists": "pts_ast", "rebounds_assists": "reb_ast", "blocks": "blocks",
           "steals": "steals", "turnovers": "turnovers", "blocks_steals": "stocks"}
OUT = []


def emit(section, obj):
    OUT.append((len(OUT), section, json.dumps(obj, default=str)))
    print(f"{section} | {json.dumps(obj, default=str)}", flush=True)


def q(conn, sql, params=None):
    cur = conn.execute(sql, params)
    return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def filt(df):
    """score_board_legs.py step 3 filter: move <= 0.15 and not now_out"""
    mv = (df["new_hp"].astype(float) - df["old_hp"].astype(float)).abs()
    return df[(mv <= 0.15) & (~df["reason"].astype(str).str.startswith("now_out"))]


# ------------------------------------------------------------ 1. deltas
def build_deltas(conn, dates):
    cols = ["game_date", "player_id", "prop", "line", "side", "old_hp", "new_hp", "reason"]
    parts = []
    for d in dates:
        CAPTURE.clear()
        os.environ["DELTA_ASOF"] = d.isoformat()
        os.environ["DELTA_SEASON"] = SEASON
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            BAD.main()
        rec = pd.DataFrame(list(CAPTURE), columns=cols)
        if len(rec):
            rec["game_date"] = d
        # X2_STORED_ALL=1: replay dates use the stored delta too (the one the back-data board was scored with; a recompute today
        # runs on PRUNED ladders and does not reproduce it)
        if d >= LIVE_FROM or (os.environ.get("X2_STORED_ALL") == "1" and conn.execute(
                "SELECT 1 FROM nba_score.availability_delta WHERE game_date = %s LIMIT 1", (d,)).fetchone()):
            st = q(conn, "SELECT game_date, player_id, prop, line::float8 line, side, old_hp::float8 old_hp, new_hp::float8 new_hp, reason "
                         "FROM nba_score.availability_delta WHERE game_date = %s", (d,))
            n_common, same = 0, None
            if len(st) and len(rec):
                m = st.merge(rec, on=["player_id", "prop", "line", "side"], suffixes=("_s", "_r"))
                m = m[m["reason_s"] == "reallocated"]
                n_common = len(m)
                if n_common:
                    same = round(float((abs(m.new_hp_s.astype(float) - m.new_hp_r.astype(float)) < 6e-4).mean()), 4)
            emit("delta_recompute_fidelity_live", {"date": d, "stored": len(st), "recomputed": len(rec), "common_realloc": n_common,
                                                   "new_hp_equal": same})
            parts.append(st)
        else:
            parts.append(rec)
    dl = pd.concat([p for p in parts if len(p)], ignore_index=True)
    n_all = int((dl.reason == "reallocated").sum())
    dl = filt(dl).copy()
    emit("delta_filter", {"reallocated_rows": n_all, "kept": len(dl), "rejected_move_gt_015": n_all - len(dl),
                          "dates_with_delta": int(dl.game_date.nunique())})
    dl["line"] = dl["line"].astype(float)
    dl["player_id"] = dl["player_id"].astype(str)
    return dl


# ------------------------------------------------------------ 2. final_hp, both ways
def run_fhp(delta):
    """delta None = stored baseline; else {prop: frame} applied to p_more / p_less as build_final_hp reads them"""
    real_read = pd.read_sql
    real_se = BFH.score_and_edge
    frames, moved = [], [0]

    def read_sql(sql, conn, *a, **kw):
        h = real_read(sql, conn, *a, **kw)
        if delta is not None and "FROM nba_score.baseline_history h" in sql and len(h):
            h["game_date"] = pd.to_datetime(h["game_date"]).dt.date
            prop = h["prop"].iloc[0]
            if prop in delta:
                k = h.assign(player_id=h["player_id"].astype(str), line=h["line"].astype(float))[["game_date", "player_id", "line"]]
                m = k.merge(delta[prop], on=["game_date", "player_id", "line"], how="left")
                assert len(m) == len(h)
                for col, new in (("p_more", "new_over"), ("p_less", "new_under")):
                    v = m[new].to_numpy(float)
                    hit = ~np.isnan(v)
                    h[col] = np.where(hit, v, h[col].to_numpy(float))
                    moved[0] += int(hit.sum())
        return h

    def se(final_hp, confidence):
        d = sys._getframe(1).f_locals.get("d")
        if d is not None and "baseline_hp" in d:
            frames.append(d[["game_date", "game_id", "player_id", "prop", "line", "side", "baseline_hp", "final_hp"]].copy())
        return real_se(final_hp, confidence)

    pd.read_sql, BFH.score_and_edge = read_sql, se
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            BFH.main()
    finally:
        pd.read_sql, BFH.score_and_edge = real_read, real_se
        print("\n".join(buf.getvalue().splitlines()[:30]), flush=True)
    out = pd.concat(frames, ignore_index=True)
    out["player_id"] = out["player_id"].astype(str)
    out["line"] = out["line"].astype(float)
    out["game_date"] = pd.to_datetime(out["game_date"]).dt.date
    return out.drop_duplicates(["game_date", "player_id", "prop", "line", "side"]), moved[0]


# ------------------------------------------------------------ metrics
def clip(p):
    return np.clip(p, 1e-4, 1 - 1e-4)


def logit(p):
    p = clip(p)
    return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def llv(p, y):
    p = clip(p)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def slope(p, y, w=None):
    X = np.column_stack([np.ones(len(p)), logit(p)])
    w = np.ones(len(p)) if w is None else w
    b = np.zeros(2)
    for _ in range(40):
        mu = sig(X @ b)
        g = X.T @ (w * (y - mu))
        H = (X.T * (w * mu * (1 - mu))) @ X + 1e-9 * np.eye(2)
        step = np.linalg.solve(H, g)
        b = b + step
        if np.abs(step).max() < 1e-7:
            break
    return float(b[1])


class Auc:
    def __init__(self, p, y):
        self.o = np.argsort(p, kind="mergesort")
        ps = p[self.o]
        self.g = np.concatenate([[0], np.cumsum(np.diff(ps) != 0)])
        self.y = y[self.o]

    def __call__(self, w=None):
        w = np.ones(len(self.y)) if w is None else w[self.o]
        pos = np.bincount(self.g, weights=w * self.y)
        neg = np.bincount(self.g, weights=w * (1 - self.y))
        below = np.cumsum(neg) - neg
        den = pos.sum() * neg.sum()
        return float((pos * (below + 0.5 * neg)).sum() / den) if den else float("nan")


def ci(v):
    return [round(float(np.nanpercentile(v, 2.5)), 5), round(float(np.nanpercentile(v, 97.5)), 5)]


def compare(df, name, cols, base="a", B=1000, seed=7):
    """point metrics per column; paired cluster (game) bootstrap of each column minus `base`"""
    if len(df) < 200 or df.won.nunique() < 2:
        emit("metrics", {"seg": name, "n": len(df), "note": "too few"})
        return
    y = df["won"].to_numpy(float)
    codes = pd.factorize(df["cluster"])[0]
    G = codes.max() + 1
    rng = np.random.default_rng(seed)
    W = [np.bincount(rng.integers(0, G, G), minlength=G).astype(float) for _ in range(B)]
    P = {c: df[c].to_numpy(float) for c in cols}
    A = {c: Auc(P[c], y) for c in cols}
    for c in cols:
        emit("metrics", {"seg": name, "col": c, "n": len(df), "games": int(G), "days": int(df.game_date.nunique()),
                         "hit": round(float(y.mean()), 4), "mean_p": round(float(P[c].mean()), 4),
                         "logloss": round(float(llv(P[c], y).mean()), 5), "slope": round(slope(P[c], y), 3), "auc": round(A[c](), 4)})
    L = {c: llv(P[c], y) for c in cols}
    n = np.bincount(codes, minlength=G)
    for c in cols:
        if c == base:
            continue
        d = L[c] - L[base]
        sd = np.bincount(codes, weights=d, minlength=G)
        ll_bs, auc_bs, sl_bs = [], [], []
        for i, gw in enumerate(W):
            ll_bs.append((gw * sd).sum() / (gw * n).sum())
            w = gw[codes]
            auc_bs.append(A[c](w) - A[base](w))
            if i < 300:
                sl_bs.append(slope(P[c], y, w) - slope(P[base], y, w))
        emit("delta_vs_" + base, {"seg": name, "col": c, "n": len(df), "d_logloss": round(float(d.mean()), 5), "ci": ci(ll_bs),
                                  "d_auc": round(A[c]() - A[base](), 5), "ci_auc": ci(auc_bs),
                                  "d_slope": round(slope(P[c], y) - slope(P[base], y), 4), "ci_slope": ci(sl_bs)})


def topn(df, name, cols, Ns=(5, 10, 20), base="a", B=3000, seed=11):
    """one leg per player per day, highest value first; hit rate per column; paired day bootstrap vs base"""
    days = sorted(df.game_date.unique())
    if not days:
        return
    for N in Ns:
        res = {}
        for c in cols:
            s = (df.sort_values(["game_date", c, "player_id", "prop", "line"], ascending=[True, False, True, True, True])
                 .drop_duplicates(["game_date", "player_id"]))
            s = s.groupby("game_date").head(N)
            res[c] = (s.groupby("game_date").won.sum().reindex(days, fill_value=0).to_numpy(float),
                      s.groupby("game_date").won.size().reindex(days, fill_value=0).to_numpy(float),
                      set(zip(s.game_date, s.player_id, s.prop, s.line, s.side)))
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, len(days), (B, len(days)))
        for c in cols:
            h, n, keys = res[c]
            row = {"seg": name, "N": N, "col": c, "days": len(days), "picks": int(n.sum()), "hit": round(float(h.sum() / n.sum()), 4)}
            if c != base:
                hb, nb, kb = res[base]
                diff = h[idx].sum(1) / n[idx].sum(1) - hb[idx].sum(1) / nb[idx].sum(1)
                row.update({"d_hit": round(float(h.sum() / n.sum() - hb.sum() / nb.sum()), 4), "ci": ci(diff),
                            "same_legs_as_base": round(len(keys & kb) / max(len(kb), 1), 3)})
            emit("topn", row)


def save():
    tb = "nba_research.x2_step4b_out_stored" if os.environ.get("X2_STORED_ALL") == "1" else "nba_research.x2_step4b_out"
    with _real_connect(URL) as w_:
        w_.execute("CREATE SCHEMA IF NOT EXISTS nba_research")
        w_.execute(f"CREATE TABLE IF NOT EXISTS {tb} (ord int, section text, body jsonb, built_at timestamptz DEFAULT now())")
        w_.execute(f"DELETE FROM {tb}")
        with w_.cursor() as cur:
            cur.executemany(f"INSERT INTO {tb} (ord, section, body) VALUES (%s,%s,%s)", OUT)


# ------------------------------------------------------------ main
def main():
    for k, v in ENV.items():
        os.environ[k] = v
    conn = guarded_connect(URL)
    conn.execute("SET statement_timeout = 0")
    last = conn.execute("SELECT max(game_date) FROM nba_market.board_outcomes WHERE game_date >= '2026-12-01'").fetchone()[0]
    dates = [r[0] for r in conn.execute("SELECT DISTINCT game_date FROM nba_score.board_scored WHERE game_date BETWEEN '2026-10-20' AND %s ORDER BY 1",
                                        (last,)).fetchall()]
    emit("window", {"first": dates[0], "last_graded": last, "slates": len(dates), "live_pre_tip": sum(d >= LIVE_FROM for d in dates)})
    dl = build_deltas(conn, dates)
    ov = dl[dl.side == "Over"][["game_date", "player_id", "prop", "line", "old_hp", "new_hp"]].rename(columns={"new_hp": "new_over", "old_hp": "old_over"})
    un = dl[dl.side == "Under"][["game_date", "player_id", "prop", "line", "new_hp"]].rename(columns={"new_hp": "new_under"})
    w = ov.merge(un, on=["game_date", "player_id", "prop", "line"])
    for c in ("new_over", "new_under", "old_over"):
        w[c] = w[c].astype(float)
    w = w.drop_duplicates(["game_date", "player_id", "prop", "line"])
    wide = {prop: g[["game_date", "player_id", "line", "new_over", "new_under"]] for prop, g in w.groupby("prop")}

    A, _ = run_fhp(None)
    Bf, moved = run_fhp(wide)
    emit("recompute", {"legs_a": len(A), "legs_b": len(Bf), "baseline_cells_replaced": moved})
    key = ["game_date", "player_id", "prop", "line", "side"]
    F = A.rename(columns={"final_hp": "a", "baseline_hp": "base_a"}).merge(
        Bf[key + ["final_hp", "baseline_hp"]].rename(columns={"final_hp": "b", "baseline_hp": "base_b"}), on=key, validate="1:1")

    bs = q(conn, """SELECT game_date, app, player_id, player, prop, line::float8 line, side, final_hp::float8 stored,
                           baseline_hp::float8 stored_base FROM nba_score.board_scored
                    WHERE game_date BETWEEN %s AND %s AND app IN ('prizepicks','underdog')""", (dates[0], last))
    bs["player_id"] = bs["player_id"].astype(str)
    L = bs.merge(F, on=key, how="left")
    emit("coverage", {"board_rows_pp_ud": len(bs), "exact_recomputed": int(L.a.notna().sum()), "share": round(float(L.a.notna().mean()), 4)})
    L = L[L.a.notna()].copy()

    L = L.merge(w[["game_date", "player_id", "prop", "line", "old_over", "new_over"]], on=["game_date", "player_id", "prop", "line"], how="left")
    L["adj"] = L.new_over.notna()
    sgn = np.where(L.side == "Over", 1.0, -1.0)
    L["shift"] = np.where(L.adj, sgn * (L.new_over - L.old_over), 0.0)
    L["b_add"] = np.where(L.adj, sig(logit(L.a.to_numpy(float)) + logit(L.base_b.to_numpy(float)) - logit(L.base_a.to_numpy(float))), L.a)

    # ---- evidence: what the board stored on live days, legs that carry an adjustment
    ev = L[(L.game_date >= LIVE_FROM) & L.adj].copy()
    ev["board_has_adj_base"] = (ev.stored_base - ev.base_b).abs() < 6e-4
    ev["final_equals_unadj"] = (ev.stored - ev.a).abs() < 6e-4
    ev["gap"] = (ev.b - ev.stored).abs()
    ev["base_gap"] = (ev.base_b - ev.base_a).abs()
    ev["b_differs_a"] = (ev.b - ev.a).abs() >= 6e-4

    def evrow(g, extra):
        r = {"n": len(g), "base_carries_adj": round(float(g.board_has_adj_base.mean()), 4),
             "final_is_unadjusted": round(float(g.final_equals_unadj.mean()), 4),
             "fix_would_change_final": round(float(g.b_differs_a.mean()), 4),
             "final_ignores_where_fix_changes": round(float(g[g.b_differs_a].final_equals_unadj.mean()), 4) if g.b_differs_a.any() else None,
             "mean_abs_base_move": round(float(g.base_gap.mean()), 4), "mean_abs_final_gap": round(float(g.gap.mean()), 4),
             "p95_final_gap": round(float(g.gap.quantile(.95)), 4), "gap_ge_02": round(float((g.gap >= .02).mean()), 4),
             "gap_ge_05": round(float((g.gap >= .05).mean()), 4)}
        r.update(extra)
        return r

    live_all = L[L.game_date >= LIVE_FROM]
    emit("evidence", {"live_exact_legs": len(live_all), "with_adjustment": len(ev), "share": round(len(ev) / max(len(live_all), 1), 4),
                      "stored_final_equals_recomputed_a_all": round(float(((live_all.stored - live_all.a).abs() < 6e-4).mean()), 4)})
    if len(ev):
        emit("evidence", evrow(ev, {"by": "all"}))
        for col in ("app", "prop", "game_date"):
            for v, g in ev.groupby(col):
                emit("evidence", evrow(g, {"by": col, "v": v}))
    save()

    # ---- outcomes, market, standard line
    oc = q(conn, """SELECT DISTINCT game_date, nba_ref.norm_name(player) nm,
                           replace(replace(market_key,'player_',''),'_alternate','') rk, side, line::float8 line,
                           ((leg_result = 'over_win') = (side = 'Over'))::int won
                    FROM nba_market.board_outcomes WHERE leg_result IN ('over_win','under_win') AND game_date BETWEEN %s AND %s""",
           (dates[0], last))
    oc["prop"] = oc.rk.map(OUT_KEY)
    oc = oc.dropna(subset=["prop"]).drop_duplicates(["game_date", "nm", "prop", "side", "line"])
    L["nm"] = L.player.map(norm_name)
    G = L.merge(oc[["game_date", "nm", "prop", "side", "line", "won"]], on=["game_date", "nm", "prop", "side", "line"])
    mk = q(conn, """SELECT game_date, player, market, line::float8 line, p_over_book::float8 p
                    FROM nba_market.rung_market WHERE game_date BETWEEN %s AND %s AND p_over_book IS NOT NULL
                      AND snapshot_label = 'window'""", (dates[0], last))
    mk["prop"] = mk.market.map(lambda m: OUT_KEY.get(str(m).replace("player_", "").replace("_alternate", "")))
    mk["nm"] = mk.player.map(norm_name)
    mk = mk.dropna(subset=["prop"]).groupby(["game_date", "nm", "prop", "line"], as_index=False).p.mean()
    G = G.merge(mk, on=["game_date", "nm", "prop", "line"], how="left")
    G["m"] = np.where(G.side == "Over", G.p, 1 - G.p)
    std = q(conn, "SELECT game_date, player_id, prop, line::float8 l0 FROM nba_score.board_std_line WHERE game_date BETWEEN %s AND %s", (dates[0], last))
    std["player_id"] = std.player_id.astype(str)
    G = G.merge(std, on=["game_date", "player_id", "prop"], how="left")
    G["is_std"] = (G.line - G.l0).abs() < 1e-9
    G["cluster"] = G.game_date.astype(str) + "|" + G.game_id.astype(str)

    by_app = G
    U = G.sort_values(["app"]).drop_duplicates(key).copy()         # one row per leg across the two apps
    emit("graded", {"rows_by_app": int(len(by_app)), "unique_legs": int(len(U)), "adjusted_unique": int(U.adj.sum()),
                    "live_unique": int((U.game_date >= LIVE_FROM).sum()), "live_adjusted": int(((U.game_date >= LIVE_FROM) & U.adj).sum()),
                    "with_market": int(U.m.notna().sum())})

    cols = ["a", "b", "b_add", "base_a", "base_b"]
    wins = {"live_pre_tip": U[U.game_date >= LIVE_FROM], "replay": U[U.game_date < LIVE_FROM], "all": U}
    for wn, D in wins.items():
        emit("span", {"win": wn, "first": D.game_date.min(), "last": D.game_date.max(), "days": int(D.game_date.nunique()), "n": len(D)})
        compare(D, wn + "|all_exact", cols)
        compare(D[D.adj], wn + "|adjusted", cols)
        compare(D[D.adj & (D["shift"] > 0.005)], wn + "|adjusted_up", ["a", "b", "b_add"])
        compare(D[D.adj & (D["shift"] < -0.005)], wn + "|adjusted_down", ["a", "b", "b_add"])
        compare(D[~D.adj], wn + "|not_adjusted", ["a", "b"])
        compare(D[D.m.notna()], wn + "|all_with_market", ["a", "b", "b_add", "m"])
        compare(D[D.m.notna() & D.adj], wn + "|adjusted_with_market", ["a", "b", "b_add", "m"])
        compare(D[D.is_std], wn + "|standard_line", ["a", "b", "b_add"])
        compare(D[D.is_std & D.adj], wn + "|standard_line_adjusted", ["a", "b", "b_add"])
        topn(D[D.is_std], wn + "|top_standard_line", ["a", "b", "b_add"])
        topn(D[D.is_std & D.m.notna()], wn + "|top_standard_with_market", ["a", "b", "m"])
        topn(D, wn + "|top_all_rungs", ["a", "b", "b_add"], Ns=(10, 20))
        topn(D[D.adj & D.is_std], wn + "|top_among_adjusted_standard", ["a", "b"], Ns=(5, 10))
        save()
    for wn in ("live_pre_tip", "all"):
        D = by_app if wn == "all" else by_app[by_app.game_date >= LIVE_FROM]
        for app, g in D.groupby("app"):
            compare(g, f"{wn}|app={app}", ["a", "b"])
            compare(g[g.adj], f"{wn}|app={app}|adjusted", ["a", "b"])
            topn(g[g.is_std], f"{wn}|app={app}|top_standard", ["a", "b"], Ns=(10,))
    for pr, g in U[U.adj].groupby("prop"):
        compare(g, f"all|prop={pr}|adjusted", ["a", "b"], B=500)
    # stored board value on live days (what was really shown) against b
    D = U[U.game_date >= LIVE_FROM]
    compare(D, "live_pre_tip|stored_board_value", ["stored", "b", "stored_base"], base="stored")
    compare(D[D.adj], "live_pre_tip|adjusted|stored_board_value", ["stored", "b", "stored_base"], base="stored")
    conn.close()
    save()
    print("DONE", len(OUT), flush=True)


if __name__ == "__main__":
    main()
