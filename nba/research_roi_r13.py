#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 13 (2026-12-22). Output table nba_research.x_roi_r13_lines (run, mode, ts, line).
Imports research_roi_r12 (canonical-order loader, state builder, tr5..tr20 features, nested helpers, itself built on the exact builder replica research_roi_r11) and adds ONLY:
 (a) as-of feature variants (all strictly earlier days): tr{3,5,7,10,12,15,20,30} (same side, last N appearance-days), trc{7,10,14,28} (calendar last-N-days, same side), trb{10,20} (both sides pooled, oriented to the leg side),
     trl10 (same side, prior rows within a line tolerance of the CURRENT line), trs (same side, exact same line), trE (EWMA), trx (mean tr10, gl10), gl{5,10,20} (game-log: share of last N games that would have won this line),
     mvh5 (line move vs last-5 appearance mean line, oriented so + = line moved against the bettor), mr (minutes last5 / last20), rest (days since last game);
 (b) MECH: mechanism tables (lift of won over the calibrated p_hier for pass/fail, by bin, by season, by side, vs line move / minutes / rest);
 (c) VAR / SMOOTH / OTHER studies: gated cells vs same ungated cell, NESTED month-by-month cell choice (raw, regularised toward tr10>=.6, neighbour-smoothed), shuffled-feature placebo of the whole procedure.
