#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 9 (front: slip strategy and structure), 2026-12-22.
Engine = R8 machinery (research_structure_r8 -> r7 -> r6: strict monthly WFA, real void evaluator, chain/indep pools, outcome-shuffle placebos).
Writes only nba_research.x_structure_r9_lines / _cells / _series.
Stages (env STG9):
  MP   UD prop-family map: leg-level map (prop x side x line_type) + family x line_type x side x structure x T grid, nested WFA, placebo of the grid
  PPF  PP regular-line per-prop-family grid (Power 2/3, Flex 3/4/5/6) x side x T, nested WFA
  IND  independent / marginal UD sources chained after UDB (T bands, line-type breakouts), placebo of the best
  STK  pool-depth staking, thin-day skip, confidence scaler (walk-forward) on UDB / UDBR / UDHR series
  SLR  Sleeper priced with the published Sleeper support table (All-In / Classic), fixed and own-multiplier-scaled
Env: STG9 RUN9 PROCS LIMIT DEND NPB B"""
import os, sys, collections, math, time, json
import numpy as np
import psycopg
os.environ.setdefault("DEND", "2026-12-16")
import research_structure_r8 as R8
R7, R6, R4, R = R8.R7, R8.R6, R8.R4, R8.R
S_, mk8, pnl, met8, masks8, stats_line = R8.S_, R8.mk8, R8.pnl, R8.met8, R8.masks8, R8.stats_line
STG9 = os.environ.get("STG9", "MP"); RUN9 = os.environ.get("RUN9", "r9"); LIMIT = int(os.environ.get("LIMIT", "0")); NPB = int(os.environ.get("NPB", "3"))
fm = R4.fm
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r9_lines(run text, stage text, ts timestamptz default now(), line text)")
            _wc.execute("create table if not exists nba_research.x_structure_r9_cells(run text, stage text, name text, roi double precision, h1 double precision, h2 double precision, lose double precision, run_len int, dd double precision, spd double precision, nd int, nslips int, win_roi double precision)")
        _wc.execute("insert into nba_research.x_structure_r9_lines(run,stage,line) values (%s,%s,%s)", (RUN9, STG9, msg))
    except Exception as e: print("tee-fail", e, flush=True)


def save_cells(rows):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r9_cells(run text, stage text, name text, roi double precision, h1 double precision, h2 double precision, lose double precision, run_len int, dd double precision, spd double precision, nd int, nslips int, win_roi double precision)")
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r9_cells values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)
        c.close()
    except Exception as e: print("cells-fail", e, flush=True)


def save_series(name, p, s):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r9_series(run text, name text, d date, profit double precision, staked double precision)")
        c.execute("delete from nba_research.x_structure_r9_series where run=%s and name=%s", (RUN9, name))
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r9_series values (%s,%s,%s,%s,%s)", [(RUN9, name, d, float(a), float(b)) for d, a, b in zip(R6.GDAYS, p, s) if b > 0])
        c.close()
    except Exception as e: print("series-fail", e, flush=True)


for m_ in (R8, R7, R6): m_.tee = tee
R8.save_series = save_series; R7.save_series = save_series

# ---------------------------------------------------------------- families / exclusion registry
def reg_excl(props, side, lts):
    name = f"F|{','.join(sorted(props)) if props else '*'}|{side}|{','.join(sorted(lts)) if lts else '*'}"
    if name not in R6.EXCL:
        ps = set(props) if props else None; ls = set(lts) if lts else None
        R6.EXCL[name] = lambda b, ps=ps, ls=ls, side=side: bool((ps is not None and b[1] not in ps) or (ls is not None and b[2] not in ls) or (side != "both" and b[0] != side))
    return name


FAMS_UD = {"points": ["points"], "rebounds": ["rebounds"], "assists": ["assists"], "threes": ["threes_made"], "pra": ["pra"], "pts_reb": ["pts_reb"], "pts_ast": ["pts_ast"], "reb_ast": ["reb_ast"],
           "steals": ["steals"], "blocks": ["blocks"], "stocks": ["stocks"], "turnovers": ["turnovers"], "combos": ["pra", "pts_reb", "pts_ast", "reb_ast"], "defense": ["steals", "blocks", "stocks"],
           "core4": ["points", "rebounds", "assists", "threes_made"], "ALL": None}
FAMS_PP = dict(FAMS_UD, oreb=["oreb"])
LTS_UD = {"nohi": ["regular", "lower_payout"], "reg": ["regular"], "low": ["lower_payout"], "high": ["higher_payout"]}


def cell_stats(p, s, nonpo, win):
    m = met8(p, s, nonpo)
    if not m: return None
    w = met8(p, s, win); m = dict(m); m["nsl"] = int((s * nonpo).sum()); m["win"] = (w["roi"] if w else float("nan")); return m


def run_grid(cfgs, price, nonpo, win, stage, tag=""):
    res = R8.par8(cfgs); out = {}; rows = []
    for c, r in res:
        P, S = pnl(r["recs"], len(c["sets"]), price); p, s = P.sum(0), S.sum(0); out[c["name"]] = (p, s)
        m = cell_stats(p, s, nonpo, win)
        if m: rows.append((RUN9, stage + tag, c["name"], m["roi"], m["h1"], m["h2"], m["lose"], int(m["run"]), m["dd"], m["spd"], m["nd"], m["nsl"], m["win"]))
    save_cells(rows)
    return out


def both_pos(m, minsl=40): return m is not None and m["nsl"] >= minsl and m["h1"] == m["h1"] and m["h2"] == m["h2"] and m["h1"] > 0 and m["h2"] > 0 and m["roi"] > 0


def nested_report(out, nonpo, label, filt, minsl=40):
    names = [n for n in sorted(out) if filt(n)]; days = R6.GDAYS
    if len(names) < 8: return
    P = np.array([out[n][0] * nonpo for n in names]); S = np.array([out[n][1] * nonpo for n in names])
    base = [R4.met(P[i], S[i], days) for i in range(len(names))]; base = [b for b in base if b]
    tee(f"R9|NEST universe {label} ({len(names)} cfgs, {len(base)} with bets): mean cfg ROI {np.mean([b['roi'] for b in base]):+.1f}")
    for crit in ("roi", "tstat"):
        for kk in (1, 5, 10):
            try:
                pr, sl, ev, picks, rho = R4.nested(P, S, days, list(range(len(names))), crit, kk)
                if ev.sum() < 20: continue
                e = np.where(ev)[0]; v = R4.met(pr[e], sl[e], [days[i] for i in e])
                if v: tee(f"R9|NEST   {label} crit {crit} k{kk}: {fm(v)} | rank-corr {rho:+.2f}")
            except Exception as ex: tee(f"R9|NEST err {label} {crit} {kk} {ex!r}")


# ---------------------------------------------------------------- MP: UD prop-family map
def ud_grid(fams, ltl, sides, Ts, ds):
    cfgs = []
    for fam, props in fams.items():
        for ltn, lts in ltl.items():
            for side in sides:
                ex = reg_excl(props, side, lts)
                for T in Ts:
                    cfgs.append(mk8(f"{fam}|{ltn}|{side}|2Px2|T{T}", ds, [S_(2, "P", 2, T, 5, "sr", "none", ex)]))
                    cfgs.append(mk8(f"{fam}|{ltn}|{side}|3Fx1|T{T}", ds, [S_(3, "F", 1, T, 4, "sr", "none", ex)]))
                    cfgs.append(mk8(f"{fam}|{ltn}|{side}|4Fx1|T{T}", ds, [S_(4, "F", 1, T, 3, "sr", "none", ex)]))
    return cfgs


def summarize_map(out, nonpo, win, minsl=40, title="PROPMAP"):
    cells = collections.defaultdict(dict)
    for n, (p, s) in out.items():
        t = n.split("|"); m = cell_stats(p, s, nonpo, win)
        if m: cells[(t[0], t[1], t[2], t[3])][t[4]] = m
    tee(f"R9|{title} per (family, line-type set, side, structure): plateau over T cells; both-seasons rule = ROI>0, H1>0, H2>0 in EVERY T cell and slips>={minsl}")
    best = {}
    for k, d_ in sorted(cells.items()):
        ms = list(d_.values()); allboth = all(both_pos(m, minsl) for m in ms) and len(ms) >= 2
        mean_roi = np.mean([m["roi"] for m in ms]); mn = min(m["roi"] for m in ms)
        if allboth:
            kk = (k[0], k[2]); sc = mean_roi
            if kk not in best or sc > best[kk][0]: best[kk] = (sc, k, ms)
            tee(f"R9|{title}PASS {k[0]} {k[1]} {k[2]} {k[3]}: mean ROI {mean_roi:+.1f} min {mn:+.1f} | H1 {np.mean([m['h1'] for m in ms]):+.1f} H2 {np.mean([m['h2'] for m in ms]):+.1f} | spd {np.mean([m['spd'] for m in ms]):.2f} lose {np.mean([m['lose'] for m in ms]):.0f}% run {np.mean([m['run'] for m in ms]):.0f} dd {np.mean([m['dd'] for m in ms]):.1f}u slips {np.mean([m['nsl'] for m in ms]):.0f} flagwin {np.nanmean([m['win'] for m in ms]):+.1f}")
    npass = sum(1 for k, d_ in cells.items() if all(both_pos(m, minsl) for m in d_.values()) and len(d_) >= 2)
    tee(f"R9|{title}COUNT cells-groups {len(cells)}, passing {npass} ({100*npass/max(len(cells),1):.1f}%)")
    return best, cells


def stage_MP():
    raw = R8.setup8("underdog", None, flags=False)
    R8.build_ds8("ud_none", raw, "r5hre", True, "none"); R7.set_days(); nonpo, po, win = masks8()
    # (1) leg-level map: qualified legs (WFA pool) per prop x side x line type
    for T in (.53, .55, .57):
        pool = R6.pool("ud_none", T, 5, "none", "none"); agg = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, [0, 0.0, 0], [0, 0.0, 0], set()])
        for d, C in pool.items():
            if PO0_(d): continue
            for c in C:
                if c["void"]: continue
                a = agg[(c["prop"], c["side"], c["b"][2])]; v = c["won"] * c["mm"]
                a[0] += 1; a[1] += c["won"]; a[2] += v; a[3] += c["mm"]; a[6].add(d)
                x = a[4] if c["blk"] == 1 else a[5]; x[0] += 1; x[1] += v
        tee(f"R9|LEGMAP T{T} RK5 qualified legs (WFA, regular days, voids excluded). cols: n | days | hit | mean mm | v=hit*mm (EV per 1u leg) | H1 n,v | H2 n,v")
        for k in sorted(agg, key=lambda k: -agg[k][0]):
            a = agg[k]
            if a[0] < 30: continue
            h1v = a[4][1] / a[4][0] if a[4][0] else float("nan"); h2v = a[5][1] / a[5][0] if a[5][0] else float("nan")
            tee(f"R9|LEGMAP T{T} {k[0]} {k[1]} {k[2]}: n {a[0]} d {len(a[6])} hit {a[1]/a[0]:.3f} mm {a[3]/a[0]:.3f} v {a[2]/a[0]:.3f} | H1 {a[4][0]} v {h1v:.3f} | H2 {a[5][0]} v {h2v:.3f}")
    # (2) family grid
    cfgs = ud_grid(FAMS_UD, LTS_UD, ("both", "Over", "Under"), (.55, .57), "ud_none")
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R9|MP cfgs {len(cfgs)}")
    out = run_grid(cfgs, "UD", nonpo, win, "MP")
    best, cells = summarize_map(out, nonpo, win)
    tee("R9|PROPMAPBEST best passing structure per (family, side) by mean ROI over T cells (ties: first)")
    for kk in sorted(best): 
        sc, k, ms = best[kk]; tee(f"R9|PROPMAPBEST {kk[0]} {kk[1]}: {k[1]} {k[3]}: mean ROI {sc:+.1f}, spd {np.mean([m['spd'] for m in ms]):.2f}, lose {np.mean([m['lose'] for m in ms]):.0f}%, H1/H2 {np.mean([m['h1'] for m in ms]):+.0f}/{np.mean([m['h2'] for m in ms]):+.0f}")
    for lab, f in (("all", lambda n: True), ("2P", lambda n: "|2Px2|" in n), ("3F", lambda n: "|3Fx1|" in n), ("4F", lambda n: "|4Fx1|" in n), ("nohi-ALL-both", lambda n: n.startswith("ALL|nohi|both"))):
        nested_report(out, nonpo, "UDMAP-" + lab, f)
    # (3) placebo of the grid (nohi only): fraction of cells passing both-halves rule under outcome shuffle
    real = [n for n in out if n.split("|")[1] == "nohi"]
    def stat(o, names):
        ms = [cell_stats(o[n][0], o[n][1], nonpo, win) for n in names if n in o]; ms = [m for m in ms if m]
        ok = [m for m in ms if both_pos(m)]; return len(ms), len(ok), (max(m["roi"] for m in ok) if ok else float("nan")), np.mean([m["roi"] for m in ms])
    r_ = stat(out, real); tee(f"R9|MPPB real nohi grid: cells with bets {r_[0]}, both-halves-positive {r_[1]} ({100*r_[1]/max(r_[0],1):.1f}%), best ROI among them {r_[2]:+.1f}, mean ROI {r_[3]:+.1f}")
    pcfg = [c for c in cfgs if c["name"].split("|")[1] == "nohi"]
    for seed in range(1, NPB + 1):
        R8.build_ds8(f"pbm{seed}", raw, "r5hre", True, "none", shuffle=seed); R7.set_days()
        pc = [dict(c, ds=f"pbm{seed}") for c in pcfg]; o = run_grid(pc, "UD", nonpo, win, "MPPB", f"{seed}")
        s_ = stat(o, [c["name"] for c in pc]); tee(f"R9|MPPB seed {seed}: cells {s_[0]}, both-halves-positive {s_[1]} ({100*s_[1]/max(s_[0],1):.1f}%), best ROI {s_[2]:+.1f}, mean {s_[3]:+.1f}")
        R6.DS.pop(f"pbm{seed}", None); R6.PC.clear()


def PO0_(d): return R8.PO0 <= d <= R8.PO1


# ---------------------------------------------------------------- PPF: PP per family
def stage_PPF():
    raw = R8.setup8("prizepicks", ["regular"])
    R8.build_ds8("pp_excl", raw, "r5hre", True, "none"); R7.set_days(); nonpo, po, win = masks8()
    structs = [(2, "P", 2, 5), (3, "P", 3, 5), (3, "F", 3, 5), (4, "F", 3, 5), (5, "F", 3, 5), (6, "F", 3, 5)]
    cfgs = []
    for fam, props in FAMS_PP.items():
        for side in ("both", "Over", "Under"):
            ex = reg_excl(props, side, None)
            for T in (.53, .55, .57, .59):
                for size, kind, n, RK in structs:
                    cfgs.append(mk8(f"{fam}|all|{side}|{size}{kind}x{n}|T{T}", "pp_excl", [S_(size, kind, n, T, RK, "hre", "b2", ex)]))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R9|PPF cfgs {len(cfgs)}"); out = run_grid(cfgs, "PP", nonpo, win, "PPF")
    best, cells = summarize_map(out, nonpo, win, minsl=40, title="PPMAP")
    for kk in sorted(best):
        sc, k, ms = best[kk]; tee(f"R9|PPMAPBEST {kk[0]} {kk[1]}: {k[3]}: mean ROI {sc:+.1f}, spd {np.mean([m['spd'] for m in ms]):.2f}, lose {np.mean([m['lose'] for m in ms]):.0f}%, dd {np.mean([m['dd'] for m in ms]):.0f}u")
    for lab, f in (("all", lambda n: True), ("3P", lambda n: "|3Px3|" in n), ("3F4F", lambda n: "|3Fx3|" in n or "|4Fx3|" in n), ("5F6F", lambda n: "|5Fx3|" in n or "|6Fx3|" in n), ("ALL-family", lambda n: n.startswith("ALL|"))):
        nested_report(out, nonpo, "PPMAP-" + lab, f)


# ---------------------------------------------------------------- IND: independent / marginal UD sources after UDB
def udb_sets(T=.55, key="sr"): return [S_(2, "P", 2, T, 5, key, "none", "hi"), S_(4, "F", 1, T, 3, key, "none", "hi")]


def ind_cands():
    X = {}
    for T in (.50, .52, .53, .54):
        for RK in (5, 6, 7):
            for n in (1, 2, 3):
                X[f"2P nohi x{n} RK{RK} T{T}"] = [S_(2, "P", n, T, RK, "sr", "none", "hi")]
    for T in (.52, .54):
        for RK in (3, 5):
            X[f"4F nohi x2 RK{RK} T{T}"] = [S_(4, "F", 2, T, RK, "sr", "none", "hi")]
        X[f"3F nohi x2 RK4 T{T}"] = [S_(3, "F", 2, T, 4, "sr", "none", "hi")]
    for ltn in ("reg", "low", "high"):
        for side in ("both", "Over", "Under"):
            ex = reg_excl(None, side, {"reg": ["regular"], "low": ["lower_payout"], "high": ["higher_payout"]}[ltn])
            for T in (.52, .54, .56):
                X[f"2P {ltn}-{side} x2 RK5 T{T}"] = [S_(2, "P", 2, T, 5, "sr", "none", ex)]
                X[f"3F {ltn}-{side} x1 RK4 T{T}"] = [S_(3, "F", 1, T, 4, "sr", "none", ex)]
                X[f"4F {ltn}-{side} x1 RK3 T{T}"] = [S_(4, "F", 1, T, 3, "sr", "none", ex)]
    return X


def stage_IND():
    raw = R8.setup8("underdog", None, flags=True)
    R8.build_ds8("ud_none", raw, "r5hre", True, "none"); R8.build_ds8("ud_rank", raw, "r5hre", True, "rank"); R7.set_days(); nonpo, po, win = masks8()
    X = ind_cands(); cfgs = [mk8("BASE", "ud_none", udb_sets(), "chain"), mk8("BASER", "ud_rank", udb_sets(), "chain")]
    for nme, sets in X.items():
        cfgs.append(mk8("X|" + nme, "ud_none", udb_sets() + sets, "chain")); cfgs.append(mk8("XR|" + nme, "ud_rank", udb_sets() + sets, "chain"))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R9|IND cfgs {len(cfgs)}"); res = R8.par8(cfgs); R_ = {}
    for c, r in res:
        P, S = pnl(r["recs"], len(c["sets"]), "UD"); R_[c["name"]] = (P, S)
    base, baseR = R_.get("BASE"), R_.get("BASER")
    if base: tee(f"R9|INDBASE UDB all-legs regular days {stats_line(met8(base[0].sum(0), base[1].sum(0), nonpo))}")
    if baseR: tee(f"R9|INDBASE UDB placeable-rank flag window {stats_line(met8(baseR[0].sum(0), baseR[1].sum(0), win))}; all-legs same window {stats_line(met8(base[0].sum(0), base[1].sum(0), win))}")
    rows = []; tab = []
    for nme in X:
        a = R_.get("X|" + nme); b = R_.get("XR|" + nme)
        if not a: continue
        Px, Sx = a[0][2:].sum(0), a[1][2:].sum(0); v = met8(Px, Sx, nonpo); w = met8(Px, Sx, win)
        wr = met8(b[0][2:].sum(0), b[1][2:].sum(0), win) if b else None
        comb = met8(a[0].sum(0), a[1].sum(0), nonpo)
        nsl = int((Sx * nonpo).sum()); tab.append((nme, v, w, wr, comb, nsl))
        tee(f"R9|INDTAB {nme}: MARGINAL {stats_line(v)} slips {nsl} | flagwin all {stats_line(w)} | flagwin placeable {stats_line(wr)} | UDB+X {stats_line(comb)}")
        if v: rows.append((RUN9, "IND", nme, v["roi"], v["h1"], v["h2"], v["lose"], int(v["run"]), v["dd"], v["spd"], v["nd"], nsl, (w["roi"] if w else float("nan"))))
    save_cells(rows)
    ok = [t for t in tab if t[1] and both_pos(dict(t[1], nsl=t[5]), 60)]
    tee(f"R9|INDPASS marginal sources positive in both halves with >=60 slips: {len(ok)} of {len(tab)}")
    for t in sorted(ok, key=lambda t: -t[1]["roi"])[:25]:
        tee(f"R9|INDPASS {t[0]}: {stats_line(t[1])} slips {t[5]} | placeable flagwin {stats_line(t[3])}")
    pick = [t[0] for t in sorted(ok, key=lambda t: -t[1]["roi"])[:6]]
    if pick:
        R8.RAW8_PB = raw; R8.PB_CFGS = [("BASE", udb_sets(), "chain", 0)] + [(n, udb_sets() + X[n], "chain", 2) for n in pick]
        tee(f"R9|INDPB placebo seeds {NPB} for {len(pick)} top marginal sources")
        from multiprocessing import Pool
        with Pool(min(R8.PROCS, 3)) as pl: outs = pl.map(R8.pb_worker, list(range(1, NPB + 1)))
        for j, item in enumerate(R8.PB_CFGS):
            vals = [o[j] for o in outs if o and o[j] is not None]
            if item[0] == "BASE": real = met8(base[0].sum(0), base[1].sum(0), nonpo)["roi"]
            else:
                a = R_["X|" + item[0]]; real = met8(a[0][2:].sum(0), a[1][2:].sum(0), nonpo)["roi"]
            if vals: tee(f"R9|INDPB {item[0]}: real ROI {real:+.1f} | placebo n {len(vals)} mean {np.mean(vals):+.1f} sd {np.std(vals):.1f} p95 {np.percentile(vals,95):+.1f} max {np.max(vals):+.1f} | real percentile {100*np.mean([v <= real for v in vals]):.0f}%")


# ---------------------------------------------------------------- STK: staking / skip / confidence (walk-forward)
STKW = int(os.environ.get("STKW", "0"))


def wf_pct(x, bet, minh=20):
    out = np.full(len(x), np.nan); hist = []
    for t in range(len(x)):
        if bet[t]:
            if len(hist) >= minh:
                h = np.array(hist[-STKW:] if STKW else hist); out[t] = (np.sum(h < x[t]) + .5 * np.sum(h == x[t])) / len(h)
            hist.append(x[t])
    return out


def series_stats(pd_, mask):
    """pd_: daily profit in units (already stake-weighted); returns total, max drawdown, longest drought (days below high-water), losing-day share"""
    x = pd_[mask]; cs = np.cumsum(x); hw = np.maximum.accumulate(np.maximum(cs, 0)); dd = float((hw - cs).max()) if len(cs) else 0.0
    dr = cur = 0
    for c_, h_ in zip(cs, hw):
        cur = cur + 1 if c_ < h_ else 0; dr = max(dr, cur)
    return float(x.sum()), dd, dr


def mc_dd(pd_, mask, H=100, B=3000, blk=7, seed=11):
    x = pd_[mask]; n = len(x); rng = np.random.default_rng(seed); nb = int(math.ceil(H / blk)); dds = np.zeros(B); fin = np.zeros(B)
    for b in range(B):
        st = rng.integers(0, n, nb); ix = np.concatenate([(np.arange(blk) + q) % n for q in st])[:H]; cs = np.cumsum(x[ix]); hw = np.maximum.accumulate(np.maximum(cs, 0)); dds[b] = (hw - cs).max(); fin[b] = cs[-1]
    return float(np.percentile(dds, 50)), float(np.percentile(dds, 95)), float((fin < 0).mean())


def boot_diff(a, b, mask, B=3000, blk=7, seed=5):
    """paired block bootstrap of total(a) - total(b) over days in mask"""
    x = (a - b)[mask]; n = len(x); rng = np.random.default_rng(seed); nb = int(math.ceil(n / blk)); d = np.zeros(B)
    for i in range(B):
        st = rng.integers(0, n, nb); ix = np.concatenate([(np.arange(blk) + q) % n for q in st])[:n]; d[i] = x[ix].sum()
    return float(x.sum()), float(np.percentile(d, 5)), float(np.percentile(d, 95)), float((d > 0).mean())


def spearman(x, y):
    rx = np.argsort(np.argsort(x)); ry = np.argsort(np.argsort(y))
    return float(np.corrcoef(rx, ry)[0, 1]) if len(x) > 3 else float("nan")


def day_feats(ds, T=.55, RK=5):
    pl = R6.pool(ds, T, RK, "none", "hi"); G = R6.GDAYS; n = len(G); dep = np.zeros(n); hre = np.zeros(n); mm = np.zeros(n); pv = np.zeros(n)
    for i, d in enumerate(G):
        C = pl.get(d)
        if C: dep[i] = len(C); hre[i] = np.mean([c["hre"] for c in C]); mm[i] = np.mean([c["mm"] for c in C]); pv[i] = np.mean([c["pv"] for c in C])
    return dep, hre, mm, pv


def stage_STK():
    raw = R8.setup8("underdog", None, flags=True)
    R8.build_ds8("ud_none", raw, "r5hre", True, "none"); R8.build_ds8("ud_rank", raw, "r5hre", True, "rank"); R7.set_days(); nonpo, po, win = masks8()
    SETS = {"UDB": ("ud_none", udb_sets(.55, "sr")), "UDH": ("ud_none", udb_sets(.55, "rav_hand_shr")), "UDBR": ("ud_rank", udb_sets(.55, "sr")), "UDHR": ("ud_rank", udb_sets(.55, "rav_hand_shr"))}
    res = R8.par8([mk8(k, v[0], v[1], "chain") for k, v in SETS.items()]); byn = {c["name"]: r for c, r in res}
    for nm, (dsn, sets) in SETS.items():
        P, S = pnl(byn[nm]["recs"], len(sets), "UD"); p, s = P.sum(0), S.sum(0); save_series("STK_" + nm, p, s)
        bet = (s > 0) & nonpo; mask = bet
        dep, hre, mm, pv = day_feats(dsn); feats = {"depth": dep, "mean_hre": hre, "mean_mm": mm, "mean_prior": pv}
        pct = {k: wf_pct(v, bet) for k, v in feats.items()}
        tee(f"R9|STK ===== {nm}: base {stats_line(met8(p, s, nonpo))}; qualified-leg depth mean {dep[bet].mean():.1f} median {np.median(dep[bet]):.0f} (hre {hre[bet].mean():.4f}, mm {mm[bet].mean():.3f})")
        # correlation of day ROI with each feature (and walk-forward percentile)
        dayroi = np.where(s > 0, p / np.maximum(s, 1), 0.0)
        for k, v in feats.items():
            rho = spearman(v[bet], dayroi[bet]); 
            rng = np.random.default_rng(3); idx = np.where(bet)[0]; nb = int(math.ceil(len(idx) / 7)); rs = []
            for _ in range(1000):
                st = rng.integers(0, len(idx), nb); ix = idx[np.concatenate([(np.arange(7) + q) % len(idx) for q in st])[:len(idx)]]; rs.append(spearman(v[ix], dayroi[ix]))
            tee(f"R9|STKCORR {nm} feature {k}: Spearman(feature, day ROI per slip) {rho:+.3f} boot90 [{np.percentile(rs,5):+.3f},{np.percentile(rs,95):+.3f}]")
            ok = bet & ~np.isnan(pct[k])
            q = np.floor(pct[k][ok] * 3).clip(0, 2)
            for z, lab in enumerate(("low", "mid", "high")):
                mz = ok.copy(); mz[ok] = (q == z)
                if s[mz].sum() > 0: tee(f"R9|STKTERC {nm} {k} wf-tercile {lab}: days {int(mz.sum())}, slips {int(s[mz].sum())}, ROI {100*p[mz].sum()/s[mz].sum():+.1f}")
        mo_ = np.array([d.year * 100 + d.month for d in R6.GDAYS])
        tee(f"R9|STKMONTH {nm}: " + " | ".join(f"{m_}: bet {int((bet&(mo_==m_)).sum())}d depth {dep[bet&(mo_==m_)].mean():.1f} ROI {100*p[bet&(mo_==m_)].sum()/max(s[bet&(mo_==m_)].sum(),1):+.0f}" for m_ in np.unique(mo_[bet])))
        # staking rules
        def eval_stake(label, st):
            st = np.where(bet, st, 0.0); pd_ = st * p; sd = st * s; avg = sd.sum() / max(s[bet].sum(), 1); roi = 100 * pd_.sum() / max(sd.sum(), 1e-9)
            flat = np.where(bet, avg, 0.0) * p
            tot_, dd_, dr_ = series_stats(pd_, bet); ftot, fdd, fdr = series_stats(flat, bet)
            diff, lo, hi, pp = boot_diff(pd_, flat, bet)
            m50, m95, pneg = mc_dd(pd_, bet); fm50, fm95, fpneg = mc_dd(flat, bet)
            tee(f"R9|STKRULE {nm} {label}: avg stake {avg:.3f}u | ROI {roi:+.1f} (flat-matched {100*p[bet].sum()/s[bet].sum():+.1f}) | profit {tot_:+.1f}u vs flat {ftot:+.1f}u -> diff {diff:+.1f}u boot90 [{lo:+.1f},{hi:+.1f}] P>0 {pp:.2f} | DD {dd_:.1f}u vs {fdd:.1f}u, drought {dr_} vs {fdr}d | MC100 DD p95 {m95:.1f}u vs {fm95:.1f}u, P(<0) {100*pneg:.0f}% vs {100*fpneg:.0f}%")
        pdp = pct["depth"]
        eval_stake("flat .3", np.full(len(p), .3))
        eval_stake("depth>=median .5 else .3", np.where(np.nan_to_num(pdp, nan=0.0) >= .5, .5, .3))
        eval_stake("depth<median .5 else .3 (inverse control)", np.where(np.nan_to_num(pdp, nan=1.0) < .5, .5, .3))
        for k in feats:
            c = pct[k]; m = np.clip(.6 + .9 * np.nan_to_num(c, nan=4 / 9), .6, 1.5)  # nan -> multiplier 1.0
            eval_stake(f"scaler x[.6,1.5] by {k}", .3 * m)
        cc = np.nanmean(np.vstack([pct["depth"], pct["mean_hre"], pct["mean_mm"]]), axis=0); m = np.clip(.6 + .9 * np.nan_to_num(cc, nan=.4 / .9), .6, 1.5)
        eval_stake("scaler composite(depth,hre,mm)", .3 * m)
        # skip rules
        base_tot = p[bet].sum(); base_s = s[bet].sum()
        for q_ in (.1, .2, .3, .4):
            skip = bet & (np.nan_to_num(pdp, nan=1.0) < q_); keep = bet & ~skip
            if keep.sum() < 20: continue
            scale = base_s / max(s[keep].sum(), 1); sk_p = p * keep * scale
            tot_, dd_, dr_ = series_stats(sk_p, bet); btot, bdd, bdr = series_stats(p * bet, bet)
            diff, lo, hi, pp = boot_diff(sk_p, p * bet, bet)
            months = np.array([d.year * 100 + d.month for d in R6.GDAYS]); rngp = np.random.default_rng(7); vals = []
            for _ in range(2000):
                kp = np.zeros(len(p), bool)
                for mo in np.unique(months[bet]):
                    ii = np.where(bet & (months == mo))[0]; nk = int((keep & (months == mo)).sum())
                    if nk: kp[rngp.choice(ii, nk, replace=False)] = True
                vals.append(100 * p[kp].sum() / max(s[kp].sum(), 1))
            realk = 100 * p[keep].sum() / s[keep].sum()
            tee(f"R9|STKSKIPPB {nm} q{int(100*q_)}: kept ROI {realk:+.1f} vs random same-month-count day selection mean {np.mean(vals):+.1f} sd {np.std(vals):.1f} p95 {np.percentile(vals,95):+.1f} | real percentile {100*np.mean([v <= realk for v in vals]):.0f}% | kept days by month " + " ".join(f"{mo}:{int((keep&(months==mo)).sum())}/{int((bet&(months==mo)).sum())}" for mo in np.unique(months[bet])))
            tee(f"R9|STKSKIP {nm} skip depth<{int(100*q_)}th wf-pct: skipped days {int(skip.sum())}/{int(bet.sum())} ({100*s[skip].sum()/max(base_s,1):.0f}% of slips) | ROI kept {100*p[keep].sum()/s[keep].sum():+.1f} vs all {100*base_tot/base_s:+.1f} | skipped-days ROI {100*p[skip].sum()/max(s[skip].sum(),1):+.1f} | stake-matched profit {tot_:+.1f}u vs {btot:+.1f}u diff {diff:+.1f}u boot90 [{lo:+.1f},{hi:+.1f}] P>0 {pp:.2f} | DD {dd_:.1f} vs {bdd:.1f}u")


# ---------------------------------------------------------------- SLR: Sleeper priced with its published support table
SL_ALLIN = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 35.0}
SL_CLASSIC = {2: {2: 2.0, 1: .5}, 3: {3: 3.0, 2: 1.0}, 4: {4: 5.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0}, 6: {6: 20.0, 5: 2.5}}


def sl_net(kind, size, won, void, own, scaled, ref=1.808):
    alive = [not v for v in void]; n2 = sum(alive)
    if n2 < 2: return 0.0
    w = [x for x, a in zip(won, alive) if a]; o = [x for x, a in zip(own, alive) if a]; h = int(sum(w))
    g = (SL_ALLIN[n2] if h == n2 else 0.0) if kind == "P" else SL_CLASSIC[n2].get(h, 0.0)
    if scaled and g > 0:
        ratio = 1.0
        for ww, oo in zip(w, o):
            if ww and oo: ratio *= (oo * 1.7857) / ref
        g *= ratio
    return g - 1.0


def stage_SLR():
    raw = R8.setup8("underdog", None, exist=True)
    R8.build_ds8("ud_excl", raw, "r5hre", True, "none"); R7.set_days(); nonpo, po, win = masks8()
    cfgs = []
    for size in (2, 3, 4, 5, 6):
        for kind in (("P", "F") if size >= 3 else ("P",)):
            for T in (.53, .55, .57):
                for RK in (3, 5):
                    for n in (1, 3):
                        cfgs.append(mk8(f"sleeper|{size}{kind}x{n}|T{T}|RK{RK}", "ud_excl", [S_(size, kind, n, T, RK, "sr", "b2", "nonreg")], ex="sleeper"))
    tee(f"R9|SLR cfgs {len(cfgs)}"); res = R8.par8(cfgs); G = R6.GDAYS; ng = int(win.sum())
    tee(f"R9|SLR window {ng} days (own Sleeper board existence, 26/27 only); table = Sleeper support 'sleeperpicks-basics' (All-In 3/6/10/20/35; Classic 2:2/.5 3:3/1 4:5/1.5 5:10/2 6:20/2.5); void 2-pick refund, 3+ re-priced")
    rows = []
    for c, r in sorted(res, key=lambda t: t[0]["name"]):
        t = c["name"].split("|")
        for scaled in (0, 1):
            p = np.zeros(len(G)); s = np.zeros(len(G))
            for rr in r["recs"]:
                _, si, size, kind, won, void, mm, own, side, _l = rr
                if any(o is None for o in own): continue
                if win[rr[0]]: p[rr[0]] += sl_net(kind, size, won, void, own, scaled); s[rr[0]] += 1
            ns = int(s.sum())
            if ns < 15: continue
            roi = 100 * p.sum() / ns; mt = met8(p, s, win)
            rows.append((t[1], t[2], t[3], scaled, ns, roi, mt))
    for k in sorted(set((r[0], r[3]) for r in rows)):
        L = [r for r in rows if (r[0], r[3]) == k]
        tee(f"R9|SLRTAB {k[0]} {'own-mult scaled' if k[1] else 'fixed table'}: cells {len(L)} mean ROI {np.mean([r[5] for r in L]):+.1f} min {min(r[5] for r in L):+.1f} max {max(r[5] for r in L):+.1f} | pos cells {sum(r[5]>0 for r in L)}/{len(L)} | mean slips {np.mean([r[4] for r in L]):.0f} | builder cell(T.55 RK5 x3): " + "; ".join(f"{stats_line(r[6])}" for r in L if r[1] == "T0.55" and r[2] == "RK5" and r[0].endswith("x3")))


# ---------------------------------------------------------------- ELE: owner election table
def mc2(p, sl, mask, stake, hc, H=100, B=3000, blk=7, seed=13):
    m = mask & (sl > 0); x = (p[m] - hc * sl[m]) * stake; n = len(x); rng = np.random.default_rng(seed); nb = int(math.ceil(H / blk)); dd = np.zeros(B); dr = np.zeros(B); fin = np.zeros(B); ls = np.zeros(B)
    for b in range(B):
        st = rng.integers(0, n, nb); ix = np.concatenate([(np.arange(blk) + q) % n for q in st])[:H]; y = x[ix]; cs = np.cumsum(y); hw = np.maximum.accumulate(np.maximum(cs, 0)); dd[b] = (hw - cs).max(); fin[b] = cs[-1]
        cur = mx = 0
        for c_, h_ in zip(cs, hw):
            cur = cur + 1 if c_ < h_ else 0; mx = max(mx, cur)
        dr[b] = mx; cur = mx2 = 0
        for v in y:
            cur = cur + 1 if v < 0 else 0; mx2 = max(mx2, cur)
        ls[b] = mx2
    return dict(dd50=float(np.percentile(dd, 50)), dd95=float(np.percentile(dd, 95)), dr95=float(np.percentile(dr, 95)), ls95=float(np.percentile(ls, 95)), pneg=float((fin < 0).mean()), med=float(np.median(fin)))


def stage_ELE():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    R6.TEAM = {}; R6.TEAM["ex"], R6.TEAM["per"] = R7.load_team7(conn); R7.load_game_map(conn)
    rawu, _ = R8.load_raw8(conn, "underdog", None); rawp, _ = R8.load_raw8(conn, "prizepicks", ["regular"]); R8.load_flags(conn); conn.close()
    R8.build_ds8("ud_none", rawu, "r5hre", True, "none"); R8.build_ds8("ud_rank", rawu, "r5hre", True, "rank"); R8.build_ds8("pp_excl", rawp, "r5hre", True, "none"); R7.set_days(); nonpo, po, win = masks8()
    exTh = reg_excl(["threes_made"], "both", ["regular", "lower_payout"]); exDf = reg_excl(["steals", "blocks", "stocks"], "both", ["regular", "lower_payout"]); exCb = reg_excl(["points", "rebounds", "assists", "threes_made"], "Under", ["regular", "lower_payout"])
    C = {
        "UDBR": ("ud_rank", udb_sets(.55, "sr"), "chain", "UD"),
        "UDHR": ("ud_rank", udb_sets(.55, "rav_hand_shr"), "chain", "UD"),
        "UDBR+4Fx2": ("ud_rank", udb_sets(.55, "sr") + [S_(4, "F", 2, .54, 3, "sr", "none", "hi")], "chain", "UD"),
        "UD-threes-2Px2": ("ud_none", [S_(2, "P", 2, .55, 5, "sr", "none", exTh)], "indep", "UD"),
        "UD-defense-2Px2": ("ud_none", [S_(2, "P", 2, .55, 5, "sr", "none", exDf)], "indep", "UD"),
        "UD-core4Under-2Px2": ("ud_none", [S_(2, "P", 2, .55, 5, "sr", "none", exCb)], "indep", "UD"),
        "PP4Fx3-T57": ("pp_excl", [S_(4, "F", 3, .57, 5, "hre", "b2", "none")], "indep", "PP"),
        "PP5Fx3-T57": ("pp_excl", [S_(5, "F", 3, .57, 5, "hre", "b2", "none")], "indep", "PP"),
        "PP3Px3-T57": ("pp_excl", [S_(3, "P", 3, .57, 5, "hre", "b2", "none")], "indep", "PP"),
        "PP6Fx3-T57": ("pp_excl", [S_(6, "F", 3, .57, 5, "hre", "b2", "none")], "indep", "PP"),
    }
    res = R8.par8([mk8(k, v[0], v[1], v[2]) for k, v in C.items()]); byn = {c["name"]: r for c, r in res}; G = R6.GDAYS; ix = {str(d): i for i, d in enumerate(G)}
    series = {}; slips = []
    for k, v in C.items():
        r = byn[k]; P, S = pnl(r["recs"], len(v[1]), v[3]); series[k] = (P.sum(0), S.sum(0))
        for rr in r["recs"]:
            d = G[rr[0]]; legs = rr[9]; slips.append(dict(d=str(d), set=k, pr=R8.rec_pr(v[3], rr), legs=legs, game=[R7.GAME.get((l[0], d)) or f"{d}-{l[4]}" for l in legs]))
    byday = collections.defaultdict(list)
    for k_ in slips: byday[k_["d"]].append(k_)

    def caps(sub, cap, order):
        pcap, lcap, gcap = cap; P = np.zeros(len(G)); S = np.zeros(len(G)); pr_ = {n: i for i, n in enumerate(order)}
        for d, L in byday.items():
            pc = collections.Counter(); lc = collections.Counter(); gc = collections.Counter()
            for k_ in sorted([x for x in L if x["set"] in sub], key=lambda k_: pr_[k_["set"]]):
                pids = [l[0] for l in k_["legs"]]; lk = [(l[0], l[1], l[2]) for l in k_["legs"]]; gm = set(k_["game"])
                if any(pc[x] + 1 > pcap for x in pids) or any(lc[x] + 1 > lcap for x in lk) or any(gc[x] + 1 > gcap for x in gm): continue
                for x in pids: pc[x] += 1
                for x in lk: lc[x] += 1
                for x in gm: gc[x] += 1
                P[ix[d]] += k_["pr"]; S[ix[d]] += 1
        return P, S
    ordr = list(C)
    for nm, sub in (("UDBR+UDHR P3L2G6", ["UDBR", "UDHR"]), ("UDBR+UDHR+UD-threes P3L2G6", ["UDBR", "UDHR", "UD-threes-2Px2"]), ("UDBR+UDHR+PP4Fx3-T57 P3L2G6", ["UDBR", "UDHR", "PP4Fx3-T57"]),
                    ("UDBR+UDHR+UDBR4Fx2 P3L2G6", ["UDBR", "UDHR", "UDBR+4Fx2"]), ("UDBR+UDHR+PP4F+PP5F P3L2G6", ["UDBR", "UDHR", "PP4Fx3-T57", "PP5Fx3-T57"])):
        series[nm] = caps(set(sub), (3, 2, 6), ordr)
    tee("R9|ELE election table. regular days (playoffs skipped), 1u/slip raw ROI; deflated = ROI minus 8 pts (haircut 0.08u per slip); boot90 = 7-day block bootstrap 90% CI of ROI; MC = 100-day block bootstrap at the stated stake, raw / haircut 8 pts")
    for nm, (p, s) in series.items():
        save_series("ELE_" + nm.replace(" ", "_"), p, s)
        m = met8(p, s, nonpo); wm = met8(p, s, win)
        if not m: tee(f"R9|ELE {nm}: no bets"); continue
        lo, hi, dd95 = R7.boot7(p * nonpo, s * nonpo)
        mc = {(st, hc): mc2(p, s, nonpo, st, hc) for st in (.3, .5) for hc in (0.0, .08)}
        tee(f"R9|ELE {nm}: spd {m['spd']:.2f} | ROI {m['roi']:+.1f} (H1 {m['h1']:+.1f} / H2 {m['h2']:+.1f}) deflated {m['roi']-8:+.1f} boot90 [{lo:+.1f},{hi:+.1f}] | flag-window {stats_line(wm)} | losing days {m['lose']:.0f}% longest losing-day run {int(m['run'])} (MC p95 {mc[(.3,0.0)]['ls95']:.0f}) | max DD 1u {m['dd']:.1f}u | DD p95 @0.3u raw/hc {mc[(.3,0.0)]['dd95']:.1f}/{mc[(.3,.08)]['dd95']:.1f}u @0.5u {mc[(.5,0.0)]['dd95']:.1f}/{mc[(.5,.08)]['dd95']:.1f}u | drought(below high-water) p95 {mc[(.3,0.0)]['dr95']:.0f}d (hc {mc[(.3,.08)]['dr95']:.0f}d), observed dry {int(m['dry'])}d | P(100d final<0) {100*mc[(.3,0.0)]['pneg']:.0f}% (hc {100*mc[(.3,.08)]['pneg']:.0f}%) | median 100d @0.3u {mc[(.3,0.0)]['med']:+.1f}u (hc {mc[(.3,.08)]['med']:+.1f}u)")


STAGES = {"ELE": stage_ELE, "MP": stage_MP, "PPF": stage_PPF, "IND": stage_IND, "STK": stage_STK, "SLR": stage_SLR}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R9|START stage {STG9} run {RUN9} DEND {os.environ.get('DEND')} procs {R8.PROCS} limit {LIMIT}")
    STAGES[STG9](); tee(f"R9|DONE stage {STG9} in {time.time()-t0:.0f}s")
