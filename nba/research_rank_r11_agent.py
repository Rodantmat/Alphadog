#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 11 (front: rankings & trailings), engine nba/research_rank_r11_agent.py on top of research_rank_r10 -> r9 -> r8 -> ... -> r3.
Writes only nba_research.x_rank_lines (tee), nba_research.x_rank_r11_pool (plateau daily arrays), nba_research.x_rank_r11_keep (task 3 table). Nothing production is touched.
Pre-registration: nba/research/AGENT_RANKING_LOG_ENTRY11_PREREG.md (frozen before any R11 number).

NEW IDEAS (all as-of, strictly pre-game; ridge-logistic monthly stack as r10 for block sources):
  B01  per-book accuracy-weighted consensus at the EXACT leg line (8 sportsbooks, window snapshot): b01m = equal weight multiplicative devig (the r10/ADD35 convention),
       b01p = equal weight power devig, b01w = power devig + weights (1/Brier_book)^2 per prop from prior months only (equal fallback if a quoting book has <150 prior legs)
  C02  joint EB shrink across rank neighbours: cell (family x side x line type) x K-rank r; est = (S[r] + .5 S[r-1] + .5 S[r+1] + .5 S_other_side[r]) / (N-sum + k=100) of (won - p0); p = p0 + est
  A15  player volatility x line distance: side-signed (mean10-line)/sd10, cv = sd10/mean10 (standardised per prop), their interaction
  dist online-research block (Stokastic/StatPick/Rotowire): normal probability from EWMA mean and sd20, mean-median skew, per-minute rate trend (r5/r20)
  mr   minutes x per-minute-rate projection probability (min10 * rate20)
  blw  model/market blend (OddsShopper 75/25, 50/50) of hd with the weighted exact-line consensus
  K01  per-player rung choice (mask: keep only the rung with the best hd*mm (a) / p0*mm (b) among the player's available rungs), UD only
  A08  void-aware qualification before ranking (mask: drop own Questionable/Doubtful; and also minutes-trend m5/m20 < .75)
  TASK2 market vetoes only where >=2 books quote (exact-line count and r10 ladder consensus count), size-matched random-veto placebos
  TASK3 prop line x rank x trailing keep-list stage with enrichment (minutes trend, role, rest, opponent defence): static both-season table with permutation placebo + as-of walk-forward keep masks
MODES (env MODE11): run  GRP=g1|g2|g3 APP=UD|PP [DIAG=1]   slip-level candidate list, plateau of 9 cells stored in x_rank_r11_pool; DIAG=1 also leg-level diagnostics
                    agg  APP=UD|PP                        paired CIs vs builder-base / builder-rav, reality check over the WHOLE family, hold-out, verdicts
                    keep APP=UD|PP                        task 3 static table + permutation placebo
Env: MODE11 GRP APP SETS ONLY DIAG TAG TS RKS"""
import os, re, sys, math, json, collections, datetime as dt
os.environ.setdefault("MODE", "r11"); os.environ.setdefault("TAG", "r11")
import numpy as np, pandas as pd, psycopg
from scipy.special import ndtr
import research_rank_r10 as R10
R9 = R10.R9; R8 = R9.R8; R7 = R8.R7; R6 = R8.R6; R5 = R8.R5; RP = R8.RP; tee = R8.tee; D = dt.date
TAG11 = os.environ.get("TAG", "r11"); RP.TAG = TAG11
MODE11 = os.environ.get("MODE11", "run"); GRP = os.environ.get("GRP", "g1"); APP = os.environ.get("APP", "UD")
HO0, HO1 = R8.HO0, R8.HO1
logit, sigm, ll = R10.logit, R10.sigm, R10.ll
SB = ["betmgm", "betonlineag", "betrivers", "bovada", "draftkings", "fanatics", "fanduel", "williamhill_us"]
_pw11 = None


def store11(key, days, XV, C):
    global _pw11
    if _pw11 is None:
        _pw11 = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        _pw11.execute("create table if not exists nba_research.x_rank_r11_pool(tag text, key text, ts timestamptz default now(), days text, xv text, c text)")
    _pw11.execute("delete from nba_research.x_rank_r11_pool where key=%s", (key,))
    _pw11.execute("insert into nba_research.x_rank_r11_pool(tag,key,days,xv,c) values (%s,%s,%s,%s,%s)",
                  (TAG11, key, json.dumps([int(d) for d in days]), json.dumps([round(float(v), 5) for v in XV]), json.dumps([round(float(v), 3) for v in C])))


def zs(x, lo=-3, hi=3): return np.clip(x, lo, hi)
def nz(x, v=0.0): return np.where(np.isfinite(x), x, v)


# ====================================================================================== B01 per-book accuracy weights (exact line)
def devig(po, pu, method):
    io = np.where(po < 0, -po / (-po + 100.0), 100.0 / (po + 100.0)); iu = np.where(pu < 0, -pu / (-pu + 100.0), 100.0 / (pu + 100.0)); S = io + iu
    if method == "mult": return io / S
    lo = np.full(io.shape, 0.2); hi = np.full(io.shape, 3.0)
    for _ in range(40):
        k = (lo + hi) / 2; f = io ** k + iu ** k - 1; hi = np.where(f > 0, hi, k); lo = np.where(f > 0, k, lo)
    k = (lo + hi) / 2; return io ** k


def weights_asof(Mat, prop_arr, mon_arr, y, min_n=150, gamma=2.0):
    """Mat: keys x books devigged P(over) (nan = not quoted); prop_arr / mon_arr: per key; y: over outcome. returns equal-weight mean, weighted mean (gamma on 1/MSE from earlier months only; equal fallback), flag weighted-used"""
    nk, nb = Mat.shape; avail = np.isfinite(Mat); se = np.where(avail, (np.nan_to_num(Mat, nan=0.5) - y[:, None]) ** 2, 0.0)
    eq = np.where(avail.any(1), np.nansum(np.where(avail, Mat, 0.0), 1) / np.maximum(avail.sum(1), 1), np.nan); wt = eq.copy(); used = np.zeros(nk, bool)
    months = sorted(set(mon_arr))
    for prop in set(prop_arr):
        ip = prop_arr == prop
        for mo in months:
            ix = np.where(ip & (mon_arr == mo))[0]
            if len(ix) == 0: continue
            pr_ = ip & (mon_arr < mo); n = avail[pr_].sum(0).astype(float); s = se[pr_].sum(0)
            if (n < min_n).all(): continue
            mse = np.where(n >= min_n, s / np.maximum(n, 1), np.nan)
            w = np.where(np.isfinite(mse), (1.0 / np.maximum(mse, 1e-6)) ** gamma, 0.0)
            ww = np.where(avail[ix], w[None, :], 0.0); den = ww.sum(1); ok = den > 0
            wv = np.where(ok, np.nansum(np.where(avail[ix], Mat[ix], 0.0) * ww, 1) / np.maximum(den, 1e-12), np.nan)
            wt[ix] = np.where(ok, wv, eq[ix]); used[ix] = ok
    return eq, wt, used


def b01_feats(conn, b):
    df = b.df.reset_index(drop=True); n = len(df)
    names = {pid: nm for pid, nm in conn.execute("select replace(player_id,'nba_',''), full_name from nba_ref.players")}
    pn = np.array([re.sub("[^a-z]", "", (names.get(p) or "").lower()) for p in df.pid.values])
    mk = np.array([R5.PROP2MKT.get(p) or "" for p in df.prop.values], object); ln = df.line.values.astype(float)
    K = pd.DataFrame({"d": df.d.values, "pn": pn, "mk": mk, "line": ln}); K = K[(K.pn != "") & (K.mk != "")].drop_duplicates()
    conn.execute("drop table if exists pg_temp.gk11"); conn.execute("create temp table gk11(d date, pn text, mk text, line float)")
    with conn.cursor() as cur:
        with cur.copy("copy gk11 from stdin") as cp:
            for r in K.itertuples(index=False): cp.write_row([r.d, r.pn, r.mk, float(r.line)])
    rows = conn.execute("""with b as (select s.game_date d, lower(regexp_replace(s.player,'[^A-Za-z]','','g')) pn, s.market_key mk, s.line::float line, s.bookmaker bk,
        (array_agg(s.price order by s.snapshot_ts desc) filter (where s.side='Over' and s.price is not null))[1] po,
        (array_agg(s.price order by s.snapshot_ts desc) filter (where s.side='Under' and s.price is not null))[1] pu
      from nba_market.board_snapshots s join gk11 g on g.d=s.game_date and g.mk=s.market_key and g.line=s.line::float and g.pn=lower(regexp_replace(s.player,'[^A-Za-z]','','g'))
      where s.snapshot_label='window' and s.bookmaker = any(%s) group by 1,2,3,4,5) select * from b where po is not null and pu is not null""", (SB,)).fetchall()
    B = pd.DataFrame(rows, columns=["d", "pn", "mk", "line", "bk", "po", "pu"]); B["po"] = B.po.astype(float); B["pu"] = B.pu.astype(float)
    tee(f"R11B01|per-book exact-line rows={len(B)}|keys={len(K)}|books={B.bk.nunique()}")
    B["pm"] = devig(B.po.values, B.pu.values, "mult"); B["pp"] = devig(B.po.values, B.pu.values, "power")
    Wm = B.pivot_table(index=["d", "pn", "mk", "line"], columns="bk", values="pm"); Wp = B.pivot_table(index=["d", "pn", "mk", "line"], columns="bk", values="pp")
    for bk in SB:
        if bk not in Wm: Wm[bk] = np.nan; Wp[bk] = np.nan
    Wm = Wm[SB]; Wp = Wp[SB].reindex(Wm.index)
    idx = Wm.index.to_frame(index=False); idx["k"] = np.arange(len(idx))
    L = pd.DataFrame({"d": df.d.values, "pn": pn, "mk": mk, "line": ln, "i": np.arange(n), "prop": df.prop.values, "side": df.side.values, "won": b.E.won.astype(float)})
    L = L.merge(idx, on=["d", "pn", "mk", "line"], how="inner")
    yo = np.where(L.side.str.lower().str.startswith("o"), L.won, 1 - L.won)
    Y = pd.DataFrame({"k": L.k, "yo": yo, "prop": L.prop}).groupby("k").agg(yo=("yo", "first"), prop=("prop", "first"))
    nk = len(idx); y = np.full(nk, np.nan); prop_k = np.full(nk, "", object); y[Y.index.values] = Y.yo.values; prop_k[Y.index.values] = Y.prop.values
    mon = np.array([x.year * 12 + x.month for x in idx.d.values])
    have = np.isfinite(y); Mm = Wm.values; Mp = Wp.values
    eqm, _, _ = weights_asof(Mm[have], prop_k[have], mon[have], y[have]); eqp, wtp, used = weights_asof(Mp[have], prop_k[have], mon[have], y[have])
    out = {}
    for nm, arr in (("m", eqm), ("p", eqp), ("w", wtp)):
        full = np.full(nk, np.nan); full[np.where(have)[0]] = arr; out[nm] = full
    usedf = np.zeros(nk, bool); usedf[np.where(have)[0]] = used; nbk = np.isfinite(Mm).sum(1).astype(float)
    pm = {nm: np.full(n, np.nan) for nm in ("m", "p", "w")}; bkx = np.full(n, np.nan); wused = np.zeros(n, bool)
    kk = L.k.values; ii = L.i.values; over = df.side.values[ii] == "Over"
    for nm in pm: pm[nm][ii] = np.where(over, out[nm][kk], 1 - out[nm][kk])
    bkx[ii] = nbk[kk]; wused[ii] = usedf[kk]
    for nm in pm: pm[nm] = np.clip(pm[nm], .02, .98)
    tee(f"R11B01|leg coverage (exact line, >=1 book)={np.isfinite(pm['m']).mean():.3f}|25/26 {np.isfinite(pm['m'][df.d.values < D(2026, 7, 1)]).mean():.3f} 26/27 {np.isfinite(pm['m'][df.d.values >= D(2026, 7, 1)]).mean():.3f}|>=2 books {np.mean(bkx >= 2):.3f}|weighted weights used on {wused[np.isfinite(pm['m'])].mean():.3f} of covered legs|mean books {np.nanmean(bkx):.2f}")
    return pm, bkx, wused


# ====================================================================================== game-log derived features (A15, dist, mr, rest)
def gl_leg_feats(conn, b):
    df = b.df.reset_index(drop=True); n = len(df); g = R10.load_gl(conn); gg = g.copy()
    keys = ("mu10", "sd10", "med10", "mu20", "sd20", "ew", "r20", "r5", "min10")
    out = {k: np.full(n, np.nan) for k in keys}
    pid_ = gg.pid.values; gm = gg.groupby("pid", sort=False)["min"]
    gg["min10"] = gm.transform(lambda s: s.rolling(10, min_periods=5).mean()); gg["smin20"] = gm.transform(lambda s: s.rolling(20, min_periods=8).sum()); gg["smin5"] = gm.transform(lambda s: s.rolling(5, min_periods=3).sum())
    gg["ldn"] = gg["dn"].astype(float)
    for prop, ix in pd.Series(np.arange(n)).groupby(df.prop.values).indices.items():
        f = R10.PROP_STAT.get(prop)
        if f is None: continue
        s = f(gg).astype(float); gs = s.groupby(pid_)
        t = pd.DataFrame({"pid": pid_, "dn": gg.dn.values})
        t["mu10"] = gs.transform(lambda x: x.rolling(10, min_periods=6).mean()).values; t["sd10"] = gs.transform(lambda x: x.rolling(10, min_periods=6).std()).values
        t["med10"] = gs.transform(lambda x: x.rolling(10, min_periods=6).median()).values; t["mu20"] = gs.transform(lambda x: x.rolling(20, min_periods=8).mean()).values
        t["sd20"] = gs.transform(lambda x: x.rolling(20, min_periods=8).std()).values; t["ew"] = gs.transform(lambda x: x.ewm(halflife=4, adjust=False, min_periods=5).mean()).values
        s20 = gs.transform(lambda x: x.rolling(20, min_periods=8).sum()).values; s5 = gs.transform(lambda x: x.rolling(5, min_periods=3).sum()).values
        t["r20"] = s20 / np.maximum(gg.smin20.values, 1.0); t["r5"] = s5 / np.maximum(gg.smin5.values, 1.0); t["min10"] = gg.min10.values
        sub = df.iloc[ix][["pid", "dn"]].reset_index(drop=True)
        A = R10.asof_merge(sub, t, "pid", "dn", "dn", list(keys))
        for k in keys: out[k][ix] = A[k].values
    A = R10.asof_merge(df[["pid", "dn"]].reset_index(drop=True), gg, "pid", "dn", "dn", ["ldn"]); out["rest"] = df.dn.values - A["ldn"].values
    tee("R11GL|coverage " + ",".join(f"{k}={np.isfinite(v).mean():.2f}" for k, v in out.items()))
    return out


def derive_gl(b, G):
    df = b.df; ln = df.line.values.astype(float); sg = np.where(df.side.values == "Over", 1.0, -1.0); out = {}
    sd10 = np.maximum(G["sd10"], .5); sd20 = np.where(np.isfinite(G["sd20"]), np.maximum(G["sd20"], .7), np.maximum(G["sd10"], .7))
    out["z10"] = sg * (G["mu10"] - ln) / sd10; cv = G["sd10"] / np.maximum(G["mu10"], 1.0)
    cvz = np.full(len(df), np.nan)
    for p, ix in pd.Series(np.arange(len(df))).groupby(df.prop.values).indices.items():
        c = cv[ix]; ok = np.isfinite(c)
        if ok.sum() > 100: m, s = np.mean(c[ok]), max(np.std(c[ok]), 1e-6); cvz[ix] = (c - m) / s
    out["cvz"] = cvz; out["skew"] = sg * (G["mu10"] - G["med10"]) / sd10
    pov = ndtr((G["ew"] - ln) / sd20); out["pnorm"] = np.where(sg > 0, pov, 1 - pov)
    mu_mr = G["min10"] * G["r20"]; sd_mr = sd20 * np.sqrt(np.maximum(mu_mr, .3) / np.maximum(G["mu20"], .5)); pmr = ndtr((mu_mr - ln) / np.maximum(sd_mr, .5)); out["pmr"] = np.where(sg > 0, pmr, 1 - pmr)
    out["rt"] = sg * (G["r5"] / np.maximum(G["r20"], 1e-6) - 1.0)
    return out


def designs11(b, F, B01, GD):
    """block sources (monthly ridge stack); direction pre-registrations in the PREREG file"""
    df = b.df; sg = np.where(df.side.values == "Over", 1.0, -1.0); hd = b.hd; lh = logit(hd); S = {}
    for nm in ("m", "p", "w"):
        pm = B01[0][nm]; hp = np.isfinite(pm); dm = np.where(hp, logit(np.where(hp, pm, .5)) - lh, 0.0)
        S["b01" + nm] = [zs(dm), zs(dm) * (sg < 0), hp.astype(float) - hp.mean()]
    z = nz(GD["z10"]); cv = nz(GD["cvz"]); S["a15"] = [zs(z), zs(cv), zs(cv) * sg, zs(z * cv)]
    pn = GD["pnorm"]; hn = np.isfinite(pn); S["dist"] = [zs(np.where(hn, logit(np.where(hn, pn, .5)) - lh, 0.0)), zs(nz(GD["skew"])), zs(nz(GD["rt"]) * 3)]
    pr = GD["pmr"]; hr = np.isfinite(pr); S["mr"] = [zs(np.where(hr, logit(np.where(hr, pr, .5)) - lh, 0.0))]
    return S, lh


# ====================================================================================== C02 joint EB shrink across rank neighbours
def c02_est(cell, oth, rk, res, dn, mo, trainable, k=100.0, R=12, joint=True):
    n = len(rk); nc = 24; est = np.zeros(n); ri = np.clip(rk, 1, R + 1).astype(int)
    for m in sorted(set(mo)):
        ms = D((m - 1) // 12, (m - 1) % 12 + 1, 1).toordinal(); tr = (dn < ms) & trainable & (rk <= R); li = np.where(mo == m)[0]
        if tr.sum() < 3000: continue
        S = np.zeros((nc, R + 3)); N = np.zeros((nc, R + 3)); np.add.at(S, (cell[tr], ri[tr]), res[tr]); np.add.at(N, (cell[tr], ri[tr]), 1.0)
        if joint:
            Sn = S.copy(); Nn = N.copy(); Sn[:, 1:] += .5 * S[:, :-1]; Sn[:, :-1] += .5 * S[:, 1:]; Nn[:, 1:] += .5 * N[:, :-1]; Nn[:, :-1] += .5 * N[:, 1:]
            Sj = Sn + .5 * S[oth]; Nj = Nn + .5 * N[oth]
        else: Sj, Nj = S, N
        e = Sj / (Nj + k); sel = li[rk[li] <= R]; est[sel] = e[cell[sel], ri[sel]]
    return est


def c02_feats(b, rkK, P):
    df = b.df; fc = R10.fam_codes(df); ov = (df.side.values == "Over").astype(int); lt = (df.ltp.values == "lower_payout").astype(int)
    cell = (fc * 2 + ov) * 2 + lt; oth = np.array([((c // 4) * 2 + (1 - (c // 2) % 2)) * 2 + (c % 2) for c in range(24)])
    won = b.E.won.astype(float); res = won - P["p0"]; dn = df.dn.values; mo = np.array([x.year * 12 + x.month for x in df.d.values]); tr = b.keep.copy()
    e_j = c02_est(cell, oth, rkK, res, dn, mo, tr, joint=True); e_b = c02_est(cell, oth, rkK, res, dn, mo, tr, joint=False)
    return np.clip(P["p0"] + e_j, .02, .98), np.clip(P["p0"] + e_b, .02, .98)


# ====================================================================================== enrichment labels, keep-list stage (task 3)
def enrich_levels(b, F, G):
    df = b.df; sg = np.where(df.side.values == "Over", 1.0, -1.0); n = len(df); L = {}
    mr = F.get("mratio", np.full(n, np.nan)); L["mtrend"] = np.where(~np.isfinite(mr), 3, np.where(mr < .9, 0, np.where(mr <= 1.1, 1, 2)))
    m10 = F.get("m10", np.full(n, np.nan)); L["role"] = np.where(~np.isfinite(m10), 3, np.where(m10 < 18, 0, np.where(m10 < 28, 1, 2)))
    rs = G.get("rest", np.full(n, np.nan)); L["rest"] = np.where(~np.isfinite(rs), 3, np.where(rs <= 1, 0, np.where(rs == 2, 1, 2)))
    oi = F.get("oppidx", np.full(n, np.nan)) * sg; ok = np.isfinite(oi)
    if ok.sum() > 1000: q1, q2 = np.quantile(oi[ok], [1 / 3, 2 / 3]); L["def"] = np.where(~ok, 3, np.where(oi <= q1, 0, np.where(oi <= q2, 1, 2)))
    else: L["def"] = np.full(n, 3)
    L["base"] = np.zeros(n, int)
    return L


def keep_wf(cell, v, di, nd, k=30.0, nmin=40, elig=None):
    """as-of keep mask: cell kept on day d iff its prior (strictly earlier days) shrunk mean v = sum/(n+k) > 0 with n >= nmin"""
    nc = int(cell.max()) + 1; S = np.zeros((nc, nd)); N = np.zeros((nc, nd)); e = np.ones(len(cell), bool) if elig is None else elig
    np.add.at(S, (cell[e], di[e]), v[e]); np.add.at(N, (cell[e], di[e]), 1.0)
    cS = np.cumsum(S, 1) - S; cN = np.cumsum(N, 1) - N; n = cN[cell, di]
    return (n >= nmin) & (cS[cell, di] / (n + k) > 0), n


def keep_masks(b, rkK, EL, mult, won):
    df = b.df; E = b.E; days = E.days; di = np.searchsorted(days, df.dn.values); nd = len(days)
    pi = pd.factorize(df.prop.values)[0]; ov = (df.side.values == "Over").astype(int); lt = (df.ltp.values == "lower_payout").astype(int); v = won * mult - 1.0
    elig = b.keep & (rkK <= 5); out = {}
    for e, lv in EL.items():
        cell = ((pi * 2 + ov) * 2 + lt) * 5 + np.clip(lv, 0, 4)
        m, n = keep_wf(cell, v, di, nd, elig=elig); out["keepwf_" + e] = m
    return out


def mode_keep():
    conn, df, b, c, rkK, won, S = R10.prepare10(APP); F = b.F; G = gl_leg_feats(conn, b); EL = enrich_levels(b, F, G); mult = np.asarray(b.mult, float); df = b.df.reset_index(drop=True)
    conn.execute("create table if not exists nba_research.x_rank_r11_keep(tag text, ts timestamptz default now(), app text, dim text, prop text, side text, ltp text, lvl int, band text, n25 int, roi25 real, n26 int, roi26 real, roi_all real)")
    conn.execute("delete from nba_research.x_rank_r11_keep where tag=%s and app=%s", (TAG11, APP))
    sea = (df.d.values >= D(2026, 7, 1)).astype(int); pay = won * mult - 1.0; ev = b.keep & (df.dn.values >= R5.EVD0 - 120)
    fam = pd.factorize(df.prop.values + "|" + df.side.values + "|" + df.ltp.values)[0]
    rowsout = []
    for dim, lv in EL.items():
        for band, mx in (("cum<=3", 3), ("cum<=5", 5)):
            m = ev & (rkK <= mx); idx = np.where(m)[0]
            if len(idx) == 0: continue
            cid = pd.factorize(pd.Series(fam[idx].astype(str)) + "|" + pd.Series(lv[idx].astype(str)))[0]; nc = cid.max() + 1
            def cellstats(pp):
                n = np.bincount(cid * 2 + sea[idx], minlength=nc * 2).reshape(nc, 2); s = np.bincount(cid * 2 + sea[idx], weights=pp[idx], minlength=nc * 2).reshape(nc, 2)
                r = s / np.maximum(n, 1); ok = (n[:, 0] >= 30) & (n[:, 1] >= 30); return n, r, ok, (ok & (r[:, 0] > 0) & (r[:, 1] > 0))
            n, r, ok, pos = cellstats(pay)
            # placebo: permute the enrichment level within (prop, side, ltp, season, day-block) groups = within prop x side x ltp x season
            grp = pd.Series(np.arange(len(idx))).groupby(pd.factorize(pd.Series(fam[idx].astype(str)) + "|" + pd.Series(sea[idx].astype(str)))[0]).indices
            rng = np.random.RandomState(11); pls = []
            lvi = lv[idx].copy()
            for it in range(30):
                sh = lvi.copy()
                for ix in grp.values(): sh[ix] = lvi[rng.permutation(ix)]
                cid2 = pd.factorize(pd.Series(fam[idx].astype(str)) + "|" + pd.Series(sh.astype(str)))[0]; nc2 = cid2.max() + 1
                n2 = np.bincount(cid2 * 2 + sea[idx], minlength=nc2 * 2).reshape(nc2, 2); s2 = np.bincount(cid2 * 2 + sea[idx], weights=pay[idx], minlength=nc2 * 2).reshape(nc2, 2); r2 = s2 / np.maximum(n2, 1)
                pls.append(int(((n2[:, 0] >= 30) & (n2[:, 1] >= 30) & (r2[:, 0] > 0) & (r2[:, 1] > 0)).sum()))
            tee(f"R11KEEPTAB|{APP}|dim={dim}|{band}|cells testable both seasons (n>=30 each)={int(ok.sum())}|positive both={int(pos.sum())}|placebo mean={np.mean(pls):.1f} sd={np.std(pls):.1f}|excess={pos.sum() - np.mean(pls):+.1f} ({(pos.sum() - np.mean(pls)) / max(np.std(pls), 1e-9):+.1f} sd)")
            first = idx; keys = pd.Series(fam[first].astype(str)) + "|" + pd.Series(lv[first].astype(str)); lab = {}
            for j in np.where(pos)[0]:
                ii = first[np.where(cid == j)[0][0]]; rowsout.append((TAG11, APP, dim, df.prop.values[ii], df.side.values[ii], df.ltp.values[ii], int(lv[ii]), band, int(n[j, 0]), float(r[j, 0]), int(n[j, 1]), float(r[j, 1]), float((n[j] * r[j]).sum() / n[j].sum())))
    with conn.cursor() as cur:
        cur.executemany("insert into nba_research.x_rank_r11_keep(tag,app,dim,prop,side,ltp,lvl,band,n25,roi25,n26,roi26,roi_all) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rowsout)
    tee(f"R11KEEPTAB|{APP}|stored {len(rowsout)} both-season-positive enriched cells in nba_research.x_rank_r11_keep")
    for r in sorted(rowsout, key=lambda x: -(x[8] + x[10]))[:30]:
        tee(f"R11KEEP|{APP}|{r[2]}|{r[3]}|{r[4]}|{r[5]}|lvl{r[6]}|{r[7]}|N={r[8]}+{r[10]}|legROI25={100 * r[9]:+.1f} legROI26={100 * r[11]:+.1f} pooled={100 * r[12]:+.1f}")


# ====================================================================================== leg-level diagnostics
def leg_diag(b, P, names, top, won, sea, extra=None):
    days = np.unique(b.df.dn.values[top]); di = np.searchsorted(days, b.df.dn.values)
    def boot_mean(v, m, nb=2000):
        s = np.bincount(di[m], weights=v[m], minlength=len(days)); n = np.bincount(di[m], minlength=len(days)).astype(float); ib = R7.boot_idx(len(days), nb); r = s[ib].sum(1) / np.maximum(n[ib].sum(1), 1e-9)
        return r.mean(), np.percentile(r, 5), np.percentile(r, 95)
    base = ll(won, P["p0"]); hd = b.hd
    for nm in names:
        if nm not in P: continue
        parts = []; dl = base - ll(won, P[nm])
        for lbl, mk in (("both", np.ones(len(sea), bool)), ("25/26", ~sea), ("26/27", sea)):
            m = top & mk; a, lo, hi = boot_mean(dl, m); au = R5.legauc(won[m], P[nm][m]) if m.sum() > 100 else float("nan")
            parts.append(f"{lbl}: dLL x1e4 {1e4 * a:+.1f} [{1e4 * lo:+.1f},{1e4 * hi:+.1f}] AUC {au:.4f}")
        a0 = R5.legauc(won[top], P["p0"][top]); tee(f"R11LEG|{APP}|{nm}|" + " | ".join(parts) + f"|AUC p0 {a0:.4f}|corr(inc,won-p0) {np.corrcoef((logit(P[nm]) - logit(P['p0']))[top], (won - P['p0'])[top])[0, 1]:+.4f}")
    if extra:
        for nm, (pa, pb) in extra.items():
            m0 = top & np.isfinite(pa) & np.isfinite(pb)
            for lbl, mk in (("both", np.ones(len(sea), bool)), ("25/26", ~sea), ("26/27", sea)):
                m = m0 & mk
                if m.sum() < 200: continue
                d = ll(won, pb) - ll(won, pa); a, lo, hi = boot_mean(np.nan_to_num(d), m)
                tee(f"R11PAIR|{APP}|{nm}|{lbl}|n={int(m.sum())}|logloss gain of first over second x1e4 {1e4 * a:+.1f} [{1e4 * lo:+.1f},{1e4 * hi:+.1f}]|brier gain x1e4 {1e4 * np.mean((pb[m] - won[m]) ** 2 - (pa[m] - won[m]) ** 2):+.1f}|AUC first {R5.legauc(won[m], pa[m]):.4f} second {R5.legauc(won[m], pb[m]):.4f}")


# ====================================================================================== prepare
def make_rand(b, mask, covered, seed):
    sea = b.df.d.values >= D(2026, 7, 1); rng = np.random.RandomState(seed); veto = np.zeros(len(mask), bool)
    for sm in (False, True):
        cov = covered & (sea == sm)
        if cov.any(): veto |= cov & (rng.rand(len(mask)) < (~mask[cov]).mean())
    return ~veto


def prepare11(app):
    conn, df, b, c, rkK, won, S10 = R10.prepare10(app)
    F = b.F; hd = b.hd; mm = b.mm; df = b.df.reset_index(drop=True); lh = logit(hd); sea = df.d.values >= D(2026, 7, 1); n = len(hd)
    errs = []
    B01 = None
    try:
        if GRP in ("g1", "g5"): B01 = b01_feats(conn, b)
    except Exception as e: tee(f"R11ERR|b01 {type(e).__name__} {e}"); errs.append("b01")
    G = {}
    try:
        if GRP in ("g2", "g3") or MODE11 == "keep": G = gl_leg_feats(conn, b)
    except Exception as e: tee(f"R11ERR|gl {type(e).__name__} {e}"); errs.append("gl")
    GD = derive_gl(b, G) if G else None
    nanv = np.full(n, np.nan); S = {}
    if GD is None and B01 is not None:
        gz = {k: np.zeros(n) for k in ("z10", "cvz", "skew", "rt")}; gz.update(pnorm=nanv, pmr=nanv); S, lh = designs11(b, F, B01, gz); S = {k: v for k, v in S.items() if k.startswith("b01")}
    elif GD is not None:
        S, lh = designs11(b, F, B01 if B01 is not None else ({k: nanv for k in "mpw"}, nanv, nanv), GD)
        if B01 is None: S = {k: v for k, v in S.items() if not k.startswith("b01")}
    P11, coefs = R10.asof_stack(b, S, lh, won, rkK) if S else ({"p0": b.P["p0"]}, {})
    P = dict(b.P); P.update({k: v for k, v in P11.items() if k != "p0"})
    if B01 is not None:
        pmw = B01[0]["w"]; hp = np.isfinite(pmw)
        for w, nm in ((.25, "blw25"), (.5, "blw50")): P[nm] = np.clip(np.where(hp, (1 - w) * b.P["p0"] + w * pmw, b.P["p0"]), .02, .98)
    try:
        if GRP == "g2": pj, pb_ = c02_feats(b, rkK, P); P["c02"] = pj; P["c02b"] = pb_
    except Exception as e: tee(f"R11ERR|c02 {type(e).__name__} {e}"); errs.append("c02")
    new = [k for k in P if k not in b.P or k == "p0"]
    for nm in [k for k in P if k not in b.P]:
        b.XK["sx_" + nm] = P[nm] * mm; b.RANKK["Ks_" + nm] = P[nm] * mm
        inc = logit(P[nm]) - logit(P["p0"]); sh = inc.copy(); rng = np.random.RandomState(2000 + sum(map(ord, nm))); grp = pd.DataFrame({"d": df.d.values, "p": df.prop.values}).groupby(["d", "p"]).indices
        for ix in grp.values():
            if len(ix) > 1: sh[ix] = inc[rng.permutation(ix)]
        b.RANKK["Ksp_" + nm] = sigm(logit(P["p0"]) + sh) * mm
    b.P = P
    # ---- masks: exact-line consensus vetoes, >=2 books (task 2), K01, A08, keep-list
    M = b.MASK
    if B01 is not None:
        for nm in ("m", "w"):
            pm = B01[0][nm]; hp = np.isfinite(pm); bk2 = hp & (B01[1] >= 2)
            for thr, t in ((.03, "3"), (.06, "6")):
                M[f"mv{nm}{t}"] = ~(hp & (pm < hd - thr)); M[f"mv{nm}{t}b2"] = ~(bk2 & (pm < hd - thr))
        M["mvrandw6b2_s1"] = make_rand(b, M["mvw6b2"], np.isfinite(B01[0]["w"]) & (B01[1] >= 2), 31); M["mvrandw3b2_s1"] = make_rand(b, M["mvw3b2"], np.isfinite(B01[0]["w"]) & (B01[1] >= 2), 32)
    pmL = F.get("pm"); bkL = F.get("bk")
    if pmL is not None and bkL is not None:
        hp = np.isfinite(pmL); b2 = hp & (bkL >= 2)
        M["mveto3b2"] = ~(b2 & (pmL < hd - .03)); M["mveto6b2"] = ~(b2 & (pmL < hd - .06))
        for sd_ in (1, 2): M[f"mvrand6b2_s{sd_}"] = make_rand(b, M["mveto6b2"], b2, 40 + sd_); M[f"mvrand3b2_s{sd_}"] = make_rand(b, M["mveto3b2"], b2, 50 + sd_)
    if app == "UD":
        grp = pd.DataFrame({"d": df.d.values, "pid": df.pid.values, "prop": df.prop.values, "side": df.side.values}).groupby(["d", "pid", "prop", "side"]).indices
        for nm, val in (("k01a", hd * mm), ("k01b", P["p0"] * mm)):
            keepm = np.ones(n, bool)
            for ix in grp.values():
                ix = ix[b.keep[ix]]
                if len(ix) >= 2: keepm[ix] = val[ix] >= val[ix].max() - 1e-12
            M[nm] = keepm
        nrung = np.zeros(n)
        for ix in grp.values(): nrung[ix] = len(ix)
        tee(f"R11K01|legs with >=2 rungs of the same player-prop-side-day: {np.mean(nrung >= 2):.3f}|k01a drops {(~M['k01a'] & b.keep).mean():.3f} of legs|k01b drops {(~M['k01b'] & b.keep).mean():.3f}")
    oq = F.get("ownq"); mr = F.get("mratio")
    if oq is not None:
        M["a08q"] = ~(np.nan_to_num(oq, nan=0.0) > 0)
        if mr is not None: M["a08q2"] = ~((np.nan_to_num(oq, nan=0.0) > 0) | (np.isfinite(mr) & (mr < .75)))
        M["mvranda08q_s1"] = make_rand(b, M["a08q"], np.ones(n, bool), 61)
    if G:
        EL = enrich_levels(b, F, G)
        for k_, m_ in keep_masks(b, rkK, EL, np.asarray(b.mult, float), won).items(): M[k_] = m_
        M["mvrandkeep_def_s1"] = make_rand(b, M["keepwf_def"], np.ones(n, bool), 71)
        tee("R11KEEPWF|share of legs kept as-of: " + ", ".join(f"{k}={M[k][b.keep & (rkK <= 5) & (df.dn.values >= R5.EVD0)].mean():.3f}" for k in M if k.startswith("keepwf_")))
    b.G = G; b.GD = GD; b.B01 = B01; b.S11 = S
    return conn, df, b, c, rkK, won, S


def run_diag(b, rkK, won):
    F = b.F; sea = b.df.d.values >= D(2026, 7, 1); top = (rkK <= 5) & b.keep & (b.df.dn.values >= R5.EVD0); P = b.P; hd = b.hd
    tee(f"R11DIAG|{APP}|K-top5 eval legs 25/26 {int((top & ~sea).sum())} 26/27 {int((top & sea).sum())}")
    leg_diag(b, P, ["b01m", "b01p", "b01w", "blw25", "blw50", "c02", "c02b", "a15", "dist", "mr"], top, won, sea)
    extra = {}
    if b.B01 is not None:
        pm = b.B01[0]
        extra["b01w vs b01p (weights, same devig)"] = (pm["w"], pm["p"]); extra["b01p vs b01m (devig power vs mult, equal weight)"] = (pm["p"], pm["m"]); extra["b01w vs b01m (all changes)"] = (pm["w"], pm["m"])
        extra["raw b01w vs hd"] = (pm["w"], np.clip(hd, .02, .98)); extra["raw b01m vs hd"] = (pm["m"], np.clip(hd, .02, .98))
        extra["raw b01w vs F.pm (ladder consensus)"] = (pm["w"], F.get("pm", np.full(len(hd), np.nan)))
        for lbl, m in (("exact-line books>=2", b.B01[1] >= 2),):
            e2 = {f"{k} [{lbl}]": (np.where(m, a, np.nan), np.where(m, bb, np.nan)) for k, (a, bb) in list(extra.items())[:3]}
            extra.update(e2)
    if b.GD is not None:
        extra["raw pnorm vs hd"] = (b.GD["pnorm"], np.clip(hd, .02, .98)); extra["raw pmr vs hd"] = (b.GD["pmr"], np.clip(hd, .02, .98)); extra["raw pnorm vs pmr"] = (b.GD["pnorm"], b.GD["pmr"])
    leg_diag(b, P, [], top, won, sea, extra)
    # residual by bins (won - hd) for the A15 features and A08 flags, K-top5 eval legs, 90% day-block CI
    days = np.unique(b.df.dn.values[top]); di = np.searchsorted(days, b.df.dn.values)
    def bin_resid(name, x, edges):
        for lbl, mk in (("25/26", ~sea), ("26/27", sea)):
            for lo, hi in zip(edges[:-1], edges[1:]):
                m = top & mk & np.isfinite(x) & (x >= lo) & (x < hi)
                if m.sum() < 60: continue
                r = won[m] - hd[m]; s = np.bincount(di[m], weights=r, minlength=len(days)); n = np.bincount(di[m], minlength=len(days)).astype(float); ib = R7.boot_idx(len(days), 1000); q = s[ib].sum(1) / np.maximum(n[ib].sum(1), 1e-9)
                tee(f"R11BIN|{APP}|{name}|[{lo:g},{hi:g})|{lbl}|n={int(m.sum())}|hit={won[m].mean():.4f} hd={hd[m].mean():.4f} resid={r.mean():+.4f} CI90 [{np.percentile(q, 5):+.4f},{np.percentile(q, 95):+.4f}]")
    if b.GD is not None:
        sg = np.where(b.df.side.values == "Over", 1.0, -1.0)
        bin_resid("cv z (Over only x=cvz)", np.where(sg > 0, b.GD["cvz"], np.nan), [-9, -.5, .5, 9]); bin_resid("cv z (Under only x=cvz)", np.where(sg < 0, b.GD["cvz"], np.nan), [-9, -.5, .5, 9])
        bin_resid("side-signed distance z10 (mean10-line)/sd10", b.GD["z10"], [-9, -.5, 0, .5, 9]); bin_resid("skew (mean10-median10)/sd10 side-signed", b.GD["skew"], [-9, -.15, .15, 9]); bin_resid("rate trend r5/r20-1 side-signed", b.GD["rt"], [-9, -.15, .15, 9])
        lowv_tight = np.where((b.GD["cvz"] < -.5) & (b.GD["z10"] > 0), 1.0, np.where(np.isfinite(b.GD["cvz"]) & np.isfinite(b.GD["z10"]), 0.0, np.nan)); bin_resid("A15 cell: low vol & line below mean (side-signed) [0=other,1=cell]", lowv_tight, [0, 1, 2])
    oq = F.get("ownq")
    if oq is not None: bin_resid("A08 own Questionable/Doubtful (0 no, 1 yes)", oq, [0, 1, 2])
    mrr = F.get("mratio")
    if mrr is not None: bin_resid("A08 m5/m20 minutes ratio", mrr, [0, .75, .9, 1.1, 9])


# ====================================================================================== status-aware void model (A08)
PVQ = {"UD": .41, "PP": .45}; PV0 = .011      # live sample 12-17..12-21 (legs_graded_live voided): Questionable legs void 41% (UD n=290) / 45% (PP n=209), unflagged 1.1%; engine default is iid 3.5%


def settle_pv(E, slips, flex, pv):
    """exact expectation with per-leg void probabilities pv[i] (E index i = leg row): fewer than 2 legs left = refund (0), Flex n -> (n-v)-pick, 2 left = Standard (as R5.settle_exact)"""
    days = E.days[E.days >= R5.EVD0]; XV = np.zeros(len(days)); X0 = np.zeros(len(days)); C = np.zeros(len(days))
    for k, dn in enumerate(days):
        for idx in slips.get(dn, []):
            n = len(idx); won = [E.won[i] for i in idx]; mm = [E.mm[i] for i in idx]; p = [pv[i] for i in idx]
            full = RP.pay(n, flex, won, mm) - 1.0; X0[k] += full; C[k] += 1; tot = 0.0
            for mask in range(1 << n):
                w = 1.0; keepj = []
                for j in range(n):
                    if (mask >> j) & 1: w *= p[j]
                    else: w *= 1 - p[j]; keepj.append(j)
                if w <= 0: continue
                n2 = len(keepj)
                if mask == 0: val = full
                else: val = 0.0 if n2 < 2 else RP.pay(n2, flex and n2 > 2, [won[j] for j in keepj], [mm[j] for j in keepj]) - 1.0
                tot += w * val
            XV[k] += tot
    return XV, X0, C


# ====================================================================================== slip-level specs
S_ = R10.S_


def specs11(grp, have, app):
    out = [S_("K|K|base|BLD", "K", "K", "base", role="refB"), S_("K|K|rav|BLD", "K", "K", "rav_hand_shr", role="refR")]
    srcs = {"g1": ["b01m", "b01p", "b01w", "blw25", "blw50"], "g2": ["c02", "a15"], "g3": ["dist", "mr"], "g4": [], "g5": ["blw25", "blw50"]}[grp]
    for X in srcs:
        if X not in have: continue
        out += [S_(f"qK|rKs_{X}|base|BLD", "K", "Ks_" + X, "base"), S_(f"qK|rKs_{X}|rav|BLD", "K", "Ks_" + X, "rav_hand_shr"), S_(f"K|K|rav3x_{X}|BLD", "K", "K", "rav3x_" + X), S_(f"K|K|sx_{X}|BLD", "K", "K", "sx_" + X),
                S_(f"qK|rKsp_{X}|rav|BLD", "K", "Ksp_" + X, "rav_hand_shr", role="placebo")]
    def mk(names, placebo=()):
        for m in names:
            out.append(S_(f"K|K|base|BLD|{m}", "K", "K", "base", m=m)); out.append(S_(f"K|K|rav|BLD|{m}", "K", "K", "rav_hand_shr", m=m))
        for m in placebo: out.append(S_(f"K|K|rav|BLD|{m}", "K", "K", "rav_hand_shr", m=m, role="placebo")); out.append(S_(f"K|K|base|BLD|{m}", "K", "K", "base", m=m, role="placebo"))
    if grp == "g1":
        mk(["mvm3", "mvm6", "mvw3", "mvw6", "mvm3b2", "mvm6b2", "mvw3b2", "mvw6b2", "mveto3", "mveto6", "mveto3b2", "mveto6b2"], ["mvrandw6b2_s1", "mvrandw3b2_s1", "mvrand6b2_s1", "mvrand6b2_s2", "mvrand3b2_s1", "mvrand3b2_s2"])
    if grp == "g4":
        mk(["a08q", "a08q2"], ["mvranda08q_s1"])
    if grp == "g3":
        mk(["a08q", "a08q2"] + (["k01a", "k01b"] if app == "UD" else []) + ["keepwf_base", "keepwf_mtrend", "keepwf_role", "keepwf_rest", "keepwf_def"], ["mvranda08q_s1", "mvrandkeep_def_s1"])
    seen = set(); res = []
    for s in out:
        if s["label"] in seen: continue
        seen.add(s["label"]); res.append(s)
    return res


def mode_run():
    conn, df, b, c, rkK, won, S = prepare11(APP)
    if os.environ.get("DIAG") == "1":
        try: run_diag(b, rkK, won)
        except Exception as e: tee(f"R11ERR|diag {type(e).__name__} {e}")
    have = set(b.P) ; sets = os.environ.get("SETS", "UD2,UD4" if APP == "UD" else "PP5,PP4").split(","); TS, RKS, _, _ = R7.grid_env(); E = c.E; days = E.days[E.days >= R5.EVD0]; ncell = len(TS) * len(RKS)
    specs = specs11(GRP, have, APP); only = os.environ.get("ONLY")
    if only: specs = [s for s in specs if s["role"] in ("refB", "refR") or re.search(only, s["label"])]
    specs = [s for s in specs if s["m"] == "ov0" or s["m"] in b.MASK]
    pvmode = GRP == "g4"; pfx = "PV|" if pvmode else ""; orig_settle = R5.settle_exact
    if pvmode:
        oq = np.nan_to_num(b.F.get("ownq", np.zeros(len(df))), nan=0.0); pv = np.where(oq > 0, PVQ[APP], PV0); R5.settle_exact = lambda E_, sl_, flex_: settle_pv(E_, sl_, flex_, pv)
        tee(f"R11PV|{APP}|status-aware void model: Questionable/Doubtful legs p_void={PVQ[APP]}, others {PV0}; share of legs flagged={np.mean(oq > 0):.3f}")
    for st in sets:
        size, flex, ns = R6.ST[st]
        for sp in specs:
            try:
                cells = []
                for T in TS:
                    for RK in RKS:
                        XV, X0, C, sl = c.run9(sp["q"], sp["r"], sp["fill"], sp["rule"], T, RK, size, ns, flex, "rl", sp["m"]); cells.append((XV, X0, C))
                tag = f"R11P|{APP}|{st}|{pfx}{sp['label']}"
                XVp, Cp = R6.plateau_line(tag, E, cells); store11(tag, days, XVp, Cp); tee(f"R11HO|{tag}|{R8.slice_line(days, XVp, Cp, ncell)}")
            except Exception as e: tee(f"R11ERR|{APP} {st} {sp['label']} {type(e).__name__} {e}")
    R5.settle_exact = orig_settle


# ====================================================================================== agg
def mode_agg():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); sets = os.environ.get("SETS", "UD2,UD4" if APP == "UD" else "PP5,PP4").split(","); ncell = 9; rows = {}
    for vv in ("", "PV|"):
        vt = "PV" if vv else ""
        for st in sets:
            A = {}
            for k, d, xv, cc in conn.execute("select key, days, xv, c from nba_research.x_rank_r11_pool where key like %s", (f"R11P|{APP}|{st}|%",)).fetchall():
                lab = k.split("|", 3)[3]
                if bool(vv) != lab.startswith("PV|"): continue
                A[lab[len(vv):]] = (np.array(json.loads(d)), np.array(json.loads(xv)), np.array(json.loads(cc)))
            if "K|K|base|BLD" not in A: tee(f"R11AGG{vt}|{APP} {st}|no reference"); continue
            days, bx, bc = A["K|K|base|BLD"]; rB = (bx, bc); rR = (A["K|K|rav|BLD"][1], A["K|K|rav|BLD"][2]) if "K|K|rav|BLD" in A else None
            isp = lambda k: "|rKsp_" in k or "mvrand" in k
            pl = {k: v for k, v in A.items() if isp(k)}; cand = {k: (v[1], v[2]) for k, v in A.items() if k not in ("K|K|base|BLD", "K|K|rav|BLD") and not isp(k)}
            if not cand: continue
            names, Dobs, sd, pe, sb = R7.reality_check(cand, rB)
            tee(f"R11RC{vt}|{APP} {st}|whole candidate family k={len(names)} vs builder-base|best raw dROI={Dobs.max():+.1f}|selection bias E[max]={sb:+.1f}|deflated {Dobs.max() - sb:+.1f}")
            if rR is not None:
                n2, D2, sd2, pe2, sb2 = R7.reality_check(dict(cand), rR); tee(f"R11RC{vt}|{APP} {st}|vs builder-rav|best raw dROI={D2.max():+.1f}|bias {sb2:+.1f}|deflated {D2.max() - sb2:+.1f}")
            hoB = R8.roi_m(bx, bc, days >= HO0); roiB = 100 * bx.sum() / max(bc.sum(), 1e-9)
            def line(k, tagn):
                _, xv, cc = A[k]; s = R8.pstats(days, xv, cc, ncell); roi = 100 * xv.sum() / max(cc.sum(), 1e-9); ho = R8.roi_m(xv, cc, days >= HO0)
                dB = R6.pdiff((xv, cc), rB) if k != "K|K|base|BLD" else (0, 0, 0, .5); dR = R6.pdiff((xv, cc), rR) if (rR is not None and k != "K|K|rav|BLD") else (0, 0, 0, .5)
                roiR = 100 * rR[0].sum() / max(rR[1].sum(), 1e-9) if rR is not None else float("nan"); hoR = R8.roi_m(*rR, days >= HO0) if rR is not None else float("nan")
                defl = (roi - roiB) - sb if tagn == "CAND" else float("nan")
                tee(f"R11{tagn}{vt}|{APP} {st}|{k}|ROI={roi:+.1f}|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}|holdout={ho:+.1f}|dROI vs builder-base={roi - roiB:+.1f} [{dB[1]:+.1f},{dB[2]:+.1f}] P>0={dB[3]:.2f}"
                    f"|vs builder-rav={roi - roiR:+.1f} [{dR[1]:+.1f},{dR[2]:+.1f}] P>0={dR[3]:.2f}|RC p={pe.get(k, float('nan')):.3f}|deflated={defl:+.1f}|hold dROI base={ho - hoB:+.1f} rav={ho - hoR:+.1f}"
                    f"|spd={cc.sum() / ncell / len(days):.2f}|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}")
                rows.setdefault(vv + k, {})[st] = dict(d=roi - roiB, dr=roi - roiR, p5=dB[1], p5r=dR[1], pg=dB[3], defl=defl, hod=ho - hoB, r26=s["r26"], r27=s["r27"], roi=roi)
            for k in ("K|K|base|BLD", "K|K|rav|BLD"):
                if k in A: line(k, "REF")
            for k in pl: line(k, "PLACEBO")
            for i in np.argsort(-Dobs): line(names[i], "CAND")
    tee("R11VERDICT|rule: ADOPT iff BOTH sets of the app: paired dROI vs live builder (K,K,base,BLD) p5>0 & whole-family-deflated>+1 & holdout dROI>=0 & 25/26>0 & 26/27>0 AND vs builder-rav dROI>0; SHADOW iff both sets dROI>=+2 & P(>0)>=.80 & both seasons>0 & holdout dROI>=-3; else REJECT (PV| = status-aware void model, own references)")
    for k, m in rows.items():
        kk = k[3:] if k.startswith("PV|") else k
        if kk in ("K|K|base|BLD", "K|K|rav|BLD") or "|rKsp_" in k or "mvrand" in k or not all(st in m for st in sets): continue
        v = [m[st] for st in sets]
        ad = all(x["p5"] > 0 and x["defl"] > 1 and x["hod"] >= 0 and x["r26"] > 0 and x["r27"] > 0 and x["dr"] > 0 for x in v)
        sh = all(x["d"] >= 2 and x["pg"] >= .8 and x["r26"] > 0 and x["r27"] > 0 and x["hod"] >= -3 for x in v)
        tee(f"R11VERDICT|{APP}|{k}|" + ("ADOPT" if ad else ("SHADOW" if sh else "REJECT")) + "|" + " ".join(f"{st}:d={x['d']:+.1f},dvsrav={x['dr']:+.1f},p5={x['p5']:+.1f},defl={x['defl']:+.1f},hold={x['hod']:+.1f}" for st, x in zip(sets, v)))


def main(): {"run": mode_run, "agg": mode_agg, "keep": mode_keep}[MODE11]()


if __name__ == "__main__": main()
