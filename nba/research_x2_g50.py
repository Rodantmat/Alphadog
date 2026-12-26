#!/usr/bin/env python3
"""X2 G50: pre-registered test of "one cross-app game cap G replaces the per-app 34% cap" (lead from X2_GCAP7_R1).
Research only, paper only, NBA. Pools / settlement / builder are research_x2_slate7 + research_x2_gcap7 (imported, not edited).
Registration and H1 choice: nba_research.x2_g50_prereg. Writes only nba_research.x2_g50_out.
STAGE=1: days up to H1_LAST only (nothing on H2 is built or settled); prints the choice per option.
STAGE=2: all days; requires the choice row in x2_g50_prereg.
Local dry run: DATA_DIR=<extracts> DUMP=<file> CHOICE='{"E6":"G50 P2",...}'."""
import json, os, sys, time
from collections import Counter, defaultdict
from multiprocessing import Pool
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate7 as B   # noqa: E402
import research_x2_gcap7 as G7   # noqa: E402

STAGE = int(os.environ.get("STAGE", "1"))
GP = int(os.environ.get("GPAIR", "200"))
NB = int(os.environ.get("NBOOT", "4000"))
NPROC = int(os.environ.get("NPROC", str(os.cpu_count() or 2)))
H1_FIRST, H1_LAST, H2_FIRST, END = "2026-10-20", "2026-11-19", "2026-11-20", B.END
OPTS = [("E6", ["F2", "U1"]), ("E10", ["F2", "F3", "U1", "U2"]), ("E14", ["F2", "F3", "U1", "U2", "S1", "P5a", "P2"])]
SETTINGS = [(G, P) for G in (50, 40, 60) for P in (1, 2)]
APPS = ["fliff", "underdog", "sleeper", "prizepicks"]
W_ = {}
T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


# ------------------------------------------------------------------ builds
def cfg_of(tag):
    """tag -> (gcap7 cfg, pool prefix). asw = as wired (slate7 builder); once = gcap7 recommended rules (skip applied later)."""
    if tag == "asw":
        return dict(G7.mk(None, 2, 1), s7=True), ""
    if tag == "once":
        return G7.mk(None, 1, 1), ""
    if tag == "rasw":
        return dict(G7.mk(None, 2, 1), s7=True), "R_"
    kind, g, p = tag[0], int(tag[1:-2]), int(tag[-1])
    if kind == "D":                                       # diagnostic grid between / beyond the registered values; g=0 = no game cap at all
        return G7.mk(g / 100 or None, p, 1, per_app=None), ""
    return G7.mk(g / 100, p, 1, per_app=None), {"C": "", "N": "T_", "R": "R_"}[kind]


