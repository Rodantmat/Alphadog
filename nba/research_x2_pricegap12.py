#!/usr/bin/env python3
"""X2 PRICEGAP12: does our baseline add once the sportsbook price at the same line is known? Research only, NBA. READ-ONLY: prints, writes nothing.
Run: nba-research-run.yml script=research_x2_pricegap12.py"""
import os, time
import numpy as np, pandas as pd, psycopg
T0 = time.time(); log = lambda *a: print(f"PG|[{time.time()-T0:5.0f}s]", *a, flush=True)
SQL = """WITH s AS MATERIALIZED (SELECT f.game_date,f.app,n.name_key,p.prop,f.line,f.side::text side,f.p_win,f.p_base,f.p_tie,f.break_even FROM nba_research.x2_final2_scores f
  JOIN nba_research.x2_final2_names n USING (nk_id) JOIN nba_research.x2_final2_props p USING (prop_id)
  WHERE f.game_date>='{a}' AND f.game_date<'{b}' AND f.app IN (0,1) AND f.anchor='P'),
 q AS MATERIALIZED (SELECT game_date,app,name_key,prop,line::real line,side,p_strict FROM nba_research.x2_strict_price WHERE game_date>='{a}' AND game_date<'{b}' AND app IN ('prizepicks','underdog') AND p_strict IS NOT NULL),
 l AS MATERIALIZED (SELECT game_date,app,name_key,prop,line::real line,side,won,void,n_books,p_mkt FROM nba_research.x2_legs WHERE game_date>='{a}' AND game_date<'{b}' AND app IN ('prizepicks','underdog') AND playable IS NOT FALSE AND won IS NOT NULL AND void IS NOT TRUE)
 SELECT s.game_date::text d,s.app,s.name_key nk,s.prop,s.line::float8 line,s.side,s.p_win::float8 pw,s.p_base::float8 pb,coalesce(q.p_strict,CASE WHEN s.game_date<'2026-08-01' THEN l.p_mkt END)::float8 px,l.won::int y,coalesce(l.n_books,0)::int nb,s.break_even::float8 be
 FROM s LEFT JOIN q ON q.game_date=s.game_date AND q.app=(CASE s.app WHEN 1 THEN 'underdog' ELSE 'prizepicks' END) AND q.name_key=s.name_key AND q.prop=s.prop AND q.line=s.line AND q.side=s.side
 JOIN l ON l.game_date=s.game_date AND l.app=(CASE s.app WHEN 1 THEN 'underdog' ELSE 'prizepicks' END) AND l.name_key=s.name_key AND l.prop=s.prop AND l.line=s.line AND l.side=s.side"""
lg = lambda p: np.log(np.clip(p, .005, .995) / (1 - np.clip(p, .005, .995)))
ll = lambda y, p: -(y * np.log(np.clip(p, .005, .995)) + (1 - y) * np.log(1 - np.clip(p, .005, .995)))


def fit(X, y, g):
    X = np.c_[np.ones(len(y)), X]; b = np.zeros(X.shape[1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-X @ b)); H = (X * (p * (1 - p))[:, None]).T @ X; st = np.linalg.solve(H, X.T @ (y - p)); b += st
        if abs(st).max() < 1e-9: break
    u, k = np.unique(g, return_inverse=True); S = np.zeros((len(u), X.shape[1])); np.add.at(S, k, X * (y - p)[:, None]); V = np.linalg.inv(H)
    se = np.sqrt(np.diag(V @ (S.T @ S) @ V)); return b, b / se


def dci(v, g):
    u, k = np.unique(g, return_inverse=True); s = np.bincount(k, v); n = np.bincount(k); W = np.random.default_rng(1).integers(0, len(u), (3000, len(u))); z = s[W].sum(1) / n[W].sum(1)
    return f"{1e4*v.mean():+.1f} [{1e4*np.percentile(z,2.5):+.1f},{1e4*np.percentile(z,97.5):+.1f}]"


