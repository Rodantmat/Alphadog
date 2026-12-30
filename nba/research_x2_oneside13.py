#!/usr/bin/env python3
"""X2 ONESIDE13: do SLIP LEVEL: one-sided sportsbook prices (fanatics steals+blocks, Over-only alternate ladders) predict legs that have NO two-sided price?
Research only, NBA. READ-ONLY: prints, writes nothing. Run: nba-research-run.yml script=research_x2_oneside13.py"""
import itertools, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, psycopg
import nba_names as NN
T0 = time.time(); log = lambda *a: print(f"PG|[{time.time()-T0:5.0f}s]", *a, flush=True)
PROP = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "steals": "steals", "blocks": "blocks", "blocks_steals": "stocks", "points_rebounds": "pts_reb",
        "points_assists": "pts_ast", "rebounds_assists": "reb_ast", "points_rebounds_assists": "pra"}
BK = "'draftkings','fanduel','betmgm','williamhill_us','betrivers','bovada','betonlineag','fanatics'"
LEG = """WITH s AS MATERIALIZED (SELECT game_date,app,name_key,prop,line::real line,side::text side,p_base,p_win,break_even FROM nba_research.x2_final2_v WHERE game_date>='{a}' AND game_date<'{b}' AND app IN ('prizepicks','underdog')),
 l AS MATERIALIZED (SELECT game_date,app,name_key,prop,line::real line,side,won,p_mkt,line_type FROM nba_research.x2_legs WHERE game_date>='{a}' AND game_date<'{b}' AND app IN ('prizepicks','underdog') AND playable IS NOT FALSE AND won IS NOT NULL AND void IS NOT TRUE)
 SELECT l.game_date::text d,l.app,l.name_key nk,l.prop,l.line::float8 line,l.side,l.won::int y,l.p_mkt::float8 px,s.p_base::float8 pb,s.p_win::float8 pw,s.break_even::float8 be,l.line_type lt FROM l JOIN s USING (game_date,app,name_key,prop,line,side)"""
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


def rets(w, m, app):
    """mean profit per $1 over every pair and 4-set (Underdog) or 3-set and 4-set (PrizePicks) of the day's legs; w 1/0, m payout modifier"""
    n = len(w); out = []
    for k in ((2, 4) if app == "underdog" else (3, 4)):
        if n < k: out.append(float("nan")); continue
        C = np.array(list(itertools.combinations(range(n), k))); W = w[C]; M = np.where(W > 0, m[C], 1.).prod(1); h = W.sum(1)
        if k == 2: g = np.where(h == 2, 3.5 * M, 0.)
        elif k == 3: g = np.where(h == 3, 6., 0.)
        elif app == "underdog": g = np.where(h == 4, 7.2 * M, np.where(h == 3, 1.4 * M, 0.))
        else: g = np.where(h == 4, 6., np.where(h == 3, 1.5, 0.))
        out.append(float(g.mean() - 1))
    return out


def main():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    for s in ("default_transaction_read_only = on", "max_parallel_workers_per_gather = 0", "statement_timeout='300s'"): c.execute("SET " + s)
    out = []; cov = []
    for a0, b0 in (("2024-10-20", "2025-06-25"), ("2025-10-20", "2026-06-25"), ("2026-10-20", "2026-11-22")):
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
            out.append(L.merge(G, on=["d", "nk0", "prop", "line"], how="left")); cov.append(L.assign(p=L.px.notna()).groupby(["app", "prop"]).p.agg(["sum", "size"]))
        log(a0, "no-price rows", sum(map(len, out)))
    D = pd.concat(out, ignore_index=True); D["y"] = D.y.astype(float); D["pb"] = D.pb.astype(float); D["be"] = D.be.astype(float); D["over"] = D.side == "O"
    D["s"] = np.where(D.d < "2025-08", "24-25", np.where(D.d < "2026-08", "25-26", "26-27")); D["mo"] = D.d.str[:7]
    D["pbo"] = np.where(D.over, D.pb, 1 - D.pb); D["yo"] = np.where(D.over, D.y, 1 - D.y)
    F = D.copy(); F['key'] = np.arange(len(F)); D['key'] = F.key; D = D[D.px.isna()]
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
    D["pj"] = np.where(D.over, D.j, 1 - D.j); F = F.merge(D[["key", "pj", "fam"]], on="key", how="left"); F["one"] = F.pj.notna(); F = F.dropna(subset=["pw", "be"])
    F = F[F["lt"].astype(str).isin(["regular", "lower_payout", "higher_payout"]) & (F.line > 0)]
    F["A"] = F.pw / F.be; F["B"] = np.where(F.one, F.pj, F.pw) / F.be; F["C"] = np.where(F.one, -1., F.A)
    for ap in ("underdog", "prizepicks"):
        X = F[(F.app == ap) & ((F.side == "U") if ap == "underdog" else (F["lt"].astype(str) == "regular"))]; R = {}; legs = {}
        for k in "ABC":
            t = X.sort_values(["A" if k == "A" else k, "nk", "prop"], ascending=[False, True, True], kind="mergesort").drop_duplicates(["d", "nk"]).groupby("d").head(10); legs[k] = t
            R[k] = pd.DataFrame({d: rets(g.y.values, (np.where(np.isfinite(g.be), .5345 / g.be, 1.) if ap == "underdog" else np.ones(len(g))), ap) for d, g in t.groupby("d")}, index=["s1", "s2"]).T
        t = legs["A"]; print(f"SHARE {ap}: of live top10 legs {len(t)}, only one-sided price {t.one.sum()} ({100*t.one.mean():.1f}%), hit {t[t.one].y.mean():.3f} claimed {t[t.one].pw.mean():.3f} joint {t[t.one].pj.mean():.3f} be {t[t.one].be.mean():.3f}; two-sided {t.px.notna().sum()} hit {t[t.px.notna()].y.mean():.3f} be {t[t.px.notna()].be.mean():.3f}; none {(t.px.isna()&~t.one).sum()} hit {t[t.px.isna()&~t.one].y.mean():.3f} be {t[t.px.isna()&~t.one].be.mean():.3f}", flush=True)
        for q_, nm in (("s1", "2-pick" if ap == "underdog" else "3-power"), ("s2", "4-flex")):
            J = pd.concat({k: R[k][q_] for k in "ABC"}, axis=1).dropna(); se = np.where(J.index < "2025-08", "24-25", np.where(J.index < "2026-08", "25-26", "26-27")); rng = np.random.default_rng(1)
            for s in ("24-25", "25-26", "26-27", "all"):
                z = J[(se == s) | (s == "all")].values
                if len(z) < 10: continue
                W = rng.integers(0, len(z), (5000, len(z))); f = lambda v: f"{100*v.mean():+.1f} [{100*np.percentile(v[W].mean(1),2.5):+.1f},{100*np.percentile(v[W].mean(1),97.5):+.1f}]"
                print(f"SLIP {ap} {nm} {s} days {len(z)} | ROI A {100*z[:,0].mean():+.1f} B {100*z[:,1].mean():+.1f} C {100*z[:,2].mean():+.1f} | B-A {f(z[:,1]-z[:,0])} | C-A {f(z[:,2]-z[:,0])} | losing days A {int((z[:,0]<0).sum())} B {int((z[:,1]<0).sum())} C {int((z[:,2]<0).sum())}", flush=True)
    log("DONE")


if __name__ == "__main__": main()
