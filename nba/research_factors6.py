#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) FRONT=FACTORS round 6: per-leg probability model (walk-forward regularised logistic) tested as a layer.
Pre-registration: nba/research/AGENT_FACTORS_LOG_ENTRY6.md. Reuses the round 2-5 engine (honest monthly WF qualification, ev=p*mm key).
Env: APP(underdog|prizepicks) MODE(all|ll|slip) NPLAC(10) LAM(200) PLACEABLE(1) CFGS RUNTAG SMOKE(0|1) B(1000)
Writes only nba_research.x_factors_out (tag RUNTAG)."""
import os
os.environ.setdefault("TOPN", "15"); os.environ.setdefault("B", "1000")
import bisect, collections, math, random, statistics as st
import numpy as np
from scipy.optimize import minimize
import research_factors2 as f2
import research_factors3 as f3
import research_factors4 as f4
import research_factors5 as f5
from research_factors2 import D, blk, STAT
P = f2.print; APP = f2.APP
MODE = os.environ.get("MODE", "all"); NPLAC = int(os.environ.get("NPLAC", "10")); LAM = float(os.environ.get("LAM", "200"))
PLACE = os.environ.get("PLACEABLE", "1") == "1"; SMOKE = os.environ.get("SMOKE", "0") == "1"; BB = int(os.environ.get("B", "1000"))
SEAS1, SEAS2 = f5.SEAS1, f5.SEAS2
TEST_FROM = f3.TEST_FROM
MINTR = 6000
FAMS = ["pts", "reb", "ast", "tpm", "ra"]            # 'oth' = baseline
if APP == "underdog":
    CFG_NAMES = os.environ.get("CFGS", "UD4x3,UD2x3,UD4x3RL55,UD2x3RL55").split(",")
else:
    f4.CFG4.update({"PP5x6T54": ("PP5x6T54", .54, 5, 5, 6, True, None), "PP5x6T55": ("PP5x6T55", .55, 5, 5, 6, True, None), "PP5x6T56": ("PP5x6T56", .56, 5, 5, 6, True, None)})
    CFG_NAMES = os.environ.get("CFGS", "PP5x6T54,PP5x6T55,PP5x6T56").split(",")
if SMOKE: CFG_NAMES = CFG_NAMES[:1]; NPLAC = min(NPLAC, 1)
LAYERS = ["R1 blend.25 requal", "R2 blend.5 requal", "R3 model requal", "R4 FQ rerank pm", "R5 FQ rerank blend.5", "R6 veto bottom10% pm", "R7 veto bottom10% pm-hre"]

# ------------------------------------------------------------------ data prep (placeable filter + playoff record)
MARKET2PROP = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made", "player_steals": "steals", "player_blocks": "blocks",
               "player_points_rebounds_assists": "pra", "player_points_rebounds": "pts_reb", "player_points_assists": "pts_ast", "player_rebounds_assists": "reb_ast",
               "player_blocks_steals": "stocks", "player_to_record_a_double_double": "double_double", "player_to_record_a_triple_double": "triple_double"}

def placeable_rows(conn, rows):
    nm = {}
    for npid, fn in conn.execute("select nba_player_id, full_name from nba_ref.players where full_name is not null"): nm[f5.norm_name(fn)] = str(npid)
    wdates = set(r[0] for r in conn.execute("select distinct game_date from nba_market.ud_line_flags where snapshot_label='window'"))
    flagged = set(); miss = 0
    for d, pl, bm, ln, lab in conn.execute("select game_date, player, base_market, line, snapshot_label from nba_market.ud_line_flags where (prediction_market or hide) and snapshot_label in ('window','morning') and line is not null"):
        if lab == "morning" and d in wdates: continue
        pid = nm.get(f5.norm_name(pl or "")); prop = MARKET2PROP.get(bm)
        if not pid or not prop: miss += 1; continue
        flagged.add((d, pid, prop, float(ln)))
    q = """select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), line from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null"""
    r2 = conn.execute(q, (APP,)).fetchall(); out = []; rem = collections.Counter(); tot = collections.Counter()
    for r in r2:
        k = (r[0], r[7], r[2], float(r[8])); m = r[0].strftime("%Y-%m"); tot[m] += 1
        if k in flagged: rem[m] += 1; continue
        out.append(r[:8])
    P(f"INFO6|placeable filter: flagged keys={len(flagged)} unmapped flag rows={miss} legs {len(r2)}->{len(out)}|removed by month " + ",".join(f"{m}:{rem[m]}/{tot[m]}" for m in sorted(tot) if rem[m]), flush=True)
    return out

def prep():
    conn, tmm, rows, G, TG, refgames = f2.load()
    if PLACE and APP == "underdog": rows = placeable_rows(conn, rows)
    legs = f2.build(tmm, rows, G, TG, refgames); f3.add_feats(legs, G, TG, conn)
    TOT, SPR = f4.load_lines2(conn, "morning"); WIN, _ = f4.load_lines2(conn, "window")
    TL, TLD = f3.tl_build(TG); f4.attach(legs, G, TOT, SPR, WIN, TL, TLD)
    f5.fill_playoff(legs, G); f5.attach_lines(conn, legs); f5.add_new(legs, G, TG, conn, TOT, SPR, TL, TLD)
    for l in legs: l["ev"] = l["hre"] * l["mm"]
    f5.set_po(legs, False)
    # playoff record (task 4)
    byM = collections.Counter(); noteam = collections.Counter(); poc = collections.Counter()
    for l in legs:
        m = l["d"].strftime("%Y-%m"); byM[m] += 1
        if l["team"] is None: noteam[m] += 1
        if l.get("po"): poc[m] += 1
    P("PLAYOFF6|legs with no game-log row/team (dropped, never scored) by month: " + ",".join(f"{m}:{noteam[m]}/{byM[m]}" for m in sorted(byM) if noteam[m]) + "|recoverable-as-playoff (date has no regular games, Apr-Jun, last team known): " + ",".join(f"{m}:{poc[m]}" for m in sorted(poc)), flush=True)
    return conn, G, legs

def load_xo(conn):
    nm = {}
    for npid, fn in conn.execute("select nba_player_id, full_name from nba_ref.players where full_name is not null"): nm[f5.norm_name(fn)] = str(npid)
    rank = {"04PM": 1, "04_15PM": 2, "05_15PM": 3}; best = {}; rows = collections.defaultdict(list)
    for d, ts, team, pl, status in conn.execute("select game_date, rpt_ts, team, player, status from nba_research.x_online_inj where status in ('Out','Doubtful','Questionable')"):
        c = f3.CANON.get(team.replace("LA Clippers", "Los Angeles Clippers")) if team else None
        if not c: continue
        r = rank.get(ts, 0); k = (d, c)
        if r > best.get(k, -1): best[k] = r; rows[k] = []
        if r == best[k]:
            p = nm.get(f5.norm_name(pl or ""))
            if p: rows[k].append((p, status))
    return dict(rows)

# ------------------------------------------------------------------ feature matrix
BASE_COLS = ["lh", "lmm", "lrk"] + ["fam_" + f for f in FAMS] + ["lt_low", "lt_high"]
FACT_COLS = ["sa", "z5", "z10", "z20", "zS", "pe10c", "pe20c", "gap20", "lcv", "relgap", "m5", "dm", "m20", "ng", "rest", "b2b", "home", "tot", "own", "absown", "imp", "gmis",
             "x_oppdefpos", "x_opp_pace", "x_opp_rebr", "x_oppdef", "x_pace", "blow", "tmout", "oppout", "inj_mis", "restr", "ret", "role", "starter", "promo", "alt_vis", "alt_home",
             "tz2p", "dens_hi", "road_a4", "team_b2b", "opp_b2b"] + ["z20_" + f for f in FAMS]
XO_COLS = ["xo_out", "xo_q", "xo_oppout", "xo_mis"]
def famof(p): return f4.FAM(p)
def sgn(x, dr, m): return dr * m.get(x, 0.0)
SOFT = {"soft": 1.0, "tough": -1.0}; FAST = {"fast": 1.0, "slow": -1.0}; STR = {"strong": 1.0, "weak": -1.0}
def mean(x): return sum(x) / len(x)

def build_matrix(legs, G, xo, conn):
    GD = {p: [x[0] for x in L] for p, L in G.items()}; ser = {}
    def series(pid, prop):
        k = (pid, prop)
        if k not in ser:
            keys = STAT.get(prop); L = G.get(pid)
            ser[k] = None if (not keys or not L) else [sum(x[1][kk] for kk in keys) for x in L]
        return ser[k]
    nb, nf = len(BASE_COLS), len(FACT_COLS); n = len(legs)
    XB = np.zeros((n, nb)); XF = np.zeros((n, nf)); XO = np.zeros((n, len(XO_COLS))); ok = np.zeros(n, bool)
    ci = {c: i for i, c in enumerate(FACT_COLS)}; avgm = {}
    def avgmin(pid, d):
        k = (pid, d)
        if k not in avgm:
            L = G.get(pid); a = None
            if L:
                i = bisect.bisect_left(GD[pid], d)
                if i >= 5: a = mean([x[1]["min"] for x in L[max(0, i - 10):i]])
            avgm[k] = a
        return avgm[k]
    for ix, l in enumerate(legs):
        pid = l["pid"]; L = G.get(pid)
        if not L or l["team"] is None: continue
        d = l["d"]; i = bisect.bisect_left(GD[pid], d)
        if i >= len(L) or L[i][0] != d or i < 5: continue
        cur = L[i]; side = l["side"]; dr = 1.0 if side == "Over" else -1.0; fe = l["fe"]; line = l.get("line"); fam = famof(l["prop"])
        h = min(max(l["hre"], .02), .98); b = XB[ix]
        b[0] = math.log(h / (1 - h)); b[1] = math.log(max(l["mm"], .3)); b[2] = math.log(l["rk"])
        for j, f in enumerate(FAMS): b[3 + j] = 1.0 if fam == f else 0.0
        lt = l["b"][2]; b[3 + len(FAMS)] = 1.0 if lt == "lower_payout" else 0.0; b[4 + len(FAMS)] = 1.0 if lt == "higher_payout" else 0.0
        x = XF[ix]; s0 = bisect.bisect_left(GD[pid], SEAS2 if d >= SEAS2 else SEAS1)
        mins = [y[1]["min"] for y in L[max(0, i - 20):i]]
        x[ci["m5"]] = mean(mins[-5:]) / 30; x[ci["m20"]] = mean(mins) / 30; x[ci["dm"]] = (mean(mins[-5:]) - mean(mins)) / 10
        x[ci["ng"]] = min(i - s0, 40) / 40 if i >= s0 else 0.0
        gap = (d - L[i - 1][0]).days; x[ci["rest"]] = min(gap, 7) / 7; x[ci["b2b"]] = 1.0 if gap <= 1 else 0.0; x[ci["home"]] = 1.0 if cur[5] else 0.0
        vals = series(pid, l["prop"])
        if vals is not None and line is not None and i >= 10:
            v20 = vals[max(0, i - 20):i]; v10 = v20[-10:]; v5 = v20[-5:]; vs = vals[s0:i] if i - s0 >= 5 else v20
            sd = max(st.pstdev(v20), .5); m20 = mean(v20)
            hit = lambda v: sum((1.0 if y > line else (.5 if y == line else 0.0)) if side == "Over" else (1.0 if y < line else (.5 if y == line else 0.0)) for y in v)
            cl = lambda z: max(-3.0, min(3.0, z))
            x[ci["sa"]] = 1.0; x[ci["z5"]] = cl(dr * (mean(v5) - line) / sd); x[ci["z10"]] = cl(dr * (mean(v10) - line) / sd); x[ci["z20"]] = cl(dr * (m20 - line) / sd)
            x[ci["zS"]] = cl(dr * (mean(vs) - line) / sd)
            pe10 = (hit(v10) + 2) / (len(v10) + 4); pe20 = (hit(v20) + 2) / (len(v20) + 4)
            x[ci["pe10c"]] = pe10 - .5; x[ci["pe20c"]] = pe20 - .5; x[ci["gap20"]] = pe20 - l["hre"]
            x[ci["lcv"]] = math.log(max(sd / max(m20, 1.0), .05)); x[ci["relgap"]] = max(-1.0, min(1.0, dr * (m20 - line) / max(line, 1.0)))
            if fam in FAMS: x[ci["z20_" + fam]] = x[ci["z20"]]
        tot, own = l.get("tot"), l.get("own")
        if tot is None or own is None: x[ci["gmis"]] = 1.0
        else:
            x[ci["tot"]] = (tot - 228) / 10; x[ci["own"]] = own / 10; x[ci["absown"]] = abs(own) / 10; x[ci["imp"]] = ((tot - own) / 2 - 114) / 6
        x[ci["x_oppdefpos"]] = sgn(fe.get("oppdefpos"), dr, SOFT); x[ci["x_opp_pace"]] = sgn(fe.get("opp_pace"), dr, FAST); x[ci["x_opp_rebr"]] = sgn(fe.get("opp_rebr"), dr, STR)
        x[ci["x_oppdef"]] = sgn(fe.get("oppdef"), dr, SOFT); x[ci["x_pace"]] = sgn(fe.get("pace"), dr, FAST)
        x[ci["blow"]] = {"big": 2.0, "mid": 1.0, "close": 0.0}.get(fe.get("blow"), 0.0)
        tf = fe.get("tmout_f"); of = fe.get("oppout_f"); O3 = {"none": 0.0, "some": 1.0, "big": 2.0}
        x[ci["tmout"]] = O3.get(tf, 0.0); x[ci["oppout"]] = O3.get(of, 0.0); x[ci["inj_mis"]] = 1.0 if tf is None else 0.0
        x[ci["restr"]] = 1.0 if fe.get("restr") == "restr" else 0.0; x[ci["ret"]] = 1.0 if fe.get("ret") in ("ret", "miss1-2") else 0.0
        x[ci["role"]] = {"heavy": 2.0, "mid": 1.0, "bench": 0.0}.get(fe.get("role"), 1.0); x[ci["starter"]] = {"starter": 1.0, "bench": -1.0}.get(fe.get("role2"), 0.0)
        x[ci["promo"]] = {"promo": 1.0, "demo": -1.0}.get(fe.get("chg"), 0.0)
        x[ci["alt_vis"]] = 1.0 if fe.get("alt") == "visit_alt" else 0.0; x[ci["alt_home"]] = 1.0 if fe.get("alt") == "home_alt" else 0.0
        x[ci["tz2p"]] = 1.0 if fe.get("tz_mag") == "tz2p" else 0.0; x[ci["dens_hi"]] = 1.0 if fe.get("dens7") == "hi" else 0.0; x[ci["road_a4"]] = 1.0 if fe.get("road_seq") == "A4p" else 0.0
        x[ci["team_b2b"]] = 1.0 if fe.get("rest_x") == "r0" else 0.0; x[ci["opp_b2b"]] = 1.0 if fe.get("orest_x") == "r0" else 0.0
        # official x_online_inj (secondary variant only)
        team = f3.ABB.get(cur[3], cur[3]); opp = f3.ABB.get(cur[4], cur[4]); o = XO[ix]
        er = xo.get((d, team)); eo = xo.get((d, opp))
        if er is None: o[3] = 1.0
        else:
            for p, status in er:
                if p == pid: continue
                a = avgmin(p, d)
                if a is None or a < 12: continue
                if status in ("Out", "Doubtful"): o[0] += a / 30
                else: o[1] += a / 30
        if eo is not None:
            for p, status in eo:
                a = avgmin(p, d)
                if a is not None and a >= 12 and status in ("Out", "Doubtful"): o[2] += a / 30
        ok[ix] = True
    P(f"INFO6|matrix legs={n} ok={int(ok.sum())} base={nb} factor={nf}", flush=True)
    return XB, XF, XO, ok

# ------------------------------------------------------------------ logistic regression (numpy/scipy)
def fit_lr(X, y, pen):
    mu = X.mean(0); sd = X.std(0); sd[sd < 1e-8] = 1.0; Z = (X - mu) / sd; n, p = Z.shape
    w0 = np.zeros(p + 1); pb = min(max(y.mean(), 1e-4), 1 - 1e-4); w0[0] = math.log(pb / (1 - pb)); pv = np.asarray(pen, float)
    def f(w):
        z = Z @ w[1:] + w[0]; pr = 1 / (1 + np.exp(-z)); ll = np.logaddexp(0, z) - y * z
        return ll.sum() + .5 * (pv * w[1:] * w[1:]).sum(), np.concatenate([[(pr - y).sum()], Z.T @ (pr - y) + pv * w[1:]])
    r = minimize(f, w0, jac=True, method="L-BFGS-B", options=dict(maxiter=300))
    return mu, sd, r.x
def pred_lr(m, X):
    mu, sd, w = m; z = ((X - mu) / sd) @ w[1:] + w[0]; return 1 / (1 + np.exp(-z))

def months_list(dates):
    ms = sorted({d.replace(day=1) for d in dates if d >= D("2025-12-01")}); return ms

def wf_predict(XB, XF, XO, y, ok, sidearr, dates, mstart, strat, mode, rng=None):
    """mode: 'm0' (BASE only), 'm1' (BASE+FACTOR), 'm1p' (placebo: m1 with labels permuted within strata), 'm2' (m1 + XO). returns p array (nan where no model)."""
    if mode == "pair":
        n = len(y); pa = np.full(n, np.nan); pb_ = np.full(n, np.nan); months = months_list(dates); X1 = np.hstack([XB, XF]); pen1 = np.zeros(X1.shape[1]); pen1[XB.shape[1]:] = LAM
        for m in months:
            for sd_ in ("Over", "Under"):
                tr = np.where(ok & (dates < m) & (sidearr == sd_))[0]; te = np.where(ok & (mstart == m) & (sidearr == sd_))[0]
                if len(tr) < MINTR or not len(te): continue
                ytr = y[tr].copy(); g = strat[tr]; o1 = np.argsort(g, kind="stable"); o2 = np.lexsort((rng.random(len(tr)), g)); yp = np.empty_like(ytr); yp[o1] = ytr[o2]
                pa[te] = pred_lr(fit_lr(X1[tr], yp, pen1), X1[te]); pb_[te] = pred_lr(fit_lr(XB[tr], yp, np.zeros(XB.shape[1])), XB[te])
        return pa, pb_
    n = len(y); p = np.full(n, np.nan); months = months_list(dates)
    if mode == "m0": X = XB
    elif mode == "m2": X = np.hstack([XB, XF, XO])
    else: X = np.hstack([XB, XF])
    nbase = XB.shape[1]; pen = np.zeros(X.shape[1]); pen[nbase:] = LAM
    if mode == "m2": pen[nbase + XF.shape[1]:] = LAM
    for m in months:
        for sd_ in ("Over", "Under"):
            tr = np.where(ok & (dates < m) & (sidearr == sd_))[0]; te = np.where(ok & (mstart == m) & (sidearr == sd_))[0]
            if len(tr) < MINTR or not len(te): continue
            ytr = y[tr].copy()
            if mode == "m1p":
                g = strat[tr]; o1 = np.argsort(g, kind="stable"); o2 = np.lexsort((rng.random(len(tr)), g)); yp = np.empty_like(ytr); yp[o1] = ytr[o2]; ytr = yp
            mdl = fit_lr(X[tr], ytr, pen if mode != "m0" else np.zeros(X.shape[1])); p[te] = pred_lr(mdl, X[te])
    return p

# ------------------------------------------------------------------ evaluation helpers
def stats(dd, cnt): return f5.stats(dd, cnt)
def verdict_pre(dl, lo, pd, beat):
    if dl[0] > 0 and dl[1] > 0 and lo > 0 and dl[2] > np.percentile(pd[:, 2], 90) and beat >= 90: return "adopt-cand(pre)"
    if dl[0] > 0 and dl[1] > 0 and beat >= 80: return "shadow"
    return "reject"
def boot_mean(diff, dayidx, nd, rng, B_=BB):
    """day-block bootstrap 90% CI of mean(diff) over legs."""
    sm = np.bincount(dayidx, weights=diff, minlength=nd); ct = np.bincount(dayidx, minlength=nd).astype(float); idx = np.where(ct > 0)[0]
    if len(idx) < 5: return float("nan"), float("nan")
    s = sm[idx]; c = ct[idx]; k = len(idx); out = np.empty(B_)
    for b in range(B_):
        w = np.bincount(rng.integers(0, k, k), minlength=k); out[b] = (w @ s) / max(w @ c, 1)
    return tuple(np.percentile(out, [5, 95]))
def lossv(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def ll_report(legs, y, ok, dates, preds, pools, rng):
    """Task 2: incremental logloss M0-M1 (and M2-M1, hre-M0) by season/family on universes."""
    hre = np.array([l["hre"] for l in legs]); fam = np.array([famof(l["prop"]) for l in legs]); seas = np.array([blk(l["d"]) for l in legs])
    days = sorted({d for d in dates if d >= TEST_FROM}); di = {d: i for i, d in enumerate(days)}
    dayidx = np.array([di.get(d, 0) for d in dates]); nd = len(days)
    test = ok & np.array([d >= TEST_FROM for d in dates]) & ~np.isnan(preds["m1"]) & ~np.isnan(preds["m0"])
    Lh = lossv(hre, y); L0 = lossv(np.nan_to_num(preds["m0"], nan=.5), y); L1 = lossv(np.nan_to_num(preds["m1"], nan=.5), y)
    B0 = (np.nan_to_num(preds["m0"], nan=.5) - y) ** 2; B1 = (np.nan_to_num(preds["m1"], nan=.5) - y) ** 2
    LP = [lossv(np.nan_to_num(pp, nan=.5), y) for pp in preds["plc"]]
    L2 = lossv(np.nan_to_num(preds["m2"], nan=.5), y) if "m2" in preds else None
    for uname, um in [("ALLFEAT", np.ones(len(legs), bool))] + list(pools.items()):
        for sname, sm in (("both", np.ones(len(legs), bool)), ("25/26", seas == 1), ("26/27", seas == 2)):
            for fname in ("ALL", "pts", "reb", "ast", "tpm", "ra", "oth"):
                m = test & um & sm & ((fam == fname) if fname != "ALL" else True)
                if m.sum() < 400: continue
                dl = (L0 - L1)[m]; lo, hi = boot_mean(dl[:, None].ravel(), dayidx[m], nd, rng, 400) if True else (0, 0)
                pl = [float((L0 - lp)[m].mean()) for lp in LP]
                line = f"LL6|{APP}|{uname}|{sname}|{fname}|n={int(m.sum())}|LL hre {Lh[m].mean():.5f} M0 {L0[m].mean():.5f} M1 {L1[m].mean():.5f}|dLL(M0-M1) {1e4*dl.mean():+.1f}e-4 [{1e4*lo:+.1f},{1e4*hi:+.1f}]|dLL(hre-M0) {1e4*(Lh-L0)[m].mean():+.1f}e-4 [{1e4*boot_mean((Lh-L0)[m], dayidx[m], nd, rng, 400)[0]:+.1f},{1e4*boot_mean((Lh-L0)[m], dayidx[m], nd, rng, 400)[1]:+.1f}]|dBrier(M0-M1) {1e4*(B0-B1)[m].mean():+.1f}e-4|placebo dLL mean {1e4*np.mean(pl):+.1f} min {1e4*np.min(pl):+.1f} max {1e4*np.max(pl):+.1f}e-4|real>placebo-max {dl.mean() > np.max(pl)}"
                if L2 is not None: line += f"|dLL(M1-M2 official-inj) {1e4*(L1 - L2)[m].mean():+.1f}e-4"
                P(line, flush=True)

def pool_mask(C, legs):
    ids = {}
    for (d, b), L in C.b2.items():
        qb = C.qbm.get(d.replace(day=1))
        if not qb or b not in qb: continue
        for l in L[:qb[b]]:
            if l["team"] is not None: ids[id(l)] = True
    return np.array([id(l) in ids for l in legs])

def day_flags(C, key, frac=.10):
    """flag bottom `frac` of the day's baseline-qualified pool by key(l) (lower = worse)."""
    day = collections.defaultdict(list)
    for (d, b), L in C.b2.items():
        qb = C.qbm.get(d.replace(day=1))
        if not qb or b not in qb: continue
        for l in L[:qb[b]]:
            if l["team"] is not None: day[d].append(l)
    fl = {}
    for d, Ls in day.items():
        k = max(1, int(math.ceil(frac * len(Ls)))); srt = sorted(Ls, key=lambda l: (key(l), l["pid"]))
        for j, l in enumerate(srt): fl[id(l)] = j < k
    return fl