Env: APP (underdog|prizepicks|sleeper|fliff) QUAL (own|pp) TRAIL (own|pp: trailing built from PP rows) MODES (MECH,VAR,SMOOTH,OTHER) RUN NPL PROCS.
Frozen choices before any run: cells T{.535,.545} x RK{3,5,7}, cap o10, key p_hier, as-of side drop S:A:r0, UD2 n10 / UD4 n6 (PP-proxy structures PP2P,PP3P n10; PP4F,PP5F n6). Nested rule = r12 (>=100 slips before the month, max profit/(slips+100))."""
import os, sys, math, collections, datetime as dt, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, psycopg
import research_roi_r12 as Y
X = Y.X; R9 = Y.R9; S = Y.S; R7 = Y.R7; R8 = Y.R8; R6 = Y.R6
E = os.environ.get; D = dt.date.fromisoformat
RUN = E("RUN", "r13"); NPL = int(E("NPL", "12")); TRAIL = E("TRAIL", "own"); MODES = E("MODES", "MECH").split(",")
TA = Y.TA; APPN = Y.APPN; EX = Y.EX
_wc = None; T0 = time.time()


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r13_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r13_lines(run,mode,line) values (%s,%s,%s)", (RUN + "_" + TA, "R13", msg))
    except Exception as e: print("tee-fail", e, flush=True)


for _m in (X, R9, R8, R7, R6, S, Y): _m.tee = tee
KEY = 2_000_000
WIN = (3, 5, 7, 10, 12, 15, 20, 30); MINP = {3: 2, 5: 3, 7: 4, 10: 6, 12: 7, 15: 9, 20: 12, 30: 18}


# ================================================================== as-of trailing machinery (vectorised, strictly earlier days)
class Tr:
    def __init__(self, src, keys):
        """src: DataFrame with key columns, d (int ordinal), v. One value per (keys, day) = mean of v."""
        self.keys = keys
        day = src.groupby(keys + ["d"], sort=True).v.mean().reset_index()
        day["gc"] = day.groupby(keys, sort=False).ngroup(); self.day = day
        self.gc = day.gc.values.astype(np.int64); self.d = day.d.values.astype(np.int64); self.v = day.v.values.astype(float)
        self.key = self.gc * KEY + self.d; self.ng = int(self.gc.max()) + 1 if len(day) else 0
        self.gst = np.searchsorted(self.gc, np.arange(self.ng)); self.cs = np.r_[0.0, np.cumsum(self.v)]
        self.gm = day.drop_duplicates("gc")[keys + ["gc"]]

    def locate(self, leg):
        L = leg[self.keys + ["d"]].merge(self.gm, on=self.keys, how="left"); gc = L.gc.values; ok = ~np.isnan(gc)
        gci = np.where(ok, gc, 0).astype(np.int64); dd = L.d.values.astype(np.int64)
        hi = np.searchsorted(self.key, gci * KEY + dd, side="left"); st = self.gst[gci] if self.ng else np.zeros(len(L), int)
        return dict(ok=ok, gc=gci, d=dd, hi=hi, st=st)

    def last(self, loc, w, minp):
        lo = np.maximum(loc["st"], loc["hi"] - w); n = loc["hi"] - lo; val = (self.cs[loc["hi"]] - self.cs[lo]) / np.maximum(n, 1)
        return np.where(loc["ok"] & (n >= minp), val, np.nan)

    def cal(self, loc, k, minp):
        lo = np.searchsorted(self.key, loc["gc"] * KEY + loc["d"] - k, side="left"); n = loc["hi"] - lo; val = (self.cs[loc["hi"]] - self.cs[lo]) / np.maximum(n, 1)
        return np.where(loc["ok"] & (n >= minp), val, np.nan)

    def ewma(self, loc, alpha=.15, minp=6):
        e = np.zeros(len(self.v)); prev = 0.0; pg = -1
        for i in range(len(self.v)):
            if self.gc[i] != pg: prev = self.v[i]; pg = self.gc[i]
            else: prev = alpha * self.v[i] + (1 - alpha) * prev
            e[i] = prev
        h1 = np.maximum(loc["hi"] - 1, 0); n = loc["hi"] - loc["st"]
        return np.where(loc["ok"] & (n >= minp), e[h1], np.nan)


def attach13(raw, lines, legs, conn, src_raw=None, src_lines=None, tag=""):
    """attach all feature variants to the leg dicts. src_* = row source for the trailing (own rows, or PP rows when TRAIL=pp)."""
    t0 = time.time(); sr = raw if src_raw is None else src_raw; sl = lines if src_lines is None else src_lines
    idx = [i for i, r in enumerate(sr) if not r[11]]
    src = pd.DataFrame({"pid": [sr[i][8] for i in idx], "prop": [sr[i][2] for i in idx], "side": [sr[i][1] for i in idx], "d": [sr[i][0].toordinal() for i in idx],
                        "v": [sr[i][4] for i in idx], "line": [sl[i] if sl[i] is not None else np.nan for i in idx]})
    LM = {}
    for r, l_ in zip(raw, lines):
        k = (r[0], r[8], r[2], r[1], r[3])
        if l_ is not None and (k not in LM or l_ < LM[k]): LM[k] = l_
    leg = pd.DataFrame({"pid": [l["pid"] for l in legs], "prop": [l["b"][1] for l in legs], "side": [l["b"][0] for l in legs], "d": [l["d"].toordinal() for l in legs],
                        "line": [LM.get((l["d"], l["pid"], l["b"][1], l["b"][0], l["b"][2]), np.nan) for l in legs]})
    F = {}
    t1 = Tr(src[["pid", "prop", "side", "d", "v"]], ["pid", "prop", "side"]); loc = t1.locate(leg)
    for w in WIN: F[f"tr{w}"] = t1.last(loc, w, MINP[w])
    for k in (7, 10, 14, 28): F[f"trc{k}"] = t1.cal(loc, k, 3)
    F["trE"] = t1.ewma(loc, .15, 6)
    # both sides pooled, oriented to the leg side (over-outcome = won if Over else 1-won)
    sb = src.copy(); sb["v"] = np.where(sb.side == "Over", sb.v, 1.0 - sb.v)
    t2 = Tr(sb[["pid", "prop", "d", "v"]], ["pid", "prop"]); loc2 = t2.locate(leg); ov = (leg.side.values == "Over")
    for w in (10, 20):
        p = t2.last(loc2, w, MINP[w]); F[f"trb{w}"] = np.where(ov, p, 1.0 - p)
    # line move: line vs mean line of the last 5 appearance-days (any side); + = moved against the bettor
    sm = src[src.line.notna()][["pid", "prop", "d", "line"]].rename(columns={"line": "v"})
    t3 = Tr(sm, ["pid", "prop"]); loc3 = t3.locate(leg); lm5 = t3.last(loc3, 5, 3); mv = (leg.line.values - lm5) / np.where(lm5 > 0, lm5, np.nan)
    F["mvh5"] = np.where(ov, mv, -mv)
    # same-line-distance form (row level): prior rows of the same pid/prop/side within 60 days whose line is within tol of the current line
    rows = src[src.line.notna()].sort_values(["pid", "prop", "side", "d"]); grp = {}
    for (p, pr, sd), g_ in rows.groupby(["pid", "prop", "side"], sort=False): grp[(p, pr, sd)] = (g_.d.values, g_.line.values, g_.v.values)
    trl = np.full(len(leg), np.nan); trs = np.full(len(leg), np.nan); lp = leg.pid.values; lpr = leg.prop.values; lsd = leg.side.values; ld = leg.d.values; ll = leg.line.values
    for i in range(len(leg)):
        g_ = grp.get((lp[i], lpr[i], lsd[i]))
        if g_ is None or ll[i] != ll[i]: continue
        dd, lns, vv = g_; hi = np.searchsorted(dd, ld[i], "left"); lo = np.searchsorted(dd, ld[i] - 60, "left")
        if hi - lo < 3: continue
        dl = np.abs(lns[lo:hi] - ll[i]); tol = max(.5, .08 * ll[i]); m1 = np.where(dl <= tol)[0][-10:]
        if len(m1) >= 4: trl[i] = vv[lo:hi][m1].mean()
        m2 = np.where(dl < 1e-9)[0][-10:]
        if len(m2) >= 3: trs[i] = vv[lo:hi][m2].mean()
    F["trl10"] = trl; F["trs"] = trs
    # game-log based (same side vs the CURRENT line), minutes regime, rest
    import research_atlas as ra
    g = ra.load_gamelog(conn); df = pd.DataFrame({"player_id": leg.pid.values, "game_date": [l["d"] for l in legs], "prop": leg.prop.values, "side": leg.side.values, "line": leg.line.values})
    gl = ra.add_gamelog_trail(df, g)
    for k in ("gl3", "gl5", "gl10", "gl20"): F[k] = np.asarray(gl[k], float)
    F["trx"] = np.where(np.isfinite(F["tr10"]) & np.isfinite(F["gl10"]), (F["tr10"] + F["gl10"]) / 2, np.nan)
    F["trav"] = np.where(np.isfinite(F["tr5"]) & np.isfinite(F["tr10"]), (F["tr5"] + F["tr10"]) / 2, np.nan)
    gg = g.sort_values(["pid", "game_date"]).copy(); gg["dd"] = [x.toordinal() for x in gg.game_date]
    gg["m5"] = gg.groupby("pid")["min"].transform(lambda s: s.rolling(5, min_periods=3).mean()); gg["m20"] = gg.groupby("pid")["min"].transform(lambda s: s.rolling(20, min_periods=8).mean())
    lf = pd.DataFrame({"pid": leg.pid.values, "dd": leg.d.values, "ord": np.arange(len(leg))}).sort_values("dd")
    mg = pd.merge_asof(lf, gg[["pid", "dd", "m5", "m20"]].rename(columns={"dd": "gdd"}).assign(dd=lambda x: x.gdd).sort_values("dd"), on="dd", by="pid", allow_exact_matches=False, direction="backward").sort_values("ord")
    F["mr"] = (mg.m5.values / np.where(mg.m20.values > 0, mg.m20.values, np.nan)); F["m5"] = mg.m5.values; F["rest"] = (mg.dd.values - mg.gdd.values).astype(float)
    for k, a in F.items():
        for i, l in enumerate(legs): l[k] = float(a[i]) if a[i] == a[i] else float("nan")
    cov = {k: float(np.isfinite(a).mean()) for k, a in F.items()}
    tee(f"FEATS{tag}|attached {len(F)} features to {len(legs)} legs in {time.time()-t0:.0f}s; coverage " + " ".join(f"{k}:{v:.2f}" for k, v in cov.items()))
    return F


def check_vs_r12(legs, F):
    """in-process check: my tr10 equals r12's tr10 (own trailing) on every leg where both exist"""
    pass


