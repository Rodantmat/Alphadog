#!/usr/bin/env python3
"""GAP round 3 task 5: 10 NEW feature ideas (R3-1..R3-10), same G1/G2 gates as round 2 (nested monthly logistic tilt vs recalibrated hd, rk<=12, day-block bootstrap; PASS needs p5>0 in BOTH seasons).
Ideas (online sources in the log): R3-1 travel tz direction + home-away b2b; R3-2 altitude; R3-3 player-vs-opponent history; R3-4 minutes vacated by absent teammates (sum min x P(out));
R3-5 shooting-efficiency regression (TS%/3P% last 10 vs last 60); R3-6 foul-proneness (PF/36); R3-7 opponent rest differential; R3-8 slate size + early-season calibration (logit(hd) x early);
R3-9 player-specific game-total elasticity; R3-10 round-number / key-number lines.  Apps: underdog (slip stage only after G1 pass), prizepicks, sleeper, fliff (G1 only).  Placebo only for G1 passers. Writes x_gap_r3_feat_*."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_r2lib import *
TZ = {**{a: 0 for a in "ATL BKN BOS CHA CLE DET IND MIA NYK ORL PHI TOR WAS".split()}, **{a: -1 for a in "CHI DAL HOU MEM MIL MIN NOP OKC SAS".split()}, **{a: -2 for a in "DEN PHX UTA".split()}, **{a: -3 for a in "GSW LAC LAL POR SAC".split()}}
ALT = {"DEN", "UTA"}
PTS_PROPS = {"points", "pra", "pts_reb", "pts_ast"}
def sdate(do): return dt.date.fromordinal(int(do))

def extra(c):
    e = q(c, "select replace(player_id,'nba_','') pid, game_date d, game_id gid, min::float mn, pf::float pf, fga::float fga, fta::float fta, fg3a::float fg3a, fg3m::float fg3m, pts::float pts from nba_stats.player_game_log where game_date>=date '2024-10-01' and coalesce(min,0)>0")
    e["d"] = pd.to_datetime(e.d).dt.date; e["do"] = e.d.map(O); e = e.sort_values(["pid", "do"]); E = {}
    for pid, x in e.groupby("pid"): E[pid] = dict(do=x.do.values, mn=x.mn.values, pf=x.pf.values, fga=x.fga.values, fta=x.fta.values, fg3a=x.fg3a.values, fg3m=x.fg3m.values, pts=x.pts.values)
    return E

def build3(ctx, E, L):
    n = len(L); names = ["tz_sa", "ha_b2b_sa", "alt_away_sa", "alt_home_sa", "vsopp_sa", "vacated_sa", "eff_sa", "pf36_sa", "oprest_sa", "slate_sa", "early_lh", "elast_sa", "key1_sa", "key2_sa"]
    F = {k: np.full(n, np.nan) for k in names}; slate = collections.Counter()
    for tid, t in ctx.T.items():
        for dd, g in zip(t["do"], t["gid"]): slate[(int(dd), g)] += 1
    ngames_day = collections.Counter(dd for (dd, g) in slate)   # team-rows per day; games = rows/2
    lh_all = logit(np.clip(L.hd.values, .02, .98))
    for j, (pid, prop, d, line, side) in enumerate(zip(L.pid.values, L.prop.values, L.d.values, L.line.values, L.side.values)):
        sg = 1.0 if str(side).lower().startswith("o") else -1.0; do = O(d); p = ctx.P.get(pid)
        # R3-10 key number (no player data needed)
        F["key1_sa"][j] = sg * float(abs(((line + 0.5) % 5.0)) < 1e-9); F["key2_sa"][j] = sg * float(abs(((line - 0.5) % 5.0)) < 1e-9)
        F["slate_sa"][j] = sg * (ngames_day.get(do, 0) / 2.0 - 8.0) / 4.0
        sstart = D("2026-10-20") if d >= S26 else D("2025-10-21"); F["early_lh"][j] = lh_all[j] * float((d - sstart).days < 30)
        if p is None or prop not in STAT: continue
        k = int(np.searchsorted(p["do"], do, side="left"))
        if k < 8 or not (k < len(p["do"]) and int(p["do"][k]) == do): continue
        s = p["st"][prop]; s20 = s[max(0, k - 20):k]; sd = max(float(s20.std()), 0.75); home = float(p["home"][k]); ab = p["abbr"][k]; opp = p["opp"][k]; tid = p["tid"][k]; otid = ctx.abbr2tid.get(opp)
        rest = do - int(p["do"][k - 1])
        # R3-1 travel
        phome = float(p["home"][k - 1]); ploc = p["abbr"][k - 1] if phome else p["opp"][k - 1]; tloc = ab if home else opp
        if ploc in TZ and tloc in TZ and rest <= 2: F["tz_sa"][j] = sg * float(TZ[tloc] - TZ[ploc])
        elif rest > 2: F["tz_sa"][j] = 0.0
        F["ha_b2b_sa"][j] = sg * float(phome == 1.0 and home == 0.0 and rest == 1)
        # R3-2 altitude
        F["alt_away_sa"][j] = sg * float(home == 0.0 and opp in ALT); F["alt_home_sa"][j] = sg * float(home == 1.0 and ab in ALT)
        # R3-3 vs opponent history (all prior seasons in log)
        m_opp = (p["opp"][:k] == opp)
        if m_opp.sum() >= 3:
            s60 = s[max(0, k - 60):k]; F["vsopp_sa"][j] = sg * float((s[:k][m_opp].mean() - s60.mean()) * m_opp.sum() / (m_opp.sum() + 6.0) / sd)
        # R3-4 minutes vacated
        inj = ctx.INJ.get((d, ab))
        if inj is not None or (d, ab) not in ctx.INJ:
            v = 0.0
            for pn_, po in (inj or {}).items():
                kp = ctx.pn2pid.get(pn_)
                if kp is None or kp == pid or kp not in ctx.P: continue
                pk = ctx.P[kp]; kk = int(np.searchsorted(pk["do"], do, side="left"))
                if kk >= 5: v += po * float(pk["mn"][max(0, kk - 10):kk].mean())
            if d >= D("2025-11-01"): F["vacated_sa"][j] = sg * v / 48.0
        e = E.get(pid)
        if e is not None:
            ke = int(np.searchsorted(e["do"], do, side="left"))
            if ke >= 20:
                # R3-5 efficiency regression
                if prop in PTS_PROPS:
                    a10 = (e["fga"][ke - 10:ke] + .44 * e["fta"][ke - 10:ke]).sum(); a60 = (e["fga"][max(0, ke - 60):ke] + .44 * e["fta"][max(0, ke - 60):ke]).sum()
                    if a10 > 40 and a60 > 150:
                        F["eff_sa"][j] = sg * float((e["pts"][ke - 10:ke].sum() / (2 * a10) - e["pts"][max(0, ke - 60):ke].sum() / (2 * a60)) / (0.5 / np.sqrt(a10)))
                elif prop == "threes_made":
                    a10 = e["fg3a"][ke - 10:ke].sum(); a60 = e["fg3a"][max(0, ke - 60):ke].sum()
                    if a10 > 20 and a60 > 80: F["eff_sa"][j] = sg * float((e["fg3m"][ke - 10:ke].sum() / a10 - e["fg3m"][max(0, ke - 60):ke].sum() / a60) / (0.5 / np.sqrt(a10)))
                # R3-6 foul proneness
                mm = e["mn"][max(0, ke - 30):ke].sum()
                if mm > 200: F["pf36_sa"][j] = sg * float((e["pf"][max(0, ke - 30):ke].sum() / mm * 36.0 - 2.8) / 0.8)
        # R3-7 opponent rest differential (team level)
        if otid is not None and tid in ctx.T and otid in ctx.T:
            ot = ctx.T[otid]["do"]; mt = ctx.T[tid]["do"]; io = int(np.searchsorted(ot, do, side="left")); im = int(np.searchsorted(mt, do, side="left"))
            if io > 0 and im > 0: F["oprest_sa"][j] = sg * float(min(do - int(ot[io - 1]), 4) - min(do - int(mt[im - 1]), 4))
        # R3-9 game-total elasticity
        if k >= 20:
            idx = np.arange(max(0, k - 40), k); tots = []; ys = []
            for i in idx:
                gl = ctx.GL.get((sdate(p["do"][i]), p["abbr"][i]))
                if gl is not None: tots.append(gl[0]); ys.append(s[i])
            gl0 = ctx.GL.get((d, ab))
            if len(tots) >= 15 and gl0 is not None and np.std(tots) > 2.0:
                tots = np.array(tots); ys = np.array(ys); beta = float(np.cov(tots, ys, bias=True)[0, 1] / np.var(tots)); beta *= len(tots) / (len(tots) + 20.0)
                F["elast_sa"][j] = sg * beta * (gl0[0] - float(tots.mean())) / sd
    return pd.DataFrame(F, index=L.index)

SPEC = {"R3-1_travel": (["tz_sa", "ha_b2b_sa"]), "R3-2_altitude": (["alt_away_sa", "alt_home_sa"]), "R3-3_vsopp": (["vsopp_sa"]), "R3-4_vacated": (["vacated_sa"]), "R3-5_efficiency": (["eff_sa"]),
        "R3-6_foul": (["pf36_sa"]), "R3-7_oprest": (["oprest_sa"]), "R3-8_slate_early": (["slate_sa", "early_lh"]), "R3-9_elasticity": (["elast_sa"]), "R3-10_keynumber": (["key1_sa", "key2_sa"])}

def run_app(c, ctx, E, app, tmm):
    lts = ("regular", "lower_payout") if app == "underdog" else ("regular",)
    L = load_legs(c, app=app, lts=lts); L = L[(L.rk <= 12) & L.hd.notna()].reset_index(drop=True); L["hdc"] = np.clip(L.hd.values, 0.02, 0.98)
    P("APP", app, "legs rk<=12", len(L), L.season.value_counts().to_dict()); Z = build3(ctx, E, L); P("coverage", {k: round(float(Z[k].notna().mean()), 3) for k in Z.columns})
    rows = []; plac = []; pooled = []; spd = []; smt = []; coefrows = []
    for nm, cols in SPEC.items():
        Zs = Z[cols]; nuse = int(Zs.notna().all(axis=1).sum())
        if nuse < 1500: P(nm, "skipped usable", nuse); rows.append(dict(app=app, feat=nm, scope="n/a", season="all", n=nuse)); continue
        pb, pt, coefs = nested_tilt(L, Zs, base_col="hdc", min_train=1500); r = g1_report(L, pb, pt, nm, app); rows += r; R = pd.DataFrame(r)
        pr(R[R.scope == "rk<=12"].drop(columns=["scope"]), f"G1 {app} {nm}", 2)
        for col in cols:
            for seas in ["25/26", "26/27"]:
                m = (L.season.values == seas) & Z[col].notna().values
                if m.sum() < 300: pooled.append(dict(app=app, feat=nm, col=col, season=seas, n=int(m.sum()))); continue
                z = Z[col].values[m]; sd_ = z.std()
                if sd_ < 1e-9: continue
                z = (z - z.mean()) / sd_; b = day_boot(L.d.values[m], (L.won.values[m] - L.hdc.values[m]) * z, z * z)
                pooled.append(dict(app=app, feat=nm, col=col, season=seas, n=int(m.sum()), slope_pp_per_sd=100 * b["mean"], p5=100 * b["p5"], p95=100 * b["p95"]))
        g_ok = bool("p5" in R.columns and len(R[(R.scope == "rk<=12") & (R.p5 > 0)]) == 2)
        if g_ok:
            pl = placebo_gain(L, Zs, reps=5, base_col="hdc", min_train=1500); m = ~np.isnan(pt) & (L.rk.values <= 12); real = float((logloss(pb[m], L.won.values[m]) - logloss(pt[m], L.won.values[m])).mean())
            P(f"PLACEBO {app} {nm}: real={real*1e4:+.2f}e-4 placebo p90 {np.nanpercentile(pl,90)*1e4:+.2f}"); plac.append(dict(app=app, feat=nm, real_x1e4=real * 1e4, placebo_p90=np.nanpercentile(pl, 90) * 1e4))
            if app == "underdog":
                U = L.copy(); adj = np.nan_to_num(pt - pb, nan=0.0); U["kb"] = U.hre + adj; U["qual"] = asof_qual(U).values
                V = {"fill_tilt": (U.qual.values, "kb"), "mask_tilt": (U.qual.values & (adj >= -0.02), "hre"), "both_tilt": (U.qual.values & (adj >= -0.02), "kb")}
                MT, PD, _ = slip_family(U, tmm, (U.qual.values, "hre"), V, "underdog", tag=nm); PD["feat"] = nm; MT["feat"] = nm; spd.append(PD); smt.append(MT); pr(PD, f"SLIP {nm}", 2)
    save_table(c, f"r3_feat_g1_{app}", pd.DataFrame(rows)); save_table(c, f"r3_feat_pooled_{app}", pd.DataFrame(pooled))
    if plac: save_table(c, f"r3_feat_plac_{app}", pd.DataFrame(plac))
    if spd: save_table(c, f"r3_feat_slip_{app}", pd.concat(spd, ignore_index=True).assign(G2=lambda d_: d_.G2.astype(int))); save_table(c, f"r3_feat_slipm_{app}", pd.concat(smt, ignore_index=True))

def main():
    apps = os.environ.get("APPS", "underdog,prizepicks,sleeper,fliff").split(","); c = conn(); ctx = Ctx(c); E = extra(c); tmm = team_map(c)
    for app in apps: run_app(c, ctx, E, app, tmm)
    P("DONE R3 FEAT")
if __name__ == "__main__": main()
