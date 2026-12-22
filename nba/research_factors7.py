#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) FRONT=FACTORS round 7: pre-registered one-family-at-a-time signal rules (owner phase 3), layering ORDER test (phase 2), tiredness/condition.
Pre-registration: nba/research/AGENT_FACTORS_LOG_ENTRY7.md (rule list, actions, verdict rule fixed BEFORE any round-7 result was seen).
Reuses the round 2-6 engine (honest monthly WF qualification, key ev=hre*mm, UD placeable-only, playoff days skipped). Baselines must reproduce round 6.
MODE=rules : each rule = one flag + ONE pre-registered primary action (demote-to-bottom | boost +0.02*hre*mm, both FQ = qualified buckets fixed). Leg-level + slip-level, placebo flags (same prevalence), paired day-bootstrap CIs.
MODE=adj   : same rules as hre adjusters (hre +-0.02, REQUALIFIED walk-forward) on UD4x3/UD2x3 (PP5x6T55), 8 placebos.
MODE=layer : orders of layers {RC rank cut 30%, F factor demote (LAYER_F rule ids), CAL walk-forward calibration of hre} incl. all orderings and pairs, with placebos.
Env: APP MODE FAMS RULES NPLAC(15) NPL_ADJ(8) CFGS RUNTAG SMOKE LAYER_F B(1000) PLACEABLE(1)
Writes only nba_research.x_factors_out, x_factors_rules_r7, x_factors_flags_r7 (shadow flags; nothing alters live slips)."""
import os
os.environ.setdefault("TOPN", "15"); os.environ.setdefault("B", "1000")
import bisect, collections, math, random, statistics as st, json
import numpy as np
import research_factors2 as f2
import research_factors3 as f3
import research_factors4 as f4
import research_factors5 as f5
import research_factors6 as f6
from research_factors2 import D, blk, STAT
P = f2.print; APP = f2.APP
MODE = os.environ.get("MODE", "rules"); NPL = int(os.environ.get("NPLAC", "15")); NPL_ADJ = int(os.environ.get("NPL_ADJ", "8"))
SMOKE = os.environ.get("SMOKE", "0") == "1"; BB = int(os.environ.get("B", "1000")); TEST_FROM = f3.TEST_FROM
KIX = f5.KIX
CFG_NAMES = f6.CFG_NAMES
if SMOKE: CFG_NAMES = CFG_NAMES[:1]; NPL = 2; NPL_ADJ = 2
mean = lambda v: sum(v) / len(v)
PTS = f3.PTS
def fam(p): return f4.FAM(p)

# ------------------------------------------------------------------ data
def prep7():
    conn, tmm, rows, G, TG, refgames = f2.load()
    if f6.PLACE and APP == "underdog": rows = f6.placeable_rows(conn, rows)
    legs = f2.build(tmm, rows, G, TG, refgames); f3.add_feats(legs, G, TG, conn)
    TOT, SPR = f4.load_lines2(conn, "morning"); WIN, _ = f4.load_lines2(conn, "window")
    TL, TLD = f3.tl_build(TG); f4.attach(legs, G, TOT, SPR, WIN, TL, TLD)
    f5.fill_playoff(legs, G); f5.attach_lines(conn, legs); f5.add_new(legs, G, TG, conn, TOT, SPR, TL, TLD)
    try: f4.ref_features(legs, conn, G, TG, TOT)
    except Exception as e: P(f"WARN7|ref_features failed {e}", flush=True)
    for l in legs: l["ev"] = l["hre"] * l["mm"]
    f5.set_po(legs, False)
    return conn, G, TG, TL, TLD, TOT, WIN, legs

def load_move(conn):
    """ex-post prop-line movement window->close (consensus). close exists only until 2026-06-13 (25/26)."""
    nm = {}
    for npid, fn in conn.execute("select nba_player_id, full_name from nba_ref.players where full_name is not null"): nm[f5.norm_name(fn)] = str(npid)
    mv = {}
    q = """select w.game_date, w.player, w.market_key, w.line, w.p_over_median, c.line, c.p_over_median from nba_market.market_consensus w
           join nba_market.market_consensus c on c.game_date=w.game_date and c.player=w.player and c.market_key=w.market_key and c.snapshot_label='close'
           where w.snapshot_label='window' and w.game_date>=date '2025-10-01' and right(w.market_key,9) <> 'alternate'"""
    for d, pl, mk, wl, wp, cl, cp in conn.execute(q):
        pid = nm.get(f5.norm_name(pl or "")); prop = f6.MARKET2PROP.get(mk)
        if pid and prop and wl is not None and cl is not None:
            mv[(d, pid, prop)] = (float(wl), float(cl), None if wp is None else float(wp), None if cp is None else float(cp))
    P(f"INFO7|prop line movement rows window+close={len(mv)}", flush=True)
    return mv

def add7(legs, G, TG, TL, TLD, TOT, WIN, conn):
    GD = {p: [x[0] for x in L] for p, L in G.items()}; inj = f5.load_injuries(conn); mv = load_move(conn)
    teams = list(TL.keys()); rc = {}
    def rank_tbl(d, keys):
        k = (d, keys)
        if k in rc: return rc[k]
        vals = {}
        for ab in teams:
            tl = TL[ab]; ti = bisect.bisect_left(TLD[ab], d); w = tl[max(0, ti - 15):ti]
            if len(w) >= 8: vals[ab] = sum(sum(x[3][kk] for kk in keys) for x in w) / len(w)
        if len(vals) < 24: rc[k] = None; return None
        order = sorted(vals, key=lambda a: vals[a]); rc[k] = ({ab: i + 1 for i, ab in enumerate(order)}, len(order)); return rc[k]
    liftc = {}
    def lift(pid, q, d, i):
        k = (pid, q, d)
        if k in liftc: return liftc[k]
        L = G[pid]; sI = np.zeros(8); wI = 0.0; sO = np.zeros(8); wO = 0.0
        for j in range(max(0, i - 60), i):
            y = L[j]
            if y[1]["min"] < 10: continue
            tt = TG.get(y[6], {}).get(y[3])
            if tt is None: continue
            w = 0.5 ** ((i - 1 - j) / 20.0); v = np.array([y[1][kk] for kk in f5.STATK]); qm = tt["pid"].get(q)
            if qm is not None and qm >= 5: sI += w * v; wI += w
            else: sO += w * v; wO += w
        r = None
        if wO >= 2.0 and wI >= 4.0: r = (sO / wO - sI / wI) * wO / (wO + 4.0)
        liftc[k] = r; return r
    outc = {}
    def fresh_out_list(tcan, ab, d, pid):
        k = (tcan, d)
        if k not in outc:
            io = inj.get((d, tcan)); res = None
            if io and io[0]:
                tl = TL.get(ab); tld = TLD.get(ab); ti = bisect.bisect_left(tld, d) if tl else 0
                lim = tl[ti - 5][0] if (tl and ti >= 5) else None; items = []
                for p in io[1]:
                    L2 = G.get(p)
                    if not L2 or lim is None: continue
                    j = bisect.bisect_left(GD[p], d)
                    if j < 5 or L2[j - 1][0] < lim: continue
                    am = mean([x[1]["min"] for x in L2[max(0, j - 10):j]])
                    if am >= 18: items.append(p)
                res = items
            outc[k] = res
        r = outc[k]
        return None if r is None else [p for p in r if p != pid]
    n_ok = 0
    for l in legs:
        x = {}; l["x7"] = x; pid = l["pid"]; d = l["d"]; L = G.get(pid)
        if not L or l["team"] is None: continue
        i = bisect.bisect_left(GD[pid], d)
        if i >= len(L) or L[i][0] != d or i < 10: continue
        cur = L[i]; team, opp, home = cur[3], cur[4], cur[5]; tcan = f3.ABB.get(team, team)
        mins = [y[1]["min"] for y in L[i - 10:i]]; x["m10"] = mean(mins); x["m3"] = mean(mins[-3:]); x["s3"] = sum(mins[-3:])
        x["gap"] = (d - L[i - 1][0]).days; x["g7"] = sum(1 for y in L[max(0, i - 7):i] if (d - y[0]).days <= 7)
        tld = TLD.get(team, [])
        def btw(j): return bisect.bisect_left(tld, L[j][0]) - bisect.bisect_right(tld, L[j - 1][0])
        x["ret0"] = (bisect.bisect_left(tld, d) - bisect.bisect_right(tld, L[i - 1][0])) >= 3
        x["ret1"] = btw(i - 1) >= 3; x["ret2"] = i >= 3 and btw(i - 2) >= 3
        keys = STAT.get(l["prop"])
        if keys:
            vals = [sum(y[1][kk] for kk in keys) for y in L[i - 20:i]] if i >= 20 else [sum(y[1][kk] for kk in keys) for y in L[:i]]
            sd = max(st.pstdev(vals), .5) if len(vals) >= 5 else None
            ro = rank_tbl(d, tuple(keys)) if opp in TL else None
            if ro and opp in ro[0]: x["oppr"] = ro[0][opp]; x["oppn"] = ro[1]
            qs = fresh_out_list(tcan, team, d, pid)
            if qs is not None and sd:
                tot = 0.0; nq = 0
                for q in qs:
                    r = lift(pid, q, d, i)
                    if r is not None: tot += sum(r[KIX[kk]] for kk in keys); nq += 1
                x["nq_out"] = len(qs); x["nq_used"] = nq
                if nq: x["lift_z"] = max(-2.0, min(2.0, tot / sd))
        if l.get("tot") is not None:
            x["tmove"] = (l["tot_w"] - l["tot"]) if (l["gk"] in WIN) else None
        m = mv.get((d, pid, l["prop"]))
        if m:
            wl, cl, wp, cp = m; s = 1.0 if l["side"] == "Over" else -1.0; ln = max(l["line"] or wl, 1.0)
            dline = s * (cl - wl)
            if abs(cl - wl) > 1e-9: x["mv"] = "for" if dline >= .04 * ln else ("against" if dline <= -.04 * ln else "flat")
            elif wp is not None and cp is not None: x["mv"] = "for" if s * (cp - wp) >= .05 else ("against" if s * (cp - wp) <= -.05 else "flat")
        n_ok += 1
    P(f"INFO7|add7 legs={len(legs)} with game-log index={n_ok} lift_z={sum(1 for l in legs if 'lift_z' in l['x7'])} oppr={sum(1 for l in legs if 'oppr' in l['x7'])} mv={sum(1 for l in legs if 'mv' in l['x7'])} tmove_ok={sum(1 for l in legs if l['x7'].get('tmove') is not None)}", flush=True)

# ------------------------------------------------------------------ pre-registered rules: (id, family, text, primary action, flag, elig)
O = lambda l: l["side"] == "Over"; U = lambda l: l["side"] == "Under"
X = lambda l, k: l["x7"].get(k) if "x7" in l else None
FE = lambda l, k: l["fe"].get(k)
def has(*ks): return lambda l: all(k in l.get("x7", {}) and l["x7"][k] is not None for k in ks)
def hasfe(*ks): return lambda l: all(FE(l, k) is not None for k in ks)
heavy = lambda l: (X(l, "m10") or 0) >= 30
def ptsf(l): return l["prop"] in PTS
def spabs(l): return abs(l["sp"]) if l.get("sp") is not None else None
def mt(l): return X(l, "m3") is not None and X(l, "m10") is not None and X(l, "m10") >= 20
def rtn(l): return bool(X(l, "ret0") or X(l, "ret1") or X(l, "ret2"))
RULES = [
 # id, family, hypothesis, action, flag, elig
 ("REF1", "referee", "Under points-family with high-FTA crew (trend-removed prior crew FTA tercile) is overpriced: demote", "demote", lambda l: U(l) and ptsf(l) and FE(l, "r_fta") == "high", hasfe("r_fta")),
 ("REF2", "referee", "Over assists with low-foul crew (prior-round lead) underperforms: demote", "demote", lambda l: O(l) and l["prop"] == "assists" and FE(l, "r_pf") == "low", hasfe("r_pf")),
 ("REF3", "referee", "Over points-family with low-FTA crew underperforms: demote", "demote", lambda l: O(l) and ptsf(l) and FE(l, "r_fta") == "low", hasfe("r_fta")),
 ("TR1", "team_rest", "Over when own team on b2b and opponent rested: demote", "demote", lambda l: O(l) and FE(l, "rest_x") == "r0" and FE(l, "orest_x") != "r0", hasfe("rest_x", "orest_x")),
 ("TR2", "team_rest", "Over when opponent on b2b and own team rested: boost", "boost", lambda l: O(l) and FE(l, "orest_x") == "r0" and FE(l, "rest_x") != "r0", hasfe("rest_x", "orest_x")),
 ("TR3", "team_rest", "Under when own team on b2b: boost", "boost", lambda l: U(l) and FE(l, "rest_x") == "r0", hasfe("rest_x")),
 ("MT1", "minutes_trend", "Over when last-3 minutes <= 85% of L10 (role shrinking): demote", "demote", lambda l: O(l) and mt(l) and X(l, "m3") <= .85 * X(l, "m10"), has("m3", "m10")),
 ("MT2", "minutes_trend", "Under when last-3 minutes <= 85% of L10: boost", "boost", lambda l: U(l) and mt(l) and X(l, "m3") <= .85 * X(l, "m10"), has("m3", "m10")),
 ("MT3", "minutes_trend", "Over when last-3 minutes >= 115% of L10 (role growing): boost", "boost", lambda l: O(l) and mt(l) and X(l, "m3") >= 1.15 * X(l, "m10"), has("m3", "m10")),
 ("RC1", "role_change", "Over after promotion to starter (started last game, <=40% before): boost", "boost", lambda l: O(l) and FE(l, "chg") == "promo", hasfe("chg")),
 ("RC2", "role_change", "Over after demotion to bench (benched last game, >=70% before): demote", "demote", lambda l: O(l) and FE(l, "chg") == "demo", hasfe("chg")),
 ("US1", "usage_redist", "Under when decayed on/off lift from fresh-out teammates (>=18 min) >= +0.30 sd: demote", "demote", lambda l: U(l) and X(l, "lift_z") is not None and X(l, "lift_z") >= .30, has("lift_z")),
 ("US2", "usage_redist", "Over when decayed on/off lift >= +0.30 sd: boost", "boost", lambda l: O(l) and X(l, "lift_z") is not None and X(l, "lift_z") >= .30, has("lift_z")),
 ("US3", "usage_redist", "Over when decayed on/off lift <= -0.30 sd: demote", "demote", lambda l: O(l) and X(l, "lift_z") is not None and X(l, "lift_z") <= -.30, has("lift_z")),
 ("PT1", "pace_total", "Under when total>=230 and both teams fast: demote", "demote", lambda l: U(l) and l.get("tot") is not None and l["tot"] >= 230 and FE(l, "pace") == "fast" and FE(l, "opp_pace") == "fast", hasfe("pace", "opp_pace")),
 ("PT2", "pace_total", "Over when total<=224 and game pace slow: demote", "demote", lambda l: O(l) and l.get("tot") is not None and l["tot"] <= 224 and FE(l, "pace") == "slow", hasfe("pace")),
 ("PT3", "pace_total", "Over when total>=232 and game pace fast: boost", "boost", lambda l: O(l) and l.get("tot") is not None and l["tot"] >= 232 and FE(l, "pace") == "fast", hasfe("pace")),
 ("LM1", "line_move", "PLACEABLE: Over when game total dropped >=1.5 morning->window: demote (25/26 only, no 26/27 window snapshot)", "demote", lambda l: O(l) and X(l, "tmove") is not None and X(l, "tmove") <= -1.5, has("tmove")),
 ("LM2", "line_move", "EX-POST (close unknown at P3): consensus prop line moved window->close against the side: demote (25/26 only)", "demote", lambda l: X(l, "mv") == "against", has("mv")),
 ("LM3", "line_move", "EX-POST: consensus prop line moved for the side: boost (25/26 only)", "boost", lambda l: X(l, "mv") == "for", has("mv")),
 ("HA1", "home_away", "Venue split (L60 same-venue vs other-venue stat mean) unfavourable by >=0.25 sd for the leg side: demote", "demote", lambda l: FE(l, "vsplit") == "vunf", hasfe("vsplit")),
 ("HA2", "home_away", "Venue split favourable by >=0.25 sd for the leg side: boost", "boost", lambda l: FE(l, "vsplit") == "vfav", hasfe("vsplit")),
 ("OD1", "opp_def_rank", "Over vs toughest-5 defence for the prop family (L15 allowed rank): demote", "demote", lambda l: O(l) and X(l, "oppr") is not None and X(l, "oppr") <= 5, has("oppr")),
 ("OD2", "opp_def_rank", "Under vs softest-5 defence for the prop family: demote", "demote", lambda l: U(l) and X(l, "oppr") is not None and X(l, "oppr") >= X(l, "oppn") - 4, has("oppr")),
 ("OD3", "opp_def_rank", "Over vs softest-5 defence: boost", "boost", lambda l: O(l) and X(l, "oppr") is not None and X(l, "oppr") >= X(l, "oppn") - 4, has("oppr")),
 ("BL1", "blowout", "Over, heavy-minutes player (L10>=30) in game with |spread|>=9: demote", "demote", lambda l: O(l) and heavy(l) and spabs(l) is not None and spabs(l) >= 9, lambda l: has("m10")(l) and l.get("sp") is not None),
 ("BL2", "blowout", "Under, heavy-minutes player with |spread|>=9: boost", "boost", lambda l: U(l) and heavy(l) and spabs(l) is not None and spabs(l) >= 9, lambda l: has("m10")(l) and l.get("sp") is not None),
 ("TI1", "tired", "Over on b2b with >=105 minutes in last 3 games: demote", "demote", lambda l: O(l) and X(l, "gap") is not None and X(l, "gap") <= 1 and X(l, "s3") >= 105, has("gap", "s3")),
 ("TI2", "tired", "Over with >=4 own games in last 7 days: demote", "demote", lambda l: O(l) and X(l, "g7") is not None and X(l, "g7") >= 4, has("g7")),
 ("TI3", "tired", "Under on b2b with >=4 games in last 7 days: boost", "boost", lambda l: U(l) and X(l, "gap") is not None and X(l, "gap") <= 1 and X(l, "g7") >= 4, has("gap", "g7")),
 ("TI4", "tired", "Under in injury-return games (first 3 games back after >=3 missed team games): demote (replicates round-3 restr finding)", "demote", lambda l: U(l) and rtn(l), has("ret0")),
 ("TI5", "tired", "Over with last-3 minutes >= 36 avg (heavy recent load): demote", "demote", lambda l: O(l) and X(l, "m3") is not None and X(l, "m3") >= 36, has("m3")),
]
RULE_IDS = [r[0] for r in RULES]

# ------------------------------------------------------------------ evaluation helpers
def pool_legs(C):
    pool = []; seen = set()
    for (d, b), L in C.b2.items():
        qb = C.qbm.get(d.replace(day=1))
        if not qb or b not in qb: continue
        for l in L[:qb[b]]:
            if l["team"] is None or id(l) in seen: continue
            seen.add(id(l)); pool.append(l)
    return pool

def boot_diff(F, Cc, key, rng, B_=400):
    days = sorted({l["d"] for l in F} | {l["d"] for l in Cc}); di = {d: i for i, d in enumerate(days)}; nd = len(days)
    sF = np.zeros(nd); nF = np.zeros(nd); sC = np.zeros(nd); nC = np.zeros(nd)
    for l in F: i = di[l["d"]]; sF[i] += key(l); nF[i] += 1
    for l in Cc: i = di[l["d"]]; sC[i] += key(l); nC[i] += 1
    pt = sF.sum() / max(nF.sum(), 1) - sC.sum() / max(nC.sum(), 1); out = []
    for _ in range(B_):
        ix = rng.integers(0, nd, nd); a = nF[ix].sum(); b = nC[ix].sum()
        if a == 0 or b == 0: continue
        out.append(sF[ix].sum() / a - sC[ix].sum() / b)
    lo, hi = np.percentile(out, [5, 95]) if out else (float("nan"), float("nan")); return pt, lo, hi

def leg_eval(C, pool, fl, elig, rng):
    res = {}
    for sname, sm in (("25/26", 1), ("26/27", 2), ("all", 0)):
        F = [l for l in pool if elig(l) and fl[id(l)] and (sm == 0 or l["blk"] == sm)]; Cc = [l for l in pool if elig(l) and not fl[id(l)] and (sm == 0 or l["blk"] == sm)]
        if len(F) < 10 or len(Cc) < 10: res[sname] = (len(F), None, None, None, None); continue
        dh = boot_diff(F, Cc, lambda l: l["won"] - l["hre"], rng); dv = boot_diff(F, Cc, lambda l: l["won"] * l["mm"] - l["ev"], rng)
        res[sname] = (len(F), mean([l["won"] for l in F]), mean([l["won"] for l in Cc]), dh, dv)
    return res

def sign_ok(action, dh):  # demote: flagged should under-perform (dh<0); boost: over-perform (dh>0)
    return dh is not None and ((dh < 0) if action == "demote" else (dh > 0))

def make_adj(action, f):
    if action == "demote": return lambda l: 10.0 if f[id(l)] else 0.0
    return lambda l: -0.02 * l["mm"] if f[id(l)] else 0.0

def run_rule_cfg(C, rid, action, flag, elig, fl, rng, npl):
    dda, cnta = C.run(adj=make_adj(action, fl)); dl = C.delta(dda, cnta); lo, hi = f3.delta_ci(C.ddb, C.cntb, dda, cnta, rng)
    runs = []
    for s in range(npl):
        pf = f4.plc_flags(C.legs, flag, elig, 7000 + s)[0]; runs.append(C.run(adj=make_adj(action, pf)))
    pd = np.array([C.delta(*r) for r in runs]); beat = 100 * (pd[:, 2] < dl[2]).mean(); vp = f6.vs_plc(C, dda, runs, rng)
    return dict(dda=dda, cnta=cnta, dl=dl, ci=(lo, hi), pd=pd, beat=beat, vp=vp, sa=f5.stats(dda, cnta))

MINFLAG = 100
def cell_pass(c, lg):
    dl = c["dl"]; return dl[0] > 0 and dl[1] > 0 and c["ci"][0] > 0 and c["beat"] >= 90 and c["vp"][1] > 0 and lg["ok"]
def rule_verdict(cells, prim, nreq):
    """cells: list of (cfgname, cell, legeval). PASS: primary-structure cell passes AND >=nreq structures delta>0 in both seasons AND leg-level sign right in both seasons AND pool flagged>=MINFLAG.
       SHADOW: >=nreq structures delta>0 both seasons AND mean beat>=80 AND leg-level sign right both seasons AND flagged>=MINFLAG. else KILL."""
    npos = sum(1 for n, c, lg in cells if c["dl"][0] > 0 and c["dl"][1] > 0); mb = np.mean([c["beat"] for n, c, lg in cells]); nflag = max(lg["n"] for n, c, lg in cells)
    pl_ = [lg for n, c, lg in cells if n == prim] or [cells[0][2]]; lgok = pl_[0]["ok"]
    pc = [c for n, c, lg in cells if n == prim]
    if nflag < MINFLAG: return "KILL (rare: <%d pool legs)" % MINFLAG
    if pc and npos >= nreq and lgok and cell_pass(pc[0], dict(ok=lgok)): return "PASS"
    if npos >= nreq and mb >= 80 and lgok: return "SHADOW"
    return "KILL"

def fmt_cell(c, sb):
    sa = c["sa"]; dl = c["dl"]; lo, hi = c["ci"]
    return (f"ROI {sa['roi']:+.1f} (base {sb['roi']:+.1f}) 25/26 {sa['r1']:+.1f} 26/27 {sa['r2']:+.1f} lose {sa['lose']:.0f}% run {sa['run']} DD {sa['dd']:.1f}u|delta {dl[2]:+.1f} [{lo:+.1f},{hi:+.1f}] (25/26 {dl[0]:+.1f}, 26/27 {dl[1]:+.1f})"
            f"|plc mean {c['pd'][:,2].mean():+.1f} p90 {np.percentile(c['pd'][:,2],90):+.1f} beat {c['beat']:.0f}%|real-minus-plc {c['vp'][0]:+.1f} [{c['vp'][1]:+.1f},{c['vp'][2]:+.1f}]|slips {sb['n']}->{sa['n']}")

def fmt_leg(le):
    out = []
    for s in ("25/26", "26/27", "all"):
        n, hf, hc, dh, dv = le[s]
        out.append(f"{s}: nflag {n}" + ("" if dh is None else f" hit {100*hf:.1f}% vs ctrl {100*hc:.1f}% dRes {100*dh[0]:+.2f}pt [{100*dh[1]:+.2f},{100*dh[2]:+.2f}] dLegValue {100*dv[0]:+.2f} [{100*dv[1]:+.2f},{100*dv[2]:+.2f}]"))
    return " || ".join(out)

# ------------------------------------------------------------------ MODE rules
def mode_rules(legs, Cs, rng):
    fams = [x for x in os.environ.get("FAMS", "").split(",") if x]; rids = [x for x in os.environ.get("RULES", "").split(",") if x]
    sel = [r for r in RULES if (not fams or r[1] in fams) and (not rids or r[0] in rids)]
    if SMOKE: sel = sel[:2]
    pools = {n: pool_legs(C) for n, C in Cs.items()}; nreq = 3 if APP == "underdog" else 2; prim = "UD4x3" if APP == "underdog" else "PP5x6T55"
    summary = []; flagstore = {}
    for rid, famly, text, action, flag, elig in sel:
        fl = {id(l): bool(flag(l)) if elig(l) else False for l in legs}; nall = sum(fl.values())
        P(f"RULE7|{APP}|{rid}|{famly}|{action}|{text}|flagged legs in universe {nall} ({100*nall/len(legs):.2f}%)", flush=True)
        cells = []
        for name, C in Cs.items():
            sb = f5.stats(C.ddb, C.cntb); le = leg_eval(C, pools[name], fl, elig, rng)
            both = all(le[s][3] is not None and sign_ok(action, le[s][3][0]) for s in ("25/26", "26/27"))
            c = run_rule_cfg(C, rid, action, flag, elig, fl, rng, NPL)
            lgd = dict(ok=both, n=le["all"][0]); cells.append((name, c, lgd))
            P(f"LEG7|{APP}|{rid}|{name}|pool|" + fmt_leg(le), flush=True)
            P(f"SLIP7|{APP}|{rid}|{name}|{action} primary|{fmt_cell(c, sb)}|leg-sign-ok-both-seasons {both}", flush=True)
            # secondary (opposite) action: exploratory only, not counted in verdict
            act2 = "boost" if action == "demote" else "demote"
            a2 = C.run(adj=make_adj(act2, fl)); d2 = C.delta(*a2)
            P(f"SEC7|{APP}|{rid}|{name}|{act2} (exploratory, not counted)|delta {d2[2]:+.1f} (25/26 {d2[0]:+.1f}, 26/27 {d2[1]:+.1f})", flush=True)
        v = rule_verdict(cells, prim, nreq)
        if rid in ("LM1",) or (rid in ("LM2", "LM3")): v += " [data: 25/26 only, cannot satisfy both-season rule; LM2/LM3 also ex-post]"
        P(f"VERDICT7|{APP}|{rid}|{famly}|{action}|{v}|structures delta>0 both seasons {sum(1 for n,c,lg in cells if c['dl'][0]>0 and c['dl'][1]>0)}/{len(cells)}|mean beat {np.mean([c['beat'] for n,c,lg in cells]):.0f}%", flush=True)
        summary.append((rid, famly, text, action, v, cells, nall))
        if v.startswith("PASS") or v.startswith("SHADOW"): flagstore[rid] = (fl, action, v)
    ch = sum(1 for s in summary if s[4].startswith("PASS")); sh = sum(1 for s in summary if s[4].startswith("SHADOW"))
    P(f"MULT7|{APP}|rules {len(summary)}|PASS {ch}|SHADOW {sh}|KILL {len(summary)-ch-sh}|cells with beat>=90%: {sum(1 for s in summary for n,c,lg in s[5] if c['beat']>=90)} of {sum(len(s[5]) for s in summary)} (chance ~10%)", flush=True)
    write_tables(legs, summary, flagstore)

def write_tables(legs, summary, flagstore):
    import psycopg
    if SMOKE: return
    try:
        conn = psycopg.connect(os.environ["DATABASE_URL"]); tag = os.environ.get("RUNTAG", "f7")
        conn.execute("""create table if not exists nba_research.x_factors_rules_r7(run_tag text, app text, rule_id text, family text, definition text, action text, verdict text, n_flag_universe int,
            detail text, pass_rule text, created_at timestamptz default now())""")
        conn.execute("""create table if not exists nba_research.x_factors_flags_r7(run_tag text, app text, game_date date, player_id text, prop text, side text, line numeric, line_type text,
            rule_id text, action text, verdict text, created_at timestamptz default now())""")
        pr = ("PASS = primary structure (UD4x3 / PP5x6T55) delta>0 in 25/26 AND 26/27, paired day-bootstrap CI low>0, beats>=90% of 15 same-prevalence random-flag placebos, real-minus-placebo CI low>0, "
              ">=3/4 UD (>=2/3 PP) structures delta>0 both seasons, flagged-vs-control leg residual has the hypothesised sign in BOTH seasons, >=100 flagged pool legs. SHADOW = same structure/season/leg-sign conditions but mean beat>=80% only. "
              "KILL otherwise; shadow rows are kept 4-6 weeks forward and killed if paired CI still spans 0 or either season turns negative.")
        for rid, famly, text, action, v, cells, nall in summary:
            det = " | ".join(f"{n}: d {c['dl'][2]:+.1f} ({c['dl'][0]:+.1f}/{c['dl'][1]:+.1f}) CI[{c['ci'][0]:+.1f},{c['ci'][1]:+.1f}] beat {c['beat']:.0f}%" for n, c, lg in cells)
            conn.execute("insert into nba_research.x_factors_rules_r7(run_tag,app,rule_id,family,definition,action,verdict,n_flag_universe,detail,pass_rule) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", (tag, APP, rid, famly, text, action, v, nall, det[:3000], pr))
        n = 0
        for rid, (fl, action, v) in flagstore.items():
            rows = []
            for l in legs:
                if fl.get(id(l)) and l["d"] >= TEST_FROM:
                    rows.append((tag, APP, l["d"], l["pid"], l["prop"], l["side"], l.get("line"), l["b"][2], rid, action, v))
            with conn.cursor() as cur: cur.executemany("insert into nba_research.x_factors_flags_r7(run_tag,app,game_date,player_id,prop,side,line,line_type,rule_id,action,verdict) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)
            n += len(rows)
        conn.commit(); P(f"INFO7|wrote rules={len(summary)} flag rows={n}", flush=True)
    except Exception as e: P(f"SAVEFAIL7 {e}", flush=True)

# ------------------------------------------------------------------ MODE adj (hre adjusters, requalified)
def mode_adj(legs, Cs, rng):
    rids = [x for x in os.environ.get("RULES", "").split(",") if x]; fams = [x for x in os.environ.get("FAMS", "").split(",") if x]
    sel = [r for r in RULES if (not fams or r[1] in fams) and (not rids or r[0] in rids)]
    if SMOKE: sel = sel[:1]
    names = list(Cs) if os.environ.get("ADJ_ALL", "0") == "1" else ([n for n in Cs if n in ("UD4x3", "UD2x3", "PP5x6T55")] or list(Cs)[:1])
    def adj_run(C, fl, sgn, hre0=None):
        for l in C.legs: l["evb"] = (min(max(l["hre"] + sgn * 0.02, .02), .98) if fl[id(l)] else l["hre"]) * l["mm"]
        b2, qbm = f3.wf_qual(C.legs, C.cfg[:6], "evb"); return f4.run2(b2, C.cfg, qbm, "evb")
    for rid, famly, text, action, flag, elig in sel:
        sgn = -1.0 if action == "demote" else 1.0; fl = {id(l): bool(flag(l)) if elig(l) else False for l in legs}
        for name in names:
            C = Cs[name]; sb = f5.stats(C.ddb, C.cntb); dda, cnta = adj_run(C, fl, sgn); dl = C.delta(dda, cnta); lo, hi = f3.delta_ci(C.ddb, C.cntb, dda, cnta, rng)
            runs = [adj_run(C, f4.plc_flags(C.legs, flag, elig, 9000 + s)[0], sgn) for s in range(NPL_ADJ)]
            pd = np.array([C.delta(*r) for r in runs]); beat = 100 * (pd[:, 2] < dl[2]).mean(); vp = f6.vs_plc(C, dda, runs, rng); sa = f5.stats(dda, cnta)
            c = dict(sa=sa, dl=dl, ci=(lo, hi), pd=pd, beat=beat, vp=vp)
            P(f"ADJ7|{APP}|{rid}|{name}|hre{sgn*0.02:+.2f} requalified|{fmt_cell(c, sb)}", flush=True)
    for l in legs: l.pop("evb", None)

# ------------------------------------------------------------------ MODE layer (ordering)
def make_cal(legs, tag, seed=None):
    """walk-forward calibration of hre: hre + shrunk mean residual of prior months by (side, family, line_type, hre-decile). seed != None: training labels permuted within the cell (placebo)."""
    by = collections.defaultdict(list)
    for l in legs: by[l["side"]].append(l["hre"])
    cuts = {s: np.quantile(v, np.linspace(0, 1, 11)[1:-1]) for s, v in by.items()}
    cell = lambda l: (l["side"], fam(l["prop"]), l["b"][2], int(np.digitize(l["hre"], cuts[l["side"]])))
    cells = [cell(l) for l in legs]; y = np.array([l["won"] for l in legs], float)
    if seed is not None:
        rr = np.random.default_rng(seed); cg = collections.defaultdict(list)
        for i, c in enumerate(cells): cg[c].append(i)
        y = y.copy()
        for c, ix in cg.items(): v = y[ix].copy(); rr.shuffle(v); y[ix] = v
    months = sorted({l["d"].replace(day=1) for l in legs}); acc = collections.defaultdict(lambda: [0, 0.0]); bym = collections.defaultdict(list)
    for i, l in enumerate(legs): bym[l["d"].replace(day=1)].append(i)
    for m in months:
        for i in bym[m]:
            a = acc.get(cells[i]) if m >= TEST_FROM else None
            legs[i][tag] = min(max(legs[i]["hre"] + (a[1] / (a[0] + 300.0) if a else 0.0), .02), .98)
        for i in bym[m]: a = acc[cells[i]]; a[0] += 1; a[1] += y[i] - legs[i]["hre"]

def run_layers(C, order, fl, calkey, rdraw, act="demote", K=.7):
    day = collections.defaultdict(list)
    for (d, b), L in C.b2.items():
        qb = C.qbm.get(d.replace(day=1))
        if not qb or b not in qb: continue
        cur = [l for l in L[:qb[b]] if l["team"] is not None]
        for l in cur: l["k7"] = l["ev"]; l["dem7"] = 0.0
        for op in order:
            if op == "RC":
                cur = sorted(cur, key=lambda l: (-(l["k7"] - l["dem7"]), l["pid"])); k = min(len(cur), max(1, math.ceil(K * len(cur))))
                if rdraw is not None: rr = random.Random(hash((rdraw, d, b)) & 0xffffffff); cur = rr.sample(cur, k)
                else: cur = cur[:k]
            elif op == "F":
                for l in cur:
                    if fl.get(id(l)): l["dem7"] = 10.0 if act == "demote" else -0.02 * l["mm"]
            elif op == "CAL":
                for l in cur: l["k7"] = l[calkey] * l["mm"]
        day[d].extend(cur)
    name, T, RK, size, ns, flex = C.cfg[:6]; dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
    for d in sorted(day):
        Cn = sorted(day[d], key=lambda x: (-(x["k7"] - x["dem7"]), x["pid"])); slips = []; pc = {}
        for _ in range(ns):
            cu = []; ts = set(); ps = set()
            for c in Cn:
                if len(cu) == size: break
                if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= 2: continue
                if any(len((ps | {c["pid"]}) & u) > 1 for u in slips): continue
                cu.append(c); ts.add(c["team"]); ps.add(c["pid"])
            if len(cu) < size: break
            slips.append(ps); dd[d] += f2.pay(size, flex, cu) - 1.0; cnt[d] += 1
            for c in cu: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return dd, cnt

def mode_layer(legs, Cs, rng):
    import itertools
    lf = [x for x in os.environ.get("LAYER_F", "").split(",") if x]; rd = {r[0]: r for r in RULES}
    make_cal(legs, "pcal")
    for s in range(NPL): make_cal(legs, "pcal_p%d" % s, seed=500 + s)
    fsets = {}
    for rid in lf:
        r = rd[rid]; fsets[rid] = ({id(l): bool(r[4](l)) if r[5](l) else False for l in legs}, r)
    if not fsets: fsets["none"] = ({id(l): False for l in legs}, None)
    for fid, (fl, r) in fsets.items():
        layers = ["RC", "F", "CAL"] if fid != "none" else ["RC", "CAL"]
        orders = [list(o) for k in (1, 2, 3) for o in itertools.permutations(layers, k)]
        for name, C in Cs.items():
            sb = f5.stats(C.ddb, C.cntb); P(f"LBASE7|{APP}|{name}|F={fid}|{f2.summarize(C.ddb, C.cntb)}", flush=True); res = {}
            for order in orders:
                dda, cnta = run_layers(C, order, fl, "pcal", None, r[3] if r else "demote"); dl = C.delta(dda, cnta); lo, hi = f3.delta_ci(C.ddb, C.cntb, dda, cnta, rng); runs = []
                for s in range(NPL):
                    pf = f4.plc_flags(C.legs, r[4], r[5], 7000 + s)[0] if r else fl
                    runs.append(run_layers(C, order, pf, "pcal_p%d" % s, s, r[3] if r else "demote"))
                pd = np.array([C.delta(*x) for x in runs]); beat = 100 * (pd[:, 2] < dl[2]).mean(); vp = f6.vs_plc(C, dda, runs, rng); sa = f5.stats(dda, cnta)
                c = dict(sa=sa, dl=dl, ci=(lo, hi), pd=pd, beat=beat, vp=vp); res["->".join(order)] = dl[2]
                P(f"LAYER7|{APP}|{name}|F={fid}|order {'->'.join(order)}|{fmt_cell(c, sb)}", flush=True)
            for a, b in itertools.combinations(layers, 2):
                x, y = res.get(f"{a}->{b}"), res.get(f"{b}->{a}")
                if x is not None and y is not None: P(f"ORDER7|{APP}|{name}|F={fid}|{a}->{b} {x:+.1f} vs {b}->{a} {y:+.1f}|ordering effect {x-y:+.1f}", flush=True)


# ------------------------------------------------------------------ MODE leguni: leg-level evidence in the whole top-15 universe (not only qualified pool)
def mode_leguni(legs, rng):
    fams = [x for x in os.environ.get("FAMS", "").split(",") if x]; rids = [x for x in os.environ.get("RULES", "").split(",") if x]
    sel = [r for r in RULES if (not fams or r[1] in fams) and (not rids or r[0] in rids)]
    base = [l for l in legs if l["team"] is not None and l.get("x7")]
    days = sorted({l["d"] for l in base}); di = {d: i for i, d in enumerate(days)}; nd = len(days)
    didx = np.array([di[l["d"]] for l in base]); blkarr = np.array([l["blk"] for l in base]); res = np.array([l["won"] - l["hre"] for l in base]); val = np.array([l["won"] * l["mm"] - l["ev"] for l in base])
    won = np.array([l["won"] for l in base], float); hre = np.array([l["hre"] for l in base])
    grp = np.array([hash((l["side"], fam(l["prop"]), 0 if l["rk"] <= 3 else 1 if l["rk"] <= 8 else 2, l["blk"], l["b"][2])) for l in base], dtype=np.int64)
    side = np.array([l["side"] == "Over" for l in base]); rr = np.random.default_rng(77)
    for rid, famly, text, action, flag, elig in sel:
        el = np.array([bool(elig(l)) for l in base]); fl = np.array([bool(flag(l)) if e else False for l, e in zip(base, el)])
        ctrl = el & ~fl
        gm = {}; gv = {}
        for g in np.unique(grp[ctrl]): m = ctrl & (grp == g); gm[g] = res[m].mean(); gv[g] = val[m].mean()
        a = np.array([res[i] - gm.get(grp[i], 0.0) for i in range(len(base))]); av = np.array([val[i] - gv.get(grp[i], 0.0) for i in range(len(base))])
        out = []
        for sname, sm in (("25/26", 1), ("26/27", 2), ("all", 0)):
            msk = fl & ((blkarr == sm) if sm else True); n = int(msk.sum())
            if n < 20: out.append(f"{sname}: nflag {n}"); continue
            d_ = a[msk].mean(); dv_ = av[msk].mean(); s_ = np.bincount(didx[msk], weights=a[msk], minlength=nd); c_ = np.bincount(didx[msk], minlength=nd).astype(float); ix_ = np.where(c_ > 0)[0]; bt = []
            for _ in range(500):
                w = np.bincount(rr.integers(0, len(ix_), len(ix_)), minlength=len(ix_)); bt.append((w @ s_[ix_]) / max(w @ c_[ix_], 1))
            lo, hi = np.percentile(bt, [5, 95])
            # placebo: random flags with same per-side prevalence among eligible, same season
            pl = []
            for _ in range(200):
                pm_ = np.zeros(len(base), bool)
                for sd_ in (True, False):
                    e2 = el & (side == sd_); pv = fl[e2].mean() if e2.sum() else 0.0; pm_ |= e2 & (rr.random(len(base)) < pv)
                mm_ = pm_ & ((blkarr == sm) if sm else True)
                if mm_.sum() >= 20: pl.append(a[mm_].mean())
            pct = 100 * (np.array(pl) < d_).mean() if pl else float("nan")
            out.append(f"{sname}: nflag {n} hit {100*won[msk].mean():.1f}% (hre {100*hre[msk].mean():.1f}%) dRes-vs-stratified-control {100*d_:+.2f}pt [{100*lo:+.2f},{100*hi:+.2f}] dLegValue {100*dv_:+.2f} placebo-pctile {pct:.0f}")
        P(f"LEGUNI7|{APP}|{rid}|{famly}|{action}|eligible {int(el.sum())} flagged {int(fl.sum())}|" + " || ".join(out), flush=True)

# ------------------------------------------------------------------ MODE export: shadow flags for rules that did not PASS the pre-registered slip rule but have documented forward-watch status
def mode_export(legs):
    spec = [x.split(":", 1) for x in os.environ.get("EXPORT", "").split(",") if x]; rd = {r[0]: r for r in RULES}; summary = []; flagstore = {}
    for rid, status in spec:
        r = rd[rid]; fl = {id(l): bool(r[4](l)) if r[5](l) else False for l in legs}; nall = sum(fl.values())
        summary.append((rid, r[1], r[2], r[3], status, [], nall)); flagstore[rid] = (fl, r[3], status)
        P(f"EXPORT7|{APP}|{rid}|{status}|flagged legs {nall}", flush=True)
    write_tables(legs, summary, flagstore)

def main():
    conn, G, TG, TL, TLD, TOT, WIN, legs = prep7(); add7(legs, G, TG, TL, TLD, TOT, WIN, conn)
    rng = np.random.default_rng(707); Cs = {n: f4.Cfg(legs, n) for n in CFG_NAMES}
    P(f"INFO7|app={APP} mode={MODE} cfgs={CFG_NAMES} nplac={NPL} placeable={f6.PLACE}", flush=True)
    if MODE == "rules": mode_rules(legs, Cs, rng)
    elif MODE == "adj": mode_adj(legs, Cs, rng)
    elif MODE == "layer": mode_layer(legs, Cs, rng)
    elif MODE == "leguni": mode_leguni(legs, rng)
    elif MODE == "export": mode_export(legs)
    import psycopg
    f2.save(psycopg.connect(os.environ["DATABASE_URL"]))

if __name__ == "__main__": main()