# ================================================================== generic helpers
def masks():
    G = S.GDAYS; is_, ho, h1, h2, m3 = R9.gmasks(); hox = np.array([D("2026-12-10") <= d for d in G]); return G, is_, ho, h1, h2, hox


def fmt_eff(Pg, Sg, Pb, Sb, m):
    return float((Pg - Pb)[m].mean()), (Y.roi(Pg, Sg, m & (Sg > 0)) - Y.roi(Pb, Sb, m & (Sb > 0)))


def cell_pen(c):
    f = c[2]
    if not f.startswith("tr") or not f[2:].isdigit(): return 0.0
    return abs(c[3] - .6) / .05 + abs(math.log2(int(f[2:]) / 10))


def nested_g(cells, n, G, mode="raw", lam=0.0, nbr=None):
    nd = len(G); ids = sorted(cells); cp = {c: np.cumsum(cells[c][n][0]) for c in ids}; cs = {c: np.cumsum(cells[c][n][1]) for c in ids}
    Pn = np.zeros(nd); Sn = np.zeros(nd); picks = []; months = sorted(set((d.year, d.month) for d in G if d >= D("2026-03-01")))
    for (y, m) in months:
        idx = [i for i, d in enumerate(G) if (d.year, d.month) == (y, m)]; i0 = idx[0]; sc = {}
        for c in ids:
            sn_ = cs[c][i0 - 1] if i0 > 0 else 0.0
            if sn_ >= Y.MINN: sc[c] = (cp[c][i0 - 1] / (sn_ + Y.KSH), cp[c][i0 - 1] / sn_, sn_)
        if not sc: picks.append(((y, m), None)); continue
        best = None
        for c in ids:
            if c not in sc: continue
            v = sc[c][0]
            if mode == "reg": v -= lam * cell_pen(c)
            elif mode == "smooth" and nbr is not None:
                vs = [v] + [sc[b][0] for b in nbr(c) if b in sc]; v = float(np.mean(vs))
            if best is None or v > best[0] + 1e-12: best = (v, c, sc[c][1], sc[c][2])
        c = best[1]; Pn[idx] = cells[c][n][0][idx]; Sn[idx] = cells[c][n][1][idx]; picks.append(((y, m), best))
    return Pn, Sn, picks


