#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 7 (front: slip strategy and structure), 2026-12-22.
Generic faithful-replay engine (r6 machinery: strict monthly WFA qualification n>=60 both seasons pooled, veto b2, real DNP/void evaluator,
independent / chained pools) for UD, PP (regular only), Sleeper/Fliff derived-from-UD sets (own-board existence) and Betr (PP legs, measured Betr tables).
Writes only nba_research.x_structure_r7_lines / _series.
Stages (env STG): PO  postseason: playoff vs regular behaviour + builder rule (skip / exclude-from-stats / separate PO qualification)
                  PP  PrizePicks grid 2-6 Power/Flex x T x RK x key hre|sr, smoothness, nested WFA, bootstrap
                  SX  Sleeper/Fliff UD-derived Flex 3-6 under PP-Flex / UD-Flex / UD-Flex-own-mult proxies, break-even payout scale
                  BT  Betr: PP legs priced with the measured Betr tables (Perfect / Dynamic incl. all-LESS discount), break-even
                  PF  multi-app portfolio, exposure caps, Monte Carlo, slips/day vs ROI frontier
Env: STG RUN7 PROCS LIMIT DEND B"""
import os, sys, datetime as dt, collections, itertools, json, time, math
import numpy as np
from multiprocessing import Pool
import psycopg
import research_structure_r2 as R
import research_structure_r4 as R4
import research_structure_r6 as R6

D = dt.date.fromisoformat
STG = os.environ.get("STG", "PO"); RUN7 = os.environ.get("RUN7", "r7"); PROCS = int(os.environ.get("PROCS", "4")); LIMIT = int(os.environ.get("LIMIT", "0"))
BOOT = int(os.environ.get("B", "2000")); DEND = R6.DEND; WF0 = R.WF0; SPLIT = R.SPLIT; RKMAX = 7
PO0, PO1 = D("2026-04-14"), D("2026-06-30")
R6.EXCL["nonreg"] = lambda b: b[2] != "regular"
EXIST = {"sleeper": {}, "fliff": {}}
_wc = None
GAME = {}


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r7_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r7_lines(run,stage,line) values (%s,%s,%s)", (RUN7, STG, msg))
    except Exception as e: print("tee-fail", e, flush=True)


def save_series(name, p, s):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r7_series(run text, name text, d date, profit double precision, staked double precision)")
        c.execute("delete from nba_research.x_structure_r7_series where run=%s and name=%s", (RUN7, name))
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r7_series values (%s,%s,%s,%s,%s)", [(RUN7, name, d, float(a), float(b)) for d, a, b in zip(R6.GDAYS, p, s) if b > 0])
        c.close()
    except Exception as e: print("series-fail", e, flush=True)


# ------------------------------------------------------------------ data
def load_raw7(conn, app, lts, d0="2025-07-01"):
    lt_g = "" if not lts else " and line_type = any(%s)"
    prm = [app, d0, DEND] + ([list(lts)] if lts else [])
    g = conn.execute(f"""select game_date, side, prop, line_type, won, mult, hit_rate_est, hit_rate_d, replace(player_id,'nba_',''), roi_floor, score_roi, line from nba_research.legs_graded
        where app=%s and game_date>=%s::date and game_date<=%s and hit_rate_est is not null and won is not null and mult is not null{lt_g}""", prm).fetchall()
    raw = [(d, s, p, lt, float(w), float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), False, float(ln)) for d, s, p, lt, w, m, h, hd, pid, rf, sr, ln in g]
    lt_b = "" if not lts else " and b.line_type = any(%s)"
    v = conn.execute(f"""select distinct on (b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line_type, b.line) b.game_date, b.side, b.prop, b.line_type, b.mult, b.hit_rate_est, b.hit_rate_d,
        replace(b.player_id,'nba_',''), b.roi_floor, b.score_roi, b.line from nba_score.board_roi b
        where b.app=%s and b.game_date>=%s::date and b.game_date<=%s and b.hit_rate_est is not null and b.mult is not null{lt_b}
          and not exists (select 1 from nba_research.legs_graded lg where lg.app=b.app and lg.game_date=b.game_date and replace(lg.player_id,'nba_','')=replace(b.player_id,'nba_','') and lg.prop=b.prop and lg.side=b.side and lg.line_type=b.line_type and lg.line=b.line)
          and not exists (select 1 from nba_stats.player_game_log gl where replace(gl.player_id,'nba_','')=replace(b.player_id,'nba_','') and gl.game_date=b.game_date)
        order by b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line_type, b.line, b.built_at desc""", prm).fetchall()
    for d, s, p, lt, m, h, hd, pid, rf, sr, ln in v:
        raw.append((d, s, p, lt, None, float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), True, float(ln)))
    return raw, len(v)


def load_team7(conn):
    ex = {}; per = collections.defaultdict(list)
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-03-01' order by 1,2"):
        ex[(p_, g_)] = t_; per[p_].append((g_, t_))
    return ex, {p: ([x[0] for x in L], [x[1] for x in L]) for p, L in per.items()}


def load_exist(conn):
    for app in ("sleeper", "fliff"):
        for d, pid, prop, side, ln, m in conn.execute("""select distinct on (game_date, replace(player_id,'nba_',''), prop, side, line) game_date, replace(player_id,'nba_',''), prop, side, line, mult
            from nba_score.board_roi where app=%s and mult is not null order by game_date, replace(player_id,'nba_',''), prop, side, line, built_at desc""", (app,)):
            EXIST[app][(d, pid, prop, side, float(ln))] = float(m)


def make_legs7(raw, rmode, void, teamfb=True):
    grp = collections.defaultdict(list)
    for (d, s, p, lt, w, m, h, hd, pid, rf, sr, isv, ln) in raw:
        if isv and not void: continue
        mm = m / 1.7857; hq = hd if hd is not None else h
        if rmode == "builder": ka = hq * mm; kb = h * mm; ev = h * mm
        elif rmode == "r5hre": ka = kb = h; ev = h * mm
        else: raise ValueError(rmode)
        c = dict(d=d, b=(s, p, lt), pid=pid, hre=h, won=0.0 if w is None else w, void=bool(isv), mm=mm, ev=ev, rf=h if rf is None else rf, sr=h if sr is None else sr, ka=ka, kb=kb,
                 blk=2 if d >= SPLIT else 1, line=ln, po=(PO0 <= d <= PO1), side=s, prop=p)
        for a in EXIST:
            k = (d, pid, p, s, ln); c["ex_" + a] = k in EXIST[a]; c["own_" + a] = (EXIST[a][k] / 1.7857) if k in EXIST[a] else None
        grp[(d, s, p, lt)].append(c)
    legs = []
    for L in grp.values():
        for i, c in enumerate(sorted(L, key=lambda c: (-c["ka"], c["pid"]))): c["rk"] = i + 1
        for i, c in enumerate(sorted(L, key=lambda c: (-c["kb"], c["pid"]))): c["rl"] = i + 1
        for c in L:
            if min(c["rk"], c["rl"]) > RKMAX: continue
            t = R6.team_of(c["pid"], c["d"], teamfb)
            if t is None: continue
            c["team"] = t; legs.append(c)
    return legs


def finalize7(legs, statskip_po):
    legs = sorted(legs, key=lambda l: l["d"]); pk = lambda d: dt.date(d.year, d.month, 1)
    starts = sorted(set(pk(l["d"]) for l in legs if l["d"] >= WF0)); snaps = {}; cur = collections.defaultdict(lambda: [0, 0.0]); i = 0
    for s in starts:
        while i < len(legs) and legs[i]["d"] < s:
            l = legs[i]; i += 1
            if l["void"] or l["rk"] > RKMAX or (statskip_po and l["po"]): continue
            v = l["won"] * l["mm"]
            for r in range(l["rk"], RKMAX + 1):
                a = cur[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += v
        snaps[s] = {k: list(v) for k, v in cur.items()}
    byday = collections.defaultdict(list)
    for l in legs: byday[l["d"]].append(l)
    return dict(legs=legs, snaps=snaps, byday=byday, pk=pk)


def set_days():
    R6.GDAYS = sorted(set(d for A in R6.DS.values() for d in A["byday"] if WF0 <= d <= DEND)); R6.PC.clear()


# ------------------------------------------------------------------ payouts
BETR_P = {2: 3, 3: 6, 4: 10, 5: 20, 6: 35, 7: 50, 8: 100, 9: 200, 10: 300}
BETR_F = {2: {1: .5, 2: 2}, 3: {2: 1, 3: 3}, 4: {3: 1.5, 4: 6}, 5: {3: .4, 4: 2, 5: 10}, 6: {4: 1, 5: 1.5, 6: 20}, 7: {5: 1.25, 6: 2, 7: 35}, 8: {5: 1.25, 6: 1.5, 7: 2, 8: 50}}
BETR_PL = {2: 2.75, 3: 5.5, 4: 9, 5: 18, 6: 31.5}   # all-LESS Perfect (2-4 as stated: 2.75/5.5/9; 5: 18, 6: 31.5)
BETR_FL = {2: {1: .5, 2: 1.75}, 3: {2: 1, 3: 2.75}, 4: {3: 1.25, 4: 5.5}, 5: {3: .25, 4: 1.75, 5: 9}, 6: {4: 1, 5: 1.25, 6: 18}}


def pay_betr(size, kind, legs):
    h = int(sum(l["won"] for l in legs)); allless = all(l["side"] == "Under" for l in legs)
    if kind == "P":
        tab = (BETR_PL if allless and size in BETR_PL else BETR_P); return tab[size] if h == size else 0.0
    tab = (BETR_FL if allless and size in BETR_FL else BETR_F)[size]; return tab.get(h, 0.0)


def gross(price, size, kind, legs, alive):
    if all(alive):
        return pay_betr(size, kind, legs) if price == "BETR" else R.pay(price, size, kind, legs)
    sub = [l for l, a in zip(legs, alive) if a]; n2 = len(sub)
    if n2 < 2: return 1.0
    if price == "BETR":
        k2 = "P" if (kind == "F" and n2 == 2 and False) else kind
        return pay_betr(n2, k2, sub)
    return R.pay_void(price, size, kind, legs, alive)


# ------------------------------------------------------------------ evaluation
def eval7(cfg):
    ds = cfg["ds"]; A = R6.DS[ds]; sets = cfg["sets"]; GD = R6.GDAYS; nd = len(GD); ix = {d: i for i, d in enumerate(GD)}; price = cfg["price"]; mmsrc = cfg.get("mmsrc"); exa = cfg.get("ex")
    pools = [R6.pool(ds, s["T"], s["RK"], s.get("veto", "b2"), s.get("excl", "none")) for s in sets]
    P = np.zeros((len(sets), nd)); S = np.zeros((len(sets), nd)); st = np.zeros((len(sets), 4)); keep = [] if cfg.get("keep") else None
    for d in GD:
        gpc = {}; gsets = []
        for si, s in enumerate(sets):
            C = pools[si].get(d)
            if not C: continue
            if exa: C = [c for c in C if c.get("ex_" + exa)]
            if not C: continue
            if mmsrc and mmsrc.startswith("own:"): C = [dict(c, mm=c["own_" + mmsrc[4:]]) for c in C if c.get("own_" + mmsrc[4:])]
            elif mmsrc == "flat": C = [dict(c, mm=1.0) for c in C]
            Cs = R6.fill_order(C, s["key"])
            if cfg["mode"] == "chain": pc, ss = gpc, gsets
            else: pc, ss = {}, []
            for cur in R6.build_set(Cs, s["size"], s["n"], set(), pc, ss):
                size, kind = s["size"], s["kind"]; al = [not l["void"] for l in cur]
                g = gross(price, size, kind, cur, al); pr = g - 1.0
                st[si, 2] += size; st[si, 3] += size - sum(al); st[si, 0] += 1; st[si, 1] += (not all(al))
                P[si, ix[d]] += pr; S[si, ix[d]] += 1
                if keep is not None: keep.append(dict(d=str(d), si=si, size=size, kind=kind, pr=pr, legs=[(l["pid"], l["prop"], l["side"], l["line"], l["team"], l["void"]) for l in cur]))
    return dict(P=P, S=S, st=st, keep=keep)


def worker7(cfg):
    try: return (cfg, eval7(cfg))
    except Exception as e:
        import traceback; print("ERR", cfg["name"], repr(e), traceback.format_exc()[-800:], flush=True); return (cfg, None)


def par7(cfgs):
    out = []
    with Pool(PROCS) as pl:
        for i, r in enumerate(pl.imap_unordered(worker7, cfgs, chunksize=2)):
            if r[1] is not None: out.append(r)
            if (i + 1) % 100 == 0: tee(f"R7|PROG {i+1}/{len(cfgs)}")
    return out


def S_(size, kind, n, T, RK, key, veto="b2", excl="none"): return dict(size=size, kind=kind, n=n, T=T, RK=RK, key=key, veto=veto, excl=excl)
def mk(name, ds, price, sets, mode="indep", **kw): return dict(name=name, ds=ds, price=price, sets=sets, mode=mode, **kw)


def tot(res): return res["P"].sum(0), res["S"].sum(0)
def masks():
    G = R6.GDAYS; po = np.array([PO0 <= d <= PO1 for d in G]); return ~po, po, np.ones(len(G), bool)
def mt(p, s, mask): return R6.met(p, s, mask)
def fm(v): return R4.fm(v)
def line(tag, name, p, s, mask): v = mt(p, s, mask); tee(f"R7|{tag} {name}: {fm(v)}" if v else f"R7|{tag} {name}: n/a"); return v


def build_ds(name, app, raw, rmode, statskip, void=True):
    R6.DS[name] = finalize7(make_legs7(raw, rmode, void), statskip)


def boot7(p, s, B=1000, hc=0.0):
    m = s > 0; return R6.boot_ci(p[m], s[m], B=B, hc=hc)


# ------------------------------------------------------------------ analytic break-even (iid legs, p per leg)
def ev_iid(p, size, kind, price, mm=1.0):
    from math import comb
    tot_ = 0.0
    for k in range(size + 1):
        legs = [dict(won=1.0 if i < k else 0.0, mm=mm, side="Over") for i in range(size)]
        g = pay_betr(size, kind, legs) if price == "BETR" else R.pay(price, size, kind, legs)
        tot_ += comb(size, k) * p ** k * (1 - p) ** (size - k) * g
    return tot_


def be_p(size, kind, price, mm=1.0):
    lo, hi = .3, .95
    for _ in range(60):
        mid = (lo + hi) / 2
        if ev_iid(mid, size, kind, price, mm) < 1: lo = mid
        else: hi = mid
    return (lo + hi) / 2


def stage_BE():
    tee("R7|BE break-even per-leg hit probability (iid legs, standard mm=1, no voids) = leg value v needed")
    for price, structs in (("UD", [(2, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")]), ("PP", [(2, "P"), (3, "P"), (4, "P"), (5, "P"), (6, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")]),
                           ("BETR", [(2, "P"), (3, "P"), (4, "P"), (5, "P"), (6, "P"), (2, "F"), (3, "F"), (4, "F"), (5, "F"), (6, "F"), (7, "F")])):
        tee("R7|BE " + price + ": " + " | ".join(f"{z}{k} {be_p(z, k, price):.4f}" for z, k in structs))


# ------------------------------------------------------------------ main builders
def setup_app(app, lts, tags):
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    R6.TEAM = {}; R6.TEAM["ex"], R6.TEAM["per"] = load_team7(conn)
    raw, nv = load_raw7(conn, app, lts); load_exist(conn); conn.close()
    tee(f"R7|DATA {app}: graded legs {len(raw)-nv}, void board legs {nv}, days {len(set(r[0] for r in raw))}")
    return raw


def ud_refs():
    return {"UD-B 2Px2+4Fx1 T.55 sr reg+lo": [S_(2, "P", 2, .55, 5, "sr", "none", "hi"), S_(4, "F", 1, .55, 3, "sr", "none", "hi")],
            "UD-C 4Fx3 T.55 RK3 sr reg+lo": [S_(4, "F", 3, .55, 3, "sr", "none", "hi")],
            "UD-A v3.5 4Fx3 T.545 RK4 ev b2 all-lt": [S_(4, "F", 3, .545, 4, "ev", "b2", "none")]}


def pp_refs():
    return {"PP5Fx3 T.55 RK5 sr": [S_(5, "F", 3, .55, 5, "sr", "b2")], "PP5Fx3 T.55 RK5 hre": [S_(5, "F", 3, .55, 5, "hre", "b2")],
            "PP6Fx3 T.55 RK5 hre": [S_(6, "F", 3, .55, 5, "hre", "b2")], "PP3Px3 T.57 RK5 hre": [S_(3, "P", 3, .57, 5, "hre", "b2")],
            "PP4Fx3 T.55 RK5 hre": [S_(4, "F", 3, .55, 5, "hre", "b2")], "PP5Px3 T.55 RK5 hre": [S_(5, "P", 3, .55, 5, "hre", "b2")]}


# ------------------------------------------------------------------ PO
def stage_PO():
    out = {}
    for app, price, lts, refs in (("underdog", "UD", None, ud_refs()), ("prizepicks", "PP", ["regular"], pp_refs())):
        raw = setup_app(app, lts, None)
        build_ds(app + "_incl", app, raw, "r5hre", False); build_ds(app + "_excl", app, raw, "r5hre", True)
        # PO-only qualification dataset: only playoff legs (2025 playoffs from 2025-04-15 + 2026 playoffs)
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        raw25, nv25 = load_raw7(conn, app, lts, d0="2025-04-01"); conn.close()
        rawpo = [r for r in raw25 if (D("2025-04-14") <= r[0] <= D("2025-06-30")) or (PO0 <= r[0] <= PO1)]
        build_ds(app + "_poonly", app, rawpo, "r5hre", False)
        out[app] = (price, refs, len(raw) - 0)
        # descriptive: leg-level behaviour in playoffs vs regular (all legs rank<=5; pool legs after qualification)
        A = R6.DS[app + "_excl"]
        for lab, f in (("regular-season (2026 Jan-Apr13 + Jul-Dec)", lambda l: not l["po"]), ("playoffs 2026-04-14..06-30", lambda l: l["po"])):
            L = [l for l in A["legs"] if f(l) and l["rk"] <= 5 and l["d"] >= WF0]; Lg = [l for l in L if not l["void"]]; days = len(set(l["d"] for l in L))
            if L: tee(f"R7|PODESC {app} {lab}: rank<=5 legs/day {len(L)/max(days,1):.0f}, hit {np.mean([l['won'] for l in Lg]):.4f}, mean hre {np.mean([l['hre'] for l in Lg]):.4f}, mean mm {np.mean([l['mm'] for l in Lg]):.3f}, v=won*mm {np.mean([l['won']*l['mm'] for l in Lg]):.4f}, void rate {100*(len(L)-len(Lg))/len(L):.2f}% ({days} days)")
    # evaluate series for every ref in 'incl' and 'excl' datasets
    set_days(); nonpo, po, allm = masks(); cfgs = []
    for app, (price, refs, _) in out.items():
        for dsx in ("incl", "excl"):
            for lab, sets in refs.items(): cfgs.append(mk(f"{lab}|{app}_{dsx}", f"{app}_{dsx}", price, sets))
        for lab, sets in refs.items():   # PO-only qualification: T relaxed, n>=60 pooled from prior playoffs only
            cfgs.append(mk(f"{lab}|{app}_poonly", f"{app}_poonly", price, sets))
    res = par7(cfgs); byn = {c["name"]: r for c, r in res}
    for app, (price, refs, _) in out.items():
        tee(f"R7|PO ===== {app} (r5hre rank, real voids, 4 combinations; stats = qualification stats incl/excl playoff legs; H1 = Jan-Jun 2026 (25/26), H2 = Jul-Dec (26/27))")
        for lab in refs:
            for dsx in ("incl", "excl"):
                r = byn.get(f"{lab}|{app}_{dsx}")
                if r is None: continue
                p, s = tot(r)
                line("PO", f"{lab} stats-{dsx}PO eval REGULAR-SEASON days", p, s, nonpo); line("PO", f"{lab} stats-{dsx}PO eval PLAYOFF days", p, s, po); line("PO", f"{lab} stats-{dsx}PO eval ALL days", p, s, allm)
            r = byn.get(f"{lab}|{app}_poonly")
            if r is not None:
                p, s = tot(r); line("PO", f"{lab} PO-ONLY qualification (prior playoffs only) eval PLAYOFF days", p, s, po)
        # builder-rule comparison table (whole-calendar profit per rule at 1u/slip)
        for lab in refs:
            ri, re_ = byn.get(f"{lab}|{app}_incl"), byn.get(f"{lab}|{app}_excl")
            if ri is None or re_ is None: continue
            pi, si = tot(ri); pe, se = tot(re_)
            rules = {"R0 naive: stats incl PO, bet all days": (pi * allm, si * allm), "R1 skip playoff days (stats excl PO)": (pe * nonpo, se * nonpo), "R1b skip PO days but stats still incl PO": (pi * nonpo, si * nonpo),
                     "R2 bet PO days, exclude PO legs from stats": (pe, se)}
            rp = byn.get(f"{lab}|{app}_poonly")
            if rp is not None:
                pp_, sp_ = tot(rp); rules["R3 regular days R1 + PO days with PO-only qualification"] = (pe * nonpo + pp_ * po, se * nonpo + sp_ * po)
            for rn, (p, s) in rules.items():
                v = R6.met(p, s, None); tee(f"R7|PORULE {app} {lab} | {rn}: {fm(v)} | profit {p.sum():+.1f}u over {int((s>0).sum())} bet days, {int(s.sum())} slips")
            # PO days: slips/day and slips count
            tee(f"R7|POSLIPS {app} {lab}: slips/day playoff days incl-stats {si[po].sum()/max((si[po]>0).sum(),1):.2f} (bet days {(si[po]>0).sum()}/{po.sum()}), excl-stats {se[po].sum()/max((se[po]>0).sum(),1):.2f} ({(se[po]>0).sum()}/{po.sum()}); regular days {se[nonpo].sum()/max((se[nonpo]>0).sum(),1):.2f}")
    # paired difference: stats-incl vs stats-excl on the SAME regular-season days (does PO contamination hurt non-PO days?) and on all days
    for app, (price, refs, _) in out.items():
        for lab in refs:
            ri, re_ = byn.get(f"{lab}|{app}_incl"), byn.get(f"{lab}|{app}_excl")
            if ri is None or re_ is None: continue
            pi, si = tot(ri); pe, se = tot(re_)
            for mname, m in (("regular days", nonpo), ("all days", allm)):
                q = R6.paired(pi, si, pe, se, m); tee(f"R7|POPAIR {app} {lab} {mname}: stats-excl MINUS stats-incl dROI {q['d_roi']:+.1f} [{q['lo']:+.1f},{q['hi']:+.1f}] P>0 {q['p']:.2f} d profit/day {q['d_pd']:+.3f}")


# ------------------------------------------------------------------ PP
def pp_grid():
    cfgs = []
    for dsx in ("excl", "incl"):
        for size, kind in [(2, "P"), (3, "P"), (4, "P"), (5, "P"), (6, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")]:
            for n in (1, 3, 6):
                for T in (.53, .55, .57):
                    for RK in (3, 5):
                        for key in ("hre", "sr"):
                            cfgs.append(mk(f"{size}{kind}x{n}|T{T:.2f}|RK{RK}|{key}|{dsx}", f"prizepicks_{dsx}", "PP", [S_(size, kind, n, T, RK, key, "b2")]))
    return cfgs


def stage_PP():
    raw = setup_app("prizepicks", ["regular"], None)
    pp_lt = collections.Counter(r[3] for r in raw); tee(f"R7|PP line types used {dict(pp_lt)} (goblin/demon never loaded; PP builder also requires standard line in pp_board_row)")
    tee(f"R7|PP score_roi null share {np.mean([r[10] is None for r in raw]):.3f}")
    build_ds("prizepicks_incl", "prizepicks", raw, "r5hre", False); build_ds("prizepicks_excl", "prizepicks", raw, "r5hre", True); set_days()
    cfgs = pp_grid()
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R7|PP cfgs {len(cfgs)} days {len(R6.GDAYS)} {R6.GDAYS[0]}..{R6.GDAYS[-1]}")
    res = par7(cfgs); res.sort(key=lambda t: t[0]["name"]); C = [c for c, _ in res]; P = np.array([r["P"].sum(0) for _, r in res]); Sx = np.array([r["S"].sum(0) for _, r in res])
    nonpo, po, allm = masks(); days = R6.GDAYS
    np.savez_compressed("/tmp/pp_grid.npz", P=P, S=Sx)
    # summary tables for the primary protocol: stats exclude PO legs; evaluation on regular-season days; the all-days view shown beside
    rows = []
    for i, c in enumerate(C):
        a = mt(P[i], Sx[i], nonpo); b = mt(P[i], Sx[i], allm)
        if a: rows.append((i, a, b))
    nm = lambda i: C[i]["name"].split("|")
    tee("R7|PPGRID=== per structure x pool: mean over T{.53,.55,.57} x RK{3,5} x key{hre,sr} x n{1,3,6} (stats-excl-PO, regular-season eval days / all days incl playoffs)")
    g = collections.defaultdict(list)
    for i, a, b in rows:
        t = nm(i)
        if t[4] == "excl": g[t[0].split("x")[0]].append((a, b))
    for k, L in sorted(g.items()):
        tee(f"R7|PPSTRUCT {k}: mean ROI regular {np.mean([a['roi'] for a,b in L]):+.1f} (H1 {np.nanmean([a['h1'] for a,b in L]):+.1f}/H2 {np.nanmean([a['h2'] for a,b in L]):+.1f}); all-days {np.mean([b['roi'] for a,b in L if b]):+.1f}; both-halves>0 {100*np.mean([(a['h1']>0 and a['h2']>0) for a,b in L]):.0f}% of {len(L)} cfgs; spd {np.mean([a['spd'] for a,b in L]):.2f} lose {np.mean([a['lose'] for a,b in L]):.0f}% dd@1u {np.mean([a['dd'] for a,b in L]):.1f}")
    # smoothness: cell = (struct, n, key); neighbourhood = T x RK (6 cells). Criteria: all 6 ROI>0, >=5/6 both halves >0, min ROI
    cells = collections.defaultdict(dict)
    for i, a, b in rows:
        t = nm(i)
        if t[4] != "excl": continue
        cells[(t[0].split("x")[0], t[0].split("x")[1], t[3])][(t[1], t[2])] = (a, b, i)
    sm = []
    for cell, d_ in cells.items():
        if len(d_) < 6: continue
        rois = [v[0]["roi"] for v in d_.values()]; both = sum(1 for v in d_.values() if v[0]["h1"] > 0 and v[0]["h2"] > 0)
        sm.append((np.mean(rois), min(rois), sum(r > 0 for r in rois), both, cell, np.mean([v[0]["spd"] for v in d_.values()]), np.mean([v[0]["dd"] for v in d_.values()]), np.mean([v[0]["lose"] for v in d_.values()])))
    sm.sort(key=lambda x: -x[0])
    tee("R7|PPSMOOTH top 25 cells by mean ROI over the 6 (T x RK) neighbours (stats-excl-PO, regular days). cols: meanROI minROI #pos/6 #both-halves>0/6 | spd dd@1u lose")
    for m_, mn, npos, both, cell, spd, dd, lose in sm[:25]:
        tee(f"R7|PPSMOOTH {cell[0]}x{cell[1]} key {cell[2]}: mean {m_:+.1f} min {mn:+.1f} pos {npos}/6 both {both}/6 | spd {spd:.2f} dd {dd:.1f}u lose {lose:.0f}%")
    smooth_ok = [x for x in sm if x[2] == 6 and x[3] >= 5]
    tee(f"R7|PPSMOOTH cells passing 'all 6 neighbours ROI>0 and >=5/6 both halves>0': {len(smooth_ok)} of {len(sm)}: " + "; ".join(f"{x[4][0]}x{x[4][1]}/{x[4][2]} ({x[0]:+.1f})" for x in smooth_ok))
    # PP5x3 and PP6 cells explicitly
    for cell, d_ in sorted(cells.items()):
        if cell[0] in ("5F", "6F", "3P", "5P") and cell[1] in ("3",):
            tee(f"R7|PPCELL {cell}: " + " ; ".join(f"T{t[0]} RK{t[1]} {fm(v[0])}" for t, v in sorted(d_.items())))
    # playoffs-included view for the same smooth cells
    tee("R7|PPPO stats-incl-PO vs stats-excl-PO, same cell, ALL days (live naive vs rule):")
    for m_, mn, npos, both, cell, spd, dd, lose in sm[:10]:
        for dsx in ("incl", "excl"):
            L = [i for i, a, b in rows if nm(i)[0] == f"{cell[0]}x{cell[1]}" and nm(i)[3] == cell[2] and nm(i)[4] == dsx]
            pm = P[L].sum(0); sm_ = Sx[L].sum(0); tee(f"R7|PPPO {cell} stats-{dsx}: " + fm(mt(pm, sm_, allm)))
    # nested walk-forward over the PP universe (regular-season eval days only)
    Pn, Sn = P * nonpo, Sx * nonpo
    for uname, f in (("ALL excl", lambda c: c["name"].endswith("|excl")), ("hre key", lambda c: c["name"].endswith("|hre|excl")), ("sr key", lambda c: c["name"].endswith("|sr|excl")),
                     ("Flex only", lambda c: "F" in c["name"].split("|")[0] and c["name"].endswith("|excl")), ("Power only", lambda c: "P" in c["name"].split("|")[0] and c["name"].endswith("|excl")),
                     ("5-6 pick", lambda c: c["name"][0] in "56" and c["name"].endswith("|excl")), ("2-4 pick", lambda c: c["name"][0] in "234" and c["name"].endswith("|excl")),
                     ("smooth-pass cells only", lambda c: any(c["name"].split("|")[0] == f"{x[4][0]}x{x[4][1]}" and c["name"].split("|")[3] == x[4][2] and c["name"].endswith("|excl") for x in smooth_ok))):
        idx = [i for i, c in enumerate(C) if f(c)]
        if len(idx) < 5: tee(f"R7|PPNEST {uname}: universe too small ({len(idx)})"); continue
        base = [R4.met(Pn[i], Sn[i], days) for i in idx]; base = [b for b in base if b]
        tee(f"R7|PPNEST universe {uname} ({len(idx)} cfgs): mean cfg ROI {np.mean([b['roi'] for b in base]):+.1f} (random pick)")
        for crit in ("roi", "tstat"):
            for kk in (1, 5, 10):
                pr, sl, ev, picks, rho = R4.nested(Pn, Sn, days, idx, crit, kk)
                if ev.sum() < 20: continue
                e = np.where(ev)[0]; v = R4.met(pr[e], sl[e], [days[i] for i in e])
                if v: tee(f"R7|PPNEST   crit {crit} k{kk}: {fm(v)} | rank-corr {rho:+.2f} | last {C[picks[-1][1]]['name'] if picks else '-'}")
    # bootstrap + stake on top smooth cells (mean of 6 neighbours = ENS) and fixed PP5x3
    def ens(cell):
        L = [i for i, a, b in rows if nm(i)[0] == f"{cell[0]}x{cell[1]}" and nm(i)[3] == cell[2] and nm(i)[4] == "excl"]
        return P[L].mean(0) * nonpo, Sx[L].mean(0) * nonpo
    for m_, mn, npos, both, cell, spd, dd, lose in sm[:8] + [x for x in sm if x[4][0] == "5F" and x[4][1] == "3"]:
        p, s = ens(cell); lo, hi, dd95 = boot7(p, s); lo2, hi2, dd2 = boot7(p, s, hc=.08)
        tee(f"R7|PPENS {cell}: {fm(mt(p, s, nonpo))} | boot90 ROI [{lo:+.1f},{hi:+.1f}] DD95@1u {dd95:.1f}u -> stake {20/max(dd95,1e-9):.2f}u | hc8 boot90 [{lo2:+.1f},{hi2:+.1f}] DD95 {dd2:.1f}u stake {20/max(dd2,1e-9):.2f}u")
        save_series("PPENS_" + "_".join(cell), p, s)
    # goblin/demon descriptive (never used as regular lines)
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    for lt, n, hit, mult in conn.execute("select line_type, count(*), avg(won::numeric), avg(mult) from nba_research.legs_graded where app='prizepicks' and game_date>=date '2025-07-01' and won is not null group by 1 order by 1"):
        tee(f"R7|PPLT {lt}: {n} legs, hit {float(hit):.4f}, mean leg factor {float(mult):.3f}, v=hit*factor/1.7857 {float(hit)*float(mult)/1.7857:.4f}")
    conn.close()


# ------------------------------------------------------------------ SX
def stage_SX():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    R6.TEAM = {}; R6.TEAM["ex"], R6.TEAM["per"] = load_team7(conn)
    raw, nv = load_raw7(conn, "underdog", None); load_exist(conn)
    for a in EXIST:
        n_ = len(EXIST[a]); dts = sorted(set(k[0] for k in EXIST[a])); tee(f"R7|SXDATA {a} board legs {n_} on {len(dts)} days {dts[0]}..{dts[-1]}")
    conn.close(); build_ds("ud_excl", "underdog", raw, "r5hre", True); set_days()
    # how many UD-qualified legs exist on each own board
    cfgs = []
    for app in ("sleeper", "fliff"):
        for proxy, price, mmsrc in (("PPflex", "PP", None), ("UDflex", "UD", "flat"), ("UDflex-ownmult", "UD", "own:" + app)):
            for size in (3, 4, 5, 6):
                for n in (1, 3):
                    for T in (.53, .55, .57):
                        for RK in (3, 5):
                            for key in ("hre", "sr"):
                                for excl in ("nonreg", "hi"):
                                    cfgs.append(mk(f"{app}|{proxy}|{size}Fx{n}|T{T:.2f}|RK{RK}|{key}|{excl}", "ud_excl", price, [S_(size, "F", n, T, RK, key, "b2", excl)], ex=app, mmsrc=mmsrc))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R7|SX cfgs {len(cfgs)}")
    res = par7(cfgs); res.sort(key=lambda t: t[0]["name"]); days = R6.GDAYS
    win = np.array([d >= D("2026-10-20") for d in days]); nonpo, po, allm = masks()
    rows = []
    for c, r in res:
        p, s = tot(r); v = R6.met(p, s, win)
        if v and v["nd"] >= 10: rows.append((c, p, s, v))
    tee(f"R7|SX evaluable cfgs {len(rows)} of {len(res)}; evaluation window = own-board days 2026-10-20..{DEND}")
    g = collections.defaultdict(list)
    for c, p, s, v in rows: g[tuple(c["name"].split("|")[:3])].append((v, p, s))
    tee("R7|SXTAB app|proxy|structure: mean ROI over T x RK x key x excl cfgs; share cfgs >0; mean slips/day; mean days; mean break-even payout scale k* (all payouts x k* => ROI 0) and implied top-prize needed")
    TOP = {"PP": {3: 3, 4: 6, 5: 10, 6: 25}, "UD": {3: 3.25, 4: 7.2, 5: 10, 6: 25}}
    for k, L in sorted(g.items()):
        rois = [v["roi"] for v, p, s in L]; ks = [1 / (1 + v["roi"] / 100) for v, p, s in L]; size = int(k[2][0]); pr = "PP" if k[1] == "PPflex" else "UD"
        tee(f"R7|SXTAB {k[0]} {k[1]} {k[2]}: mean ROI {np.mean(rois):+.1f} | >0 {100*np.mean([r>0 for r in rois]):.0f}% of {len(L)} | spd {np.mean([v['spd'] for v,p,s in L]):.2f} | days {np.mean([v['nd'] for v,p,s in L]):.0f} | k* mean {np.mean(ks):.3f} (needs top prize {TOP[pr][size]*np.mean(ks):.2f}x vs table {TOP[pr][size]}x) | lose {np.mean([v['lose'] for v,p,s in L]):.0f}%")
    # the builder cells: SL5/FL5 T.55 RK5 sr nonreg x3
    tee("R7|SXBUILDER builder cells (5Fx3 T.55 RK5 sr nonreg) with confidence:")
    for c, p, s, v in rows:
        t = c["name"].split("|")
        if t[2] == "5Fx3" and t[3] == "T0.55" and t[4] == "RK5" and t[5] == "sr" and t[6] == "nonreg":
            lo, hi, dd = boot7(p * win, s * win); k_ = 1 / (1 + v["roi"] / 100)
            tee(f"R7|SXBUILDER {t[0]} {t[1]}: {fm(v)} | boot90 ROI [{lo:+.1f},{hi:+.1f}] DD95@1u {dd:.1f}u | break-even payout scale k*={k_:.3f}")
    # best cells and whether breakeven scale is safely below 1 (margin)
    best = sorted(rows, key=lambda x: -x[3]["roi"])[:15]
    tee("R7|SXBEST top 15 cells by ROI on own-board days (IN-SAMPLE choice, ~54 days; do not trust):")
    for c, p, s, v in best: tee(f"R7|SXBEST {c['name']}: {fm(v)} | k*={1/(1+v['roi']/100):.3f}")
    # robust breakeven requirement: distribution of ROI across cfgs per app/proxy
    for app in ("sleeper", "fliff"):
        for proxy in ("PPflex", "UDflex", "UDflex-ownmult"):
            L = [v["roi"] for c, p, s, v in rows if c["name"].startswith(f"{app}|{proxy}|")]
            if L: tee(f"R7|SXDIST {app} {proxy}: n={len(L)} ROI p10 {np.percentile(L,10):+.1f} median {np.median(L):+.1f} p90 {np.percentile(L,90):+.1f}; payout scale for median cell to break even {1/(1+np.median(L)/100):.3f}")
    # payout sensitivity: ROI of a few cells when every payout is scaled by k in {.8,.9,1.0,1.1}
    for c, p, s, v in rows:
        t = c["name"].split("|")
        if t[2] in ("3Fx3", "4Fx3", "5Fx3", "6Fx3") and t[3] == "T0.55" and t[4] == "RK5" and t[5] == "sr" and t[6] == "nonreg":
            m = win & (s > 0); sp, ss = float(p[m].sum()), float(s[m].sum())
            tee(f"R7|SXSENS {t[0]} {t[1]} {t[2]}: ROI at payout scale .80/.90/1.00/1.10/1.20 = " + " / ".join(f"{100*((1+sp/ss)*k-1):+.1f}" for k in (.8, .9, 1, 1.1, 1.2)))


# ------------------------------------------------------------------ BT
def stage_BT():
    stage_BE()
    raw = setup_app("prizepicks", ["regular"], None)
    build_ds("prizepicks_excl", "prizepicks", raw, "r5hre", True); set_days(); cfgs = []
    for size, kind in [(2, "P"), (3, "P"), (4, "P"), (5, "P"), (6, "P"), (7, "F"), (2, "F"), (3, "F"), (4, "F"), (5, "F"), (6, "F")]:
        for n in (1, 3):
            for T in (.53, .55, .57):
                for RK in (3, 5):
                    for key in ("hre", "sr"):
                        cfgs.append(mk(f"BETR|{size}{kind}x{n}|T{T:.2f}|RK{RK}|{key}", "prizepicks_excl", "BETR", [S_(size, kind, n, T, RK, key, "b2")]))
    # PP-priced twin for comparison
    for size, kind in [(5, "F"), (6, "F"), (3, "P"), (4, "F")]:
        for T in (.55, .57):
            cfgs.append(mk(f"PPTWIN|{size}{kind}x3|T{T:.2f}|RK5|hre", "prizepicks_excl", "PP", [S_(size, kind, 3, T, 5, "hre", "b2")]))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    res = par7(cfgs); res.sort(key=lambda t: t[0]["name"]); nonpo, po, allm = masks()
    g = collections.defaultdict(list)
    for c, r in res:
        p, s = tot(r); v = mt(p, s, nonpo)
        if v: g[c["name"].split("|")[1]].append((c["name"], v, p, s))
    tee("R7|BTTAB Betr (PP regular legs, measured Betr Perfect/Dynamic tables incl all-LESS discount, no Betr-board history exists): mean over T x RK x key x n")
    for k, L in sorted(g.items(), key=lambda x: x[0]):
        if k.startswith("PPTWIN"): continue
        tee(f"R7|BTTAB {k}: mean ROI {np.mean([v['roi'] for _, v, _, _ in L]):+.1f} (H1 {np.nanmean([v['h1'] for _, v, _, _ in L]):+.1f}/H2 {np.nanmean([v['h2'] for _, v, _, _ in L]):+.1f}) both>0 {100*np.mean([(v['h1']>0 and v['h2']>0) for _, v, _, _ in L]):.0f}% spd {np.mean([v['spd'] for _, v, _, _ in L]):.2f} lose {np.mean([v['lose'] for _, v, _, _ in L]):.0f}%")
    for nm_, L in sorted(g.items()):
        if nm_.startswith("PPTWIN") or nm_[:4] in ("5Fx3", "6Fx3"):
            pass
    tee("R7|BTCELL selected cells (Betr table vs same cell under PP table):")
    d_ = {c["name"]: r for c, r in res}
    for c, r in res:
        t = c["name"].split("|")
        if t[0] == "BETR" and t[1] in ("5Fx3", "6Fx3", "3Px3", "4Fx3", "5Px3") and t[3] == "RK5":
            p, s = tot(r); tee(f"R7|BTCELL {c['name']}: {fm(mt(p, s, nonpo))} | k*={1/(1+mt(p,s,nonpo)['roi']/100):.3f}")
    for c, r in res:
        if c["name"].startswith("PPTWIN"):
            p, s = tot(r); tee(f"R7|BTCELL {c['name']}: {fm(mt(p, s, nonpo))}")



def stage_POQ():
    for app, price, lts, excl in (("underdog", "UD", None, "hi"), ("prizepicks", "PP", ["regular"], "none")):
        raw = setup_app(app, lts, None); build_ds(app + "_excl", app, raw, "r5hre", True); set_days()
        for T in (.55, .57):
            pool = R6.pool(app + "_excl", T, 5, "b2", excl); nonpo, po, allm = masks()
            for lab, f in (("regular-season", lambda d: not (PO0 <= d <= PO1)), ("playoffs", lambda d: PO0 <= d <= PO1)):
                L = [c for d, C in pool.items() if f(d) for c in C]; days = len([d for d in pool if f(d)]); Lg = [c for c in L if not c["void"]]
                if not Lg: tee(f"R7|POQ {app} T{T} {lab}: no qualified legs"); continue
                tee(f"R7|POQ {app} T{T} {lab}: qualified legs/day {len(L)/max(days,1):.1f} ({days} days), hit {np.mean([c['won'] for c in Lg]):.4f}, mean hre {np.mean([c['hre'] for c in Lg]):.4f}, mean prior bucket v {np.mean([c['pv'] for c in Lg]):.4f}, realized v=won*mm {np.mean([c['won']*c['mm'] for c in Lg]):.4f}, mean mm {np.mean([c['mm'] for c in Lg]):.3f}, void {100*(len(L)-len(Lg))/len(L):.2f}%, Under share {100*np.mean([c['side']=='Under' for c in Lg]):.0f}%, n={len(Lg)}")


# ------------------------------------------------------------------ PF
NAMED = {}


def define_named(f):
    """name -> (app, ds, price, sets, extra)"""
    return NAMED


def load_game_map(conn):
    for pid, d, gid in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, game_id from nba_stats.player_game_log where game_date>=date '2026-01-01' order by 1,2"):
        GAME[(pid, d)] = gid


def stage_PF():
    comp = os.environ.get("PFSETS", "UDB,UDC,PP5F,PP6F,SL5,FL5,BETR5F").split(",")
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    R6.TEAM = {}; R6.TEAM["ex"], R6.TEAM["per"] = load_team7(conn); load_game_map(conn)
    rawu, _ = load_raw7(conn, "underdog", None); rawp, _ = load_raw7(conn, "prizepicks", ["regular"]); load_exist(conn); conn.close()
    build_ds("ud_excl", "underdog", rawu, "r5hre", True); build_ds("pp_excl", "prizepicks", rawp, "r5hre", True); set_days()
    REG = {
        "UDB": mk("UDB", "ud_excl", "UD", [S_(2, "P", 2, .55, 5, "sr", "none", "hi"), S_(4, "F", 1, .55, 3, "sr", "none", "hi")], keep=True),
        "UDC": mk("UDC", "ud_excl", "UD", [S_(4, "F", 3, .55, 3, "sr", "none", "hi")], keep=True),
        "UDH": mk("UDH", "ud_excl", "UD", [S_(2, "P", 2, .55, 5, "rav_sr_shr", "none", "hi"), S_(4, "F", 1, .55, 3, "rav_sr_shr", "none", "hi")], keep=True),
        "PP5F": mk("PP5F", "pp_excl", "PP", [S_(5, "F", 3, float(os.environ.get("PPT", ".55")), 5, os.environ.get("PPKEY", "hre"), "b2")], keep=True),
        "PP6F": mk("PP6F", "pp_excl", "PP", [S_(6, "F", 3, float(os.environ.get("PPT", ".55")), 5, os.environ.get("PPKEY", "hre"), "b2")], keep=True),
        "PP3P": mk("PP3P", "pp_excl", "PP", [S_(3, "P", 3, float(os.environ.get("PPT", ".55")), 5, os.environ.get("PPKEY", "hre"), "b2")], keep=True),
        "SL5": mk("SL5", "ud_excl", "PP", [S_(5, "F", 3, .55, 5, "sr", "b2", "nonreg")], ex="sleeper", keep=True),
        "FL5": mk("FL5", "ud_excl", "PP", [S_(5, "F", 3, .55, 5, "sr", "b2", "nonreg")], ex="fliff", keep=True),
        "BETR5F": mk("BETR5F", "pp_excl", "BETR", [S_(5, "F", 3, .55, 5, "hre", "b2")], keep=True),
    }
    cfgs = [REG[c] for c in comp if c in REG]; res = par7(cfgs); byn = {c["name"]: r for c, r in res}; days = R6.GDAYS; nonpo, po, allm = masks()
    SL = {}; allslips = []
    for c, r in res:
        p, s = tot(r); line("PFSET", c["name"], p, s, nonpo)
        for k in r["keep"]:
            k["set"] = c["name"]; allslips.append(k)
    for k in allslips:
        d = D(k["d"]); k["game"] = [GAME.get((l[0], d)) or f"{k['d']}-{l[4]}" for l in k["legs"]]
    tee(f"R7|PF total slips {len(allslips)} from {comp}")
    # exposure-capped daily portfolios (priority = order of comp; within a set by stored order)
    prio = {n: i for i, n in enumerate(comp)}
    capsets = {"nocap": (99, 99, 99), "P4L3G8": (4, 3, 8), "P3L2G6": (3, 2, 6), "P2L2G5": (2, 2, 5), "P2L1G4": (2, 1, 4)}
    byday = collections.defaultdict(list)
    for k in allslips: byday[k["d"]].append(k)
    ix = {str(d): i for i, d in enumerate(days)}; B = BOOT; rng = np.random.default_rng(11)
    out = {}
    for cn, (pcap, lcap, gcap) in capsets.items():
        P = np.zeros(len(days)); S = np.zeros(len(days)); acc_by_set = collections.Counter(); rej = 0
        for d, L in byday.items():
            L = sorted(L, key=lambda k: prio[k["set"]]); pc = collections.Counter(); lc = collections.Counter(); gc = collections.Counter()
            for k in L:
                pids = [l[0] for l in k["legs"]]; lkeys = [(l[0], l[1], l[2]) for l in k["legs"]]; games = set(k["game"])
                if any(pc[x] + 1 > pcap for x in pids) or any(lc[x] + 1 > lcap for x in lkeys) or any(gc[x] + 1 > gcap for x in games): rej += 1; continue
                for x in pids: pc[x] += 1
                for x in lkeys: lc[x] += 1
                for x in games: gc[x] += 1
                P[ix[d]] += k["pr"]; S[ix[d]] += 1; acc_by_set[k["set"]] += 1
        out[cn] = (P, S); v = mt(P, S, nonpo)
        tee(f"R7|PFCAP {cn} (player {pcap} / leg {lcap} / game {gcap}): {fm(v)} | rejected slips {rej} accepted per set {dict(acc_by_set)}")
        save_series("PF_" + cn, P, S)
    # Monte Carlo on regular-season days (7-day blocks), stakes .2/.3/.5, hc8 = 8-pt ROI haircut; H = 100 and 250 days
    def mc(P, S, stake, H, hc, B=3000):
        m = nonpo; p = P[m] * stake - hc * S[m] * stake; n = len(p); res_ = []; dds = np.zeros(B); dr = np.zeros(B); fin = np.zeros(B); runs = np.zeros(B)
        nb = int(math.ceil(H / 7))
        for b in range(B):
            st = rng.integers(0, n, nb); ixs = np.concatenate([(np.arange(7) + q) % n for q in st])[:H]; x = p[ixs]; cs = np.cumsum(x); hw = np.maximum.accumulate(np.maximum(cs, 0)); dds[b] = (hw - cs).max(); fin[b] = cs[-1]
            best = 0; cur = 0; mx = 0
            for v in cs:
                if v > best: best = v; cur = 0
                else: cur += 1; mx = max(mx, cur)
            dr[b] = mx; rr = 0; bs = 0
            for v in x:
                rr = rr + 1 if v < 0 else 0; bs = max(bs, rr)
            runs[b] = bs
        return np.median(dds), np.percentile(dds, 95), np.median(dr), np.percentile(dr, 95), float((fin < 0).mean()), float(np.median(fin)), np.percentile(runs, 95)
    for cn in ("nocap", "P3L2G6", "P2L2G5"):
        P, S = out[cn]
        for stake in (.2, .3, .5):
            for hc in (0.0, .08):
                a = mc(P, S, stake, 100, hc); b2 = mc(P, S, stake, 250, hc, B=1500)
                tee(f"R7|PFMC {cn} stake {stake}u hc{int(hc*100)} H100: DD med/p95 {a[0]:.1f}/{a[1]:.1f}u, drought med/p95 {a[2]:.0f}/{a[3]:.0f}d, losing-run p95 {a[6]:.0f}d, P(final<0) {100*a[4]:.0f}%, median final {a[5]:+.1f}u | H250: DD {b2[0]:.1f}/{b2[1]:.1f}u drought {b2[2]:.0f}/{b2[3]:.0f}d P(<0) {100*b2[4]:.0f}% median {b2[5]:+.1f}u")
    # frontier: add sets cumulatively (nocap and P3L2G6)
    tee("R7|PFFRONT cumulative sets in priority order (regular-season days): slips/day vs ROI")
    for cn in ("nocap", "P3L2G6"):
        pcap, lcap, gcap = capsets[cn]
        for upto in range(1, len(comp) + 1):
            sub = set(comp[:upto]); P = np.zeros(len(days)); S = np.zeros(len(days))
            for d, L in byday.items():
                pc = collections.Counter(); lc = collections.Counter(); gc = collections.Counter()
                for k in sorted([x for x in L if x["set"] in sub], key=lambda k: prio[k["set"]]):
                    pids = [l[0] for l in k["legs"]]; lkeys = [(l[0], l[1], l[2]) for l in k["legs"]]; games = set(k["game"])
                    if any(pc[x] + 1 > pcap for x in pids) or any(lc[x] + 1 > lcap for x in lkeys) or any(gc[x] + 1 > gcap for x in games): continue
                    for x in pids: pc[x] += 1
                    for x in lkeys: lc[x] += 1
                    for x in games: gc[x] += 1
                    P[ix[d]] += k["pr"]; S[ix[d]] += 1
            tee(f"R7|PFFRONT {cn} +{comp[upto-1]} -> {'+'.join(comp[:upto])}: {fm(mt(P, S, nonpo))}")


STAGES = {"POQ": stage_POQ, "PO": stage_PO, "PP": stage_PP, "SX": stage_SX, "BT": stage_BT, "PF": stage_PF, "BE": stage_BE}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R7|START stage {STG} run {RUN7} DEND {DEND} procs {PROCS}")
    STAGES[STG](); tee(f"R7|DONE stage {STG} in {time.time()-t0:.0f}s")