def layer_runs(C, pmk, only=None):
    """returns dict layer -> (dd, cnt) for the model probabilities stored in leg key pmk."""
    res = {}
    for nm, w in (("R1 blend.25 requal", .25), ("R2 blend.5 requal", .5), ("R3 model requal", 1.0)):
        if only is not None and nm not in only: continue
        for l in C.legs: l["evb"] = ((1 - w) * l["hre"] + w * l[pmk]) * l["mm"]
        b2, qbm = f3.wf_qual(C.legs, C.cfg[:6], "evb"); res[nm] = f4.run2(b2, C.cfg, qbm, "evb")
    for l in C.legs: l["evb"] = l[pmk] * l["mm"]
    res["R4 FQ rerank pm"] = C.run(adj=lambda l: l["ev"] - l["evb"])
    for l in C.legs: l["evb"] = (.5 * l["hre"] + .5 * l[pmk]) * l["mm"]
    res["R5 FQ rerank blend.5"] = C.run(adj=lambda l: l["ev"] - l["evb"])
    if only is not None: return res, None, None
    fl6 = day_flags(C, lambda l: l[pmk]); res["R6 veto bottom10% pm"] = C.run(veto=lambda l: fl6.get(id(l), False))
    fl7 = day_flags(C, lambda l: l[pmk] - l["hre"]); res["R7 veto bottom10% pm-hre"] = C.run(veto=lambda l: fl7.get(id(l), False))
    return res, fl6, fl7

