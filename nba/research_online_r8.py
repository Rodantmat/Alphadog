#!/usr/bin/env python3
"""ONLINE round 8. STAGE=FEAT (5 new as-of feature families, nested walk-forward tilt + placebo + slip stage), EXPO (exposure-cap / frustration slip test), ARB (3 cross-app checks).
Env: STAGE, APP (underdog|prizepicks), TAG, FORCE. READ-ONLY on production; writes nba_research.x_gap_r8_* (via save_table prefix x_gap_) only. Reuses research_gap_r2lib/common."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_r2lib import *
import collections

def feats_r8(ctx, L, Lfull):
    n = len(L); K = ["chg1", "chg5", "slate", "wkd", "stage", "early", "prevload", "loadb2b", "ot", "gm", "gm2"]; F = {k: np.full(n, np.nan) for k in K}
    # prior regular-line history per (pid,prop): median line per day
    H = collections.defaultdict(list)
    med = Lfull.groupby(["pid", "prop", "d"]).line.median().reset_index().sort_values("d")
    for pid, prop, d, ln in zip(med.pid, med.prop, med.d, med.line): H[(pid, prop)].append((d, float(ln)))
    nslate = collections.Counter()
    for (d, ab) in ctx.GL.keys(): nslate[d] += 1
    for j, (pid, prop, d, line, side) in enumerate(zip(L.pid.values, L.prop.values, L.d.values, L.line.values, L.side.values)):
        sg = 1.0 if str(side).lower().startswith("o") else -1.0
        h = H.get((pid, prop))
        if h:
            prev = [x for x in h if x[0] < d]
            if prev:
                F["chg1"][j] = sg * (prev[-1][1] - line) / max(line, 3.0)
                if len(prev) >= 3: F["chg5"][j] = sg * (np.mean([x[1] for x in prev[-5:]]) - line) / max(line, 3.0)
        ng = nslate.get(d, 0) / 2.0
        if ng > 0: F["slate"][j] = sg * (ng - 7.0) / 4.0
        F["wkd"][j] = sg * float(d.weekday() >= 5)
        p = ctx.P.get(pid)
        if p is None: continue
        do = O(d); k = int(np.searchsorted(p["do"], do, side="left"))
        if k < 8: continue
        tid = p["tid"][k - 1]; t = ctx.T.get(tid)
        if t is not None:
            st0 = O(dt.date(d.year if d.month >= 7 else d.year - 1, 10, 1)); tg = int(np.searchsorted(t["do"], do, side="left") - np.searchsorted(t["do"], st0, side="left"))
            F["stage"][j] = sg * min(tg, 20) / 20.0; F["early"][j] = sg * float(tg < 12)
            lastd = int(p["do"][k - 1]); F["gm"][j] = sg * min(int(((t["do"] > lastd) & (t["do"] < do)).sum()), 10) / 10.0
            if k >= 2:
                F["gm2"][j] = sg * min(int(((t["do"] > int(p["do"][k - 2])) & (t["do"] < lastd)).sum()), 10) / 10.0
        m10 = p["mn"][max(0, k - 11):k - 1]
        if len(m10) >= 5:
            pm = float(p["mn"][k - 1]); dev = (pm - m10.mean()) / max(float(m10.std()), 2.0); F["prevload"][j] = sg * dev
            b2b = float(do - int(p["do"][k - 1]) == 1); F["loadb2b"][j] = sg * dev * b2b; F["ot"][j] = sg * float(pm >= 40.0)
    return pd.DataFrame(F, index=L.index)

SPEC = {"R8_chg": ["chg1", "chg5"], "R8_slate": ["slate", "wkd"], "R8_stage": ["stage", "early"], "R8_load": ["prevload", "loadb2b", "ot"], "R8_gm": ["gm", "gm2"]}

def stage_feat():
    app = os.environ.get("APP", "underdog"); force = os.environ.get("FORCE") == "1"; tag = os.environ.get("TAG", app)
    c = conn(); lts = ("regular", "lower_payout") if app == "underdog" else ("regular",)
    Lfull = load_legs(c, app=app, lts=("regular",)); L = load_legs(c, app=app, lts=lts); L = L[(L.rk <= 12) & L.hd.notna()].reset_index(drop=True)
    tmm = team_map(c) if app == "underdog" else None; P("APP", app, "legs", len(L), L.season.value_counts().to_dict())
    ctx = Ctx(c); F = feats_r8(ctx, L, Lfull); L["hdc"] = np.clip(L.hd.values, 0.02, 0.98)
    P("coverage", {k: round(float(F[k].notna().mean()), 3) for k in F.columns})
    rows = []; coefrows = []; slip_MT = []; slip_PD = []; plac = []
    for nm, cols in SPEC.items():
        Zs = F[cols]
        if Zs.notna().all(axis=1).sum() < 2500: P(nm, "skipped usable", int(Zs.notna().all(axis=1).sum())); rows.append(dict(app=app, feat=nm, scope="n/a", season="all", n=int(Zs.notna().all(axis=1).sum()))); continue
        pb, pt, coefs = nested_tilt(L, Zs, base_col="hdc"); r = g1_report(L, pb, pt, nm, app); rows += r
        cm = pd.DataFrame(coefs).T if coefs else pd.DataFrame()
        if len(cm): cm.columns = cols; cm["month"] = cm.index; cm["feat"] = nm; cm["app"] = app; coefrows.append(cm.reset_index(drop=True))
        R = pd.DataFrame(r); pr(R[R.scope == "rk<=12"].drop(columns=["scope"]), f"G1 {app} {nm}", 2)
        if len(cm): P("mean coefs", nm, dict(zip(cols, np.round(cm[cols].mean().values, 3))))
        g_ok = bool(len(R[(R.scope == "rk<=12") & (R.p5 > 0)]) == 2) if "p5" in R.columns else False
        if g_ok or force:
            pl = placebo_gain(L, Zs, reps=5, base_col="hdc"); m = ~np.isnan(pt) & (L.rk.values <= 12); real = float((logloss(pb[m], L.won.values[m]) - logloss(pt[m], L.won.values[m])).mean())
            P(f"PLACEBO {app} {nm}: real={real*1e4:+.2f}e-4 placebo mean {np.nanmean(pl)*1e4:+.2f} p90 {np.nanpercentile(pl,90)*1e4:+.2f}"); plac.append(dict(app=app, feat=nm, real_x1e4=real * 1e4, placebo_mean=np.nanmean(pl) * 1e4, placebo_p90=np.nanpercentile(pl, 90) * 1e4))
        if app == "underdog" and (g_ok or force):
            U = L.copy(); adj = np.nan_to_num(pt - pb, nan=0.0); U["kb"] = U.hre + adj; U["qual"] = asof_qual(U).values
            V = {"fill_tilt": (U.qual.values, "kb"), "mask_tilt": (U.qual.values & (adj >= -0.02), "hre"), "both_tilt": (U.qual.values & (adj >= -0.02), "kb")}
            MT, PD, _ = slip_family(U, tmm, (U.qual.values, "hre"), V, "underdog", tag=nm); PD["feat"] = nm; MT["feat"] = nm; slip_MT.append(MT); slip_PD.append(PD); pr(PD, f"SLIP {nm} paired vs BASE", 2)
    save_table(c, f"r8_g1_{tag}", pd.DataFrame(rows))
    if coefrows: save_table(c, f"r8_coef_{tag}", pd.concat(coefrows, ignore_index=True).astype({"month": str}))
    if plac: save_table(c, f"r8_placebo_{tag}", pd.DataFrame(plac))
    if slip_PD: save_table(c, f"r8_slip_{tag}", pd.concat(slip_PD, ignore_index=True)); save_table(c, f"r8_slipm_{tag}", pd.concat(slip_MT, ignore_index=True))
    P("DONE FEAT", app)

# ---------------- exposure cap (frustration) ----------------
def build_cap(day_legs, size, ns, cap, share, keycol, tcap):
    C = sorted(day_legs, key=lambda x: -x[keycol]); slips = []; pc = {}; sets = []; tc = {}
    for _ in range(ns):
        cur = []; ts = set(); ps = set()
        for c_ in C:
            if len(cur) == size: break
            if c_["team"] in ts or c_["pid"] in ps or pc.get(c_["pid"], 0) >= cap: continue
            if tcap and tc.get(c_["team"], 0) >= tcap: continue
            if any(len((ps | {c_["pid"]}) & u) > share for u in sets): continue
            cur.append(c_); ts.add(c_["team"]); ps.add(c_["pid"])
        if len(cur) < size: break
        sets.append(ps); slips.append(cur)
        for c_ in cur: pc[c_["pid"]] = pc.get(c_["pid"], 0) + 1; tc[c_["team"]] = tc.get(c_["team"], 0) + 1
    return slips
def run_cap(L, mask, tmm, structs, tcap, nsmul=1, cap=2, share=1):
    sub = L[mask]; byday = collections.defaultdict(list)
    for r in sub.itertuples(index=False):
        t = tmm.get((r.pid, r.d))
        if t is not None: byday[r.d].append(dict(pid=r.pid, won=r.won, mm=r.mm, hre=r.hre, team=t))
    out = {}
    for (n, flex) in structs:
        rows = []
        for d in sorted(byday):
            for s in build_cap(byday[d], n, ns_for("underdog", n, flex) * nsmul, cap, share, "hre", tcap): rows.append((d, pay("underdog", n, flex, s) - 1.0))
        out[(n, flex)] = pd.DataFrame(rows, columns=["d", "pnl"])
    return out
def stage_expo():
    c = conn(); L = load_legs(c, app="underdog", lts=("regular", "lower_payout")); L = L[L.rk <= 12].reset_index(drop=True); tmm = team_map(c)
    structs = [(2, False), (3, True), (4, True), (5, True)]
    rows = []; prs = []
    for T_, RK in [(0.55, 5), (0.54, 5), (0.535, 4)]:
        q_ = asof_qual(L, RK=RK, T=T_).values; base = run_cap(L, q_, tmm, structs, None)
        var = {f"tcap{tc}": run_cap(L, q_, tmm, structs, tc) for tc in (1, 2, 3)}
        # larger daily volume with cap (more slips, spread over teams)
        var["tcap2_x2"] = run_cap(L, q_, tmm, structs, 2, nsmul=2)
        for nm, res in [("BASE", base)] + list(var.items()):
            for st, r in res.items():
                m = summarize(r); m.update(variant=nm, struct=struct_label(st), T=T_, RK=RK); rows.append(m)
        for nm, res in var.items():
            for st in structs:
                p = paired_report(base[st], res[st]); p.update(variant=nm, struct=struct_label(st), T=T_, RK=RK); prs.append(p)
    M = pd.DataFrame(rows); PD = pd.DataFrame(prs)
    pr(M[["T", "RK", "struct", "variant", "days", "slips_day", "roi", "roi2526", "roi2627", "losedays", "lose_run", "maxdd", "units"]], "EXPO metrics", 1); pr(PD, "EXPO paired vs BASE", 2)
    save_table(c, "r8_expo_m", M); save_table(c, "r8_expo_p", PD); P("DONE EXPO")

# ---------------- cross-app checks ----------------
def stage_arb():
    c = conn(); out = {}
    # C1 equal-line price arbitrage UD vs PP (same player/prop/side/line; outcome identical, only price differs)
    X = q(c, """select a.game_date d, a.line_type ult, b.line_type plt, a.mult::float um, b.mult::float pm, a.won::float won, a.prop, a.side
        from nba_research.legs_graded a join nba_research.legs_graded b on a.game_date=b.game_date and a.player_id=b.player_id and a.prop=b.prop and a.side=b.side and a.line=b.line
        where a.app='underdog' and b.app='prizepicks' and a.game_date>='2025-11-01' and a.won is not null and a.mult is not null and b.mult is not null""")
    X["d"] = pd.to_datetime(X["d"]).dt.date; X = X[X.d.map(in_reg)]; X["season"] = X.d.map(season); X["gap"] = X.pm - X.um
    X["bk"] = pd.cut(X.gap, [-9, -0.2, -0.05, 0.05, 0.2, 9], labels=["PP<<UD", "PP<UD", "same", "PP>UD", "PP>>UD"])
    X["vu"] = X.won * X.um - 1; X["vp"] = X.won * X.pm - 1; X["vb"] = X.won * np.maximum(X.um, X.pm) - 1
    g = X.groupby(["season", "bk"], observed=True).agg(n=("won", "size"), wr=("won", "mean"), roi_ud=("vu", "mean"), roi_pp=("vp", "mean"), roi_best=("vb", "mean"), gap=("gap", "mean")).reset_index()
    pr(g, "C1 equal-line UD vs PP price gap (single-leg ROI at each app's mult)", 3)
    g2 = X.groupby(["season", "ult", "plt"], observed=True).agg(n=("won", "size"), wr=("won", "mean"), roi_ud=("vu", "mean"), roi_pp=("vp", "mean"), roi_best=("vb", "mean")).reset_index(); g2 = g2[g2.n >= 300]
    pr(g2, "C1b by line_type pair", 3); save_table(c, "r8_arb_c1", g); save_table(c, "r8_arb_c1b", g2.astype({"ult": str, "plt": str}))
    bb = day_boot(X.d, (X.vb - X.vu).values); P("C1 best-of-two minus UD per leg, day-boot", bb)
    # C2 middles across apps (regular lines, main line = median per player/prop/day)
    R = {}
    for app in ["underdog", "prizepicks", "sleeper", "fliff"]:
        Z = q(c, f"select game_date d, player_id pid, prop, line::float line, side, won::float won from nba_research.legs_graded where app='{app}' and line_type='regular' and game_date>='2025-11-01' and won is not null")
        Z["d"] = pd.to_datetime(Z["d"]).dt.date; Z = Z[Z.d.map(in_reg)]
        main = Z.groupby(["d", "pid", "prop"]).line.median().rename("ml").reset_index(); Zm = Z.merge(main, on=["d", "pid", "prop"])
        Zm = Zm[(Zm.line - Zm.ml).abs() < 1e-9]; ov = Zm[Zm.side == "Over"].drop_duplicates(["d", "pid", "prop"])[["d", "pid", "prop", "line", "won"]].rename(columns={"won": "wo"})
        un = Zm[Zm.side == "Under"].drop_duplicates(["d", "pid", "prop"])[["d", "pid", "prop", "won"]].rename(columns={"won": "wu"}); R[app] = ov.merge(un, on=["d", "pid", "prop"])
    rows = []; apps = list(R)
    for i in range(len(apps)):
        for j in range(len(apps)):
            if i == j: continue
            A, B = apps[i], apps[j]; M = R[A].merge(R[B], on=["d", "pid", "prop"], suffixes=("_a", "_b")); M = M[M.line_a < M.line_b - 1e-9]; M["delta"] = M.line_b - M.line_a
            M["season"] = M.d.map(season); M["mid"] = M.wo_a * M.wu_b; M["db"] = pd.cut(M.delta, [0, 0.5, 1.0, 1.5, 99], labels=["0.5", "1.0", "1.5", "2+"])
            for (se, db), x in M.groupby(["season", "db"], observed=True):
                if len(x) < 15: continue
                rows.append(dict(over_app=A, under_app=B, season=se, delta=str(db), n=len(x), p_mid=x.mid.mean(), wr_over_low=x.wo_a.mean(), wr_under_high=x.wu_b.mean(), exp_wins=x.wo_a.mean() + x.wu_b.mean()))
    C2 = pd.DataFrame(rows); pr(C2, "C2 cross-app middles: Over on lower-line app + Under on higher-line app (main lines)", 3); save_table(c, "r8_arb_c2", C2)
    # C3 pick'em main line vs sharp consensus main line, side-aligned gap, realised wr vs model hre
    rows = []
    for app in ["underdog", "prizepicks", "sleeper", "fliff"]:
        L = load_legs(c, app=app, lts=("regular",)); L = L[L.hd.notna() | L.hre.notna()].reset_index(drop=True)
        Mk = market_feats(c, L); L["gap"] = Mk.gap_sa.values; L["pmk"] = Mk.pmk.values
        L["gb"] = pd.cut(L.gap, [-99, -1.5, -0.75, -0.25, 0.25, 0.75, 1.5, 99], labels=["<=-1.5", "-1", "-0.5", "0", "+0.5", "+1", ">=+1.5"])
        L = L[L.gap.notna() & (L.rk <= 12)]
        for (se, gb), x in L.groupby(["season", "gb"], observed=True):
            if len(x) < 40: continue
            rows.append(dict(app=app, season=se, gap_bucket=str(gb), n=len(x), wr=x.won.mean(), hre=x.hre.mean(), resid=x.won.mean() - x.hre.mean(), pmk=x.pmk.mean(), val=x.v.mean()))
    C3 = pd.DataFrame(rows); pr(C3, "C3 app main line vs sharp main line, + = app line EASIER for the leg side", 3); save_table(c, "r8_arb_c3", C3); P("DONE ARB")

if __name__ == "__main__":
    {"FEAT": stage_feat, "EXPO": stage_expo, "ARB": stage_arb}[os.environ.get("STAGE", "FEAT")]()
