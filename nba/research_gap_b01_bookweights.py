#!/usr/bin/env python3
"""GAP B01 - per-book accuracy-weighted consensus vs equal-weight mean, devig method comparison (read-only; nba_research.x_gap_b01_*)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *

SB = ["betmgm", "betonlineag", "betrivers", "bovada", "draftkings", "fanatics", "fanduel", "williamhill_us"]
def devig(po, pu, method):
    io = np.where(po < 0, -po / (-po + 100.0), 100.0 / (po + 100.0)); iu = np.where(pu < 0, -pu / (-pu + 100.0), 100.0 / (pu + 100.0)); S = io + iu
    if method == "mult": return io / S
    if method == "power":
        lo = np.full(io.shape, 0.2); hi = np.full(io.shape, 3.0)   # find k: io^k+iu^k=1 (k>=1 when S>=1)
        for _ in range(40):
            k = (lo + hi) / 2; f = io ** k + iu ** k - 1; hi = np.where(f > 0, hi, k); lo = np.where(f > 0, k, lo)
        k = (lo + hi) / 2; return io ** k
    if method == "shin":
        dd = io - iu; z = np.clip(((S - 1) * (dd ** 2 - S)) / (S * (dd ** 2 - 1) + 1e-12), 0, 0.5)
        return (np.sqrt(z ** 2 + 4 * (1 - z) * io ** 2 / S) - z) / (2 * (1 - z) + 1e-12)
    raise ValueError(method)

def main():
    c = conn()
    L = load_legs(c); L["mk"] = L["prop"].map(MK); L = L[L["mk"].notna() & L.pn.notna()].reset_index(drop=True)
    L = L[(L.line % 1) != 0].reset_index(drop=True)      # half-point lines only for calibration (no push ambiguity)
    K = L[["d", "pn", "mk", "line"]].drop_duplicates(); P("legs(half-line)", len(L), "keys", len(K))
    c.execute("create temp table gk(d date, pn text, mk text, line float)")
    with c.cursor() as cur:
        with cur.copy("copy gk from stdin") as cp:
            for r in K.itertuples(index=False): cp.write_row(list(r))
    B = q(c, """with b as (select s.game_date d, lower(regexp_replace(s.player,'[^A-Za-z]','','g')) pn, s.market_key mk, s.line::float line, s.bookmaker bk,
        (array_agg(s.price order by s.snapshot_ts desc) filter (where s.side='Over' and s.price is not null))[1] po,
        (array_agg(s.price order by s.snapshot_ts desc) filter (where s.side='Under' and s.price is not null))[1] pu
      from nba_market.board_snapshots s join gk g on g.d=s.game_date and g.mk=s.market_key and g.line=s.line::float and g.pn=lower(regexp_replace(s.player,'[^A-Za-z]','','g'))
      where s.snapshot_label='window' and s.bookmaker = any(%s) group by 1,2,3,4,5) select * from b where po is not null and pu is not null""", (SB,))
    B["d"] = pd.to_datetime(B["d"]).dt.date; P("per-book rows", len(B))
    for m in ["mult", "power", "shin"]: B["p_" + m] = devig(B.po.values.astype(float), B.pu.values.astype(float), m)
    Lk = L.reset_index().rename(columns={"index": "li"})
    # y_over: outcome of OVER side for the leg's line
    isover = Lk.side.str.lower().str.startswith("o"); Lk["yo"] = np.where(isover, Lk.won, 1 - Lk.won)
    one = Lk.groupby(["d", "pn", "mk", "line"], as_index=False).agg(prop=("prop", "first"), yo=("yo", "first"), hre=("hre", "max"), hd=("hd", "max"), rk=("rk", "min"), season=("season", "first"))  # over/under rows share one over-outcome; rk = best rank of the two sides
    W = {m: B.pivot_table(index=["d", "pn", "mk", "line"], columns="bk", values="p_" + m) for m in ["mult", "power", "shin"]}
    base = W["mult"].reset_index().merge(one, on=["d", "pn", "mk", "line"], how="inner")
    for b in SB:
        if b not in base: base[b] = np.nan
    P("keys with >=1 book", len(base), "by season", base.season.value_counts().to_dict(), "books/key mean", float(base[SB].notna().sum(1).mean()))
    base["month"] = pd.to_datetime(base.d).dt.strftime("%Y-%m")
    months = sorted(base.month.unique()); y = base.yo.values.astype(float)
    # ---- per-book accuracy by prop x month (for weights from prior months only)
    acc = {}   # (prop, month, book) -> (sum sq err, n, sum logloss)
    ll_b = {b: logloss(base[b].fillna(0.5).values, y) for b in SB}; se_b = {b: (base[b].fillna(0.5).values - y) ** 2 for b in SB}
    has = {b: base[b].notna().values for b in SB}
    pm = {}
    for prop in base.prop.unique():
        for mo in months:
            ix = (base.prop.values == prop) & (base.month.values == mo)
            for b in SB:
                ib = ix & has[b]
                pm[(prop, mo, b)] = (se_b[b][ib].sum(), ll_b[b][ib].sum(), int(ib.sum()))
    def prior(prop, mo, b):
        s = l = n = 0
        for m2 in months:
            if m2 >= mo: break
            a = pm[(prop, m2, b)]; s += a[0]; l += a[1]; n += a[2]
        return s, l, n
    gammas = [0.0, 1.0, 2.0, 4.0, 8.0]
    P_eq = np.full(len(base), np.nan); P_w = {g: np.full(len(base), np.nan) for g in gammas}; P_best = np.full(len(base), np.nan)
    Mat = base[SB].values
    for prop in base.prop.unique():
        for mo in months:
            ix = np.where((base.prop.values == prop) & (base.month.values == mo))[0]
            if len(ix) == 0: continue
            mt = Mat[ix]; avail = ~np.isnan(mt); eq = np.nanmean(np.where(avail, mt, np.nan), axis=1); P_eq[ix] = eq
            st = {b: prior(prop, mo, b) for b in SB}; ok = all(st[b][2] >= 150 for b in SB)
            if not ok: continue                                   # weights need >=150 prior legs per book (else month excluded from the weighted comparison)
            mse = np.array([st[b][0] / st[b][2] for b in SB]); lls = np.array([st[b][1] / st[b][2] for b in SB])
            for g in gammas:
                w = (1.0 / mse) ** g; ww = np.where(avail, w[None, :], 0.0); P_w[g][ix] = np.nansum(np.where(avail, mt, 0.0) * ww, axis=1) / np.maximum(ww.sum(1), 1e-12)
            bb = int(np.argmin(lls)); bsel = np.where(avail[:, bb], mt[:, bb], eq)
            P_best[ix] = bsel
    base["p_eq"] = P_eq; base["p_best"] = P_best
    for g in gammas: base[f"p_w{int(g)}"] = P_w[g]
    ev = base[base.p_w1.notna() & base.p_eq.notna()].copy(); P("evaluable keys (weights available)", len(ev), ev.season.value_counts().to_dict())
    # ---- G1: logloss/Brier equal vs weighted vs best, all keys and top-12 per bucket-day (rk<=12 by hre)
    def score(df, col): return logloss(df[col].values, df.yo.values), brier(df[col].values, df.yo.values)
    rows = []
    for scope, sel in [("all", np.ones(len(ev), bool)), ("rk<=12", (ev.rk <= 12).values)]:
        for seas in ["25/26", "26/27", "both"]:
            m = sel & ((ev.season == seas).values if seas != "both" else True); sub = ev[m]
            if len(sub) < 300: continue
            le, be = score(sub, "p_eq")
            for col in ["p_w0", "p_w1", "p_w2", "p_w4", "p_w8", "p_best"]:
                ok = sub[col].notna().values; lw, bw = score(sub[ok], col)
                dl = le[ok] - lw; bl = be[ok] - bw       # positive = weighted better
                b1 = day_boot(sub[ok].d, dl); b2 = day_boot(sub[ok].d, bl)
                rows.append(dict(scope=scope, season=seas, method=col, n=int(ok.sum()), ll_eq=float(le[ok].mean()), ll_m=float(lw.mean()), dLL_x1e4=1e4 * b1["mean"], LL_p5=1e4 * b1["p5"], LL_p95=1e4 * b1["p95"], dBrier_x1e4=1e4 * b2["mean"], B_p5=1e4 * b2["p5"], B_p95=1e4 * b2["p95"]))
    G1 = pd.DataFrame(rows); pr(G1, "G1 leg-level: improvement vs equal-weight mean (positive = better; units 1e-4)", 2)
    # ---- nested choice of gamma: each month pick gamma with best prior-month logloss (expanding), report nested
    mths = sorted(ev.month.unique()); nested = np.full(len(ev), np.nan); chosen = {}
    for i, mo in enumerate(mths):
        if i < 2: continue
        prv = ev[ev.month < mo]; best = None
        for col in ["p_w0", "p_w1", "p_w2", "p_w4", "p_w8", "p_best", "p_eq"]:
            s = logloss(prv[col].values, prv.yo.values); s = np.nanmean(s)
            if best is None or s < best[0]: best = (s, col)
        chosen[mo] = best[1]; ix = (ev.month == mo).values; nested[ix] = ev.loc[ix, best[1]].values
    ev["p_nested"] = nested; P("NESTED choice per month:", chosen)
    rows = []
    for scope, sel in [("all", np.ones(len(ev), bool)), ("rk<=12", (ev.rk <= 12).values)]:
        for seas in ["25/26", "26/27", "both"]:
            m = sel & ev.p_nested.notna().values & ((ev.season == seas).values if seas != "both" else True); sub = ev[m]
            if len(sub) < 300: continue
            dl = logloss(sub.p_eq.values, sub.yo.values) - logloss(sub.p_nested.values, sub.yo.values); b1 = day_boot(sub.d, dl)
            rows.append(dict(scope=scope, season=seas, n=len(sub), nested_dLL_x1e4=1e4 * b1["mean"], p5=1e4 * b1["p5"], p95=1e4 * b1["p95"]))
    NS = pd.DataFrame(rows); pr(NS, "G4 nested (gamma/best-book chosen on prior months only)", 2)
    # ---- G3 placebo: permute weights across books (per prop, per month) 20x; real gamma=2 must beat placebo p90
    real = None; pl = []
    sub = ev[ev.p_w2.notna()]; l_eq = logloss(sub.p_eq.values, sub.yo.values).mean(); real = l_eq - logloss(sub.p_w2.values, sub.yo.values).mean()
    rng = np.random.default_rng(7); M2 = sub[SB].values; av = ~np.isnan(M2)
    for it in range(20):
        pp = np.full(len(sub), np.nan)
        for prop in sub.prop.unique():
            for mo in mths:
                ix = np.where((sub.prop.values == prop) & (sub.month.values == mo))[0]
                if len(ix) == 0: continue
                st = {b: prior(prop, mo, b) for b in SB}
                if not all(st[b][2] >= 150 for b in SB): continue
                mse = np.array([st[b][0] / st[b][2] for b in SB]); w = (1 / mse) ** 2; w = rng.permutation(w)
                ww = np.where(av[ix], w[None, :], 0.0); pp[ix] = np.nansum(np.where(av[ix], M2[ix], 0.0) * ww, 1) / np.maximum(ww.sum(1), 1e-12)
        pl.append(l_eq - np.nanmean(logloss(pp[~np.isnan(pp)], sub.yo.values[~np.isnan(pp)])))
    P(f"PLACEBO gamma=2: real dLL={real*1e4:+.2f}e-4 | placebo mean {np.mean(pl)*1e4:+.2f} p90 {np.percentile(pl,90)*1e4:+.2f} max {np.max(pl)*1e4:+.2f}")
    # ---- devig methods on equal-weight consensus
    rows = []
    for mname in ["mult", "power", "shin"]:
        Wm = W[mname].reset_index(); Wm = Wm.merge(one[["d", "pn", "mk", "line", "yo", "rk", "season"]], on=["d", "pn", "mk", "line"])
        pe = Wm[[b for b in SB if b in Wm]].mean(axis=1).values
        for seas in ["25/26", "26/27"]:
            for scope, sel in [("all", np.ones(len(Wm), bool)), ("rk<=12", (Wm.rk <= 12).values)]:
                m = sel & (Wm.season == seas).values & ~np.isnan(pe)
                rows.append(dict(devig=mname, season=seas, scope=scope, n=int(m.sum()), logloss=float(logloss(pe[m], Wm.yo.values[m]).mean()), brier=float(brier(pe[m], Wm.yo.values[m]).mean())))
    DV = pd.DataFrame(rows); pr(DV, "DEVIG methods (equal-weight consensus, same keys per method)", 5)
    # per-book standalone accuracy (diagnostic)
    pb = []
    for b in SB:
        ok = has[b]
        for seas in ["25/26", "26/27"]:
            m = ok & (base.season.values == seas)
            if m.sum() > 300: pb.append(dict(book=b, season=seas, n=int(m.sum()), logloss=float(ll_b[b][m].mean()), brier=float(se_b[b][m].mean())))
    PB = pd.DataFrame(pb); pr(PB, "PER-BOOK standalone accuracy", 5)
    for nm, df in [("g1", G1), ("nested", NS), ("devig", DV), ("perbook", PB)]: save_table(c, f"b01_{nm}", df)
    ev[["d", "pn", "mk", "line", "p_eq", "p_w1", "p_w2", "p_best", "yo", "season"]].to_pickle("/tmp/b01_ev.pkl")
    P("DONE B01")
if __name__ == "__main__": main()