def vs_plc(C, dda, plc_runs, rng):
    days = sorted(set(C.ddb) | set(dda) | set().union(*[set(p[0]) for p in plc_runs])); nb = max(1, sum(C.cntb.values()))
    xa = np.array([dda.get(d, 0.0) for d in days]); xp = np.mean([[p[0].get(d, 0.0) for d in days] for p in plc_runs], axis=0); dx = xa - xp
    pt = 100 * dx.sum() / nb; bb = []
    for _ in range(BB): ix = rng.integers(0, len(days), len(days)); bb.append(100 * dx[ix].sum() / nb)
    lo, hi = np.percentile(bb, [5, 95]); return pt, lo, hi

def slip_block(label, legs, Cs, pmk, plc_arrays, only, rng, table, leg_evidence=False):
    real = {}; flags = {}
    for name, C in Cs.items(): real[name], fl6, fl7 = layer_runs(C, pmk, only); flags[name] = (fl6, fl7)
    if leg_evidence:
        for name, C in Cs.items():
            for tag, fl in zip(("R6", "R7"), flags[name]):
                a = [l["won"] - l["hre"] for l in C.legs if id(l) in fl and fl[id(l)]]; b = [l["won"] - l["hre"] for l in C.legs if id(l) in fl and not fl[id(l)]]
                P(f"VETOLEG6|{name}|{tag}|flagged n={len(a)} res {100*np.mean(a):+.2f}pt vs unflagged n={len(b)} res {100*np.mean(b):+.2f}pt|diff {100*(np.mean(a)-np.mean(b)):+.2f}pt", flush=True)
    store = {(name, ly): [] for name in Cs for ly in real[name]}
    for s_, arr in enumerate(plc_arrays):
        for i, l in enumerate(legs): l["pmp"] = float(arr[i])
        for name, C in Cs.items():
            rs, _, _ = layer_runs(C, "pmp", only)
            for ly in rs: store[(name, ly)].append(rs[ly])
        P(f"INFO6|{label[:12]} placebo seed {s_+1}/{len(plc_arrays)} done", flush=True)
    t0 = []
    for name, C in Cs.items():
        sb = stats(C.ddb, C.cntb)
        if label.startswith("PRIMARY"): P(f"BASE6|{name}|{f2.summarize(C.ddb, C.cntb)}", flush=True)
        for ly, (dda, cnta) in real[name].items():
            dl = C.delta(dda, cnta); lo, hi = f3.delta_ci(C.ddb, C.cntb, dda, cnta, rng); sa = stats(dda, cnta)
            runs = store[(name, ly)]; pd = np.array([C.delta(*r) for r in runs]) if runs else np.zeros((1, 3)); beat = 100 * (pd[:, 2] < dl[2]).mean() if runs else float("nan")
            vpl = vs_plc(C, dda, runs, rng) if runs else (float("nan"),) * 3
            vd = verdict_pre(dl, lo, pd, beat); t0.append([label, ly, name, sa, sb, dl, (lo, hi), pd, beat, vd, vpl])
    for ly in {t[1] for t in t0}:
        pos = sum(1 for t in t0 if t[1] == ly and t[5][2] > 0)
        for t in t0:
            if t[1] == ly and t[9] == "adopt-cand(pre)" and pos < (3 if APP == "underdog" else 2): t[9] = "shadow (fails cross-structure)"
            if t[1] == ly and t[9] == "adopt-cand(pre)" and not (t[10][1] > 0): t[9] = "adopt-cand(pre) but real-minus-placebo CI spans 0"
    table.extend([tuple(t) for t in t0])