def cf(c): return "none" if c is None else f"T{c[0]} RK{c[1]} {'nogate' if not c[2] else '%s>=%g' % (c[2], c[3])}"


def collect13(res):
    C = collections.defaultdict(dict)
    for t, o in res.items():
        if not t[6]: C[t[0]][(t[1][1], t[1][2], "", 0.0)] = o
        else:
            _, f, th = t[6].split(":"); C[t[0]][(t[1][1], t[1][2], f, float(th))] = o
    return C


def set_feat(legs, name, arr):
    for l, v in zip(legs, arr): l[name] = float(v)


# ================================================================== study (VAR / SMOOTH / OTHER)
def run_study(tag, legs, feats, ths, cells, structs, npl, smooth=False):
    G, is_, ho, h1, h2, hox = masks(); n_ = len(legs)
    tasks = []
    for sn, n in structs:
        for (T, RK) in cells:
            tasks.append((sn, Y.sp0(T, RK), "p_hier", "o10", "S:A:r0", Y.NL, ""))
            for f in feats:
                for th in ths: tasks.append((sn, Y.sp0(T, RK), "p_hier", "o10", "S:A:r0", Y.NL, f"g:{f}:{th:g}"))
    tee(f"{tag}|{TA} tasks {len(tasks)} feats {len(feats)} thr {ths} cells {cells} structs {structs}")
    res = X.prun(tasks); C = collect13(res)
    def nbr_of(c):
        out = []
        if not c[2] or not c[2].startswith("tr") or not c[2][2:].isdigit() or c[2] not in feats: return out
        wi = feats.index(c[2]); ti = ths.index(c[3]) if c[3] in ths else None
        for dw in (-1, 0, 1):
            for dtt in (-1, 0, 1):
                if dw == 0 and dtt == 0: continue
                w2 = wi + dw; t2 = (ti + dtt) if ti is not None else None
                if 0 <= w2 < len(feats) and t2 is not None and 0 <= t2 < len(ths): out.append((c[0], c[1], feats[w2], ths[t2]))
        return out
    real = {}
    for sn, n in structs:
        cc = C[sn]; base = {c: v for c, v in cc.items() if not c[2]}; gated = {c: v for c, v in cc.items() if c[2]}
        tee(f"{tag}|=== {TA} {sn} n{n}: {len(base)} ungated cells, {len(gated)} gated cells")
        surf = {}; surf1 = {}; surf2 = {}
        for f in feats:
            row = []
            for th in ths:
                du = []; dr = []; du1 = []; du2 = []; vol = []; pos = 0
                for (T, RK) in cells:
                    Pb, Sb = base[(T, RK, "", 0.0)][n]; Pg, Sg = gated[(T, RK, f, th)][n]
                    a, b = fmt_eff(Pg, Sg, Pb, Sb, is_); du.append(a); dr.append(b); pos += (b > 0)
                    du1.append((Pg - Pb)[is_ & h1].mean()); du2.append((Pg - Pb)[is_ & h2].mean()); vol.append(Sg[is_].mean() / max(Sb[is_].mean(), 1e-9))
                surf[(f, th)] = float(np.mean(du)); surf1[(f, th)] = float(np.mean(du1)); surf2[(f, th)] = float(np.mean(du2))
                row.append(f"{th:g}: du {np.mean(du):+.3f} dROI {np.nanmean(dr):+.1f} pos {pos}/{len(cells)} H1 {np.mean(du1):+.2f} H2 {np.mean(du2):+.2f} vol {np.mean(vol):.2f}")
            tee(f"{tag}|EFFECT {sn} {f} (mean over {len(cells)} T/RK cells, IS): " + " | ".join(row))
        picks_all = {}
        P0, S0, pk0 = nested_g(base, n, G); picks_all["N0 ungated"] = (P0, S0)
        modes = [("N1 gated raw", dict(mode="raw")), ("N1 reg lam.01", dict(mode="reg", lam=.01)), ("N1 reg lam.03", dict(mode="reg", lam=.03))]
        if smooth: modes.append(("N1 smoothed", dict(mode="smooth", nbr=nbr_of)))
        for nm, kw in modes:
            Pn, Sn, pk = nested_g(gated, n, G, **kw); picks_all[nm] = (Pn, Sn)
            tee(f"{tag}|NEST {sn} {nm} picks: " + "; ".join(f"{y}-{m:02d} {cf(b[1]) if b else 'none'}" for (y, m), b in pk))
        if "tr10" in feats and .6 in ths:
            n3 = {c: v for c, v in gated.items() if c[2] == "tr10" and c[3] == .6}; Pn, Sn, pk = nested_g(n3, n, G); picks_all["N3 tr10>=.6 fixed"] = (Pn, Sn)
        if not smooth:
            for f in feats:
                nf = {c: v for c, v in gated.items() if c[2] == f}; Pn, Sn, pk = nested_g(nf, n, G); picks_all[f"N1 {f}"] = (Pn, Sn)
                if .6 in ths:
                    nf6 = {c: v for c, v in nf.items() if c[3] == .6}; Pn, Sn, pk = nested_g(nf6, n, G); picks_all[f"N3 {f}>=.6"] = (Pn, Sn)
        for nm, (Pm, Sm) in picks_all.items():
            tee(X.mline(f"{tag}|NEST {sn} {nm}", Pm, Sm))
            if nm != "N0 ungated":
                tee(f"{tag}|NEST {sn} {nm} minus N0 IS: {R9.pf(R9.pair_days(P0, S0, Pm, Sm, is_ & ((S0 > 0) | (Sm > 0))))} | extHO {Y.pf2(Y.pbs(P0, S0, Pm, Sm, hox & ((S0 > 0) | (Sm > 0)), 2))}")
        real[sn] = dict(surf=surf, surf1=surf1, surf2=surf2, gain={nm: float((Pm - P0)[is_].mean()) for nm, (Pm, Sm) in picks_all.items() if nm != "N0 ungated"},
                        roi1={nm: Y.roi(Pm, Sm, is_ & (Sm > 0)) for nm, (Pm, Sm) in picks_all.items()})
        if smooth: surface_report(tag, sn, feats, ths, surf, surf1, surf2)
    # ---------------- placebo
    ORIG = {f: np.array([l[f] for l in legs]) for f in feats}; bm = {}; Bq = np.array([bm.setdefault(l["b"], len(bm)) for l in legs]); mon = np.array([l["d"].year * 12 + l["d"].month for l in legs]); g = mon * 1000 + Bq
    o1 = np.lexsort((np.arange(n_), g)); gtasks = [t for t in tasks if t[6]]; pl = []
    for seed in range(npl):
        rng = np.random.default_rng(3000 + seed); o2 = np.lexsort((rng.random(n_), g))
        for f in feats:
            new = np.empty(n_); new[o1] = ORIG[f][o2]; set_feat(legs, f, new)
        S.PC.clear(); X.PCX.clear(); pr = X.prun(gtasks); Cp = collect13(pr); st = {}
        for sn, n in structs:
            base = {c: v for c, v in C[sn].items() if not c[2]}; gated = Cp[sn]; P0, S0, _ = nested_g(base, n, G); surf = {}
            for f in feats:
                for th in ths:
                    surf[(f, th)] = float(np.mean([(gated[(T, RK, f, th)][n][0] - base[(T, RK, "", 0.0)][n][0])[is_].mean() for (T, RK) in cells]))
            Pn, Sn, _ = nested_g(gated, n, G); Pr, Sr, _ = nested_g(gated, n, G, mode="reg", lam=.01)
            gf = {}
            if not smooth:
                for f in feats:
                    nf = {c: v for c, v in gated.items() if c[2] == f}; Pf, Sf, _ = nested_g(nf, n, G); gf[f] = float((Pf - P0)[is_].mean())
            st[sn] = dict(surf=surf, gainraw=float((Pn - P0)[is_].mean()), gainreg=float((Pr - P0)[is_].mean()), gf=gf)
        pl.append(st); tee(f"{tag}|PLACEBO seed {seed} done " + " ".join(f"{sn}: raw {st[sn]['gainraw']:+.3f} reg {st[sn]['gainreg']:+.3f}" for sn, _ in structs))
    for f in feats: set_feat(legs, f, ORIG[f])
    S.PC.clear(); X.PCX.clear()
    for sn, n in structs:
        r = real[sn]
        for k, nm in (("gainraw", "N1 gated raw"), ("gainreg", "N1 reg lam.01")):
            arr = np.array([p[sn][k] for p in pl]); rv = r["gain"][nm]
            tee(f"{tag}|PLACEBO {sn} nested du/day gain over N0 [{nm}]: real {rv:+.3f} | placebo mean {arr.mean():+.3f} sd {arr.std():.3f} max {arr.max():+.3f} | real exceeds {100*np.mean(arr < rv):.0f}% of {len(arr)}")
        for f in feats:
            for th in ths:
                arr = np.array([p[sn]["surf"][(f, th)] for p in pl]); rv = r["surf"][(f, th)]
                if th in (.55, .6, .65) or smooth is False:
                    tee(f"{tag}|PLACEBO {sn} effect {f}>={th:g}: real {rv:+.3f} | placebo mean {arr.mean():+.3f} sd {arr.std():.3f} max {arr.max():+.3f} | real exceeds {100*np.mean(arr < rv):.0f}%")
            if not smooth:
                arr = np.array([p[sn]["gf"][f] for p in pl]); rv = r["gain"][f"N1 {f}"]
                tee(f"{tag}|PLACEBO {sn} nested gain {f} (feature-specific N1 over N0): real {rv:+.3f} | placebo mean {arr.mean():+.3f} sd {arr.std():.3f} max {arr.max():+.3f} | real exceeds {100*np.mean(arr < rv):.0f}%")
        if smooth:
            rs = r["surf"]; rmax = max(rs.values()); rr = roughness(rs, feats, ths)
            pm = np.array([max(p[sn]["surf"].values()) for p in pl]); prr = np.array([roughness(p[sn]["surf"], feats, ths) for p in pl])
            pc = np.array([np.mean([v > 0 for v in p[sn]["surf"].values()]) for p in pl])
            tee(f"{tag}|SMOOTHTEST {sn}: real surface max {rmax:+.3f} vs placebo max-of-surface mean {pm.mean():+.3f} (max {pm.max():+.3f}), real exceeds {100*np.mean(pm < rmax):.0f}% | roughness (mean |neighbour diff|) real {rr:.3f} vs placebo {prr.mean():.3f} sd {prr.std():.3f} | share of grid cells with du>0: real {100*np.mean([v > 0 for v in rs.values()]):.0f}% vs placebo {100*pc.mean():.0f}% (max {100*pc.max():.0f}%)")