def simulate(job):
    opt, tag = job
    keys = dict(OPTS)[opt]
    pools, slate, days = W_["pools"], W_["slate"], W_["days"]
    D = B.defs(1)
    cfg, pre = cfg_of(tag)
    sets = sorted([(k, D[k]) for k in keys], key=lambda x: G7.PR[x[1].app])
    if pre:
        sets = [(k, B.SetDef(pre + sd.pool, sd.n, sd.k, sd.structure, sd.app, sd.uses,
                             (pre + sd.exclude[0], sd.exclude[1]) if sd.exclude else None, sd.pair)) for k, sd in sets]
    names = [k for k, _ in sets]
    sdm = dict(sets)
    nd, ns = len(days), len(names)
    A = {k: np.zeros((ns, GP, nd), np.float32) for k in ("S", "N", "C", "W", "Np", "Wp")}
    lg = np.zeros((GP, nd), np.float32); lp = np.zeros((GP, nd), np.float32)     # realised loss to the worst game / player
    share = np.zeros((GP, nd), np.float32)                                        # largest game share of the day's stake
    spots = []
    for j, d in enumerate(days):
        if not any(d in pools.get(sd.pool, {}) for _, sd in sets):
            continue
        for g in range(GP):
            out, geff = G7.build_day(sets, d, slate.get(d, 0), pools, [7, g, int(d.replace("-", ""))], cfg)
            if not out:
                continue
            tot = 0.0
            gs, gl, pl = defaultdict(float), defaultdict(float), defaultdict(float)
            for name, app, legs, ranks in out:
                i = names.index(name); s = B.STAKE[app]
                v = B.settle(app, sdm[name].structure, legs, d, "today")
                vp = B.settle(app, sdm[name].structure, legs, d, "paid")
                A["S"][i, g, j] += s; A["N"][i, g, j] += s * (v - 1); A["C"][i, g, j] += 1; A["W"][i, g, j] += v > 1 + 1e-9
                A["Np"][i, g, j] += s * (vp - 1); A["Wp"][i, g, j] += vp > 1 + 1e-9
                tot += s
                net = s * (v - 1)
                for k in {l.game for l in legs}:
                    gs[k] += s
                if net < -1e-9:
                    for k in {l.game for l in legs if l.st == "L"}:
                        gl[k] += net
                    for k in {l.nk for l in legs if l.st == "L"}:
                        pl[k] += net
            share[g, j] = max(gs.values()) / tot
            lg[g, j] = min(gl.values()) if gl else 0
            lp[g, j] = min(pl.values()) if pl else 0
            if g == 0 and tag.startswith("C") and d in ("2026-11-25", "2026-12-01", "2026-12-15", "2026-10-28"):
                spots.append(dict(d=d, opt=opt, tag=tag, games=slate.get(d), slips=[
                    [n, B.STAKE[a], B.settle(a, sdm[n].structure, legs, d), [[x.nk, x.prop, x.line, x.side, x.m, x.st, x.game] for x in legs]]
                    for n, a, legs, _ in out]))
    return opt, tag, names, A, lg, lp, share, spots


# ------------------------------------------------------------------ metrics
PERIODS = [("H1", H1_FIRST, H1_LAST), ("H2", H2_FIRST, END), ("26-27", "2026-10-01", END), ("26a", "2026-10-01", B.NOV),
           ("26b", "2026-11-09", END), ("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"),
           ("24-26", "2024-07-01", "2026-06-30"), ("pooled", "2024-07-01", END)]


def arrays(res, part, era, skip):
    """-> S,N,C,W (GP x days) of one part of a build."""
    names, A = res[2], res[3]
    if part == "all":
        idx = list(range(len(names)))
    elif part in APPS:
        D = B.defs(1)
        idx = [i for i, n in enumerate(names) if D[n].app == part]
    else:
        idx = [names.index(part)] if part in names else []
    if not idx:
        return None
    keys = ("S", "N", "C", "W") if era == "today" else ("S", "Np", "C", "Wp")
    out = [A[k][idx].astype(float).sum(0) for k in keys]
    if skip:
        keep = (W_["ng"] >= 3)[None, :]
        out = [x * keep for x in out]
    return out


def pmask(a, b):
    dd = W_["dd"]
    return (dd >= a) & (dd <= b) & W_["pick"]


def stats(S_, N_, C, W, m):
    dd, ng = W_["dd"], W_["ng"]
    if not m.any() or not (S_[:, m] > 0).any():
        return None
    r = B.summarize(dd[m], (ng <= 1)[m], S_[:, m], N_[:, m], C[:, m], W[:, m])
    if r:
        r["spsd"] = float(C[:, m].sum(1).mean() / m.sum())            # slips per slate day with pick data (skipped days count 0)
        r["stake_total"] = float(S_[:, m].sum(1).mean())
        r["worst_day_abs"] = float(N_[:, m].min())
    return r


def one_loss(res, key, skip, m):
    x = res[4 if key == "game" else 5].astype(float)
    if skip:
        x = x * (W_["ng"] >= 3)[None, :]
    v = x[:, m].min(1)
    return float(v.mean()), float(v.min())