def main():
    conn, G, legs = prep(); xo = load_xo(conn)
    XB, XF, XO, ok = build_matrix(legs, G, xo, conn)
    n = len(legs); y = np.array([float(l["won"]) for l in legs]); dates = np.array([l["d"] for l in legs], dtype=object)
    sidearr = np.array([l["side"] for l in legs]); mstart = np.array([l["d"].replace(day=1) for l in legs], dtype=object)
    hq = np.digitize(XB[:, 0], np.quantile(XB[ok, 0], np.linspace(0, 1, 21)[1:-1]))
    strat = np.array([hash((l["side"], famof(l["prop"]), l["b"][2], int(hq[i]))) for i, l in enumerate(legs)], dtype=np.int64)
    rng = np.random.default_rng(606)
    P0 = wf_predict(XB, XF, XO, y, ok, sidearr, dates, mstart, strat, "m0"); P1 = wf_predict(XB, XF, XO, y, ok, sidearr, dates, mstart, strat, "m1")
    PX = wf_predict(XB, XF, XO, y, ok, sidearr, dates, mstart, strat, "m2")
    pairs = [wf_predict(XB, XF, XO, y, ok, sidearr, dates, mstart, strat, "pair", np.random.default_rng(900 + s_)) for s_ in range(NPLAC)]
    plc = [p[0] for p in pairs]; plc0 = [p[1] for p in pairs]
    cov = np.mean(~np.isnan(P1[ok & np.array([d >= TEST_FROM for d in dates])]))
    P(f"INFO6|WF predictions coverage on test legs={cov:.3f}|lam={LAM}|nplac={NPLAC}|placeable={PLACE}", flush=True)
    for i, l in enumerate(legs):
        l["pm"] = float(P1[i]) if not np.isnan(P1[i]) else l["hre"]; l["pm0"] = float(P0[i]) if not np.isnan(P0[i]) else l["hre"]
    Cs = {}
    for name in CFG_NAMES: Cs[name] = f4.Cfg(legs, name)
    pools = {}
    for name in CFG_NAMES:
        if name in ("UD2x3", "UD4x3", "PP5x6T54"): pools["POOL_" + name] = pool_mask(Cs[name], legs)
    preds = dict(m0=P0, m1=P1, m2=PX, plc=plc)
    if MODE in ("all", "ll"): ll_report(legs, y, ok, dates, preds, pools, rng)
    if MODE in ("all", "slip"):
        hre_arr = np.array([l["hre"] for l in legs])
        res_ = lambda arr: np.where(np.isnan(arr), hre_arr, arr)
        table = []
        slip_block("PRIMARY M1", legs, Cs, "pm", [res_(p) for p in plc], None, rng, table, leg_evidence=True)
        # post-hoc DECOMPOSITION of the primary result (declared as diagnostic, not a new hypothesis): which block carries the gain?
        for i, l in enumerate(legs): l["pm0k"] = float(P0[i]) if not np.isnan(P0[i]) else l["hre"]; l["pmF"] = min(max(l["hre"] + l["pm"] - l["pm0k"], .02), .98)
        only = {"R1 blend.25 requal", "R3 model requal", "R4 FQ rerank pm", "R5 FQ rerank blend.5"}
        slip_block("D1 M0 (BASE block only: rank/price/family/line_type recalibration)", legs, Cs, "pm0k", [res_(p) for p in plc0], only, rng, table)
        slip_block("D2 FACTOR increment only: hre + (M1 - M0)", legs, Cs, "pmF", [np.clip(hre_arr + res_(a) - res_(b), .02, .98) for a, b in zip(plc, plc0)], only, rng, table)
        for lab, ly, name, sa, sb, dl, ci, pd, beat, vd, vpl in table:
            P(f"TABLE6|{APP}|{lab}|{ly}|{name}|ROI after {sa['roi']:+.1f} (base {sb['roi']:+.1f})|25/26 {sa['r1']:+.1f}|26/27 {sa['r2']:+.1f}|lose {sa['lose']:.0f}%|run {sa['run']}|DD {sa['dd']:.1f}u|delta {dl[2]:+.1f} [{ci[0]:+.1f},{ci[1]:+.1f}] (25/26 {dl[0]:+.1f}, 26/27 {dl[1]:+.1f})|plc mean {pd[:,2].mean():+.1f} p90 {np.percentile(pd[:,2],90):+.1f} beat {beat:.0f}%|real-minus-placebo-mean {vpl[0]:+.1f} [{vpl[1]:+.1f},{vpl[2]:+.1f}]|slips {sb['n']}->{sa['n']}|{vd}", flush=True)
        prim = [t for t in table if t[0].startswith("PRIMARY")]
        P(f"MULT6|{APP}|primary cells={len(prim)}|beat>=90% placebo: {sum(1 for t in prim if t[8]>=90)} (chance ~{0.1*len(prim):.1f})|shadow-or-better(pre-reg): {sum(1 for t in prim if t[9].startswith('shadow') or t[9].startswith('adopt'))}|delta>0: {sum(1 for t in prim if t[5][2]>0)}|real-minus-placebo CI low>0: {sum(1 for t in prim if t[10][1]>0)}", flush=True)
    import psycopg
    f2.save(psycopg.connect(os.environ["DATABASE_URL"]))

if __name__ == "__main__": main()