def roughness(surf, feats, ths):
    d = []
    for i, f in enumerate(feats):
        for j, th in enumerate(ths):
            if i + 1 < len(feats): d.append(abs(surf[(f, th)] - surf[(feats[i + 1], th)]))
            if j + 1 < len(ths): d.append(abs(surf[(f, th)] - surf[(f, ths[j + 1])]))
    return float(np.mean(d))


def surface_report(tag, sn, feats, ths, s, s1, s2):
    tee(f"{tag}|SURFACE {sn} du/day IS (rows window, cols thr {list(ths)}):")
    for f in feats: tee(f"{tag}|SURF {sn} {f:5s} " + " ".join(f"{s[(f, th)]:+.3f}" for th in ths) + " | H1 " + " ".join(f"{s1[(f, th)]:+.2f}" for th in ths) + " | H2 " + " ".join(f"{s2[(f, th)]:+.2f}" for th in ths))
    both = [(f, th) for f in feats for th in ths if s1[(f, th)] > 0 and s2[(f, th)] > 0 and s[(f, th)] > 0]
    tee(f"{tag}|STABLEREGION {sn}: grid points with du>0 in IS and in both seasons: {len(both)}/{len(feats)*len(ths)}: " + ", ".join(f"{f}>={th:g}" for f, th in both))
    if ("tr10", .6) in s:
        i = feats.index("tr10"); j = ths.index(.6); nb = [(feats[a], ths[b]) for a in range(max(0, i - 1), min(len(feats), i + 2)) for b in range(max(0, j - 1), min(len(ths), j + 2)) if (a, b) != (i, j)]
        tee(f"{tag}|NEIGHBOURS of tr10>=.6 {sn}: positive du in {sum(1 for k in nb if s[k] > 0)}/{len(nb)} neighbours; mean neighbour du {np.mean([s[k] for k in nb]):+.3f} vs centre {s[('tr10', .6)]:+.3f}")