def boot(res_map, m, L):
    """paired block bootstrap (circular blocks of 7 days, random pairing seed per resample), same draws for every build."""
    idx0 = np.flatnonzero(m)
    D = len(idx0)
    rng = np.random.default_rng(11)
    g = rng.integers(0, GP, NB)
    st = rng.integers(0, D, (NB, L // 7 + 1))
    ix = idx0[((st[:, :, None] + np.arange(7)) % D).reshape(NB, -1)[:, :L]]
    out = {}
    for k, (S_, N_) in res_map.items():
        x = N_[g[:, None], ix]
        eq = np.cumsum(x, 1)
        out[k] = ((np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1), x.min(1), eq[:, -1], S_[g[:, None], ix].sum(1))
    return out


def evaluate(results, stage):
    rows, spots = [], []
    pers = [p for p in PERIODS if stage == 2 or p[0] in ("H1", "24-25", "25-26", "24-26")]
    for opt, keys in OPTS:
        R = {tag: r for (o, tag), r in results.items() if o == opt}
        # name -> (build, skip)
        V = {}
        for tag in R:
            if tag == "asw":
                V["asw"], V["asw+skip"] = (tag, False), (tag, True)
            elif tag == "once":
                V["once+skip"], V["once"] = (tag, True), (tag, False)
            elif tag == "rasw":
                V["random asw"] = (tag, False)
            elif tag[0] == "D":
                g_ = int(tag[1:-2])
                V[f"diag G{g_ or 'none'} P{tag[-1]}"] = (tag, True)
            else:
                nm = f"G{tag[1:3]} P{tag[-1]}"
                nm = {"C": "", "N": "noteam ", "R": "random "}[tag[0]] + nm
                V[nm] = (tag, True)
                if tag[0] == "C":
                    V[nm + " noskip"] = (tag, False)
        parts = ["all", "underdog"] + [a for a in APPS if a != "underdog"] + keys
        for part in parts:
            for era in ("today", "paid"):
                if era == "paid" and part != "underdog" and not (part == "all"):
                    continue
                for name, (tag, skip) in V.items():
                    if part not in ("all", "underdog") and name.startswith(("noteam", "random", "diag")):
                        continue
                    z = arrays(R[tag], part, era, skip)
                    if z is None:
                        continue
                    za = arrays(R["asw"], part, era, False)
                    for per, a, b in pers:
                        m = pmask(a, b)
                        r = stats(*z, m)
                        if not r:
                            continue
                        if part == "all" and era == "today":
                            r["game_loss"], r["game_loss_abs"] = one_loss(R[tag], "game", skip, m)
                            r["player_loss"], r["player_loss_abs"] = one_loss(R[tag], "player", skip, m)
                            sel = (z[0] > 0) & m[None, :] & (W_["ng"] >= 3)[None, :]
                            if sel.any():
                                v = R[tag][6][sel]
                                r["gshare"], r["gshare_max"] = float(v.mean()), float(v.max())
                                if name[:1] == "G":
                                    r["over_cap"] = float((v > int(name[1:3]) / 100 + 1e-6).mean())
                        # same-total-stake controls: as-wired scaled by one constant factor, and day by day
                        Sa, Na, Ca, Wa = za
                        tot_a = Sa[:, m].sum(1).mean()
                        if name != "asw" and tot_a > 0:
                            k = float(z[0][:, m].sum(1).mean() / tot_a)
                            rk = stats(Sa * k, Na * k, Ca, Wa, m)
                            if rk:
                                r.update(k=k, sc_roi=rk["roi"], sc_mdd=rk["mdd"], sc_worst=rk["worst_day"])
                            f = np.divide(z[0], Sa, out=np.zeros_like(Sa), where=Sa > 0)
                            rd = stats(Sa * f, Na * f, z[2], z[3], m)
                            if rd:
                                r.update(sd_roi=rd["roi"], sd_mdd=rd["mdd"], sd_worst=rd["worst_day"])
                        rows.append(("risk", dict(opt=opt, name=name, part=part, era=era, period=per, **r)))
        if stage != 2:
            continue
        # block bootstrap, paired with as-wired
        core = {n: v for n, v in V.items() if not n.startswith(("noteam", "random", "diag")) and not n.endswith("noskip")}
        for per, a, b in pers:
            if per not in ("H1", "H2", "26-27", "pooled"):
                continue
            m = pmask(a, b)
            rm = {}
            for n, (tag, skip) in core.items():
                z = arrays(R[tag], "all", "today", skip)
                rm[n] = (z[0], z[1])
            horizons = [("period", int(m.sum()))] + ([("170d", 170)] if per in ("26-27", "pooled") else [])
            for hz, L in horizons:
                o = boot(rm, m, L)
                da, wa, pa, sa = o["asw"]
                for n, (dd_, wd, pf, sk) in o.items():
                    kk = sk.mean() / sa.mean()
                    rows.append(("boot", dict(opt=opt, name=n, period=per, horizon=hz, L=L, dd_p50=float(np.median(dd_)),
                                              dd_p90=float(np.quantile(dd_, .9)), dd_p95=float(np.quantile(dd_, .95)), wd_p50=float(np.median(wd)),
                                              wd_p05=float(np.quantile(wd, .05)), wd_min=float(wd.min()),
                                              p_dd_le=float((dd_ <= da + 1e-9).mean()), p_wd_ge=float((wd >= wa - 1e-9).mean()),
                                              p_dd_le_scaled=float((dd_ <= kk * da + 1e-9).mean()), p_wd_ge_scaled=float((wd >= kk * wa - 1e-9).mean()),
                                              p_loss=float((pf < 0).mean()))))
            # day-clustered intervals of the ROI and profit difference against as-wired (5000 resamples of days)
            rng = np.random.default_rng(3)
            idx = np.flatnonzero(m)
            ix = idx[rng.integers(0, len(idx), (5000, len(idx)))]
            Sa, Na = rm["asw"][0].mean(0), rm["asw"][1].mean(0)
            for n, (S_, N_) in rm.items():
                if n == "asw":
                    continue
                Sm, Nm = S_.mean(0), N_.mean(0)
                d_roi = Nm[ix].sum(1) / Sm[ix].sum(1) - Na[ix].sum(1) / Sa[ix].sum(1)
                d_pf = Nm[ix].sum(1) - Na[ix].sum(1)
                keep3 = idx[np.argsort((Nm - Na)[idx])[:-3]]                 # without the 3 days that favour the candidate most
                rows.append(("diff", dict(opt=opt, name=n, period=per, droi=float(Nm[idx].sum() / Sm[idx].sum() - Na[idx].sum() / Sa[idx].sum()),
                                          droi_lo=float(np.quantile(d_roi, .025)), droi_hi=float(np.quantile(d_roi, .975)),
                                          p_droi_ge=float((d_roi >= 0).mean()), dprofit=float(Nm[idx].sum() - Na[idx].sum()),
                                          dprofit_lo=float(np.quantile(d_pf, .025)), dprofit_hi=float(np.quantile(d_pf, .975)),
                                          droi_ex3=float(Nm[keep3].sum() / Sm[keep3].sum() - Na[keep3].sum() / Sa[keep3].sum()),
                                          dprofit_ex3=float(Nm[keep3].sum() - Na[keep3].sum()))))
        # slate size
        ng = W_["ng"]
        for per, a, b in pers:
            if per not in ("H1", "H2", "26-27", "pooled"):
                continue
            for bk, lo, hi in (("1-2", 1, 2), ("3", 3, 3), ("4-6", 4, 6), ("7+", 7, 99)):
                m = pmask(a, b) & (ng >= lo) & (ng <= hi)
                for n, (tag, skip) in core.items():
                    S_, N_, C, W = arrays(R[tag], "all", "today", skip)
                    if not m.any():
                        continue
                    on = (S_ > 0) & m[None, :]
                    r = dict(opt=opt, name=n, period=per, bucket=bk, days=int(m.sum()), bet_days=float(on.sum(1).mean()),
                             slips=float(C[:, m].sum(1).mean() / m.sum()), stake=float(S_[:, m].sum(1).mean() / m.sum()),
                             roi=float(N_[:, m].sum() / S_[:, m].sum()) if S_[:, m].sum() else None, profit=float(N_[:, m].sum(1).mean()),
                             worst=float(N_[:, m].min(1).mean()), worst_abs=float(N_[:, m].min()),
                             lose=float((N_[on] < -1e-9).mean()) if on.any() else None)
                    sh = R[tag][6][on]
                    r["gshare"], r["gshare_max"] = (float(sh.mean()), float(sh.max())) if sh.size else (None, None)
                    r["game_loss"], r["game_loss_abs"] = one_loss(R[tag], "game", skip, m)
                    rows.append(("slate", r))
        # reproduction of X2_GCAP7 with its 30 seeds
        for n, tag, skip in (("asw", "asw", False), ("once+skip", "once", True), ("G50 P2 skip", "C50P2", True)):
            z = arrays(R[tag], "all", "today", skip)
            m = (W_["dd"] >= "2026-07-01") & (W_["dd"] <= END)
            r = B.summarize(W_["dd"][m], (W_["ng"] <= 1)[m], *[x[:30][:, m] for x in z])
            rows.append(("repro30", dict(opt=opt, name=n, spd=r["spd"], roi=r["roi"], mdd=r["mdd"], worst=r["worst_day"])))
    for r in results.values():
        spots += r[7]
    rows += [("spot", s) for s in spots]
    return rows


# ------------------------------------------------------------------ pre-registered rule
def conditions(c, a):
    return [round(100 * c["roi"], 1) >= round(100 * a["roi"], 1) - 1.0, c["spsd"] > a["spsd"] + 1e-9,
            round(c["mdd"]) <= round(a["mdd"]), round(c["worst_day"]) >= round(a["worst_day"])]


def verdict(rows, period):
    get = {(r["opt"], r["name"], r["part"], r["era"], r["period"]): r for s, r in rows if s == "risk"}
    out = []
    for opt, _ in OPTS:
        a = get[opt, "asw", "all", "today", period]
        for G, P in SETTINGS:
            n = f"G{G} P{P}"
            c = get[opt, n, "all", "today", period]
            cond = conditions(c, a)
            u = True
            for era in ("today", "paid"):
                ua = get.get((opt, "asw", "underdog", era, "24-26")) or get[opt, "asw", "underdog", "today", "24-26"]
                uc = get.get((opt, n, "underdog", era, "24-26")) or get[opt, n, "underdog", "today", "24-26"]
                u &= round(100 * uc["roi"], 1) >= round(100 * ua["roi"], 1) - 1.0 and round(uc["mdd"]) <= round(ua["mdd"])
            out.append(dict(opt=opt, name=n, G=G, P=P, period=period, C=[int(x) for x in cond], passed=all(cond), U=bool(u),
                            roi=c["roi"], spsd=c["spsd"], mdd=c["mdd"], worst=c["worst_day"], asw_roi=a["roi"], asw_spsd=a["spsd"],
                            asw_mdd=a["mdd"], asw_worst=a["worst_day"]))
    return out


def choose(v):
    ch = {}
    for opt, _ in OPTS:
        x = [r for r in v if r["opt"] == opt]
        ok = [r for r in x if r["passed"]]
        if ok:
            pool = [r for r in ok if r["U"]] or ok
        else:
            few = min(4 - sum(r["C"]) for r in x)
            pool = [r for r in x if 4 - sum(r["C"]) == few]
        best = sorted(pool, key=lambda r: (-round(r["roi"], 4), round(r["mdd"]), abs(r["G"] - 50), r["P"]))[0]
        ch[opt] = best["name"]
    return ch


def main():
    pools, slate, conn = B.load()
    import hashlib
    for name in list(pools):
        pools["R_" + name] = {d: sorted(v, key=lambda l: hashlib.md5((d + l.nk + l.prop + l.side + "g7").encode()).hexdigest())
                              for d, v in pools[name].items()}
    for name in [p for p in list(pools) if not p.startswith("R_")]:          # no-team-cap diagnostic: a unique "team" per app-player
        t = {}
        for d, v in pools[name].items():
            t[d] = []
            for l in v:
                x = B.Leg(l.app, l.d, l.nk, l.prop, l.line, l.side, l.m, l.app + "~" + l.nk, l.game, l.st)
                x.game = l.game
                t[d].append(x)
        pools["T_" + name] = t
    days = B.season_days(slate)
    if STAGE == 1:
        days = [d for d in days if d <= H1_LAST]
    pick = np.array([d in pools.get("U1", {}) or d in pools.get("FL_pub", {}) for d in days])
    W_.update(pools=pools, slate=slate, days=days, dd=np.array(days), ng=np.array([slate.get(d, 0) for d in days]), pick=pick)
    log("stage", STAGE, "days", len(days), "H1 pick days", int(pmask(H1_FIRST, H1_LAST).sum()), "H2", int(pmask(H2_FIRST, END).sum()),
        "26-27", int(pmask("2026-10-01", END).sum()))
    jobs = []
    for opt, _ in OPTS:
        tags = ["asw", "once"] + [f"C{G}P{P}" for G, P in SETTINGS]
        if STAGE == 2:
            tags += ["rasw"] + [f"{k}{G}P{P}" for k in "NR" for G, P in SETTINGS]
            tags += [f"D{g}P{p}" for g in (34, 45, 55, 70, 0) for p in (1, 2)]
        jobs += [(opt, t) for t in tags]
    results = {}
    with Pool(NPROC) as p:
        for k, res in enumerate(p.imap(simulate, jobs)):
            results[res[0], res[1]] = res
            log(k + 1, "/", len(jobs), res[0], res[1])
    rows = evaluate(results, STAGE)
    v1 = verdict(rows, "H1")
    rows += [("verdict", r) for r in v1]
    ch = choose(v1)
    for r in v1:
        print("H1", r["opt"], r["name"], "C=", r["C"], "U=", int(r["U"]), f"roi {100*r['roi']:.1f}/{100*r['asw_roi']:.1f} "
              f"slips {r['spsd']:.2f}/{r['asw_spsd']:.2f} dd {r['mdd']:.0f}/{r['asw_mdd']:.0f} worst {r['worst']:.0f}/{r['asw_worst']:.0f}", flush=True)
    print("H1 CHOICE", json.dumps(ch), flush=True)
    if STAGE == 2:
        if os.environ.get("CHOICE"):
            reg = json.loads(os.environ["CHOICE"])
        else:
            with conn.cursor() as cur:
                cur.execute("SELECT body FROM nba_research.x2_g50_prereg WHERE kind='choice' ORDER BY id DESC LIMIT 1")
                reg = cur.fetchone()[0]["choice"]
        rows.append(("choice", dict(registered=reg, recomputed=ch, same=reg == ch)))
        v2 = verdict(rows, "H2")
        rows += [("verdict", r) for r in v2]
        for r in v2:
            print("H2", r["opt"], r["name"], "C=", r["C"], f"roi {100*r['roi']:.1f}/{100*r['asw_roi']:.1f} slips {r['spsd']:.2f}/"
                  f"{r['asw_spsd']:.2f} dd {r['mdd']:.0f}/{r['asw_mdd']:.0f} worst {r['worst']:.0f}/{r['asw_worst']:.0f}",
                  "<< CHOSEN" if reg[r["opt"]] == r["name"] else "", flush=True)
        for opt, _ in OPTS:
            h1 = [r for r in v1 if r["opt"] == opt and r["name"] == reg[opt]][0]
            h2 = [r for r in v2 if r["opt"] == opt and r["name"] == reg[opt]][0]
            rows.append(("decision", dict(opt=opt, setting=reg[opt], h1=h1["C"], h2=h2["C"], adopt=h1["passed"] and h2["passed"])))
            print("DECISION", opt, reg[opt], "H1", h1["C"], "H2", h2["C"], "ADOPT" if h1["passed"] and h2["passed"] else "DO NOT ADOPT")
    out = [(STAGE, s, json.dumps(B.clean(r))) for s, r in rows]
    if conn is not None:
        import psycopg
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c2, c2.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_g50_out (id serial, ts timestamptz DEFAULT now(), stage int, section text, data jsonb)")
            cur.execute("DELETE FROM nba_research.x2_g50_out WHERE stage=%s", (STAGE,))
            with cur.copy("COPY nba_research.x2_g50_out (stage, section, data) FROM STDIN") as cp:
                for r in out:
                    cp.write_row(r)
    if os.environ.get("DUMP"):
        with open(os.environ["DUMP"], "w") as f:
            for r in out:
                f.write("\t".join(map(str, r)) + "\n")
    log("DONE rows", len(out))


if __name__ == "__main__":
    main()
