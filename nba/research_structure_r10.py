#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 10 (front: slip strategy and structure), 2026-12-22.
Engine = R9/R8/R7/R6 machinery (strict monthly WFA qualification n>=60, real voids, exact-void evaluator, chain/indep pools, outcome-shuffle placebos).
NEW in R10: (a) legs_graded_live (2026-12-17..12-21) is UNIONED into the raw legs (graded + live-void rows; board-void rows replaced by the live voided rows);
(b) a daily-refresh qualification variant ("D": qualification snapshot = all graded days BEFORE the day, Dec 2026 only) next to the standard monthly one ("M");
(c) hold-out discipline: selection windows end 2026-12-09, hold-out = 2026-12-10..12-21 (and the 5 newest days 12-17..12-21).
Writes only nba_research.x_structure_r10_lines / _cells / _series.
Stages (env STG10): ELE (frozen R9 sets re-run + hold-out + caps + stake table) | LIFT (UD/PP structurally different sources, selection <=12-09, hold-out after) | SF (Sleeper/Fliff 3-4 pick sets) | STK (R9 stake-scaler confirm on extended data)
Env: STG10 RUN10 PROCS LIMIT DEND NPB STKW"""
import os, sys, collections, math, time, json, datetime as dt
os.environ.setdefault("DEND", "2026-12-21")
import numpy as np
import psycopg
import research_structure_r9 as R9
R8, R7, R6, R4 = R9.R8, R9.R7, R9.R6, R9.R4
D = dt.date.fromisoformat
S_, mk8, pnl, met8, masks8, stats_line = R8.S_, R8.mk8, R8.pnl, R8.met8, R8.masks8, R8.stats_line
STG10 = os.environ.get("STG10", "ELE"); RUN10 = os.environ.get("RUN10", "r10"); LIMIT = int(os.environ.get("LIMIT", "0")); NPB = int(os.environ.get("NPB", "4"))
DEND = R6.DEND
HO0, HO1 = D("2026-12-10"), D("2026-12-21"); HOB0 = D("2026-12-17"); PRE1 = D("2026-12-09"); SPLIT = R8.SPLIT
_wc = None


# ------------------------------------------------------------------ logging / tables
def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r10_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r10_lines(run,stage,line) values (%s,%s,%s)", (RUN10, STG10, msg))
    except Exception as e: print("tee-fail", e, flush=True)


CELL_DDL = """create table if not exists nba_research.x_structure_r10_cells(run text, stage text, name text, variant text, spd double precision, roi double precision, defl double precision,
 h1 double precision, h2 double precision, h2pre double precision, pre_roi double precision, ho_roi double precision, ho_n int, hob_roi double precision, hob_n int,
 lose double precision, run_len int, dd double precision, nd int, nslips int, strict boolean, extra text)"""


def save_cells(rows):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute(CELL_DDL)
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r10_cells values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)
        c.close()
    except Exception as e: print("cells-fail", e, flush=True)


def save_series(name, p, s, run=None):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r10_series(run text, name text, d date, profit double precision, staked double precision)")
        c.execute("delete from nba_research.x_structure_r10_series where run=%s and name=%s", (RUN10, name))
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r10_series values (%s,%s,%s,%s,%s)", [(RUN10, name, d, float(a), float(b)) for d, a, b in zip(R6.GDAYS, p, s) if b > 0])
        c.close()
    except Exception as e: print("series-fail", e, flush=True)


for m_ in (R9, R8, R7, R6): m_.tee = tee
R9.save_cells = lambda rows: None; R9.save_series = save_series; R8.save_series = save_series; R7.save_series = save_series


# ------------------------------------------------------------------ data: union legs_graded_live; daily-refresh qualification variant
_orig_load = R8.load_raw8


def load_raw10(conn, app, lts, d0="2025-07-01"):
    raw, nv = _orig_load(conn, app, lts, d0)
    lt_g = "" if not lts else " and line_type = any(%s)"
    prm = [app, DEND] + ([list(lts)] if lts else [])
    rows = conn.execute(f"""select game_date, side, prop, line_type, won, mult, hit_rate_est, hit_rate_d, replace(player_id,'nba_',''), roi_floor, score_roi, line, score_certified, coalesce(voided,false)
        from nba_research.legs_graded_live where app=%s and game_date<=%s and hit_rate_est is not null and mult is not null{lt_g}""", prm).fetchall()
    f_ = lambda x: None if x is None else float(x)
    K = set((d, pid, p, s, lt, float(ln)) for d, s, p, lt, w, m, h, hd, pid, rf, sr, ln, ce, vd in rows)
    raw = [r for r in raw if not (r[11] and (r[0], r[8], r[2], r[1], r[3], float(r[12])) in K)]   # drop board-void duplicates now covered by live rows
    nlive = nvoid = 0
    for d, s, p, lt, w, m, h, hd, pid, rf, sr, ln, ce, vd in rows:
        if w is None or vd:
            raw.append((d, s, p, lt, None, float(m), float(h), f_(hd), pid, f_(rf), f_(sr), True, float(ln), f_(ce))); nvoid += 1
        else:
            raw.append((d, s, p, lt, float(w), float(m), float(h), f_(hd), pid, f_(rf), f_(sr), False, float(ln), f_(ce))); nlive += 1
    tee(f"R10|LIVEUNION {app}: live graded legs {nlive}, live void legs {nvoid}, total void legs now {sum(1 for r in raw if r[11])}, last day {max(r[0] for r in raw)}")
    return raw, sum(1 for r in raw if r[11])


R8.load_raw8 = load_raw10
_orig_fin = R7.finalize7; DAILY = {"on": False}; DAILY0 = D("2026-12-01")


def finalize10(legs, statskip_po):
    if not DAILY["on"]: return _orig_fin(legs, statskip_po)
    legs = sorted(legs, key=lambda l: l["d"]); pk = lambda d: d if d >= DAILY0 else dt.date(d.year, d.month, 1)
    starts = sorted(set(pk(l["d"]) for l in legs if l["d"] >= R7.WF0)); snaps = {}; cur = collections.defaultdict(lambda: [0, 0.0]); i = 0
    for s in starts:
        while i < len(legs) and legs[i]["d"] < s:
            l = legs[i]; i += 1
            if l["void"] or l["rk"] > R7.RKMAX or (statskip_po and l["po"]): continue
            v = l["won"] * l["mm"]
            for r in range(l["rk"], R7.RKMAX + 1):
                a = cur[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += v
        snaps[s] = {k: list(v) for k, v in cur.items()}
    byday = collections.defaultdict(list)
    for l in legs: byday[l["d"]].append(l)
    return dict(legs=legs, snaps=snaps, byday=byday, pk=pk)


R7.finalize7 = finalize10


def build_pair(name, raw, pl_mode, shuffle=None):
    """builds monthly dataset <name> and daily-refresh dataset <name>_D"""
    DAILY["on"] = False; R8.build_ds8(name, raw, "r5hre", True, pl_mode, shuffle=shuffle)
    DAILY["on"] = True; R8.build_ds8(name + "_D", raw, "r5hre", True, pl_mode, shuffle=shuffle); DAILY["on"] = False


def setup_core(exist=False, ud_only=False):
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    R6.TEAM = {}; R6.TEAM["ex"], R6.TEAM["per"] = R7.load_team7(conn); R7.load_game_map(conn)
    rawu, _ = R8.load_raw8(conn, "underdog", None)
    rawp = None if ud_only else R8.load_raw8(conn, "prizepicks", ["regular"])[0]
    R8.load_flags(conn)
    if exist: R7.load_exist(conn)
    conn.close(); return rawu, rawp


# ------------------------------------------------------------------ metrics
M = {}


def make_masks():
    G = R6.GDAYS; nonpo, po, win = masks8(); f = lambda fn: np.array([bool(fn(d)) for d in G])
    M["nonpo"] = nonpo; M["all"] = nonpo
    M["pre"] = nonpo & f(lambda d: d <= PRE1); M["H1"] = nonpo & f(lambda d: d < SPLIT); M["H2"] = nonpo & f(lambda d: d >= SPLIT)
    M["H2pre"] = nonpo & f(lambda d: SPLIT <= d <= PRE1); M["HO"] = nonpo & f(lambda d: HO0 <= d <= HO1); M["HOb"] = nonpo & f(lambda d: HOB0 <= d <= HO1)
    M["flag"] = win


def segroi(p, s, mk):
    n = float(s[mk].sum()); return (100 * float(p[mk].sum()) / n if n > 0 else float("nan")), int(n)


def describe(stage, name, variant, p, s, extra="", save=True, quiet=False):
    m = met8(p, s, M["all"])
    if not m: return None
    r = dict(name=name, variant=variant, spd=m["spd"], roi=m["roi"], defl=m["roi"] - 8, h1=m["h1"], h2=m["h2"], lose=m["lose"], run=int(m["run"]), dd=m["dd"], nd=m["nd"], nsl=int(s[M["all"]].sum()))
    r["h2pre"], r["h2pre_n"] = segroi(p, s, M["H2pre"]); r["pre"], r["pre_n"] = segroi(p, s, M["pre"]); r["ho"], r["ho_n"] = segroi(p, s, M["HO"]); r["hob"], r["hob_n"] = segroi(p, s, M["HOb"])
    ok = lambda x: x == x and x > 0
    r["strict"] = bool(ok(r["h1"]) and ok(r["h2"]) and r["nsl"] >= 60); r["strict_pre"] = bool(ok(r["h1"]) and ok(r["h2pre"]) and r["pre_n"] >= 60)
    lo, hi, _ = R7.boot7(p * M["nonpo"], s * M["nonpo"]); r["lo"], r["hi"] = lo, hi
    fx = lambda z: "na" if z != z else "%+.1f" % z
    if not quiet:
        tee(f"R10|{stage} {variant} {name}: spd {r['spd']:.2f} slips {r['nsl']} | ROI {r['roi']:+.1f} defl {r['defl']:+.1f} boot90 [{lo:+.1f},{hi:+.1f}] | 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} (26/27 to 12-09 {fx(r['h2pre'])}) | HO 12-10..21 {fx(r['ho'])} (n {r['ho_n']}) last5d {fx(r['hob'])} (n {r['hob_n']}) | lose {r['lose']:.0f}% run {r['run']} dd {r['dd']:.1f}u | strict {'PASS' if r['strict'] else 'fail'} (pre-12-10 {'PASS' if r['strict_pre'] else 'fail'}) {extra}")
    if save:
        save_cells([(RUN10, stage, name, variant, r["spd"], r["roi"], r["defl"], r["h1"], r["h2"], r["h2pre"], r["pre"], r["ho"], r["ho_n"], r["hob"], r["hob_n"], r["lose"], r["run"], r["dd"], r["nd"], r["nsl"], r["strict"], extra)])
    return r


def paired_roi(pa, sa, pb, sb, mask):
    """B (e.g. primary+X) minus A (primary): delta ROI with block-bootstrap 90% CI"""
    return R6.paired(pa, sa, pb, sb, mask)


# ------------------------------------------------------------------ caps combination (as R9 ELE)
def collect_slips(res_by_name, C, G):
    out = []
    for k, v in C.items():
        r = res_by_name[k]; price = v[3]
        for rr in r["recs"]:
            d = G[rr[0]]; legs = rr[9]
            out.append(dict(d=str(d), set=k, pr=R8.rec_pr(price, rr), legs=legs, game=[R7.GAME.get((l[0], d)) or f"{d}-{l[4]}" for l in legs]))
    return out


def caps_series(slips, sub, cap, order, G):
    ix = {str(d): i for i, d in enumerate(G)}; byday = collections.defaultdict(list)
    for k_ in slips:
        if k_["set"] in sub: byday[k_["d"]].append(k_)
    pcap, lcap, gcap = cap; P = np.zeros(len(G)); S = np.zeros(len(G)); pr_ = {n: i for i, n in enumerate(order)}
    for d, L in byday.items():
        pc = collections.Counter(); lc = collections.Counter(); gc = collections.Counter()
        for k_ in sorted(L, key=lambda k_: pr_[k_["set"]]):
            pids = [l[0] for l in k_["legs"]]; lk = [(l[0], l[1], l[2]) for l in k_["legs"]]; gm = set(k_["game"])
            if any(pc[x] + 1 > pcap for x in pids) or any(lc[x] + 1 > lcap for x in lk) or any(gc[x] + 1 > gcap for x in gm): continue
            for x in pids: pc[x] += 1
            for x in lk: lc[x] += 1
            for x in gm: gc[x] += 1
            P[ix[d]] += k_["pr"]; S[ix[d]] += 1
    return P, S


def stake_table(label, p, s, stakes=(.1, .2, .3, .4, .5), dd_budget=20.0):
    """per stake: raw / hc8 100-day block-bootstrap DD p95, drought p95, longest-losing-run p95, P(100d<0), median; recommended = largest stake with hc DD p95 <= budget"""
    rec = None; rows = []
    for st in stakes:
        a = R9.mc2(p, s, M["nonpo"], st, 0.0); b = R9.mc2(p, s, M["nonpo"], st, .08)
        rows.append((st, a, b))
        tee(f"R10|STAKE {label} @{st:.1f}u: DD p95 raw/hc {a['dd95']:.1f}/{b['dd95']:.1f}u (median {a['dd50']:.1f}/{b['dd50']:.1f}) | drought p95 raw/hc {a['dr95']:.0f}/{b['dr95']:.0f}d | losing-day run p95 {a['ls95']:.0f}/{b['ls95']:.0f} | P(100d<0) {100*a['pneg']:.0f}%/{100*b['pneg']:.0f}% | median 100d profit raw/hc {a['med']:+.1f}/{b['med']:+.1f}u")
        if b["dd95"] <= dd_budget: rec = st
    tee(f"R10|STAKEREC {label}: largest stake with hc DD p95 <= {dd_budget:.0f}u = {rec if rec else 'below 0.1u'}")
    return rec, rows


# ------------------------------------------------------------------ frozen round-9 sets
def exfam(props, side, lts): return R9.reg_excl(props, side, lts)


def frozen_sets(sfx):
    """exactly the R9 ELE sets (T/RK/keys fixed as chosen in round 9); sfx '' = monthly qualification, '_D' = daily-refresh qualification"""
    exTh = exfam(["threes_made"], "both", ["regular", "lower_payout"]); exDf = exfam(["steals", "blocks", "stocks"], "both", ["regular", "lower_payout"]); exCb = exfam(["points", "rebounds", "assists", "threes_made"], "Under", ["regular", "lower_payout"])
    ud_r, ud_n, pp = "ud_rank" + sfx, "ud_none" + sfx, "pp_excl" + sfx
    C = {
        "UDBR": (ud_r, R9.udb_sets(.55, "sr"), "chain", "UD"),
        "UDHR": (ud_r, R9.udb_sets(.55, "rav_hand_shr"), "chain", "UD"),
        "UDBR+4Fx2": (ud_r, R9.udb_sets(.55, "sr") + [S_(4, "F", 2, .54, 3, "sr", "none", "hi")], "chain", "UD"),
        "UD-threes-2Px2": (ud_n, [S_(2, "P", 2, .55, 5, "sr", "none", exTh)], "indep", "UD"),
        "UD-defense-2Px2": (ud_n, [S_(2, "P", 2, .55, 5, "sr", "none", exDf)], "indep", "UD"),
        "UD-core4Under-2Px2": (ud_n, [S_(2, "P", 2, .55, 5, "sr", "none", exCb)], "indep", "UD"),
        "UDBR-T53": (ud_r, R9.udb_sets(.53, "sr"), "chain", "UD"),
        "UDBR-T57": (ud_r, R9.udb_sets(.57, "sr"), "chain", "UD"),
        "PP4Fx3-T55": (pp, [S_(4, "F", 3, .55, 5, "hre", "b2", "none")], "indep", "PP"),
        "PP4Fx3-T57": (pp, [S_(4, "F", 3, .57, 5, "hre", "b2", "none")], "indep", "PP"),
        "PP4Fx3-T59": (pp, [S_(4, "F", 3, .59, 5, "hre", "b2", "none")], "indep", "PP"),
        "PP5Fx3-T55": (pp, [S_(5, "F", 3, .55, 5, "hre", "b2", "none")], "indep", "PP"),
        "PP5Fx3-T57": (pp, [S_(5, "F", 3, .57, 5, "hre", "b2", "none")], "indep", "PP"),
        "PP5Fx3-T59": (pp, [S_(5, "F", 3, .59, 5, "hre", "b2", "none")], "indep", "PP"),
        "PP3Px3-T57": (pp, [S_(3, "P", 3, .57, 5, "hre", "b2", "none")], "indep", "PP"),
        "PP6Fx3-T57": (pp, [S_(6, "F", 3, .57, 5, "hre", "b2", "none")], "indep", "PP"),
    }
    return C


COMBOS = (("UDBR+UDHR P3L2G6", ["UDBR", "UDHR"]), ("UDBR+UDHR+UD-threes P3L2G6", ["UDBR", "UDHR", "UD-threes-2Px2"]), ("UDBR+UDHR+UDBR4Fx2 P3L2G6", ["UDBR", "UDHR", "UDBR+4Fx2"]),
          ("UDBR+UDHR+PP4Fx3-T57 P3L2G6", ["UDBR", "UDHR", "PP4Fx3-T57"]), ("UDBR+UDHR+PP4F+PP5F P3L2G6", ["UDBR", "UDHR", "PP4Fx3-T57", "PP5Fx3-T57"]))


def stage_ELE():
    rawu, rawp = setup_core()
    build_pair("ud_none", rawu, "none"); build_pair("ud_rank", rawu, "rank"); build_pair("pp_excl", rawp, "none"); R7.set_days(); make_masks(); G = R6.GDAYS
    tee(f"R10|ELE days {len(G)} ({G[0]}..{G[-1]}), regular days {int(M['nonpo'].sum())}, hold-out days {int(M['HO'].sum())}, last-5 days {int(M['HOb'].sum())}, 26/27 to 12-09 {int(M['H2pre'].sum())}")
    allser = {}
    for sfx, vname in (("", "M"), ("_D", "D")):
        C = frozen_sets(sfx); names = list(C)
        if LIMIT: names = names[:LIMIT]
        res = R8.par8([mk8(k, C[k][0], C[k][1], C[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}; series = {}
        for k in names:
            if k not in byn: continue
            P, S = pnl(byn[k]["recs"], len(C[k][1]), C[k][3]); series[k] = (P.sum(0), S.sum(0))
        slips = collect_slips(byn, {k: C[k] for k in names if k in byn}, G)
        for nm, sub in COMBOS:
            if all(x in byn for x in sub): series[nm] = caps_series(slips, set(sub), (3, 2, 6), list(C), G)
        for k in ("P2L2G5", "P4L3G8"):
            cap = {"P2L2G5": (2, 2, 5), "P4L3G8": (4, 3, 8)}[k]
            if all(x in byn for x in ("UDBR", "UDHR")): series[f"UDBR+UDHR {k}"] = caps_series(slips, {"UDBR", "UDHR"}, cap, list(C), G)
        for nm, (p, s) in series.items():
            allser[(vname, nm)] = (p, s); describe("ELE", nm, vname, p, s); save_series(f"ELE_{vname}_{nm.replace(' ', '_')}", p, s)
    # per-slip hold-out detail for the primary sets (day by day)
    for vname in ("M", "D"):
        for nm in ("UDBR+UDHR P3L2G6", "PP4Fx3-T57", "PP5Fx3-T57", "UD-threes-2Px2", "UDBR+4Fx2"):
            if (vname, nm) not in allser: continue
            p, s = allser[(vname, nm)]; ix = np.where(M["HO"] & (s > 0))[0]
            tee(f"R10|HODAY {vname} {nm}: " + " ".join(f"{str(G[i])[5:]}:{int(s[i])}sl/{p[i]:+.2f}u" for i in ix))
    # strict-rule summary and stake tables on the monthly variant (standard, comparable to R9)
    tee("R10|STRICT rule = ROI>0 in 25/26 AND 26/27 and >=60 slips (extended history through 12-21)")
    for vname in ("M", "D"):
        for nm in sorted(set(k[1] for k in allser if k[0] == vname)):
            r = describe("ELE", nm, vname, *allser[(vname, nm)], save=False, quiet=True)
            if r: tee(f"R10|STRICTROW {vname} {nm}: {'PASS' if r['strict'] else 'FAIL'} (25/26 {r['h1']:+.1f}, 26/27 {r['h2']:+.1f}, slips {r['nsl']}); same rule as of 12-09: {'PASS' if r['strict_pre'] else 'FAIL'}")
    for nm in ("UDBR", "UDHR", "UDBR+UDHR P3L2G6", "UDBR+UDHR+UD-threes P3L2G6", "UDBR+UDHR+UDBR4Fx2 P3L2G6", "UDBR+UDHR+PP4Fx3-T57 P3L2G6", "PP4Fx3-T57", "PP5Fx3-T57", "PP3Px3-T57", "PP6Fx3-T57", "UD-threes-2Px2"):
        if ("M", nm) in allser: stake_table(nm, *allser[("M", nm)])


# ------------------------------------------------------------------ LIFT
FAMS2 = {"threes": (["threes_made"], "both"), "threesU": (["threes_made"], "Under"), "reboundsU": (["rebounds"], "Under"), "stealsU": (["steals"], "Under"), "stocksU": (["stocks"], "Under"),
         "blocksU": (["blocks"], "Under"), "defenseU": (["steals", "blocks", "stocks"], "Under"), "under3": (["rebounds", "steals", "stocks"], "Under"), "under4": (["rebounds", "steals", "stocks", "threes_made"], "Under")}


def ud_cands():
    X = {}
    for n in (1, 2, 3):
        for RK in (4, 5, 6):
            for T in (.52, .54, .56, .58): X[f"UD 3Fx{n} RK{RK} T{T}"] = [S_(3, "F", n, T, RK, "sr", "none", "hi")]
    for n in (1, 2):
        for RK in (5, 6, 7):
            for T in (.52, .54, .56): X[f"UD 5Fx{n} RK{RK} T{T}"] = [S_(5, "F", n, T, RK, "sr", "none", "hi")]
    for RK in (6, 7):
        for T in (.52, .54): X[f"UD 6Fx1 RK{RK} T{T}"] = [S_(6, "F", 1, T, RK, "sr", "none", "hi")]
    for n in (1, 2, 3):
        for RK in (3, 4, 5):
            for T in (.52, .54, .56): X[f"UD 4Fx{n} RK{RK} T{T}"] = [S_(4, "F", n, T, RK, "sr", "none", "hi")]
    for n in (1, 2, 3):
        for RK in (4, 5, 6):
            for T in (.54, .56, .58): X[f"UD 2Px{n} RK{RK} T{T}"] = [S_(2, "P", n, T, RK, "sr", "none", "hi")]
    for fam, (props, side) in FAMS2.items():
        ex = exfam(props, side, ["regular", "lower_payout"])
        for n in (1, 2):
            for T in (.53, .55, .57): X[f"FAM {fam} 2Px{n} T{T}"] = [S_(2, "P", n, T, 5, "sr", "none", ex)]
        for T in (.53, .55, .57): X[f"FAM {fam} 3Fx1 T{T}"] = [S_(3, "F", 1, T, 4, "sr", "none", ex)]
    return X


def pp_cands():
    X = {}
    for size, kind in ((2, "P"), (3, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")):
        for n in (1, 2, 3):
            for T in (.55, .57, .59): X[f"PP {size}{kind}x{n} T{T}"] = [S_(size, kind, n, T, 5, "hre", "b2", "none")]
    return X


def neighbour_key(nme):
    """same candidate with T +-.02 (plateau check)"""
    import re
    m = re.search(r"T(0?\.\d+)", nme); T = float(m.group(1)); return [re.sub(r"T0?\.\d+", f"T{round(T+d, 2)}", nme) for d in (-.02, .02)]


def stage_LIFT():
    rawu, rawp = setup_core()
    R8.build_ds8("ud_rank", rawu, "r5hre", True, "rank"); R8.build_ds8("pp_excl", rawp, "r5hre", True, "none"); R7.set_days(); make_masks(); G = R6.GDAYS
    base_sets = R9.udb_sets(.55, "sr"); XU = ud_cands(); XP = pp_cands()
    cfgs = [mk8("BASE", "ud_rank", base_sets, "chain")]
    for nme, sets in XU.items(): cfgs.append(mk8("X|" + nme, "ud_rank", base_sets + sets, "chain"))
    for nme, sets in XP.items(): cfgs.append(mk8("X|" + nme, "pp_excl", sets, "indep"))
    if LIMIT: cfgs = [cfgs[0]] + cfgs[1:][::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R10|LIFT cfgs {len(cfgs)} (UD {len(XU)} chained after UDBR sets on the placeable-rank universe, PP {len(XP)} independent)")
    res = R8.par8(cfgs); byn = {c["name"]: (c, r) for c, r in res}; table = {}
    c0, r0 = byn["BASE"]; P0, S0 = pnl(r0["recs"], 2, "UD"); bp, bs = P0.sum(0), S0.sum(0)
    describe("LIFT", "BASE UDBR", "M", bp, bs)
    for nme in list(XU) + list(XP):
        if "X|" + nme not in byn: continue
        c, r = byn["X|" + nme]; isud = nme.startswith(("UD", "FAM")); price = "UD" if isud else "PP"
        P, S = pnl(r["recs"], len(c["sets"]), price); k0 = 2 if isud else 0; p, s = P[k0:].sum(0), S[k0:].sum(0)
        table[nme] = (p, s, r, c)
    rows = {}
    for nme, (p, s, r, c) in table.items():
        d_ = describe("LIFT", nme, "M", p, s, quiet=True, save=False)
        if d_: rows[nme] = d_
    # SELECTION (data through 12-09 only): both seasons positive, >=60 slips in the pre window, and plateau (T-.02 or T+.02 neighbour also pre-positive in both seasons)
    def pre_ok(d_): return d_ is not None and d_["strict_pre"] and d_["pre"] > 0
    sel = []
    for nme, d_ in rows.items():
        if not pre_ok(d_): continue
        nb = [rows.get(k) for k in neighbour_key(nme)]; nb = [x for x in nb if x]; pl_ = sum(1 for x in nb if pre_ok(x))
        d_["plateau"] = pl_; d_["nbs"] = len(nb); sel.append(nme)
    tee(f"R10|LIFTSEL candidates {len(rows)}; pass strict rule on data through 12-09 (both seasons >0, >=60 slips): {len(sel)}")
    for nme in sorted(sel, key=lambda n: -rows[n]["pre"]):
        d_ = rows[nme]
        fx = lambda z: "na" if z != z else "%+.1f" % z
        tee(f"R10|LIFTSEL {nme}: spd {d_['spd']:.2f} slips pre {d_['pre_n']} | pre-12-09 ROI {d_['pre']:+.1f} (25/26 {fx(d_['h1'])}, 26/27 to 12-09 {fx(d_['h2pre'])}) | plateau {d_['plateau']}/{d_['nbs']} | HOLD-OUT 12-10..21 {fx(d_['ho'])} (n {d_['ho_n']}) last5d {fx(d_['hob'])} (n {d_['hob_n']}) | full ROI {d_['roi']:+.1f} defl {d_['defl']:+.1f} boot90 [{d_['lo']:+.1f},{d_['hi']:+.1f}] | extended strict {'PASS' if d_['strict'] else 'FAIL'} 25/26 {fx(d_['h1'])} 26/27 {fx(d_['h2'])} | lose {d_['lose']:.0f}% run {d_['run']} dd {d_['dd']:.1f}u")
    save_cells([(RUN10, "LIFTALL", n, "M", d_["spd"], d_["roi"], d_["defl"], d_["h1"], d_["h2"], d_["h2pre"], d_["pre"], d_["ho"], d_["ho_n"], d_["hob"], d_["hob_n"], d_["lose"], d_["run"], d_["dd"], d_["nd"], d_["nsl"], d_["strict"], f"selpre={n in sel}") for n, d_ in rows.items()])
    # summary of selection-vs-holdout: of the preselected, how many stay positive in the hold-out? (selection bias gauge)
    ho_pos = [n for n in sel if rows[n]["ho"] == rows[n]["ho"] and rows[n]["ho"] > 0]
    tee(f"R10|LIFTHO preselected {len(sel)}; positive in the 12-10..12-21 hold-out {len(ho_pos)}; mean hold-out ROI of preselected (slip-weighted) {100*sum(table[n][0][M['HO']].sum() for n in sel)/max(1,sum(table[n][1][M['HO']].sum() for n in sel)):+.1f}; all candidates mean hold-out ROI {100*sum(table[n][0][M['HO']].sum() for n in table)/max(1,sum(table[n][1][M['HO']].sum() for n in table)):+.1f}")
    # PLACEBO for the top preselected per app (outcome shuffle, full pipeline repeated)
    top_ud = [n for n in sorted(sel, key=lambda n: -rows[n]["pre"]) if n in XU and rows[n]["plateau"] >= 1][:6]; top_pp = [n for n in sorted(sel, key=lambda n: -rows[n]["pre"]) if n in XP and rows[n]["plateau"] >= 1][:5]
    tee(f"R10|LIFTPB top UD {top_ud}; top PP {top_pp}")
    for lab, raw, plm, price, items in (("UD", rawu, "rank", "UD", [("BASE", base_sets, "chain", 0, "UD")] + [(n, base_sets + XU[n], "chain", 2, "UD") for n in top_ud]), ("PP", rawp, "none", "PP", [(n, XP[n], "indep", 0, "PP") for n in top_pp])):
        if len(items) <= (1 if lab == "UD" else 0): continue
        PB["raw"] = raw; PB["pl"] = plm; PB["items"] = items
        from multiprocessing import Pool
        with Pool(min(R8.PROCS, 3)) as pl: outs = pl.map(pb10, list(range(1, NPB + 1)))
        for j, item in enumerate(items):
            vals = [o[j] for o in outs if o and o[j] is not None]; nme = item[0]
            real = d_real = (describe("LIFT", "BASE UDBR", "M", bp, bs, quiet=True, save=False)["roi"] if nme == "BASE" else rows[nme]["roi"])
            if vals: tee(f"R10|LIFTPBRES {lab} {nme}: real {real:+.1f} | placebo n {len(vals)} mean {np.mean(vals):+.1f} sd {np.std(vals):.1f} p95 {np.percentile(vals,95):+.1f} max {np.max(vals):+.1f} | real percentile {100*np.mean([v <= real for v in vals]):.0f}%")
    # COMBINATION with primary under exposure caps: independent runs of the selected sets + UDBR/UDHR (daily slips from each set), paired CI vs the primary
    pick = []
    for nme in top_ud + top_pp:
        tk = nme.split(" "); fam = (f"FAM {tk[1]} {tk[2].split('x')[0]}" if tk[0] == "FAM" else f"{tk[0]} {tk[1].split('x')[0]}")
        fk = lambda x: (lambda t: (f"FAM {t[1]} {t[2].split('x')[0]}" if t[0] == "FAM" else f"{t[0]} {t[1].split('x')[0]}"))(x.split(" "))
        if all(fk(x) != fam for x in pick): pick.append(nme)
    pick = pick[:5]; tee(f"R10|LIFTCOMBO picks (best preselected per structure family): {pick}")
    C = {"UDBR": ("ud_rank", R9.udb_sets(.55, "sr"), "chain", "UD"), "UDHR": ("ud_rank", R9.udb_sets(.55, "rav_hand_shr"), "chain", "UD")}
    for n in pick: C["SRC|" + n] = ("ud_rank" if n in XU else "pp_excl", XU.get(n) or XP[n], "indep", "UD" if n in XU else "PP")
    res2 = R8.par8([mk8(k, v[0], v[1], v[2]) for k, v in C.items()]); byn2 = {c["name"]: r for c, r in res2}; slips = collect_slips(byn2, {k: v for k, v in C.items() if k in byn2}, G)
    order = list(C)
    prim = caps_series(slips, {"UDBR", "UDHR"}, (3, 2, 6), order, G); describe("LIFTCOMBO", "UDBR+UDHR P3L2G6", "M", *prim)
    pp0 = prim
    for n in pick:
        k = "SRC|" + n
        if k not in byn2: continue
        for capn, cap in (("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8))):
            pc = caps_series(slips, {"UDBR", "UDHR", k}, cap, order, G); d_ = describe("LIFTCOMBO", f"UDBR+UDHR+{n} {capn}", "M", *pc)
            pr_ = paired_roi(pp0[0], pp0[1], pc[0], pc[1], M["nonpo"])
            tee(f"R10|LIFTPAIR +{n} {capn}: delta ROI vs primary {pr_['d_roi']:+.1f} [{pr_['lo']:+.1f},{pr_['hi']:+.1f}] P(delta>0) {pr_['p']:.2f} | delta profit per calendar day {pr_['d_pd']:+.3f}u [{pr_['pd_lo']:+.3f},{pr_['pd_hi']:+.3f}] (1u/slip)")
            save_series(f"LIFT_{n.replace(' ', '_')}_{capn}", pc[0], pc[1])
    if len(pick) >= 2:
        for capn, cap in (("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8))):
            ks = {"UDBR", "UDHR"} | {"SRC|" + n for n in pick if "SRC|" + n in byn2}
            pc = caps_series(slips, ks, cap, order, G); describe("LIFTCOMBO", f"UDBR+UDHR+ALL picks {capn}", "M", *pc); save_series(f"LIFT_ALLPICKS_{capn}", pc[0], pc[1])
            pr_ = paired_roi(pp0[0], pp0[1], pc[0], pc[1], M["nonpo"]); tee(f"R10|LIFTPAIR ALLPICKS {capn}: delta ROI {pr_['d_roi']:+.1f} [{pr_['lo']:+.1f},{pr_['hi']:+.1f}] P(delta>0) {pr_['p']:.2f}")
            stake_table(f"ALLPICKS {capn}", pc[0], pc[1])


PB = {"raw": None, "pl": "none", "items": []}


def pb10(seed):
    try:
        R8.build_ds8(f"pb{seed}", PB["raw"], "r5hre", True, PB["pl"], shuffle=seed); R7.set_days(); out = []
        for nme, sets, mode, k0, price in PB["items"]:
            r = R8.eval8(mk8(nme, f"pb{seed}", sets, mode)); P, S = pnl(r["recs"], len(sets), price)
            p, s = P[k0:].sum(0), S[k0:].sum(0); m = s * M["nonpo"]
            out.append(100 * float((p * M["nonpo"]).sum()) / max(float(m.sum()), 1e-9) if m.sum() >= 10 else None)
        R6.DS.pop(f"pb{seed}", None); R6.PC.clear(); return out
    except Exception as e:
        import traceback; print("PBERR", seed, repr(e), traceback.format_exc()[-600:], flush=True); return None


# ------------------------------------------------------------------ SF: Sleeper / Fliff 3-4 pick sets (own-board history only since 2026-10-20 => 26/27 only; payouts UNCONFIRMED)
def stage_SF():
    rawu, _ = setup_core(exist=True, ud_only=True)
    R8.build_ds8("ud_excl", rawu, "r5hre", True, "none"); R7.set_days(); make_masks(); G = R6.GDAYS
    own0 = {a: sorted(set(k[0] for k in R7.EXIST[a])) for a in R7.EXIST}
    tee(f"R10|SF own-board days: sleeper {len(own0['sleeper'])} ({own0['sleeper'][0]}..{own0['sleeper'][-1]}), fliff {len(own0['fliff'])} ({own0['fliff'][0]}..{own0['fliff'][-1]}); evaluation window = days >= 2026-10-20 (R8 flag window), 25/26 UNTESTABLE")
    cfgs = []
    for app in ("sleeper", "fliff"):
        for size, kind in ((2, "P"), (3, "P"), (4, "P"), (3, "F"), (4, "F")):
            for n in (1, 2):
                for T in (.53, .55, .57):
                    for RK in (3, 5): cfgs.append(mk8(f"{app}|{size}{kind}x{n}|T{T}|RK{RK}", "ud_excl", [S_(size, kind, n, T, RK, "sr", "b2", "nonreg")], "indep", ex=app))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    res = R8.par8(cfgs); win = M["flag"]; rows = []
    for c, r in sorted(res, key=lambda t: t[0]["name"]):
        app, st, T, RK = c["name"].split("|"); size = int(st[0]); kind = st[1]
        for pricing in (("sleeper-table", "own-mult") if app == "sleeper" else ("PP-flex-proxy",)):
            p = np.zeros(len(G)); s = np.zeros(len(G))
            for rr in r["recs"]:
                _, si, sz, kd, won, void, mm, own, side, _l = rr
                if not win[rr[0]] or any(o is None for o in own): continue
                if app == "sleeper": p[rr[0]] += R9.sl_net(kd, sz, won, void, own, pricing == "own-mult")
                else: p[rr[0]] += R8.rec_pr("PP", rr)
                s[rr[0]] += 1
            ns = int(s.sum())
            if ns < 15: continue
            rows.append((app, st, T, RK, pricing, ns, 100 * p.sum() / ns, p, s))
    for app in ("sleeper", "fliff"):
        for st in ("2Px1", "3Px1", "4Px1", "3Fx1", "4Fx1", "2Px2", "3Px2", "4Px2", "3Fx2", "4Fx2"):
            L = [x for x in rows if x[0] == app and x[1] == st]
            for pricing in sorted(set(x[4] for x in L)):
                Lp = [x for x in L if x[4] == pricing]
                if not Lp: continue
                pos = sum(1 for x in Lp if x[6] > 0)
                tee(f"R10|SFTAB {app} {st} [{pricing}]: cells {len(Lp)} mean ROI {np.mean([x[6] for x in Lp]):+.1f} min {min(x[6] for x in Lp):+.1f} max {max(x[6] for x in Lp):+.1f} positive {pos}/{len(Lp)} mean slips {np.mean([x[5] for x in Lp]):.0f} | builder cell T.55 RK5: " + "; ".join(f"ROI {x[6]:+.1f} n {x[5]} lose {100*np.mean(x[7][x[8]>0] < 0):.0f}% HO12-10..21 {segroi(x[7], x[8], M['HO'])[0]:+.1f}(n {segroi(x[7], x[8], M['HO'])[1]})" for x in Lp if x[2] == "T0.55" and x[3] == "RK5"))
    tee("R10|SF verdict rule: only 26/27 exists, so the both-seasons rule cannot be satisfied: everything stays SHADOW; payouts (Sleeper table LOW confidence; Fliff has no table) must be confirmed in-app before any stake")


# ------------------------------------------------------------------ STK: R9 stake / scaler confirm on extended data
def stage_STK():
    make_masks_after = None
    R9.stage_STK()


STAGES = {"ELE": stage_ELE, "LIFT": stage_LIFT, "SF": stage_SF, "STK": stage_STK}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R10|START stage {STG10} run {RUN10} DEND {DEND} procs {R8.PROCS} limit {LIMIT} npb {NPB}")
    STAGES[STG10](); tee(f"R10|DONE stage {STG10} in {time.time()-t0:.0f}s")