# ================================================================== MECH
def mech(legs, conn):
    G = S.GDAYS; G0 = set(G); sp = R9.SPLIT
    for (T, RK) in ((.535, 7), (.545, 3)):
        pool = S.pool(X.UDK, T, RK, "none", EX); cs = [c for d in G for c in (pool.get(d) or []) if not c["void"]]
        tee(f"MECH|{TA} pool T{T} RK{RK}: {len(cs)} non-void legs on {len(G)} days")
        mech_tab(f"pool T{T} RK{RK}", cs, sp)
    allc = [l for l in legs if l["d"] in G0 and not l["void"] and l.get("rk", 99) <= 7]
    tee(f"MECH|{TA} universe rk<=7: {len(allc)} legs"); mech_tab("universe rk<=7", allc, sp)


def arr(cs, k): return np.array([c.get(k, np.nan) for c in cs], float)


def mech_tab(tag, cs, sp):
    won = arr(cs, "won"); mm = arr(cs, "mm"); ph = arr(cs, "p_hier"); hre = arr(cs, "hre"); val = won * mm; over = np.array([c["b"][0] == "Over" for c in cs]); s2 = np.array([c["d"] >= sp for c in cs]); res = won - ph
    tee(f"MECH|{tag}| base: n {len(cs)} won {np.nanmean(won):.3f} p_hier {np.nanmean(ph):.3f} resid {np.nanmean(res):+.4f} value(won*mm) {np.nanmean(val):.3f} over-share {over.mean():.2f}; season2 share {s2.mean():.2f}")
    def seg(m): return f"n {int(m.sum()):5d} won {np.nanmean(won[m]):.3f} resid {np.nanmean(res[m]):+.4f}+-{np.nanstd(res[m])/max(math.sqrt(m.sum()),1):.4f} val {np.nanmean(val[m]):.3f}" if m.sum() > 5 else f"n {int(m.sum())}"
    for f in ("tr5", "tr10", "tr20", "trc7", "trc14", "trc28", "trb10", "trb20", "trl10", "trs", "trE", "trav", "trx", "gl5", "gl10", "gl20"):
        x = arr(cs, f); fin = np.isfinite(x)
        for th in (.55, .6):
            p = fin & (x >= th); q = fin & (x < th)
            tee(f"MECH|{tag}|{f}>={th:g}: cover {100*fin.mean():.0f}% pass {100*p.sum()/max(fin.sum(),1):.0f}% | PASS {seg(p)} | FAIL {seg(q)} | NaN {seg(~fin)} | pass H1 {seg(p & ~s2)} H2 {seg(p & s2)} | fail H1 {seg(q & ~s2)} H2 {seg(q & s2)} | pass Over {seg(p & over)} Under {seg(p & ~over)}")
    x = arr(cs, "tr10"); fin = np.isfinite(x)
    for lo, hi in ((0, .3), (.3, .45), (.45, .6), (.6, .75), (.75, 1.01)):
        m = fin & (x >= lo) & (x < hi); tee(f"MECH|{tag}|tr10 bin [{lo:.2f},{hi:.2f}): {seg(m)}")
    for f in ("gl10", "mvh5", "mr", "rest"):
        y = arr(cs, f); ok = np.isfinite(x) & np.isfinite(y)
        if ok.sum() > 30: tee(f"MECH|{tag}|corr(tr10,{f}) {np.corrcoef(x[ok], y[ok])[0,1]:+.3f} on {int(ok.sum())}")
    mv = arr(cs, "mvh5"); fm = np.isfinite(mv)
    if fm.sum() > 100:
        md = np.nanmedian(mv[fm])
        for nm, a in (("tr10>=.6", x >= .6), ("tr10<.6", x < .6)):
            for nm2, b in ((f"line moved against bettor (mvh5>{md:+.3f})", mv > md), ("line moved with bettor", mv <= md)):
                m = fin & fm & a & b; tee(f"MECH|{tag}|2x2 {nm} x {nm2}: {seg(m)}")
    for f, qs in (("mr", (.33, .67)), ("rest", (.33, .67)), ("m5", (.33, .67))):
        y = arr(cs, f); fy = np.isfinite(y)
        if fy.sum() < 100: continue
        a, b = np.nanquantile(y[fy], qs)
        for nm, mk in ((f"{f}<={a:.2f}", y <= a), (f"{f} mid", (y > a) & (y <= b)), (f"{f}>{b:.2f}", y > b)):
            m = fy & mk; tee(f"MECH|{tag}|regime {nm}: all {seg(m)} | tr10>=.6 {seg(m & fin & (x >= .6))} | tr10<.6 {seg(m & fin & (x < .6))}")
    # incremental information: slope of residual on tr10 / gl10 / both (OLS by hand)
    for fs in (("tr10",), ("gl10",), ("tr10", "gl10"), ("trb10",), ("trl10",), ("trc14",)):
        Z = np.column_stack([arr(cs, f) for f in fs]); ok = np.all(np.isfinite(Z), 1) & np.isfinite(res)
        if ok.sum() < 200: continue
        A = np.column_stack([np.ones(ok.sum()), Z[ok] - np.nanmean(Z[ok], 0)]); yv = res[ok]; beta, *_ = np.linalg.lstsq(A, yv, rcond=None); e = yv - A @ beta
        cov = np.linalg.pinv(A.T @ A) * e.var(); se = np.sqrt(np.diag(cov))
        tee(f"MECH|{tag}|OLS resid~{'+'.join(fs)} n {int(ok.sum())}: " + " ".join(f"b[{n_}] {b:+.3f} (t {b/s_:+.1f})" for n_, b, s_ in zip(("c",) + fs, beta, se)))


