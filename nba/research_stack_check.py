#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - PRE-REGISTERED STACK CHECK (owner season weights, 2026-12-17).
Re-measures a FIXED list of stacks (no searching) on real UD legs by season block / month, with the owner's season weights, plus a matched random placebo (same count of legs per day drawn from the same prop+side population).
Stack spec = side|prop|rankA|N|rankB|M. Env: APPS (underdog), LT (regular), STACKS (semicolon list), W_POST1 W_PRE W_LAST W_OLD (weights), EQUIV=1 (treat UD 2024-25 lower_payout legs with mult>=1.75 as regular).
Prints SC| lines.
"""
import os, sys, time, datetime as dt
import numpy as np, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import research_rank_extra as RX
APP = (os.environ.get("APPS") or "underdog").split(",")[0]
LT = os.environ.get("LT") or "regular"
EQUIV = os.environ.get("EQUIV") == "1"
W = [float(os.environ.get(k) or d) for k, d in (("W_POST", 1.0), ("W_PRE", 0.25), ("W_LAST", 0.25), ("W_OLD", 0.1))]
PP_STACKS = "Under|assists|tr20|40|hit_rate_est|1;Under|assists|tr20|20|hit_rate_est|1;Under|assists|tr20|10|hit_rate_est|1;Under|assists|tr20_min|40|hit_rate_est|1;Under|assists|tr20|40|hit_rate_est|2;Under|assists|tr20|40|hit_prob|1"
PPREF = ";".join(f"Under|assists|tr20|{N}|{r}|{M}" for N in (40, 20) for r in ("ref_pf", "ref_pf_lo", "ref_fta", "ref_fta_lo") for M in (1, 2)) + ";Under|assists|tr20|40|hit_rate_est|1"
UDEQ = "Over|points|gapz10|20|roi|1;Over|points|gapz10|20|hit_rate_est|1;Over|points|gapz10|10|roi|1;Over|points|gapz10|40|roi|1;Over|points|gapz10|20|roi|2;Under|turnovers|rest|5|score_roi|1;Under|turnovers|rest|5|score_certified|1;Under|turnovers|rest|10|score_roi|1;Under|turnovers|rest|5|score_roi|2"
UDEQ2 = ";".join(f"Over|points|{a}|{N}|gapz10|{M}" for a in ("roi", "hit_rate_est", "score_roi") for N in (10, 20, 40) for M in (1, 2))
PPSIG = ";".join(f"Under|assists|{a}|{N}|hit_rate_est|{M}" for a in ("sg_rest_lo", "sg_nout_lo", "sg_mintr_lo", "sg_b2b") for N in (5, 10, 20, 40) for M in (1, 2))
PPCORE = ";".join(f"Under|{p}|hit_prob|9999|{r}|{M}" for p in ("assists", "rebounds", "points", "threes_made", "pra") for r in ("hit_rate_est", "score_roi") for M in (1, 2, 3))
PPSIG2 = ";".join(f"Under|assists|{a}|{N}|hit_rate_est|{M}" for a in ("sg_lead_out", "sg_out_ast", "sg_opp_ast", "sg_opp_pts", "sg_opp_pace", "sg_opp_pace_lo", "sg_opp_ast_lo") for N in (5, 10, 20, 40) for M in (1, 2))
UDALL = ";".join(f"Over|ALL|gapz10|{N}|{r}|{M}" for N in (5, 10, 20, 40, 80) for r in ("hit_rate_est", "score_roi", "sg_opp_ast", "sg_lead_out") for M in (1, 2, 3)) + ";" + ";".join(f"Over|{p}|gapz10|9999|hit_rate_est|{M}" for p in ("points", "pra", "rebounds", "assists", "pts_reb", "pts_ast", "reb_ast", "threes_made") for M in (1, 2))
UDALL2 = ";".join(f"Over|ALL|gapz10|{N}|{r}|{M}" for N in (3, 5, 10, 20, 40, 80, 160, 320, 9999) for r in ("score_roi", "roi", "score_certified") for M in (1, 2))
LAYGRID = ";".join(f"{sd}|{p}|{f}|{N}|{r}|{M}" for sd in ("Under", "Over") for p in ("points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast", "stocks", "steals", "blocks", "turnovers") for f in ("tr10", "tr40", "shr30", "streak", "trAll") for N in (10, 40, 160) for r in ("hit_rate_est", "score_roi") for M in (1, 2))
UDTOP = ";".join(f"{s}|{f}|{N}|{r}|{M}" for s in ("Under|points", "Under|rebounds") for f in ("tr10", "tr40", "streak", "shr30", "trAll") for N in (5, 10, 20, 40, 80, 160) for r in ("hit_rate_est", "score_roi") for M in (1, 2, 3))
PPSTRUCT = ";".join(f"Under|assists|{a}|{N}|hit_rate_est|{M}" for a in ("sg_rest_lo", "sg_b2b", "sg_mintr_lo", "sg_nout_lo", "tr40", "sg_opp_ast_lo") for N in (5, 10, 20, 40) for M in (2, 3, 4, 5))
PPSTRUCT2 = ";".join(f"Under|{p}|{a}|{N}|hit_rate_est|{M}" for p in ("points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast", "stocks", "steals", "blocks", "turnovers") for a in ("sg_rest_lo", "sg_b2b", "sg_mintr_lo", "tr40") for N in (10, 20, 40) for M in (2, 3, 4))
PPOPP = ";".join(f"Under|{p}|{a}|{N}|hit_rate_est|{M}" for p in ("points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast", "stocks", "steals", "blocks", "turnovers") for a in ("sg_opp_b2b", "sg_rest_gap") for N in (10, 40, 160) for M in (1, 2, 3))
UDREB = ";".join(f"Under|rebounds|{a}|{N}|hit_rate_est|{M}" for a in ("sg_opp_b2b", "sg_rest_gap") for N in (40, 160) for M in (2, 3))
REB3 = ";".join(f"Under|{p}|{a}|{N}|hit_rate_est|{M}" for p in ("rebounds", "pra", "pts_reb", "reb_ast", "assists", "points") for a in ("sg_game_miss_lo", "sg_opp_miss_lo", "sg_team_miss_lo", "sg_blow", "sg_opp_rbpct_lo", "sg_opp_rbpct") for N in (10, 40, 160) for M in (1, 2))
LAYINJ = ";".join(f"Under|{p}|{a}|{N}|{r}|{M}" for p in ("rebounds", "assists", "points", "pra") for a, r in (("sg_opp_b2b", "sg_lead_out"), ("sg_opp_b2b", "sg_out_ast"), ("sg_lead_out", "hit_rate_est"), ("sg_out_ast", "hit_rate_est"), ("sg_rest_gap", "sg_lead_out")) for N in (40, 160) for M in (2, 3))
NEWP = ";".join(f"{s}|{p}|hit_prob|9999|{r}|{M}" for s in ("Under", "Over") for p in ("points_q1", "rebounds_q1", "assists_q1", "fantasy_score", "double_double", "ftm", "fga", "fgm", "fta", "personal_fouls", "oreb", "dreb", "points_h1", "pra_h1", "two_pointers_made", "fg3a") for r in ("hit_rate_est", "score_roi", "roi") for M in (1, 2, 3))
NEWV = ";".join(f"Over|{p}|hit_prob|9999|{r}|{M}" for p in ("oreb", "fantasy_score") for r in ("hit_rate_est", "score_roi") for M in (2, 3))
NEWQ = ";".join(f"{s}|{p}|hit_prob|9999|{r}|{M}" for s in ("Over", "Under") for p in ("points_q1", "rebounds_q1", "assists_q1") for r in ("hit_rate_est", "roi", "score_roi") for M in (2, 3))
_S4 = [b + s for b in ("sg_min_trend", "sg_min_lvl", "sg_min_vol", "sg_pf_rate", "sg_p3in4", "sg_opp3in4", "sg_opp_3pa", "sg_opp_oreb", "sg_own_oreb") for s in ("", "_lo")]
SIGN = os.environ.get("SIGN") or "160"
SIG4S = ";".join(f"{s}|{p}|{a}|{SIGN}|hit_rate_est|{M}" for s in ("Under", "Over") for p in ("rebounds", "points", "assists") for a in _S4 for M in (2, 3))
_S5 = [b + s for b in ("sg_away", "sg_alt", "sg_alt_home", "sg_road_len", "sg_rest_d") for s in ("", "_lo")]
SIG5S = ";".join(f"{s}|{p}|{a}|{SIGN}|hit_rate_est|{M}" for s in ("Under", "Over") for p in ("rebounds", "points", "assists", "pra") for a in _S5 for M in (2, 3))
_S6 = [b + s for b in ("sg_start10", "sg_start_chg", "sg_crew_pf", "sg_crew_pts", "sg_crew_fta") for s in ("", "_lo")]
SIG6S = ";".join(f"{s}|{p}|{a}|{SIGN}|hit_rate_est|{M}" for s in ("Under", "Over") for p in ("rebounds", "points", "assists", "pra") for a in _S6 for M in (2, 3))
RESTG = ";".join(f"Under|{p}|sg_rest_d_lo|{N}|{r}|{M}" for p in ("points", "pra", "rebounds", "assists", "fantasy_score") for N in (15, 20, 30, 40, 50, 60, 80, 100) for r in ("hit_rate_est", "score_roi") for M in (2, 3))
OPPG = ";".join(f"Under|{p}|{a}|{N}|{r}|{M}" for p in ("rebounds", "points", "pra", "assists") for a in ("sg_opp_b2b", "sg_rest_gap") for N in (20, 40, 60, 100) for r in ("hit_rate_est", "score_roi") for M in (2, 3))
_S7 = [b + s for b in ("sg_vac_min", "sg_vac_reb", "sg_vac_fga", "sg_vac_ast", "sg_tz_east", "sg_tz_abs", "sg_tz_home") for s in ("", "_lo")]
SIG7S = ";".join(f"{s}|{p}|{a}|{SIGN}|hit_rate_est|{M}" for s in ("Under", "Over") for p in ("rebounds", "points", "assists", "pra") for a in _S7 for M in (2, 3))
BASEL = ";".join(f"Under|{p}|hit_prob|9999|hit_rate_est|{M}" for p in ("rebounds", "points", "pra", "assists") for M in (2, 3)) + ";" + ";".join(f"Under|rebounds|hit_prob|9999|{r}|{M}" for r in ("score_roi", "roi", "score_certified") for M in (2, 3))
TIGHT = ";".join(f"Under|rebounds|{a}|{N}|hit_rate_est|{M}" for a in ("sg_rest_d_lo", "sg_opp_b2b", "sg_rest_gap", "sg_tz_east_lo", "sg_vac_ast_lo", "sg_vac_min_lo") for N in (3, 4, 5, 6, 8, 10) for M in (2, 3))
ALLB = ";".join(f"{s}|{p}|hit_prob|9999|{r}|{M}" for s in ("Under", "Over") for p in ("points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast", "stocks", "steals", "blocks", "turnovers") for r in ("hit_rate_est", "roi", "score_roi") for M in (2, 3, 4))
WALKQ = ";".join(f"Under|rebounds|sg_rest_d_lo|{N}|hit_rate_est|{M}" for N in (20, 40, 100) for M in (2, 3))
MINQ = ";".join(f"Under|rebounds|sg_rest_d_lo|{N}|{r}|{M}" for N in (40, 60, 100) for r in ("sg_min_trend", "sg_min_lvl", "sg_min_trend_lo", "sg_min_lvl_lo", "sg_min_vol_lo") for M in (2, 3))
CONSG = ";".join(f"{s}|{p}|hit_prob|9999|{r}|{M}" for s in ("Under", "Over") for p in ("points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast", "stocks", "steals", "blocks", "turnovers") for r in ("cons_edge", "cons_gap", "cons_p") for M in (2, 3, 4))
STACKS = (os.environ.get("STACKS") or (CONSG if os.environ.get("STACKSET") == "consg" else None) or (ALLB if os.environ.get("STACKSET") == "allb" else None) or (TIGHT if os.environ.get("STACKSET") == "tight" else None) or (BASEL if os.environ.get("STACKSET") == "basel" else None) or (SIG7S if os.environ.get("STACKSET") == "sig7" else None) or (WALKQ if os.environ.get("STACKSET") == "walkq" else None) or (MINQ if os.environ.get("STACKSET") == "minq" else None) or (OPPG if os.environ.get("STACKSET") == "oppgrid" else None) or (RESTG if os.environ.get("STACKSET") == "restgrid" else None) or (SIG6S if os.environ.get("STACKSET") == "sig6" else None) or (SIG5S if os.environ.get("STACKSET") == "sig5" else None) or (SIG4S if os.environ.get("STACKSET") == "sig4" else None) or (NEWQ if os.environ.get("STACKSET") == "newq" else None) or (NEWV if os.environ.get("STACKSET") == "newv" else None) or (NEWP if os.environ.get("STACKSET") == "newp" else None) or (LAYINJ if os.environ.get("STACKSET") == "layinj" else None) or (REB3 if os.environ.get("STACKSET") == "reb3" else None) or (UDREB if os.environ.get("STACKSET") == "udreb" else None) or (PPOPP if os.environ.get("STACKSET") == "ppopp" else None) or (PPSTRUCT2 if os.environ.get("STACKSET") == "ppstruct2" else None) or (PPSTRUCT if os.environ.get("STACKSET") == "ppstruct" else None) or (UDTOP if os.environ.get("STACKSET") == "udtop" else None) or (LAYGRID if os.environ.get("STACKSET") == "laygrid" else None) or (UDALL2 if os.environ.get("STACKSET") == "udall2" else None) or (UDALL if os.environ.get("STACKSET") == "udall" else None) or (PPSIG2 if os.environ.get("STACKSET") == "ppsig2" else None) or (PPCORE if os.environ.get("STACKSET") == "ppcore" else None) or (PPSIG if os.environ.get("STACKSET") == "ppsig" else None) or (UDEQ2 if os.environ.get("STACKSET") == "udeq2" else None) or (UDEQ if os.environ.get("STACKSET") == "udeq" else None) or (PPREF if os.environ.get("STACKSET") == "ppref" else None) or (PP_STACKS if os.environ.get("STACKSET") == "pp" else None) or "Under|threes_made|cons_gap|10|shr10|2;Under|threes_made|cons_gap|10|trAll|2;Under|turnovers|tr40|5|hit_prob|2;Under|turnovers|tr40|5|score_certified|2").split(";")
RCM = {}
def D(s): return dt.date.fromisoformat(s)
def sidx(d): return 0 if d < D("2025-07-01") else (1 if d < D("2026-07-01") else 2)
def blk(d):
    s = sidx(d)
    if s == 2: return 0 if d >= D("2026-11-07") else 1
    return 2 if s == 1 else 3
def pos_in_day(v, idx, di):
    out = np.full(len(idx), 10**9); ok = np.where(~np.isnan(v[idx]))[0]
    if len(ok) == 0: return out
    o = ok[np.lexsort((-v[idx][ok], di[idx][ok]))]; dd = di[idx][o]
    first = np.r_[0, np.where(np.diff(dd) != 0)[0] + 1]
    out[o] = np.arange(len(o)) - np.repeat(first, np.diff(np.r_[first, len(o)])) + 1
    return out
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    rows = conn.execute("""SELECT game_date, line_type, side, prop, hit_prob, score_certified, hit_rate_est, hit_rate_d, roi, roi_floor, score_roi,
          breakeven, mult, sample_n, won, player_id, line
          FROM nba_research.legs_graded WHERE app=%s""", (APP,)).fetchall()
    f = lambda i: np.array([np.nan if r[i] is None else float(r[i]) for r in rows])
    dates = [r[0] for r in rows]; lt = np.array([r[1] for r in rows]); sd = np.array([r[2] for r in rows]); pr = np.array([r[3] for r in rows])
    hp, sc, hre, hrd, roi, rf, sroi, be, mult, sn = f(4), f(5), f(6), f(7), f(8), f(9), f(10), f(11), f(12), f(13)
    won = np.array([float(r[14]) for r in rows]); pnl = won * mult - 1.0
    if EQUIV and APP == "underdog":
        old = np.array([d < D("2025-07-01") for d in dates]); lt = np.where(old & (lt == "lower_payout") & (mult >= 1.75), "regular", lt)
    udates = sorted(set(dates)); dix = {d: i for i, d in enumerate(udates)}; di = np.array([dix[d] for d in dates])
    bl = np.array([blk(d) for d in dates]); mo = np.array([d.strftime("%Y-%m") for d in dates])
    pids = [str(r[15]) for r in rows]; lines = [r[16] for r in rows]
    RK = {"hit_prob": hp, "score_certified": sc, "hit_rate_est": hre, "hit_rate_d": hrd, "roi": roi, "roi_floor": rf, "score_roi": sroi, "edge_hp_be": hp - be, "sample_n": sn}
    RK.update(RX.trail_ranks(conn, dates, [r[15] for r in rows], list(pr), list(sd)))
    RK.update(RX.extra_ranks(conn, dates, pids, list(pr), list(sd), lines))
    RK.update(RX.cons_ranks(conn, dates, pids, list(pr), list(sd), lines, hp, be))
    import research_refcrew as RC
    _rc = RC.build(conn); _nan = float("nan")
    _cp = np.array([(_rc.get((d, str(r[15])), (_nan, _nan))[0]) for d, r in zip(dates, rows)]); _cf = np.array([(_rc.get((d, str(r[15])), (_nan, _nan))[1]) for d, r in zip(dates, rows)])
    RK["ref_pf"] = np.nan_to_num(_cp, nan=-9.0); RK["ref_fta"] = np.nan_to_num(_cf, nan=-9.0); RK["ref_pf_lo"] = np.nan_to_num(-_cp, nan=-9.0); RK["ref_fta_lo"] = np.nan_to_num(-_cf, nan=-9.0)
    if os.environ.get("SIG") == "1":
        import research_sigranks as SR
        RK.update(SR.build(conn, dates, pids))
    if os.environ.get("SIG") == "2":
        import research_sigranks2 as SR2
        RK.update(SR2.build(conn, dates, pids))
    if os.environ.get("SIG3") == "1":
        import research_sigranks3 as SR3
        RK.update(SR3.build(conn, dates, pids))
    if os.environ.get("SIG6") == "1":
        import research_sigranks6 as SR6
        RK.update(SR6.build(conn, dates, pids))
    if os.environ.get("SIG5") == "1":
        import research_sigranks5 as SR5
        RK.update(SR5.build(conn, dates, pids))
    if os.environ.get("SIG4") == "1":
        import research_sigranks4 as SR4
        RK.update(SR4.build(conn, dates, pids))
    if os.environ.get("SIG7") == "1":
        import research_sigranks7 as SR7
        RK.update(SR7.build(conn, dates, pids))
    rng = np.random.default_rng(11)
    TEAM = None
    if os.environ.get("DISTINCT") == "1":
        tmm = {}
        for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log order by 1,2"):
            tmm[(p_, g_)] = t_
        TEAM = [tmm.get((p_, d_)) for p_, d_ in zip(pids, dates)]
    def report(tag, sel):
        n = len(sel); 
        if n == 0: print(f"SC|{tag}|n=0"); return
        x = pnl[sel]; b = bl[sel]
        parts = []; num = den = 0.0
        for k, nm in enumerate(["cur_post", "cur_pre", "last", "older"]):
            m = b == k
            parts.append(f"{nm}={100*x[m].mean():+.1f}%/{int(m.sum())}" if m.sum() else f"{nm}=-")
            num += W[k] * x[m].sum(); den += W[k] * m.sum()
        mo_s = " ".join(f"{u[2:]}:{100*x[mo[sel]==u].mean():+.0f}/{int((mo[sel]==u).sum())}" for u in sorted(set(mo[sel])) if (mo[sel] == u).sum() >= 15 and u >= "2026-10")
        print(f"SC|{tag}|n={n}|unw={100*x.mean():+.1f}%|weighted={100*num/max(den,1e-9):+.1f}%|{' '.join(parts)}|cur_months {mo_s}", flush=True)
    for st in STACKS:
        S, P, a, N, b2, M = st.split("|"); N = int(N); M = int(M)
        if a not in RK or b2 not in RK: continue
        idx = np.where((lt == LT) & (sd == S) & ((pr == P) | (P == "ALL")))[0]
        pa = pos_in_day(RK[a], idx, di); s1 = idx[pa <= N]
        pb = pos_in_day(RK[b2], s1, di); sel = s1[pb <= M]
        if TEAM is not None and M >= 2:
            o_ = np.lexsort((-np.nan_to_num(RK[b2][s1], nan=-1e9), di[s1])); got = {}; keep = []
            for j in s1[o_]:
                dd_ = di[j]; tt_ = TEAM[j]
                if tt_ is None: continue
                g_ = got.setdefault(dd_, set())
                if len(g_) >= M or tt_ in g_: continue
                g_.add(tt_); keep.append(j)
            sel = np.array(sorted(keep), dtype=int)
        report(f"{S}|{P}|{a}|top{N}->{b2}|top{M}|{LT}", sel)
        if os.environ.get("STRUCT") == "1" and M >= 2:
            PWR = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0}
            if APP == "underdog": PWR = {2: 3.5, 3: 6.5, 4: 12.0, 5: 20.0}
            FLX = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}}
            UFX = {3: (3.25, 1.09), 4: (7.2, 1.5), 5: (10.0, 2.5, 0.5), 6: (25.0, 2.6, 0.25)}  # from nba_market.ud_payout_quotes: all-hit = base x prod(mods); 1-loss ~ b1 x prod(surviving mods)
            MM = mult / 1.7857
            DER = os.environ.get("DERIVE") or ""
            SLB = {2: 1.0, 3: 1.0797, 4: 1.102, 5: 1.1742, 6: 1.2755}
            CP = float(os.environ.get("CPRICE") or 1.788)  # real Sleeper/Fliff regular Under leg mult (avg 1.788/1.787 since 2026-10-20)
            def pwr(lg, M, h):
                if h != M: return 0.0
                if DER in ("sleeper_real", "fliff_real"): return float(np.prod(mult[lg])) * (SLB.get(M, 1.0) if DER == "sleeper_real" else 1.0)
                if DER in ("sleeper", "fliff"): return (CP ** M) * (SLB.get(M, 1.0) if DER == "sleeper" else 1.0)
                if DER == "betr": return {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0}.get(M, 0.0)
                return PWR[M] * float(np.prod(MM[lg])) if APP == "underdog" else PWR[M]
            def flx(lg, M, h):
                if APP == "underdog" and M in UFX:
                    t = UFX[M]; k = M - h
                    if k >= len(t): return 0.0
                    return t[k] * float(np.prod(MM[lg][won[lg] == 1] if k > 0 else MM[lg]))
                return FLX.get(M, {}).get(h, 0.0)
            SDL = []
            acc = {k: [0.0, 0.0, 0.0, 0.0] for k in range(4)}  # blk -> [days, power pnl, flex pnl, hits-all]
            for dday in np.unique(di[sel]):
                lg = sel[di[sel] == dday]
                if len(lg) != M: continue
                h = int(won[lg].sum()); k = int(bl[lg[0]])
                SDL.append((dday, pwr(lg, M, h) - 1.0, int(bl[lg[0]])))
                acc[k][0] += 1; acc[k][1] += pwr(lg, M, h) - 1.0; acc[k][2] += flx(lg, M, h) - 1.0; acc[k][3] += (h == M)
            RCM[st] = {x[0]: (x[1], W[x[2]]) for x in SDL}
            parts = []; nw = dw = fw = 0.0
            for k, nm in enumerate(["cur_post", "cur_pre", "last", "older"]):
                d_, p_, f_, h_ = acc[k]
                parts.append(f"{nm}=P{100*p_/d_:+.1f}%/F{100*f_/d_:+.1f}%/all{100*h_/d_:.0f}%/{int(d_)}d" if d_ else f"{nm}=-")
                nw += W[k] * p_; fw += W[k] * f_; dw += W[k] * d_
            print(f"ST|{S}|{P}|{a}|top{N}->{b2}|M{M}|Pw={100*nw/max(dw,1e-9):+.1f}%|Fw={100*fw/max(dw,1e-9):+.1f}%|{' '.join(parts)}", flush=True)
            if SDL:
                pn_ = np.array([x[1] for x in SDL]); cs = np.cumsum(pn_); dd_ = float((np.maximum.accumulate(cs) - cs).max())
                run = best = 0
                for v in pn_:
                    run = run + 1 if v < 0 else 0; best = max(best, run)
                top5 = np.sort(pn_)[::-1][5:]; nb_ = np.array([x[1] for x in SDL if x[2] == 0]); print(f"DB5|{S}|{P}|{a}|top{N}->{b2}|M{M}|roi_without_best5days={100*top5.mean():+.1f}%|days={len(top5)}|first_half={100*pn_[:len(pn_)//2].mean():+.1f}%|second_half={100*pn_[len(pn_)//2:].mean():+.1f}%|thirds=" + "/".join(f"{100*c.mean():+.1f}" for c in np.array_split(pn_, 3)), flush=True)
                hits = np.where(pn_ > 0)[0]; gap = int(np.diff(np.r_[-1, hits, len(pn_)]).max() - 1) if len(pn_) else 0
                seasons = {}
                for x in SDL: seasons.setdefault(x[2], []).append(x[1])
                _mm = {}
                for x in SDL: _mm.setdefault(udates[x[0]].strftime("%y-%m"), []).append(x[1])
                print(f"MO|{S}|{P}|{a}|top{N}->{b2}|M{M}|" + " ".join(f"{k}:{100*np.mean(v):+.0f}%/{len(v)}d" for k, v in sorted(_mm.items())), flush=True)
                print(f"SD|{S}|{P}|{a}|top{N}->{b2}|M{M}|days={len(pn_)}|roi={100*pn_.mean():+.1f}%|units={pn_.sum():+.1f}|maxDD={dd_:.1f}u|losing_day_share={100*(pn_<0).mean():.0f}%|longest_losing_run={best}d|longest_no_hit_gap={gap}d|" + " ".join(f"blk{k}:{np.mean(v):+.2f}u/d" for k, v in sorted(seasons.items())), flush=True)
            if TEAM is not None:
                days_ = [dd for dd in np.unique(di[sel]) if (di[sel] == dd).sum() == M]
                pws = []; fws = []
                for rep_ in range(int(os.environ.get("PLN") or 20)):
                    pn = fn = dn = 0.0
                    for dd in days_:
                        c = idx[di[idx] == dd]; c = c[rng.permutation(len(c))]; g_ = set(); ch = []
                        for j in c:
                            t_ = TEAM[j]
                            if t_ is None or t_ in g_: continue
                            g_.add(t_); ch.append(j)
                            if len(ch) == M: break
                        if len(ch) < M: continue
                        h = int(won[ch].sum()); w_ = W[int(bl[ch[0]])]
                        ch = np.array(ch); pn += w_ * (pwr(ch, M, h) - 1.0); fn += w_ * (flx(ch, M, h) - 1.0); dn += w_
                    if dn: pws.append(100 * pn / dn); fws.append(100 * fn / dn)
                if pws: print(f"STP|{S}|{P}|{a}|top{N}->{b2}|M{M}|placebo Pw mean={np.mean(pws):+.1f}% sd={np.std(pws):.1f} max={max(pws):+.1f}|Fw mean={np.mean(fws):+.1f}% max={max(fws):+.1f}", flush=True)
        # base population and matched random placebo (same legs per day count)
        report(f"BASE {S}|{P}|{LT}", idx)
        per = np.bincount(di[sel], minlength=len(udates)); rs = []
        for r in range(20):
            pick = []
            for dday in np.where(per > 0)[0]:
                c = idx[di[idx] == dday]
                if len(c): pick.extend(rng.choice(c, size=min(per[dday], len(c)), replace=False))
            rs.append(np.array(pick))
        pl = np.concatenate(rs); report(f"PLACEBO x20 matched {S}|{P}|{LT}", pl)
    if os.environ.get("RC") == "1" and RCM:
        # White Reality Check + Hansen-style SPA (studentized, consistent recentring) over ALL stacks tried, season-weighted daily pnl, no-bet day = 0
        keys = list(RCM); alld = sorted(set(d for k in keys for d in RCM[k])); T = len(alld); ix = {d: i for i, d in enumerate(alld)}
        F = np.zeros((T, len(keys))); wt = np.ones(T)
        for j, k in enumerate(keys):
            for d, (p_, w_) in RCM[k].items(): F[ix[d], j] = p_ * w_; wt[ix[d]] = w_
        sw = wt.sum(); mu = F.sum(0) / sw
        sdv = np.array([np.sqrt(max(((F[:, j] / wt - mu[j]) ** 2 * wt).sum() / sw, 1e-12)) for j in range(len(keys))])
        tstat = mu / (sdv / np.sqrt(T)); thr = -np.sqrt(2 * np.log(np.log(T)))
        best = int(np.argmax(mu)); bests = int(np.argmax(tstat)); B = int(os.environ.get("RCB") or 2000); q = 1 / float(os.environ.get("RCL") or 5)
        rv = np.zeros(B); sv = np.zeros(B); g = np.random.default_rng(5)
        cen = np.where(tstat > thr, mu, np.minimum(mu, 0)) * 0
        for b in range(B):
            ids = np.empty(T, dtype=int); ids[0] = g.integers(T)
            for t in range(1, T): ids[t] = g.integers(T) if g.random() < q else (ids[t - 1] + 1) % T
            mb = F[ids].sum(0) / wt[ids].sum() - mu
            rv[b] = np.sqrt(T) * mb.max()
            sb = np.array([np.sqrt(max(((F[ids, j] / wt[ids] - (mb[j] + mu[j])) ** 2 * wt[ids]).sum() / wt[ids].sum(), 1e-12)) for j in range(len(keys))]) if b < 400 else None
            if sb is not None: sv[b] = (np.sqrt(T) * mb / sb).max()
        V = np.sqrt(T) * mu[best]; p_rc = float((rv >= V).mean()); Vs = tstat[bests]; p_spa = float((sv[:400] >= Vs).mean())
        print(f"RC|stacks={len(keys)}|days={T}|best_by_mean={keys[best]}|mean={100*mu[best]:+.1f}%|p_RC={p_rc:.4f}|best_by_t={keys[bests]}|t={Vs:.2f}|p_SPA_like={p_spa:.4f}", flush=True)
        for j in np.argsort(-mu)[:10]: print(f"RCTOP|{keys[j]}|mean={100*mu[j]:+.1f}%|t={tstat[j]:.2f}", flush=True)
if __name__ == "__main__": main()