def noprice(A):
    A[["pw", "pb", "px", "be"]] = A[["pw", "pb", "px", "be"]].astype(float); A["y"] = A.y.astype(float); A["mo"] = A.d.str[:7]
    for ap, nm in ((1, "UD"), (0, "PP")):
        X = A[A.app.astype(int) == ap].copy(); X["rb"] = np.nan; months = sorted(X.mo.unique())
        for m in months[2:]:
            h = X[X.mo < m]; h = h.sample(min(len(h), 60000), random_state=1); b, _ = fit(np.asarray(lg(h.pb)).reshape(-1, 1), h.y.values, h.d.values)
            g = X.mo == m; X.loc[g, "rb"] = 1 / (1 + np.exp(-(b[0] + b[1] * lg(X.loc[g, "pb"]))))
        X = X.dropna(subset=["rb"]); X["ea"] = X.pw / X.be; X["eb"] = X.rb / X.be; X["ec"] = X.px / X.be
        for topn in (10, 20):
            R = {}
            for k in ("ea", "eb", "ec"):
                t = X.sort_values(k, ascending=False).drop_duplicates(["d", "nk"]).groupby("d").head(topn); R[k] = (t.assign(z=t.y - t.be).groupby("d").z.mean(), t)
            J = pd.concat({k: v[0] for k, v in R.items()}, axis=1).dropna(); se = np.where(J.index < "2025-08", "24-25", np.where(J.index < "2026-08", "25-26", "26-27")); rng = np.random.default_rng(1)
            for s in ("24-25", "25-26", "26-27", "all"):
                z = J[(se == s) | (s == "all")].values
                if len(z) < 15: continue
                W = rng.integers(0, len(z), (5000, len(z))); f = lambda v: f"{100*v.mean():+.1f} [{100*np.percentile(v[W].mean(1),2.5):+.1f},{100*np.percentile(v[W].mean(1),97.5):+.1f}]"
                log(f"NOPRICE {nm} top{topn} {s} days {len(z)} | edge pts: with price+model {100*z[:,0].mean():+.1f} no price {100*z[:,1].mean():+.1f} price only {100*z[:,2].mean():+.1f} | A-B {f(z[:,0]-z[:,1])} | A-C {f(z[:,0]-z[:,2])}")
            ta, tb = R["ea"][1], R["eb"][1]; log(f"   {nm} top{topn} A claimed {ta.pw.mean():.3f} hit {ta.y.mean():.3f} be {ta.be.mean():.3f} | B claimed {tb.rb.mean():.3f} hit {tb.y.mean():.3f} be {tb.be.mean():.3f}")


def main():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET default_transaction_read_only = on"); c.execute("SET max_parallel_workers_per_gather = 0"); c.execute("SET statement_timeout='300s'"); c.execute("SET enable_nestloop = off")
    out = []
    for a0, b0 in (("2024-10-20", "2025-06-25"), ("2025-10-20", "2026-06-25"), ("2026-10-20", "2026-11-23")):
        for a in pd.date_range(a0, b0, freq="10D"):
            b = min(a + pd.Timedelta(days=10), pd.Timestamp(b0)); cur = c.execute(SQL.format(a=a.date(), b=b.date())); out += [pd.DataFrame(cur.fetchall(), columns=[x.name for x in cur.description])]
        log(a0, "rows so far", sum(map(len, out)))
    D = pd.concat(out).dropna(subset=["pw", "pb", "px", "be"]); D[["pw", "pb", "px", "be", "line"]] = D[["pw", "pb", "px", "be", "line"]].astype(float); D["nb"] = D.nb.astype(int); D["app"] = D.app.astype(int); D["y"] = D.y.astype(int); D = D.sort_values("side", ascending=False).drop_duplicates(["d", "app", "nk", "prop", "line"])
    D["s"] = np.where(D.d < "2025-08", "24-25", np.where(D.d < "2026-08", "25-26", "26-27"))
    for ap, nm in ((1, "UD"), (0, "PP")):
        for s in ("24-25", "25-26", "26-27", "all"):
            x = D[(D.app == ap) & ((D.s == s) | (s == "all"))]
            if len(x) < 400: log(nm, s, "n", len(x), "too few"); continue
            y = x.y.values.astype(float); g = x.d.values; b, t = fit(np.c_[lg(x.px), lg(x.pb)], y, g)
            log(f"{nm} {s} n {len(x)} days {x.d.nunique()} | price {b[1]:+.2f} t {t[1]:+.1f} | baseline {b[2]:+.2f} t {t[2]:+.1f} | corr {np.corrcoef(lg(x.px),lg(x.pb))[0,1]:.2f} | logloss e-4: p_win-price {dci(ll(y,x.pw.values)-ll(y,x.px.values),g)} p_win-base {dci(ll(y,x.pw.values)-ll(y,x.pb.values),g)}")
            if s == "all" or ap == 0 and s == "26-27":
                for q0, q1 in ((1, 2), (3, 5), (6, 99)):
                    z = x[(x.nb >= q0) & (x.nb <= q1)]
                    if len(z) > 400: b, t = fit(np.c_[lg(z.px), lg(z.pb)], z.y.values.astype(float), z.d.values); log(f"   books {q0}-{q1} n {len(z)} price {b[1]:+.2f} t {t[1]:+.1f} baseline {b[2]:+.2f} t {t[2]:+.1f}")
            z = x[x.pw / x.be >= 1.02]
            if len(z) > 200: log(f"   selected (claimed edge 2%+) n {len(z)} hit {z.y.mean():.3f} p_win {z.pw.mean():.3f} price {z.px.mean():.3f} base {z.pb.mean():.3f} break-even {z.be.mean():.3f}")
            v = x[(x.px / x.be >= 1.02)]
            if len(v) > 200: log(f"   price alone 2%+ n {len(v)} hit {v.y.mean():.3f} price {v.px.mean():.3f} break-even {v.be.mean():.3f}")
    noprice(pd.concat(out).dropna(subset=["pw", "pb", "px", "be"]))
    log("DONE")


if __name__ == "__main__": main()