# ================================================================== main
def main():
    conn, raw, lines, ppraw = Y.setup12(); tee(f"START13|APP {APPN} QUAL {Y.QUAL} TRAIL {TRAIL} modes {MODES} NPL {NPL}")
    cr, cl = Y.canon(raw, lines); legs = Y.build_state(cr, cl, ppraw); G = S.GDAYS
    src_r = src_l = None
    if TRAIL == "pp" and APPN != "prizepicks":
        rp, lp, _, _ = X.ld(conn, "prizepicks"); src_r, src_l = Y.canon(rp, lp)
    old10 = np.array([l["tr10"] for l in legs], float)
    F = attach13(cr, cl, legs, conn, src_r, src_l, tag=f"[{TRAIL}]")
    if TRAIL == "own":
        dif = np.abs(F["tr10"] - old10); ok = np.isfinite(old10) | np.isfinite(F["tr10"])
        tee(f"CHECK|tr10 vs r12 tr10: legs with a value in either {int(ok.sum())}, NaN mismatch {int((np.isfinite(old10) != np.isfinite(F['tr10'])).sum())}, max abs diff {np.nanmax(dif) if np.isfinite(dif).any() else 0:.2e}")
    cells = [(T, RK) for T in (.535, .545) for RK in (3, 5, 7)]
    for m in MODES:
        t1 = time.time()
        if m == "MECH": mech(legs, conn)
        elif m == "VAR":
            feats = ["tr10", "tr5", "trav", "trc10", "trc14", "trc28", "trb10", "trb20", "trl10", "trs", "trE", "gl10", "gl20", "trx"]
            run_study("VAR", legs, feats, (.5, .55, .6, .65), cells, Y.STR, NPL)
        elif m == "SMOOTH":
            feats = [f"tr{w}" for w in WIN]; run_study("SMOOTH", legs, feats, (.45, .5, .525, .55, .575, .6, .625, .65, .675, .7), cells, Y.STR, NPL, smooth=True)
        elif m == "OTHER":
            feats = ["tr5", "tr10", "tr15", "trb10", "trc14"]; cells2 = [(T, RK) for T in (.53, .54, .55) for RK in (3, 5, 7)]
            run_study("OTHER", legs, feats, (.55, .6, .65), cells2, Y.STR, NPL)
        tee(f"{m}|DONE {time.time()-t1:.0f}s")
    tee(f"ALL13|DONE {time.time()-T0:.0f}s")


if __name__ == "__main__": main()
