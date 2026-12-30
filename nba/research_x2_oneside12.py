#!/usr/bin/env python3
"""X2 ONESIDE12: do one-sided sportsbook prices (fanatics steals+blocks, Over-only alternate ladders) predict legs that have NO two-sided price?
Research only, NBA. READ-ONLY: prints, writes nothing. Run: nba-research-run.yml script=research_x2_oneside12.py"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, psycopg
import nba_names as NN
T0 = time.time(); log = lambda *a: print(f"PG|[{time.time()-T0:5.0f}s]", *a, flush=True)
PROP = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "steals": "steals", "blocks": "blocks", "blocks_steals": "stocks", "points_rebounds": "pts_reb",
        "points_assists": "pts_ast", "rebounds_assists": "reb_ast", "points_rebounds_assists": "pra"}
BK = "'draftkings','fanduel','betmgm','williamhill_us','betrivers','bovada','betonlineag','fanatics'"
LEG = """WITH s AS MATERIALIZED (SELECT game_date,app,name_key,prop,line::real line,side::text side,p_base,break_even FROM nba_research.x2_final2_v WHERE game_date>='{a}' AND game_date<'{b}' AND app IN ('prizepicks','underdog','sleeper','fliff_sb')),
 l AS MATERIALIZED (SELECT game_date,app,name_key,prop,line::real line,side,won,p_mkt,line_type FROM nba_research.x2_legs WHERE game_date>='{a}' AND game_date<'{b}' AND app IN ('prizepicks','underdog','sleeper','fliff_sb') AND playable IS NOT FALSE AND won IS NOT NULL AND void IS NOT TRUE)
 SELECT l.game_date::text d,l.app,l.name_key nk,l.prop,l.line::float8 line,l.side,l.won::int y,l.p_mkt::float8 px,s.p_base::float8 pb,s.break_even::float8 be,l.line_type lt FROM l JOIN s USING (game_date,app,name_key,prop,line,side)"""
BOOK = f"""SELECT game_date::text d,bookmaker bk,market_key mk,player,side,line::float8 line,price::float8 price,snapshot_ts ts FROM nba_market.board_snapshots WHERE game_date>='{{a}}' AND game_date<'{{b}}' AND bookmaker IN ({BK})
 AND snapshot_label='window' AND length(event_id)=32 AND line IS NOT NULL AND snapshot_ts<commence_time AND side IN ('Over','Under')"""
lg = lambda p: np.log(np.clip(p, .005, .995) / (1 - np.clip(p, .005, .995))); ex = lambda z: 1 / (1 + np.exp(-z))
ll = lambda y, p: -(y * np.log(np.clip(p, .005, .995)) + (1 - y) * np.log(1 - np.clip(p, .005, .995)))


def fit(X, y, g=None):
    X = np.c_[np.ones(len(y)), X]; b = np.zeros(X.shape[1])
    for _ in range(40):
        p = ex(X @ b); H = (X * (p * (1 - p))[:, None]).T @ X + 1e-9 * np.eye(X.shape[1]); st = np.linalg.solve(H, X.T @ (y - p)); b += st
        if abs(st).max() < 1e-9: break
    if g is None: return b
    u, k = np.unique(g, return_inverse=True); S = np.zeros((len(u), X.shape[1])); np.add.at(S, k, X * (y - p)[:, None]); V = np.linalg.inv(H); return b, b / np.sqrt(np.diag(V @ (S.T @ S) @ V))


def ci(v, g, k_=1.):
    u, k = np.unique(g, return_inverse=True); s = np.bincount(k, v); n = np.bincount(k); W = np.random.default_rng(1).integers(0, len(u), (3000, len(u))); z = s[W].sum(1) / n[W].sum(1)
    return f"{k_*np.mean(v):+.1f} [{k_*np.percentile(z,2.5):+.1f},{k_*np.percentile(z,97.5):+.1f}]"


def main():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    for s in ("default_transaction_read_only = on", "max_parallel_workers_per_gather = 0", "statement_timeout='300s'"): c.execute("SET " + s)
    out = []; cov = []
    for a0, b0 in (("2024-10-20", "2025-06-25"), ("2025-10-20", "2026-06-25"), ("2026-10-20", "2026-12-30")):
        for a in pd.date_range(a0, b0, freq="5D"):
            b = min(a + pd.Timedelta(days=5), pd.Timestamp(b0))
            if a >= b: continue
            q = lambda t: (lambda cur: pd.DataFrame(cur.fetchall(), columns=[x.name for x in cur.description]))(c.execute(t.format(a=a.date(), b=b.date())))
            L = q(LEG); B = q(BOOK)
            if not len(L) or not len(B): continue
            nm = {p: NN.norm_name(p) for p in B.player.unique()}; B["nk"] = B.player.map(nm); B["nk"] = B.nk.map(lambda x: NN.NAME_OVERRIDES.get(x, x))
            L["nk0"] = L.nk.map(lambda x: NN.NAME_OVERRIDES.get(x, x))
            B["alt"] = B.mk.str.endswith("_alternate"); B["prop"] = B.mk.str.replace("player_", "", n=1).str.replace("_alternate", "").map(PROP); B = B.dropna(subset=["prop", "price"]); B = B[B.price.abs() >= 100]
            B["ip"] = np.where(B.price > 0, 100 / (B.price + 100), -B.price / (-B.price + 100))
            B = B.sort_values("alt").drop_duplicates(["d", "bk", "nk", "prop", "line", "side"])
            two = B.groupby(["d", "bk", "nk", "prop", "line"]).side.transform("nunique") == 2
            o = B[~two & (B.side == "Over")]; o = o.assign(x=lg(o.ip)); k = ["d", "nk", "prop", "line"]
            G = o.groupby(k).agg(x=("x", "mean"), nb=("bk", "nunique"), fan=("bk", lambda v: int("fanatics" in set(v)))).reset_index().rename(columns={"nk": "nk0"})
            out.append(L[L.px.isna()].merge(G, on=["d", "nk0", "prop", "line"], how="left")); cov.append(L.assign(p=L.px.notna()).groupby(["app", "prop"]).p.agg(["sum", "size"]))
        log(a0, "no-price rows", sum(map(len, out)))
    D = pd.concat(out, ignore_index=True); D["y"] = D.y.astype(float); D["pb"] = D.pb.astype(float); D["be"] = D.be.astype(float); D["over"] = D.side == "O"
    D["s"] = np.where(D.d < "2025-08", "24-25", np.where(D.d < "2026-08", "25-26", "26-27")); D["mo"] = D.d.str[:7]
    D["pbo"] = np.where(D.over, D.pb, 1 - D.pb); D["yo"] = np.where(D.over, D.y, 1 - D.y)
    t = D[D.prop.isin(PROP.values())].groupby(["s", "app", "prop"]).agg(n=("y", "size"), priced=("x", "count")).reset_index(); t["pct"] = (100 * t.priced / t.n).round()
    print("COVERAGE of no-price legs by a one-sided price\n" + t.to_string(index=False), flush=True)
    D = D.dropna(subset=["x", "pb"]); D["fam"] = np.where(D.prop == "stocks", "stocks", np.where(D.prop.isin(["steals", "blocks"]), "stl/blk", np.where(D.prop == "threes_made", "threes", np.where(D.prop.isin(["points", "rebounds", "assists"]), "core", "combo"))))
    U = D.drop_duplicates(["d", "nk", "prop", "line"]).copy()          # one Over outcome per line
    D["q"] = np.nan; D["r"] = np.nan; D["j"] = np.nan; U["q"] = np.nan; U["r"] = np.nan; U["j"] = np.nan
    for f in ("stocks", "threes", "core", "combo"):
        z = U[U.fam == f]
        for m in sorted(z.mo.unique()):
            h = z[z.mo < m]
            if len(h) < 400 or h.d.nunique() < 15: continue
            lb = lambda v: np.c_[lg(v.pbo)]; bq = fit(np.c_[h.x], h.yo.values); br = fit(lb(h), h.yo.values); bj = fit(np.c_[h.x, lg(h.pbo)], h.yo.values)
            for T in (U, D):
                g = (T.fam == f) & (T.mo == m); v = T[g]; T.loc[g, "q"] = ex(bq[0] + bq[1] * v.x); T.loc[g, "r"] = ex(br[0] + br[1] * lg(v.pbo)); T.loc[g, "j"] = ex(bj[0] + bj[1] * v.x + bj[2] * lg(v.pbo))
        for s in ("24-25", "25-26", "26-27", "all"):
            w = z[(z.s == s) | (s == "all")]
            if len(w) < 300: log(f, s, "n", len(w), "few"); continue
            b, tt = fit(np.c_[w.x, lg(w.pbo)], w.yo.values, w.d.values); b1, t1 = fit(np.c_[w.x], w.yo.values, w.d.values)
            e = U.loc[w.index].dropna(subset=["q"]); y = e.yo.values; g = e.d.values
            log(f"{f} {s} lines {len(w)} days {w.d.nunique()} Over hit {w.yo.mean():.3f} raw implied {ex(w.x).mean():.3f} baseline {w.pbo.mean():.3f} | alone: slope {b1[1]:+.2f} t {t1[1]:+.1f} | joint price {b[1]:+.2f} t {tt[1]:+.1f} baseline {b[2]:+.2f} t {tt[2]:+.1f}")
            if len(e) > 300: log(f"     walk-forward n {len(e)} log loss gain e-4 (positive = price better): price v recal baseline {ci(ll(y,e.r.values)-ll(y,e.q.values),g,1e4)} | joint v recal baseline {ci(ll(y,e.r.values)-ll(y,e.j.values),g,1e4)} | price v raw baseline {ci(ll(y,e.pbo.values)-ll(y,e.q.values),g,1e4)}")
    D = D.dropna(subset=["q", "be"]); D = D[D["lt"].astype(str).isin(["regular", "lower_payout", "higher_payout"])]
    for c_ in ("q", "r", "j"): D[c_ + "s"] = np.where(D.over, D[c_], 1 - D[c_]) / D.be
    D["bs"] = D.pb / D.be
    for ap in ("prizepicks", "underdog", "sleeper", "fliff_sb"):
        for fs, nm in ((["stocks"], "stocks"), (["threes", "core", "combo"], "alternates")):
            X = D[(D.app == ap) & D.fam.isin(fs)]
            for top in (3, 10):
                R = {k: X.sort_values(k, ascending=False).drop_duplicates(["d", "nk"]).groupby("d").head(top).assign(z=lambda t: t.y / t.be - 1) for k in ("bs", "rs", "qs", "js")}
                for s in ("25-26", "26-27", "all"):
                    v = {k: t[(t.s == s) | (s == "all")] for k, t in R.items()}
                    if v["bs"].d.nunique() < 15: continue
                    print(f"TOP{top} {ap} {nm} {s} days {v['bs'].d.nunique()} | leg ROI % " + " | ".join(f"{n} hit {v[k].y.mean():.3f} be {v[k].be.mean():.3f} {ci(v[k].z.values, v[k].d.values, 100)}" for k, n in (("bs", "live base"), ("rs", "recal base"), ("qs", "price"), ("js", "joint"))), flush=True)
    s = U[(U.fam == "stocks") & (U.d == "2026-12-23")].head(3); print("CHECK\n" + s[["d", "nk", "prop", "line", "x", "yo", "pbo", "q"]].to_string(index=False)); log("DONE")


if __name__ == "__main__": main()
