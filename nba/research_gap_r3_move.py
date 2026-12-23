#!/usr/bin/env python3
"""GAP round 3 tasks 2+3: PRE-REGISTERED app line-move signal (morning->window), tilt and veto, nested walk-forward, placebo, frozen scoring.
PRE-REGISTRATION (written before the first run, see AGENT_GAP_EXEC_LOG_R3.md):
 mv = -side*(window_line - morning_line); mv>0 = line moved to an EASIER number for the leg's side; mv<0 = moved against (harder).
 Hypothesis H: legs whose line moved against them beat hd (R2-2: +3.5pp, n=638); coefficient on z=mv/sd should be NEGATIVE.
 TILT T1: walk-forward weekly refit logit(won)~a+b*logit(hd)+c*z on rk<=12 legs of days BEFORE the week (ridge l2=8 on c, min 12 train days); fill key = hre + (p_tilt - p_base).
 TILT Thalf: same with delta halved.  VETO V1: drop qualified legs with mv>0 (no fitted parameter).  Qualification = as-of qual (unchanged).
 Family = 3 variants x 5 structures (2P,3F,4F,5F,6F) UD, 26/27 days only (no 25/26 morning snapshot exists => two-season rule can NOT be met).
 G2' (26/27 only): paired dROI p5>0, d2627>0, hold-out(12-10..)>=0, White RC p<.20, deflated>=+2.  Placebo: permute mv within day x prop (PLACEBO reps).
 FROZEN: coefficient fit on all days <= FREEZE (default 2026-12-21) stored in x_gap_r3_frozen; days > FREEZE scored out-of-sample (n reported, may be 0). Pseudo-OOS: refit < 12-10, score 12-10..FREEZE.
env: PLACEBO=20 FREEZE=2026-12-21"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *
from scipy.special import expit, logit
PLACEBO = int(os.environ.get("PLACEBO", "20")); FREEZE = D(os.environ.get("FREEZE", "2026-12-21")); HOLD = D("2026-12-10")

def irls(X, y, pen, iters=40):
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = expit(X @ b); W = p * (1 - p) + 1e-9; g = X.T @ (y - p) - pen * b; H = (X * W[:, None]).T @ X + np.diag(pen) + 1e-8 * np.eye(len(b)); st = np.linalg.solve(H, g); b += st
        if np.abs(st).max() < 1e-7: break
    return b

def get_mv(c, L, app):
    B = q(c, f"select game_date d, {SQL_NORM} pn, market_key mk, snapshot_label lab, avg(line)::float ln from nba_market.board_snapshots where bookmaker=%s and snapshot_label in ('morning','window') and game_date>=date '2026-10-01' and side='Over' group by 1,2,3,4", (app,))
    B["d"] = pd.to_datetime(B["d"]).dt.date
    W = B[B.lab == "window"].rename(columns={"ln": "lw"})[["d", "pn", "mk", "lw"]].merge(B[B.lab == "morning"].rename(columns={"ln": "lm"})[["d", "pn", "mk", "lm"]], on=["d", "pn", "mk"], how="inner")
    L = L.copy(); L["mk"] = L.prop.map(MK); X = L.merge(W, on=["d", "pn", "mk"], how="left"); X.index = L.index
    sg = np.where(X.side.str.lower().str.startswith("o"), 1.0, -1.0)
    return -sg * (X.lw.values - X.lm.values)    # v2: MAIN-market window vs morning line (alt rungs live in *_alternate keys; v1 compared the graded rung line with the main morning line = artefact for lower_payout legs). + = easier for side

def walk(L, mv, l2=8.0, min_days=12, scope_rk=12, cutoff=None, perm=None):
    """weekly walk-forward. returns pb, pt, c_coef per row (NaN where untested). mv: array aligned to L. cutoff: if set, fit ONCE on days < cutoff and score days >= cutoff."""
    n = len(L); pb = np.full(n, np.nan); pt = np.full(n, np.nan); cc = np.full(n, np.nan)
    d = L.d.values; y = L.won.values; lh = logit(np.clip(L.hd.values, 0.02, 0.98)); ok = np.isfinite(mv) & (L.rk.values <= scope_rk) & np.isfinite(lh)
    days = sorted(set(d)); 
    wk = {x: (x.isocalendar()[0], x.isocalendar()[1]) for x in days}
    groups = []
    if cutoff is None:
        cur = None
        for x in days:
            if wk[x] != cur: groups.append([x]); cur = wk[x]
            else: groups[-1].append(x)
    else: groups = [[x for x in days if x >= cutoff]]
    for g in groups:
        start = g[0]; tr = ok & (d < start); te = ok & np.isin(d, g)
        if len(set(d[tr])) < min_days or te.sum() == 0: continue
        sdv = mv[tr].std() or 1.0; zt = mv[tr] / sdv
        Xb = np.column_stack([np.ones(tr.sum()), lh[tr]]); bb = irls(Xb, y[tr], np.array([0.0, 0.0]))
        Xz = np.column_stack([np.ones(tr.sum()), lh[tr], zt]); bz = irls(Xz, y[tr], np.array([0.0, 0.0, l2]))
        pb[te] = expit(np.column_stack([np.ones(te.sum()), lh[te]]) @ bb); pt[te] = expit(np.column_stack([np.ones(te.sum()), lh[te], mv[te] / sdv]) @ bz); cc[te] = bz[2]
    return pb, pt, cc

def g1(L, pb, pt, name, app, mask=None):
    rows = []
    for scope, sel in [("rk<=12", np.ones(len(L), bool)), ("rk<=5", L.rk.values <= 5)]:
        m = sel & ~np.isnan(pt) & (L.season.values == "26/27")
        if mask is not None: m &= mask
        S = L[m]
        if len(S) < 300: rows.append(dict(app=app, feat=name, scope=scope, n=len(S))); continue
        yy = S.won.values; b = day_boot(S.d.values, logloss(pb[m], yy) - logloss(pt[m], yy))
        rows.append(dict(app=app, feat=name, scope=scope, n=int(len(S)), days=b["ndays"], dLL_x1e4=1e4 * b["mean"], p5=1e4 * b["p5"], p95=1e4 * b["p95"]))
    return rows

def sv(c, name, df):
    df = df.copy()
    for k in df.columns:
        if df[k].dtype == bool: df[k] = df[k].astype(int)
    save_table(c, name, df)

def main():
    c = conn(); out = {}; tmm = team_map(c)
    # ------------ leg-level, all four apps (26/27), decomposition + nested tilt
    G1 = []; DEC = []; UDL = None
    for app in ["underdog", "prizepicks", "sleeper", "fliff"]:
        lts = ("regular", "lower_payout") if app == "underdog" else ("regular",)
        L = load_legs(c, app=app, lts=lts, since="2026-10-01"); L = L[(L.rk <= 12) & L.hd.notna()].reset_index(drop=True); L["mk"] = L.prop.map(MK); L = L[L.mk.notna()].reset_index(drop=True)
        mv = get_mv(c, L, app); L["mv"] = mv; L["res"] = L.won - L.hd.clip(.02, .98)
        P(app, "legs", len(L), "with mv", int(L.mv.notna().sum()), "moved share", float((L.mv.abs() > 1e-9).mean()), "days", L.d.nunique())
        S = L[L.mv.notna()]
        for nm, m in [("against(mv<0)", S.mv < -1e-9), ("easier(mv>0)", S.mv > 1e-9), ("unmoved", S.mv.abs() <= 1e-9)]:
            for sdn in ["all", "Over", "Under"]:
                T = S[m & ((S.side.str.lower() == sdn.lower()) if sdn != "all" else True)]
                if len(T) < 100: DEC.append(dict(app=app, group=nm, side=sdn, n=len(T))); continue
                b = day_boot(T.d.values, T.res.values); DEC.append(dict(app=app, group=nm, side=sdn, n=len(T), days=b["ndays"], resid_pp=100 * b["mean"], p5=100 * b["p5"], p95=100 * b["p95"], hit=float(T.won.mean())))
        # nested walk-forward tilt (ridge)
        mvv = L.mv.values.astype(float); pb, pt, cc = walk(L, mvv); G1 += g1(L, pb, pt, "T_linear_mv", app)
        for sc, m in [("against_only", L.mv < -1e-9), ("easier_only", L.mv > 1e-9)]: G1 += g1(L, pb, pt, "T_linear_mv|" + sc, app, mask=m.values)
        if app == "underdog": UDL = (L, pb, pt, cc)
    DECd = pd.DataFrame(DEC); pr(DECd, "RESID of won-hd by line-move group (26/27)", 2); G1d = pd.DataFrame(G1); pr(G1d, "G1 nested walk-forward tilt (dLL x1e4 positive = tilt better)", 2)
    sv(c, "r3_move_decomp", DECd); save_table(c, "r3_move_g1", G1d)
    # ------------ UD slip stage (26/27 only, qualified pool)
    L0 = load_legs(c); L0["mk"] = L0.prop.map(MK); L0 = L0[L0.hd.notna() | True].reset_index(drop=True)
    L0["qual"] = asof_qual(L0[L0.rk <= 5].reindex(L0.index) if False else L0).values
    LL = L0[(L0.season == "26/27")].reset_index(drop=True); LL["mv"] = get_mv(c, LL, "underdog")
    P("UD 26/27 legs", len(LL), "qual", int(LL.qual.sum()), "with mv", int(LL.mv.notna().sum()), "qual with mv", int((LL.qual & LL.mv.notna()).sum()))
    # tilt delta on the (rk<=12, hd available) universe, walk-forward weekly
    LR = LL[(LL.rk <= 12) & LL.hd.notna()].copy(); mvr = LR.mv.values.astype(float); pbR, ptR, ccR = walk(LR, mvr)
    delta = pd.Series(np.nan, index=LL.index); delta.loc[LR.index] = ptR - pbR; LL["k_T1"] = LL.hre + delta.fillna(0.0); LL["k_Th"] = LL.hre + 0.5 * delta.fillna(0.0)
    structs = UD_STRUCT; qm = LL.qual.values.copy()
    base = (qm, "hre"); variants = {"T1_tilt": (qm, "k_T1"), "Thalf_tilt": (qm, "k_Th"), "V1_veto_easier": (qm & ~(LL.mv.values > 1e-9), "hre")}
    MT, PD, allr = slip_family(LL, tmm, base, variants, "underdog", structs, "R3move")
    PD["G2prime"] = [bool(r.p5 > 0 and r.d2627 > 0 and r.dhold >= 0 and r.p_rc_family < 0.20 and r.deflated >= 2) for r in PD.itertuples()]
    pr(PD, "UD slip stage 26/27 only (paired vs BASE)", 2); pr(MT, "metrics", 2)
    # placebo: permute mv within day x prop among legs with mv
    PL = []
    for rep in range(PLACEBO):
        mp = LL.mv.values.copy(); ix = np.where(~np.isnan(mp))[0]; sub = LL.iloc[ix][["d", "prop"]].copy(); sub["m"] = mp[ix]; sub["m"] = permute_within(sub, "m", by=("d", "prop"), seed=rep + 11); mp[ix] = sub["m"].values
        LR2 = LL[(LL.rk <= 12) & LL.hd.notna()].copy(); pb2, pt2, _ = walk(LR2, mp[LR2.index.values] if False else mp[[LL.index.get_loc(i) for i in LR2.index]])
        dl = pd.Series(np.nan, index=LL.index); dl.loc[LR2.index] = pt2 - pb2; LL["k_P"] = LL.hre + dl.fillna(0.0)
        vv = {"P_tilt": (qm, "k_P"), "P_veto": (qm & ~(mp > 1e-9), "hre")}; bres = run_slips(LL, qm, "hre", tmm, "underdog", structs)
        for nm, (m, k) in vv.items():
            r = run_slips(LL, m, k, tmm, "underdog", structs)
            for st in structs:
                pr_ = paired_report(bres[st], r[st]); PL.append(dict(rep=rep, variant=nm, struct=struct_label(st), dROI=pr_["dROI"]))
    PLd = pd.DataFrame(PL); obs = PD.set_index(["variant", "struct"]).dROI
    if len(PLd):
        sm = PLd.groupby(["variant", "struct"]).dROI.agg(["mean", lambda s: s.quantile(.9), "max"]); sm.columns = ["plc_mean", "plc_p90", "plc_max"]; sm = sm.reset_index(); sm["variant_obs"] = sm.variant.map({"P_tilt": "T1_tilt", "P_veto": "V1_veto_easier"})
        sm["obs_dROI"] = [float(obs.get((v, s), np.nan)) for v, s in zip(sm.variant_obs, sm.struct)]; sm["beats_p90"] = sm.obs_dROI > sm.plc_p90; pr(sm, "PLACEBO (permuted mv): obs vs placebo", 2); sv(c, "r3_move_placebo", sm)
    sv(c, "r3_move_paired", PD); sv(c, "r3_move_metrics", MT)
    # ------------ FROZEN spec + pseudo-OOS
    LRf = LR.copy(); ok = np.isfinite(mvr) & (LRf.d.values <= FREEZE); y = LRf.won.values[ok]; lh = logit(np.clip(LRf.hd.values[ok], .02, .98)); sdv = mvr[ok].std(); z = mvr[ok] / sdv
    bz = irls(np.column_stack([np.ones(ok.sum()), lh, z]), y, np.array([0.0, 0.0, 8.0])); P("FROZEN coef through", FREEZE, "a,b,c", bz.tolist(), "sd_mv", sdv, "n", int(ok.sum()))
    fro = pd.DataFrame([dict(frozen_at=str(dt.datetime.utcnow()), freeze_through=str(FREEZE), a=float(bz[0]), b=float(bz[1]), c_z=float(bz[2]), sd_mv=float(sdv), n_train=int(ok.sum()), veto_rule="drop qualified UD legs with mv>0", tilt_rule="key=hre+(p_tilt-p_base)")]); sv(c, "r3_frozen", fro)
    # pseudo OOS: single fit on days < HOLD, score HOLD..FREEZE (not truly frozen: the window has been seen in earlier rounds); strict OOS: days > FREEZE
    for lab, cut, hi in [("pseudoOOS_12-10..12-21", HOLD, FREEZE), ("strictOOS_>freeze", FREEZE + dt.timedelta(days=1), D("2099-01-01"))]:
        pbx, ptx, ccx = walk(LR, mvr, cutoff=cut); m = ~np.isnan(ptx) & (LR.d.values >= cut) & (LR.d.values <= hi)
        n_days = len(set(LR.d.values[m])); P(lab, "scored legs", int(m.sum()), "days", n_days)
        if m.sum() >= 50:
            S = LR[m]; yy = S.won.values; b = day_boot(S.d.values, logloss(pbx[m], yy) - logloss(ptx[m], yy)); P(lab, "dLL x1e4", 1e4 * b["mean"], "p5", 1e4 * b["p5"], "p95", 1e4 * b["p95"], "coef", float(np.nanmean(ccx[m])))
            for nm, mm_ in [("against", S.mv < -1e-9), ("easier", S.mv > 1e-9), ("unmoved", S.mv.abs() <= 1e-9)]:
                T = S[mm_.values]
                if len(T): P(lab, nm, "n", len(T), "hit", float(T.won.mean()), "hd", float(T.hd.mean()), "resid_pp", 100 * float((T.won - T.hd.clip(.02, .98)).mean()))
            dlt = pd.Series(ptx[m] - pbx[m], index=S.index); qS = LL.loc[S.index]; qq = qS[qS.qual]
            if len(qq):
                r = qq.won - qq.hd.clip(.02, .98); P(lab, "QUAL legs n", len(qq), "against n", int((qq.mv < -1e-9).sum()), "resid_pp against", 100 * float(r[qq.mv < -1e-9].mean()) if (qq.mv < -1e-9).any() else None, "easier n", int((qq.mv > 1e-9).sum()), "resid_pp easier", 100 * float(r[qq.mv > 1e-9].mean()) if (qq.mv > 1e-9).any() else None)
    # slip-level frozen scoring over HOLD..FREEZE and after
    for lab, lo, hi in [("slips_12-10..12-21", HOLD, FREEZE), ("slips_>freeze", FREEZE + dt.timedelta(days=1), D("2099-01-01"))]:
        sel = (LL.d >= lo) & (LL.d <= hi)
        if not sel.any(): P(lab, "n slips 0 (no graded days)"); continue
        bres = run_slips(LL[sel].reset_index(drop=True), qm[sel.values], "hre", tmm, "underdog", structs); vres = run_slips(LL[sel].reset_index(drop=True), qm[sel.values] & ~(LL.mv.values[sel.values] > 1e-9), "hre", tmm, "underdog", structs)
        for st in structs:
            P(lab, struct_label(st), "base slips", len(bres[st]), "veto slips", len(vres[st]), "base units", float(bres[st].pnl.sum()), "veto units", float(vres[st].pnl.sum()))
    P("DONE R3 MOVE")
if __name__ == "__main__": main()
