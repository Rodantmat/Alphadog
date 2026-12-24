#!/usr/bin/env python3
"""X2 MINRISK R1 (research only): can the right tail of minutes (actual >= expected + 4 / + 6) be predicted at the baseline cut-off, and does it help the LESS / MORE legs?
Reads existing tables and modules unchanged (x2_bv2_core, research_x2_r6test, research_x2_under). Writes ONLY nba_research.x2_minrisk_{scores,out,models}.
Documentation: nba/research/X2_MINRISK_R1.md

STAGE=dev    nothing dated after 2026-06-30 enters any feature, model or leg table. Walk-forward monthly scores, dev/validation leg grid. Scores stored.
STAGE=final  2026-27, once, after RULES below was committed. Months up to 2026-06 are read back from the stored dev scores; Oct-Dec 2026 are fitted here. Leak certification.
As-of: features of date d use games dated < d, the schedule, the baseline day layer of d and the injury report listing in force at the baseline cut-off of d.
Models for a month use games before its first day. Hyper-parameters are fixed in advance, nothing is tuned.
"""
import hashlib, json, lzma, os, pickle, subprocess, sys, time, traceback, warnings
warnings.filterwarnings("ignore")
STAGE = os.environ.get("STAGE", "dev"); PART = os.environ.get("PART", ""); SYN = os.environ.get("SYN") == "1"
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); TMP = os.environ.get("MR_TMP", "/tmp") + "/minrisk.pkl"
if not PART and not SYN: subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm==4.5.0", "numba"])
import numpy as np, pandas as pd
END = "2026-06-30" if STAGE == "dev" else "2026-12-31"; DEV1 = "2026-01-31"; VAL1 = "2026-06-30"; T0 = time.time(); VER = "minrisk_r1"
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)

# ---- FROZEN RULES (filled in and committed before the only 2026-27 read). id: (app, side, key, N, filter) ; see select()
RULES = {}

OUT = []
def clean(v):
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, (list, tuple, np.ndarray)): return [clean(x) for x in v]
    if isinstance(v, dict): return {k: clean(x) for k, x in v.items()}
    if isinstance(v, float): return None if not np.isfinite(v) else round(v, 5)
    return v
def emit(sec, **r): OUT.append((STAGE, PART, sec, len(OUT), json.dumps({k: clean(v) for k, v in r.items()}, default=str)))
def save(c):
    if SYN: json.dump(OUT, open(f"{TMP}.{STAGE}.{PART}.json", "w")); return
    with c.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_minrisk_out (stage text, part text, section text, row_no int, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_minrisk_out WHERE stage=%s AND part=%s", (STAGE, PART))
        with cur.copy("COPY nba_research.x2_minrisk_out FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)
def window(d): return np.where(d <= DEV1, "dev", np.where(d <= VAL1, "val", "final"))
def season(d): return np.where(d < "2025-08-01", "2024-25", np.where(d < "2026-08-01", "2025-26", "2026-27"))

# ================================================================== PART A: features and models
TARGETS = {"up4": 4, "up6": 6, "dn4": -4}
QL = [.03, .10, .25, .50, .75, .90, .97]
def ewx(X, V, W, pid, sea, hl, sd=.8):
    """decayed weighted sums per entity, rows in order. V (n,k), W (n,k)"""
    S, Q = X._ew(np.nan_to_num(np.asarray(V, float)) * W, np.asarray(W, float), pid.astype(np.int64), sea.astype(np.int64), np.array([.5 ** (1 / hl)]), sd); return S[:, 0], Q[:, 0]

def build(X, h, t, rows, y, played, FX, stt, BS, birth):
    """every feature is a pure function of information dated before the row's date, plus schedule, day layer and listing of that date. BS: stored baseline rows (C and D) by pid, gid"""
    F = FX["F"]; n = len(rows); rd = X.dn(rows.d); hd = X.dn(h.d); td = X.dn(t.d); C = {}
    z = rows[["pid", "gid"]].merge(BS, on=["pid", "gid"], how="left"); mpc = z.mpc.values.astype(float); ex = z.ex.values.astype(float); pp = z.pp.values.astype(float)
    m10 = np.nan_to_num(F.min_ew10.values); mis = np.nan_to_num(F.missed.values); src = rows.src.values; gone = src == 9; s1 = np.isin(src, [1, 9]); pc = F.posc.values.astype(int)
    AX = X.day_features(rows, FX, stt, np.where(np.isfinite(mpc), mpc, np.nan_to_num(F.min_ew5.values)))
    for k in X.MINF1: C[k] = F[k].values
    for k in AX.columns: C["a_" + k] = AX[k].values
    C.update(ex=ex, bq90=z.q90.values - ex, bq10=z.q10.values - ex, bsd=z.sdv.values, pplay=pp, ex_c=ex - mpc, src=src.astype(float))
    for k in ("min_ew1", "min_ew3", "min_ew10", "min_ew20"): C["ex_" + k] = ex - F[k].values
    base_cols = list(C)
    # ---------------- history of the player's own surprises (minutes minus what the baseline day layer expected; before 2024-10 minus the 5-game mean)
    ys = y["min"].values.astype(float); e0 = np.where(np.isfinite(ex), ex, F.min_ew5.values.astype(float)); res = ys - e0
    zz = h[["pid", "gid"]].merge(pd.DataFrame(dict(pid=rows.pid.values, gid=rows.gid.values, res=res, m10=F.min_ew10.values)).drop_duplicates(["pid", "gid"]), on=["pid", "gid"], how="left")
    r = zz.res.values; ok = np.isfinite(r).astype(float); r0 = np.nan_to_num(r); pid = h.pid.values.astype(np.int64); sea = pd.factorize(h.season, sort=True)[0].astype(np.int64); mn = h["min"].values.astype(float)
    pm = dict(zip(zip(t.tid.values, t.gid.values), t.pm.values.astype(float))); hpm = np.array([pm.get(k, 0.) for k in zip(h.tid.values, h.gid.values)])
    bl = (np.abs(hpm) >= 15) * ok; cl = (np.abs(hpm) <= 5) * ok; q4 = h.min_q4.values.astype(float); okq = np.isfinite(q4) * 1.
    ixh = FX["ix"]; J = np.maximum(ixh, 0); no = ixh < 0
    def put(k, v): v = np.asarray(v, float)[J].copy(); v[no] = np.nan; C[k] = v
    def sm(V, W, hl, k0, pr): a, b = ewx(X, np.asarray(V, float)[:, None], np.asarray(W, float)[:, None], pid, sea, hl); return (a[:, 0] + k0 * pr) / (b[:, 0] + k0)
    for hl in (5, 25):
        put(f"h_up4_{hl}", sm(r0 >= 4, ok, hl, 5, .2)); put(f"h_up6_{hl}", sm(r0 >= 6, ok, hl, 5, .11)); put(f"h_dn4_{hl}", sm(r0 <= -4, ok, hl, 5, .2)); put(f"h_res_{hl}", sm(r0, ok, hl, 5, 0.)); put(f"h_abs_{hl}", sm(np.abs(r0), ok, hl, 5, 4.4)); put(f"h_pos_{hl}", sm(np.maximum(r0, 0), ok, hl, 5, 2.2))
    put("h_blow", sm(r0, bl, 25, 5, 0.)); put("h_close", sm(r0, cl, 25, 5, 0.)); put("h_q4blow", sm(np.nan_to_num(q4), bl * okq, 25, 4, 5.) - sm(np.nan_to_num(q4), (1 - bl) * okq, 25, 4, 5.)); put("h_q4", sm(np.nan_to_num(q4), okq, 10, 3, 5.))
    sh = np.maximum(mn - np.nan_to_num(q4), 0) / 36.; put("h_q4share", sm(np.nan_to_num(q4) / 12 - sh, okq, 10, 4, 0.))
    pf = h.pf.values.astype(float); one = np.ones(len(h)); m10h = np.nan_to_num(zz.m10.values); ft = ((pf >= 5) & (mn < m10h - 3)) | (pf >= 6); put("h_ft", sm(ft, one, 30, 8, .05)); put("h_pf", sm(pf, one, 20, 5, 2.)); ftr = sm(ft, one, 30, 8, .05); pf36 = sm(pf, one, 20, 5, 2.) / np.maximum(sm(mn, one, 20, 5, 20.), 5) * 36
    us = (h.fga + .44 * h.fta + h.tov).values.astype(float); u3 = ewx(X, us[:, None], one[:, None], pid, sea, 3)[0][:, 0] / np.maximum(ewx(X, mn[:, None], one[:, None], pid, sea, 3)[0][:, 0], 5) * 36; u20 = ewx(X, us[:, None], one[:, None], pid, sea, 20)[0][:, 0] / np.maximum(ewx(X, mn[:, None], one[:, None], pid, sea, 20)[0][:, 0], 5) * 36
    put("h_us20", u20); put("h_ustr", u3 - u20)
    g = h.groupby("pid", sort=False)["min"]; ro = {k: g.rolling(k, min_periods=min(k, 3)) for k in (5, 10, 20)}; R = {}
    for k in (5, 10, 20): R[f"mx{k}"] = ro[k].max().values; R[f"av{k}"] = ro[k].mean().values
    R["sd10"] = ro[10].std().values; R["sk20"] = ro[20].skew().values; R["mn10"] = ro[10].min().values
    hot = (mn > np.concatenate([[np.nan], R["av10"][:-1]]) + 4) & (np.concatenate([[-1], pid[:-1]]) == pid)
    put("r_hot10", pd.Series(hot * 1.).groupby(pid).rolling(10, min_periods=1).mean().values)
    put("r_mx20av", R["mx20"] - R["av20"]); put("r_mx10av", R["mx10"] - R["av10"]); put("r_mx5av", R["mx5"] - R["av5"]); put("r_sd10", R["sd10"]); put("r_sk20", R["sk20"]); put("r_mn10av", R["av10"] - R["mn10"])
    def lag(v, k): s = pd.Series(np.asarray(v, float)); return s.groupby(pid).shift(k).values
    L = np.column_stack([mn] + [lag(mn, k) for k in range(1, 10)])
    for k in (3, 5, 10): w = (k - 1) / 2 - np.arange(k); put(f"r_sl{k}", (L[:, :k] * w).sum(1) / (w ** 2).sum())
    put("r_res1", r0); put("r_res2", lag(r0, 1)); put("r_res3m", (r0 + np.nan_to_num(lag(r0, 1)) + np.nan_to_num(lag(r0, 2))) / 3)
    st = np.nan_to_num(h.starter.values.astype(float)); sl = np.nan_to_num(lag(st, 1)); put("r_st3", (st + sl + np.nan_to_num(lag(st, 2))) / 3); put("r_stch", st - sl); put("r_stchg20", sm(np.abs(st - sl), one, 15, 3, .1))
    for k in ("mx20", "mx10"): v = R[k][J].copy(); v[no] = np.nan; C["r_ex_" + k] = v - ex
    # ---------------- team rotation habits, both teams
    tk = {k: i for i, k in enumerate(zip(t.tid.values, t.gid.values))}; hti = np.array([tk[k] for k in zip(h.tid.values, h.gid.values)]); nt = len(t); T = np.zeros((nt, 9))
    o = np.lexsort((-mn, hti)); hs = hti[o]; stt_ = np.r_[0, np.flatnonzero(np.diff(hs)) + 1]; rk = np.arange(len(o)) - np.repeat(stt_, np.diff(np.r_[stt_, len(o)]))
    T[:, 0] = np.bincount(hti, mn >= 10, nt); T[:, 1] = np.bincount(hs, mn[o] * (rk < 5), nt); T[:, 2] = np.bincount(hs, mn[o] * (rk < 8), nt); tot = np.bincount(hti, mn, nt)
    T[:, 3] = tot > 247; T[:, 4] = np.abs(t.pm.values) <= 5; T[:, 5] = np.abs(t.pm.values) >= 15; T[:, 6] = np.bincount(hti, np.abs(r0) * ok, nt) / np.maximum(np.bincount(hti, ok, nt), 1); T[:, 7] = np.bincount(hti, np.abs(st - sl), nt); T[:, 8] = np.bincount(hti, pf, nt)
    tid = t.tid.values.astype(np.int64); ts = pd.factorize(t.season, sort=True)[0].astype(np.int64); PRT = np.array([9.5, 165., 220., .06, .28, .25, 4.4, .8, 20.]); nm = ["n10", "top5", "top8", "ot", "close", "blow", "absres", "stchg", "pf"]; E = {}
    for hl in (4, 20): a, b = ewx(X, T, np.ones_like(T), tid, ts, hl, .5); E[hl] = (a + 5 * PRT) / (b + 5)
    ti = FX["t_ix"]; oi = X.lookup(tid, td, rows.opp.values.astype(np.int64), rd)
    for j, k in enumerate(nm):
        a = np.where(ti >= 0, E[20][np.maximum(ti, 0), j], PRT[j]); b = np.where(oi >= 0, E[20][np.maximum(oi, 0), j], PRT[j])
        if k in ("n10", "top5", "top8", "absres", "stchg"): C["t_" + k] = a; C["t_tr_" + k] = np.where(ti >= 0, E[4][np.maximum(ti, 0), j] - E[20][np.maximum(ti, 0), j], 0.)
        else: C["t_" + k] = a + b
    # season phase: completed games and record so far
    w = pd.DataFrame(dict(tid=tid, s=ts, w=(t.pm.values > 0) * 1.)); cw = w.groupby(["tid", "s"]).w.cumsum().values; cn = w.groupby(["tid", "s"]).cumcount().values + 1; wp = (cw + 5) / (cn + 10); same = (ti >= 0) & (t.season.values[np.maximum(ti, 0)] == rows.season.values)
    C["p_gno"] = np.where(same, cn[np.maximum(ti, 0)], 0).astype(float); wpr = np.where(same, wp[np.maximum(ti, 0)], .5); C["p_win"] = wpr; C["p_tank"] = np.maximum(C["p_gno"] - 50, 0) / 32 * np.maximum(.45 - wpr, 0) * 10
    byr = rows.pid.map(birth).values.astype(float); age = (rd - byr) / 365.25; C["p_age"] = age
    # ---------------- who may still miss the game: probability-weighted vacated minutes, rest candidates, depth, foul-prone competitors
    out = np.where(np.isin(stt, ["O", "D", "X"]) | gone | ((stt == "N") & (mis >= 1)) | ((stt == "") & (mis >= 5)), 1., 0.); act = 1 - out; m10a = np.where(m10 >= 8, m10, 0.); pab = np.where(np.isfinite(pp), np.clip(1 - pp, 0, 1), .1) * act * (mis < 5); code = pd.factorize(rows.gid.values.astype(np.int64) * 100 + rows.tid.values % 100)[0]; ng = code.max() + 1
    def tot_(v, by=None): k = code if by is None else code * 4 + by; return np.bincount(k, v, ng * (1 if by is None else 4))[k] - v
    pv = pab * m10a; C["u_pv"] = tot_(pv); C["u_pvs"] = tot_(pv, pc); q_ = np.isin(stt, ["Q", "P"]) * act; C["u_nq"] = tot_(q_ * (m10a > 0)); C["u_qmin"] = tot_((stt == "Q") * act * m10a); C["u_star"] = tot_(pab * (m10a >= 28) * m10a)
    mx = pd.Series(pv).groupby(code).transform("max").values; C["u_mx"] = np.where(pv >= mx, 0., mx)
    hl_ = act * m10a * s1; C["d_n10"] = tot_((hl_ >= 10) * 1.); C["d_n10s"] = tot_((hl_ >= 10) * 1., pc); C["d_min"] = tot_(hl_); C["d_mins"] = tot_(hl_, pc)
    exa = np.nan_to_num(ex) * act * np.isfinite(ex); C["d_exsum"] = tot_(exa) + exa; C["d_exppsum"] = tot_(exa * (1 - pab)) + exa; C["d_gap"] = 240 - C["d_exppsum"]; C["d_shr"] = np.nan_to_num(ex) / np.maximum(C["d_exsum"], 60)
    C["d_exs"] = tot_(exa, pc); C["d_exnear"] = tot_(np.where(exa >= 14, exa, 0), pc)
    fts = np.where(no, .05, ftr[J]); C["f_same"] = tot_(hl_ * fts, pc); C["f_all"] = tot_(hl_ * fts); C["f_pf36s"] = tot_(hl_ * np.where(no, 3.3, pf36[J]), pc) / np.maximum(C["d_mins"], 8); C["f_opp"] = FX["ofp"][:, X.FULL.index("pf")]; C["f_oppfta"] = FX["of"][:, X.FULL.index("fta")]
    nw = np.nan_to_num(F.newteam.values); C["n_new"] = tot_(act * nw * m10a); C["n_back"] = tot_(act * (np.nan_to_num(F.since_gap.values, nan=50) <= 3) * m10a)
    # short-absence habit from earlier dates only (all candidate rows of that player), in general and on the second night of a back-to-back
    b2b = np.nan_to_num(F.b2b.values); done = np.isin(rows.gid.values, h.gid.unique()); hist = done & (src == 1) & (mis < 3) & (m10 >= 8); o = np.lexsort((rd, rows.pid.values)); o = o[hist[o]]; kp, kd = rows.pid.values[o].astype(np.int64), rd[o]; ms = (~played[o]) * 1.
    a, b = ewx(X, np.column_stack([ms, ms]), np.column_stack([np.ones(len(o)), b2b[o]]), kp, np.zeros(len(o)), 40, 1.); i = X.lookup(kp, kd, rows.pid.values.astype(np.int64), rd); I = np.maximum(i, 0)
    rg = np.where(i >= 0, (a[I, 0] + 8 * .07) / (b[I, 0] + 8), .07); rb = np.where(i >= 0, (a[I, 1] + 4 * .12) / (b[I, 1] + 4), .12); hz = np.where(b2b > 0, rb, rg) * act * (mis < 1) * (~np.isin(stt, ["Q", "P"])); C["u_rest"] = tot_(hz * m10a); C["u_rests"] = tot_(hz * m10a, pc); C["u_restb"] = C["u_rest"] * b2b
    C["u_old"] = tot_(b2b * act * (np.nan_to_num(age) >= 32) * (m10a >= 24) * m10a); C["u_own"] = rg
    # ---------------- absorption: how this player moved in earlier games when these very teammates were missing
    dgi = np.where(done)[0]; ab_ = done & ~played & (src == 1) & (m10 >= 12) & (mis < 25); lift = ys - m10
    gk = rows.gid.values.astype(np.int64) * 100 + rows.tid.values % 100; byg = {}
    for i_ in np.where(ab_)[0]: byg.setdefault(gk[i_], []).append(i_)
    want = np.where((out > 0) & s1 & (m10 >= 12) & (mis < 25), np.clip(1 - mis / 25, 0, 1), 0.); unc = np.where((out == 0) & (pab >= .12) & (m10 >= 12), pab, 0.); tgt = {}
    for i_ in np.where((want > 0) | (unc > 0))[0]: tgt.setdefault(gk[i_], []).append(i_)
    P = np.zeros((n, 5)); acc = {}; od = np.argsort(rd, kind="stable"); cut = np.r_[0, np.flatnonzero(np.diff(rd[od])) + 1, n]; pidr = rows.pid.values.astype(np.int64).tolist(); rl = res.tolist(); ll = lift.tolist(); gl = gk.tolist(); src1 = (src != 9).tolist(); pl = played.tolist(); wl = want.tolist(); ul = unc.tolist()
    for a_, b_ in zip(cut[:-1], cut[1:]):
        ix = od[a_:b_].tolist()
        for i_ in ix:
            lst_ = tgt.get(gl[i_])
            if not lst_ or not src1[i_]: continue
            p0 = P[i_]
            for j in lst_:
                if j == i_: continue
                v = acc.get((pidr[i_], pidr[j]))
                if v is None: continue
                if wl[j] > 0: p0[0] += wl[j] * v[1] / (v[0] + 4); p0[1] += wl[j] * v[2] / (v[0] + 4); p0[4] += v[0]
                else: p0[2] += ul[j] * v[1] / (v[0] + 4); p0[3] += ul[j] * v[2] / (v[0] + 4)
        for i_ in ix:
            if not pl[i_] or rl[i_] != rl[i_]: continue
            for j in byg.get(gl[i_], ()):
                v = acc.setdefault((pidr[i_], pidr[j]), [0, 0., 0.]); v[0] += 1; v[1] += rl[i_]; v[2] += ll[i_]
    for j, k in enumerate(("c_res_out", "c_lift_out", "c_res_unc", "c_lift_unc", "c_n_out")): C[k] = P[:, j]
    vg = np.bincount(code, ab_ * m10 * np.clip(1 - mis / 15, 0, 1), ng)[code]; vv = h[["pid", "gid"]].merge(pd.DataFrame(dict(pid=rows.pid.values, gid=rows.gid.values, vg=vg, lf=lift)).drop_duplicates(["pid", "gid"]), on=["pid", "gid"], how="left"); x_ = np.nan_to_num(vv.vg.values) / 10; l_ = vv.lf.values; k_ = np.isfinite(l_) * 1.; l_ = np.nan_to_num(l_)
    A, B = ewx(X, np.column_stack([x_, l_, x_ * x_, x_ * l_]), np.repeat(k_[:, None], 4, 1), pid, sea, 30, .8); W = np.maximum(B[:, 0], 1e-9); cv = A[:, 3] / W - A[:, 0] * A[:, 1] / W ** 2; va = A[:, 2] / W - (A[:, 0] / W) ** 2; slope = cv * W / (va * W + 15.)
    put("c_slope", slope); vnow = (C["a_vt"] + C["u_pv"]) / 10; C["c_abs"] = np.nan_to_num(C["c_slope"]) * (vnow - np.where(no, 0, (A[:, 0] / W)[J])); C["c_absu"] = np.nan_to_num(C["c_slope"]) * C["u_pv"] / 10
    M = pd.DataFrame({k: np.asarray(v, np.float32) for k, v in C.items()}); M = M.replace([np.inf, -np.inf], np.nan); return M, base_cols, res, out

def facts(X, h, t, rows, y, played, stt, BS, FX, out):
    """after-the-fact causes (diagnosis only, never a feature)"""
    z = rows[["pid", "gid"]].merge(BS, on=["pid", "gid"], how="left"); ex = z.ex.values.astype(float); ys = y["min"].values.astype(float); m10 = np.nan_to_num(FX["F"].min_ew10.values); code = pd.factorize(rows.gid.values.astype(np.int64) * 100 + rows.tid.values % 100)[0]; ng = code.max() + 1; src = rows.src.values
    pmd = dict(zip(zip(t.tid.values, t.gid.values), t.pm.values.astype(float))); m = np.array([pmd.get(k, np.nan) for k in zip(rows.tid.values, rows.gid.values)]); tm = h.groupby(["gid", "tid"])["min"].sum(); tl = np.array([tm.get(k, np.nan) for k in zip(rows.gid.values, rows.tid.values)])
    done = np.isin(rows.gid.values, h.gid.unique()); late = done & ~played & (out == 0) & (src != 9) & (m10 >= 15); mis = np.nan_to_num(FX["F"].missed.values); late &= mis < 5
    h2 = h[["pid", "gid", "min_q3", "min_q4", "pf"]]; k = rows[["pid", "gid"]].merge(h2, on=["pid", "gid"], how="left"); inj = played & (m10 >= 15) & (ys < .65 * np.where(np.isfinite(ex), ex, m10)) & (k.min_q4.values == 0) & (k.pf.values < 5); foul = played & (m10 >= 15) & (k.pf.values >= 5) & (ys < np.where(np.isfinite(ex), ex, m10) - 3)
    def others(f): v = f.astype(float); return np.bincount(code, v, ng)[code] - v > 0
    s = pd.DataFrame(dict(p=h.pid.values, m=h["min"].values)); nx = (s.groupby("p").m.shift(-1) + s.groupby("p").m.shift(-2) + s.groupby("p").m.shift(-3)) / 3; nx = rows[["pid", "gid"]].merge(h[["pid", "gid"]].assign(nx=nx.values), on=["pid", "gid"], how="left").nx.values
    lq = np.isin(stt, ["Q", "P"])
    return pd.DataFrame(dict(ot=tl > 247, blow=np.abs(m) >= 15, late_abs=others(late), late_abs_q=others(late & lq), late_abs_unl=others(late & ~lq), mate_exit=others(inj), mate_foul=others(foul), role_up=(nx - ex) >= 3))

def gfit(X, M, y, params, rounds):
    import lightgbm as lgb
    p = dict(verbosity=-1, num_leaves=10, learning_rate=.035, min_data_in_leaf=250, feature_fraction=.35, bagging_fraction=.8, bagging_freq=1, lambda_l2=10., seed=7, deterministic=True, force_col_wise=True, num_threads=os.cpu_count()); p.update(params)
    return lgb.train(p, lgb.Dataset(M, y), rounds)
def ridge_fit(M, y, lam=300.):
    med = np.nanmedian(M, 0); med = np.nan_to_num(med); Z = np.where(np.isnan(M), med, M); mu = Z.mean(0); sd = Z.std(0) + 1e-6; Z = np.clip((Z - mu) / sd, -5, 5); Z = np.column_stack([np.ones(len(Z)), Z]); b = np.zeros(Z.shape[1]); b[0] = np.log(y.mean() / (1 - y.mean())); L = np.full(len(b), lam); L[0] = 0
    for _ in range(12):
        p = 1 / (1 + np.exp(-Z @ b)); s = np.linalg.solve((Z.T * (p * (1 - p))) @ Z + np.diag(L), Z.T @ (y - p) - L * b); b += s
        if np.abs(s).max() < 1e-6: break
    return med, mu, sd, b
def ridge_pred(m, M): med, mu, sd, b = m; Z = np.where(np.isnan(M), med, M); Z = np.clip((Z - mu) / sd, -5, 5); return 1 / (1 + np.exp(-(b[0] + Z @ b[1:])))
CUTS = [10, 16, 22, 28, 33]
def cell_of(ex, bsd_, msd): return np.searchsorted(CUTS, ex) * 3 + np.searchsorted([5, 7.5], np.nan_to_num(msd, nan=6.))
NM = np.array([.0125, .05, .15, .25, .35, .45, .55, .65, .75, .85, .925, .975]); NW = np.array([.025, .05, .1, .1, .1, .1, .1, .1, .1, .1, .05, .05]); NW = NW / NW.sum()
def month_models(X, M, res, tr, sets, mth):
    out = {}; Mv = M.values
    for nm, cols in sets.items():
        ci = [M.columns.get_loc(k) for k in cols]; Z = Mv[np.ix_(np.where(tr)[0], ci)]
        for tg, c in TARGETS.items():
            if nm not in ("full", "base") and tg != "up4": continue
            yy = ((res[tr] >= c) if c > 0 else (res[tr] <= c)).astype(float); out[(nm, tg)] = gfit(X, Z, yy, {"objective": "binary"}, 220)
            if nm == "full": out[("ridge", tg)] = ridge_fit(Z, yy)
        if nm == "full":
            for ql in QL: out[("q", ql)] = gfit(X, Z, res[tr], {"objective": "quantile", "alpha": ql}, 160)
    return out
def month_scores(mods, M, sets, te):
    P = {}; ix = np.where(te)[0]; Mv = M.values
    for k, m in mods.items():
        if k[0] == "ridge": ci = [M.columns.get_loc(c) for c in sets["full"]]; P[f"ridge_{k[1]}"] = ridge_pred(m, Mv[np.ix_(ix, ci)])
        else: ci = [M.columns.get_loc(c) for c in sets["full" if k[0] == "q" else k[0]]]; P[f"q{int(round(k[1]*100)):02d}" if k[0] == "q" else f"{k[0]}_{k[1]}"] = m.predict(Mv[np.ix_(ix, ci)])
    return pd.DataFrame(P, index=ix)
def walk(X, M, rows, res, elig, train_ok, sets, months, keep=()):
    D = rows.d.values; ym = rows.d.dt.to_period("M"); parts = []; kept = {}
    cell = cell_of(M.ex.values, None, M.min_sd.values); CT = {}
    for m in months:
        m0 = np.datetime64(m.start_time); te = elig & (ym == m).values; tr = train_ok & (D < m0)
        if te.sum() == 0 or tr.sum() < 3000: continue
        mods = month_models(X, M, res, tr, sets, m); p = month_scores(mods, M, sets, te); ix = p.index.values
        cq = np.zeros((18, len(NM))); cr = np.zeros((18, 3)); a = res[tr]; b = cell[tr]
        for j in range(18):
            z = a[b == j]; z = z if len(z) >= 150 else a[b // 3 == j // 3]; z = z if len(z) >= 150 else a; cq[j] = np.quantile(z, NM); cr[j] = [(z >= 4).mean(), (z >= 6).mean(), (z <= -4).mean()]
        for j, k in enumerate(TARGETS): p["cell_" + k] = cr[cell[ix], j]
        for j in range(len(NM)): p[f"cn{j:02d}"] = cq[cell[ix], j]
        q = np.sort(p[[f"q{int(round(l*100)):02d}" for l in QL]].values, axis=1)
        for j, l in enumerate(QL): p[f"q{int(round(l*100)):02d}"] = q[:, j]
        parts.append(p); log("month", m, "train", int(tr.sum()), "scored", int(te.sum()))
        if str(m) in keep: kept[str(m)] = mods
    return pd.concat(parts) if parts else pd.DataFrame(), kept

def auc(p, y):
    from scipy.stats import rankdata
    y = np.asarray(y).astype(bool); n1 = y.sum(); n0 = len(y) - n1
    return float((rankdata(p)[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else None
def cslope(X, p, y): b = X.logit_fit(np.log(np.clip(p, 1e-4, .9999) / (1 - np.clip(p, 1e-4, .9999)))[:, None], np.asarray(y, float), 1e-6); return float(b[0]), float(b[1])
def predictability(X, P, names):
    """P: one row per scored played player-game"""
    for lab, sel in (("all", P.ex > 0), ("rotation_ex>=12", (P.ex >= 12) & (P.pplay >= .5)), ("ex>=24", (P.ex >= 24) & (P.pplay >= .5))):
        for w, g in P[sel].groupby("win"):
            days = g.d.values; u, inv = np.unique(days, return_inverse=True); rng = np.random.default_rng(3); bs = [np.concatenate([np.flatnonzero(inv == k) for k in rng.integers(0, len(u), len(u))]) for _ in range(60)] if lab == "rotation_ex>=12" else []
            for tg, c in TARGETS.items():
                y = ((g.res >= c) if c > 0 else (g.res <= c)).values; br = y.mean(); pc = np.clip(g["cell_" + tg].values, .005, .995); b0 = ((pc - y) ** 2).mean()
                for nm in [f"cell_{tg}", f"base_{tg}", f"ridge_{tg}", f"full_{tg}"] + ([f"{x}_up4" for x in names] if tg == "up4" else []) + (["bq90", "bsd"] if c > 0 else []):
                    if nm not in g: continue
                    v = g[nm].values.astype(float); isp = nm not in ("bq90", "bsd"); r = dict(set=lab, window=w, target=tg, model=nm, n=len(g), days=len(u), base=br, auc=auc(v, y))
                    if isp:
                        r["brier"] = ((v - y) ** 2).mean(); r["brier_skill_vs_cell"] = 1 - r["brier"] / b0; r["cal_a"], r["cal_b"] = cslope(X, v, y); r["mean_p"] = v.mean(); o = np.argsort(v, kind="stable"); ch = np.array_split(o, 10); r["dec_pred"] = [v[k].mean() for k in ch]; r["dec_obs"] = [y[k].mean() for k in ch]; r["lift10"] = y[ch[-1]].mean() / br; r["lift1"] = y[ch[0]].mean() / br
                    if bs and nm in (f"full_{tg}",): a = [auc(v[k], y[k]) for k in bs]; b = [auc(v[k], y[k]) - auc(pc[k], y[k]) for k in bs]; r["auc_lo"], r["auc_hi"] = np.quantile(a, [.025, .975]); r["gain_lo"], r["gain_hi"] = np.quantile(b, [.025, .975])
                    emit("predict", **r)
            for l in (.5, .75, .9):
                q = g[f"q{int(l*100):02d}"].values; j = int(np.argmin(np.abs(NM - l))); cn = np.column_stack([g[f"cn{k:02d}"] for k in range(len(NM))]); qc = np.array([np.interp(l, NM, z) for z in cn]); pin = lambda q_: np.mean(np.maximum(l * (g.res.values - q_), (l - 1) * (g.res.values - q_)))
                emit("quantile", set=lab, window=w, q=l, n=len(g), pinball=pin(q), pinball_cell=pin(qc), gain=1 - pin(q) / pin(qc), cover=(g.res.values <= q).mean(), cover_cell=(g.res.values <= qc).mean())
            emit("mae", set=lab, window=w, n=len(g), mae_baseline=np.abs(g.res).mean(), mae_model_median=np.abs(g.res - g.q50).mean(), bias_baseline=g.res.mean(), sd_res=g.res.std())
def base_rates(P):
    P = P.assign(role=np.where(P.st_l1 >= .5, "starter", np.where(P.ex >= 15, "rotation", "fringe")), eb=pd.cut(P.ex, [0, 10, 16, 22, 28, 33, 60]).astype(str), season=season(P.d.values.astype(str)))
    for by in (["season"], ["season", "role"], ["season", "eb"], ["win"], ["win", "role"]):
        for k, g in P.groupby(by): k = k if isinstance(k, tuple) else (k,); emit("base_rate", by="+".join(by), key="|".join(map(str, k)), n=len(g), up4=(g.res >= 4).mean(), up6=(g.res >= 6).mean(), dn4=(g.res <= -4).mean(), res_mean=g.res.mean(), res_sd=g.res.std())
def residual(X, P, feats):
    """how much of the upside is explained only by things nobody knew at the cut-off"""
    G = P[(P.ex >= 12) & (P.pplay >= .5)].copy(); FL = ["ot", "blow", "late_abs", "late_abs_q", "late_abs_unl", "mate_exit", "mate_foul", "role_up"]
    G["y"] = (G.res >= 4).astype(float)
    for w, g in G.groupby("win"):
        dec = pd.qcut(g.full_up4.rank(method="first"), 10, labels=False).values
        for f in FL + ["any_known_later"]:
            v = (g[f] if f in g else (g.ot | g.late_abs | g.mate_exit | g.mate_foul)).values.astype(bool); y = g.y.values; e0 = np.array([y[(dec == k) & ~v].mean() if ((dec == k) & ~v).any() else np.nan for k in range(10)])[dec]
            emit("cause", window=w, cause=f, n=len(g), up4=y.mean(), share_of_rows=v.mean(), share_of_up4=v[y == 1].mean(), rate_with=y[v].mean() if v.any() else None, rate_without=y[~v].mean(), expected_without_same_risk=np.nanmean(e0[v]) if v.any() else None, attributable_share_of_up4=np.nansum((y - e0)[v]) / y.sum())
    past = ["ot", "blow", "late_abs", "mate_exit", "mate_foul"]; tr = (G.win == "dev").values; Z0 = G[feats].values.astype(np.float32); Z1 = np.column_stack([Z0, G[past].values.astype(np.float32)])
    late = np.column_stack([Z0, G[["late_abs"]].values.astype(np.float32)])
    for nm, Z in (("cutoff_features", Z0), ("plus_late_absence_known", late), ("plus_all_game_facts", Z1)):
        for obj in ("binary", "regression"):
            m = gfit(X, Z[tr], (G.y if obj == "binary" else G.res).values[tr], {"objective": obj}, 220); p = m.predict(Z)
            for w in ("val", "final"):
                k = (G.win == w).values
                if k.sum() < 200: continue
                r = G.res.values[k]
                if obj == "binary": emit("info_value", features=nm, window=w, n=int(k.sum()), auc_up4=auc(p[k], G.y.values[k]), brier=((p[k] - G.y.values[k]) ** 2).mean())
                else: emit("info_value", features=nm, window=w, n=int(k.sum()), r2_minutes_residual=1 - ((r - p[k]) ** 2).mean() / ((r - r.mean()) ** 2).mean(), mae=np.abs(r - p[k]).mean())

def load_side(X, c, end):
    b = X.q(c, f"SELECT player_id pid, game_id::bigint gid, game_date d, layer, status, exp_out, p_play pp, exp_min ex, min_q10 q10, min_q90 q90, min_sd sdv, cut_at, src, formula_version fv FROM nba_research.x2_baseline_v2_rows WHERE game_date<='{end}'")
    b["d"] = pd.to_datetime(b.d); emit("meta", baseline_versions=b.fv.value_counts().to_dict()); log("baseline", b.fv.value_counts().to_dict())
    B = b[b.layer == "D"].drop(columns=["layer"]).merge(b[b.layer == "C"][["pid", "gid", "ex"]].rename(columns={"ex": "mpc"}), on=["pid", "gid"], how="left").drop_duplicates(["pid", "gid"]).rename(columns={"src": "bsrc"})
    l = X.q(c, f"SELECT game_date d, team_id tid, player_id pid, status::text s, report_ts ts FROM nba_research.x2_baseline_v2_listing WHERE game_date<='{end}'"); l["d"] = pd.to_datetime(l.d); l["ts"] = pd.to_datetime(l.ts, utc=True, format="ISO8601"); l = l.sort_values(["d", "tid", "pid"]).reset_index(drop=True).astype({"tid": "int64", "pid": "int64"})
    a = X.q(c, "SELECT nba_player_id pid, birth_date bd FROM nba_ref.players WHERE nba_player_id IS NOT NULL AND birth_date IS NOT NULL").drop_duplicates("pid"); birth = dict(zip(a.pid.astype(int), X.dn(a.bd).astype(float)))
    g = X.q(c, f"SELECT game_id::bigint gid, right(home_team_id,10) home, spread_home sp, total tt, line_ts_utc lts FROM nba_research.x2_signals_game WHERE game_date<='{end}'"); g["home"] = pd.to_numeric(g.home.astype(str).str.extract(r"(\d+)")[0], errors="coerce"); g["lts"] = pd.to_datetime(g.lts, utc=True, format="ISO8601"); g = g.drop_duplicates("gid")
    pr = [r[0] for r in c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='nba_research' AND table_name='x2_profile_player' AND column_name IN (SELECT feature FROM nba_research.x2_profile_dict WHERE block IN ('minutes','role','teammate')) ORDER BY 1").fetchall()]
    p = X.q(c, f"SELECT player_id pid, game_id::bigint gid, {','.join(pr)} FROM nba_research.x2_profile_player WHERE game_date<='{end}'").drop_duplicates(["pid", "gid"]); return B, l, birth, g, p
def status_of(X, rows, lst): s = X.statuses(rows, lst); s[(rows.d < pd.Timestamp("2024-10-01")).values] = ""; return s

def hashes(A):
    A = np.nan_to_num(np.round(A.astype(np.float64), 4), nan=-9999.).astype(np.float32) + 0.; return [hashlib.sha1(r.tobytes()).hexdigest()[:12] for r in A]
def part_a():
    import x2_bv2_core as X
    c = None if SYN else X.conn(); global SY
    if SYN: import syn as SY; raw = SY.raw(); B, lst, birth, sg, prof = SY.side(raw)
    else:
        raw = X.load(c); log("raw loaded"); B, lst, birth, sg, prof = load_side(X, c, END)
    e = pd.Timestamp(END)
    for k in ("h", "t", "s", "ro"): raw[k] = raw[k][raw[k].d <= e].reset_index(drop=True)
    emit("meta", core_version=X.VERSION, last_game=str(raw["h"].d.max().date()), stage=STAGE)
    h, t, rows, y, played, FX = X.assemble(raw, lst); stt = status_of(X, rows, lst); log("assembled", len(rows))
    M, base_cols, res, out = build(X, h, t, rows, y, played, FX, stt, B, birth); FC = facts(X, h, t, rows, y, played, stt, B, FX, out); log("features", M.shape)
    full = list(M.columns); z = rows[["pid", "gid", "tid"]].merge(B[["pid", "gid", "exp_out", "cut_at", "bsrc"]], on=["pid", "gid"], how="left"); xo = z.exp_out.astype(str).isin(["t", "True", "true"]).values; has = np.isfinite(M.ex.values)
    # separate steps: market (line stamped before the cut-off only) and the stored profile blocks
    k = rows[["gid", "tid"]].merge(sg, on="gid", how="left"); ct = pd.to_datetime(z.cut_at, utc=True, format="ISO8601"); okl = (k.lts <= ct).values; sp = np.where(k.home.values == rows.tid.values, k.sp.values, -k.sp.values); M["mk_sp"] = np.where(okl, sp, np.nan).astype(np.float32); M["mk_asp"] = np.abs(M.mk_sp); M["mk_tot"] = np.where(okl, k.tt.values, np.nan).astype(np.float32); mk = ["mk_sp", "mk_asp", "mk_tot"]
    pc = [x for x in prof.columns if x not in ("pid", "gid")]; pm = rows[["pid", "gid"]].merge(prof, on=["pid", "gid"], how="left")[pc].astype(np.float32); pm.columns = ["pf_" + x for x in pc]; M = pd.concat([M, pm], axis=1)
    sets = {"full": full, "base": base_cols, "market": full + mk, "profile": full + list(pm.columns)}; emit("meta", n_features={k: len(v) for k, v in sets.items()}, features=full, market_line_before_cut=float(okl[has].mean()))
    elig = has & ~xo & (z.bsrc.values != 3); tr_ok = elig & played & np.isfinite(res); ym = rows.d.dt.to_period("M"); months = [m for m in sorted(ym[has].unique())]; fh = hashlib.sha1("|".join(full).encode()).hexdigest()[:8]
    if STAGE == "final": months = [m for m in months if str(m) >= ("2025-12" if SYN else "2026-07")]; sets.pop("profile"); sets.pop("market")
    SC, kept = walk(X, M, rows, res, elig, tr_ok, sets, months, keep=(str(months[-1]),)); ix = SC.index.values
    SC["d"] = rows.d.values[ix]; SC["pid"] = rows.pid.values[ix]; SC["gid"] = rows.gid.values[ix]; SC["tid"] = rows.tid.values[ix]; SC["hash"] = hashes(M[full].values[ix])
    SC["cut_at"] = z.cut_at.values[ix]
    if STAGE == "final" and not SYN:
        old = X.q(c, f"SELECT * FROM nba_research.x2_minrisk_scores WHERE game_date<='{VAL1}'"); old = old.rename(columns=dict(game_date="d", player_id="pid", game_id="gid", team_id="tid", feat_hash="hash", p_up4="full_up4", p_up6="full_up6", p_dn4="full_dn4", exp_min="ex", cell_up4="cell_up4")); old["d"] = pd.to_datetime(old.d)
        ox = rows.reset_index()[["index", "pid", "gid"]].merge(old, on=["pid", "gid"], how="inner").set_index("index"); emit("meta", stored_rows=len(old), stored_rows_matched=len(ox), stored_hash_equal=float((np.array(hashes(M[full].values[ox.index.values])) == ox.hash.values).mean())); ox = ox[[k for k in ox.columns if k in SC.columns]]; SC = pd.concat([ox, SC]).sort_index()
    if not SYN: store(c, SC if STAGE == "dev" else SC[SC.d > pd.Timestamp(VAL1)], M, B, fh)
    A = SC.copy(); ix = SC.index.values; A = pd.concat([A, FC.iloc[ix].set_axis(A.index)], axis=1)
    for k in ("ex", "bq90", "bsd", "pplay", "st_l1"): A[k] = M[k].values[ix]
    A["res"] = res[ix]; A["act"] = y["min"].values[ix]; A["d"] = pd.to_datetime(A.d).dt.strftime("%Y-%m-%d"); A["win"] = window(A.d.values.astype(str)); PL = A[np.isfinite(A.res)].copy(); log("scored", len(A), "played", len(PL))
    base_rates(PL); predictability(X, PL, ["market", "profile"]); residual(X, pd.concat([PL.drop(columns=[k for k in full if k in PL]), M.loc[PL.index, full]], axis=1), full)
    lm = list(kept.values())[0]
    for tg in ("up4", "dn4"):
        gi = lm[("full", tg)].feature_importance("gain"); o = np.argsort(-gi)[:30]; emit("importance", target=tg, month=list(kept)[0], top=[[full[i], round(float(gi[i] / gi.sum()), 4)] for i in o])
    pickle.dump(A.drop(columns=["hash"]), open(TMP, "wb"))
    save(c); log("part A saved")
    if STAGE == "final":
        if not SYN:
            blob = lzma.compress(json.dumps({"version": VER, "features": full, "feature_hash": fh, "cell_cuts": CUTS, "models": {f"{a}|{b}": (m.model_to_string() if a != "ridge" else [np.asarray(v).tolist() for v in m]) for (a, b), m in lm.items() if a in ("full", "q")}}).encode(), preset=6)
            c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_minrisk_models (model_version text, month text, bundle bytea, built_at timestamptz default now(), PRIMARY KEY (model_version, month))"); c.execute("INSERT INTO nba_research.x2_minrisk_models (model_version,month,bundle) VALUES (%s,%s,%s) ON CONFLICT (model_version,month) DO UPDATE SET bundle=EXCLUDED.bundle", (VER, list(kept)[0], blob))
        certify(X, raw, B, lst, birth, rows, M[full], SC, res); save(c)
COLS = ["full_up4", "full_up6", "full_dn4", "ridge_up4", "base_up4", "cell_up4", "cell_up6", "cell_dn4", "base_up6", "base_dn4", "ridge_up6", "ridge_dn4"] + [f"q{int(round(l*100)):02d}" for l in QL] + [f"cn{j:02d}" for j in range(12)]
def store(c, SC, M, B, fh):
    """q.. = quantiles of minutes minus exp_min; cn.. = the baseline's own cell distribution (same unit). q50/q75/q90 in minutes = exp_min + value"""
    nm = {"full_up4": "p_up4", "full_up6": "p_up6", "full_dn4": "p_dn4"}
    c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_minrisk_scores (game_date date, player_id int, game_id int, team_id int, model_version text, feat_hash text, cut_at timestamptz, exp_min real, " + ",".join(f"{nm.get(k, k)} real" for k in COLS) + ", min_q50 real, min_q75 real, min_q90 real, PRIMARY KEY (game_date, player_id, game_id))")
    c.execute("DELETE FROM nba_research.x2_minrisk_scores WHERE game_date BETWEEN %s AND %s", (str(SC.d.min())[:10], str(SC.d.max())[:10])); ex = M.ex.values[SC.index.values].astype(float); v = f"{VER}:{fh}"
    with c.cursor() as cur, cur.copy("COPY nba_research.x2_minrisk_scores FROM STDIN") as cp:
        A = SC[COLS].values.astype(float); d = pd.to_datetime(SC.d).dt.strftime("%Y-%m-%d").values
        for i in range(len(SC)): cp.write_row((d[i], int(SC.pid.values[i]), int(SC.gid.values[i]), int(SC.tid.values[i]), v, SC.hash.values[i], None if pd.isna(SC.cut_at.values[i]) else str(SC.cut_at.values[i]), ex[i], *[None if x != x else float(x) for x in A[i]], *[float(np.clip(ex[i] + SC[k].values[i], 0, 53)) for k in ("q50", "q75", "q90")]))
    log("stored scores", len(SC))
def certify(X, raw, B, lst, birth, rows, MF, SC, res):
    """rebuild 5 dates from inputs that hold no result dated on or after the date: features, monthly refit and scores must be identical"""
    days = sorted(pd.to_datetime(SC.d).unique()); by = {k: [d for d in days if season(np.array([str(d)[:10]]))[0] == k] for k in ("2024-25", "2025-26", "2026-27")}; pick = [v[int(len(v) * f)] for k, f in (("2024-25", .5), ("2025-26", .3), ("2026-27", .15), ("2026-27", .55), ("2026-27", .97)) for v in [by[k]] if v]
    for D in pick:
        try:
            D = pd.Timestamp(D); gd = set(raw["h"].gid[raw["h"].d >= D]); r2 = {**raw, "h": raw["h"][raw["h"].d < D], "p": raw["p"][~raw["p"].gid.isin(gd)]}
            l2 = lst[lst.d <= D]; b2 = B[B.d <= D]; h, t, rw, y, pl, FX = X.assemble(r2, l2, before=D); s2 = status_of(X, rw, l2); assert not pl[(rw.d == D).values].any()
            m2, _, rs, _ = build(X, h, t, rw, y, pl, FX, s2, b2, birth); k = rw.reset_index().merge(rows.reset_index()[["index", "pid", "gid"]], on=["pid", "gid"], suffixes=("", "_h")); k = k[k.d == D]; a, b = m2.values[k["index"].values].astype(float), MF.values[k["index_h"].values].astype(float)
            df = np.where(np.isnan(a) & np.isnan(b), 0, np.abs(a - b)); df[np.isnan(df)] = 9e9; bad = df > 1e-3; m0 = D.replace(day=1); zz = rw[["pid", "gid"]].merge(b2[["pid", "gid", "exp_out", "bsrc"]], on=["pid", "gid"], how="left"); el = np.isfinite(m2.ex.values) & ~zz.exp_out.astype(str).isin(["t", "True", "true"]).values & (zz.bsrc.values != 3)
            tr = el & pl & np.isfinite(rs) & (rw.d < m0).values; mods = month_models(X, m2, rs, tr, {"full": list(m2.columns)}, None); te = el & (rw.d == D).values; p = month_scores(mods, m2, {"full": list(m2.columns)}, te); q = np.sort(p[[f"q{int(round(l*100)):02d}" for l in QL]].values, axis=1)
            for j, l in enumerate(QL): p[f"q{int(round(l*100)):02d}"] = q[:, j]
            p["pid"] = rw.pid.values[p.index]; p["gid"] = rw.gid.values[p.index]; j = p.merge(SC, on=["pid", "gid"], suffixes=("", "_s")); cs = ["full_up4", "full_up6", "full_dn4"] + [f"q{int(round(l*100)):02d}" for l in QL]; mx = max(float(np.abs(j[x] - j[x + "_s"]).max()) for x in cs)
            emit("certify", date=str(D.date()), rows=len(k), values=int(a.size), features_different=int(bad.sum()), max_feature_diff=float(df.max()), bad_features=[m2.columns[i] for i in np.where(bad.any(0))[0]][:20], train_rows=int(tr.sum()), scores_replayed=len(p), scores_stored=int((pd.to_datetime(SC.d) == D).sum()), scores_matched=len(j), max_score_diff=mx); log(OUT[-1][-1][:400])
        except Exception as ex_: traceback.print_exc(); emit("certify", date=str(D), error=repr(ex_)[:300])

# ================================================================== PART B: legs
def lg(p): p = np.clip(p, .002, .998); return np.log(p / (1 - p))
def ex_(x): return 1 / (1 + np.exp(-x))
def mix_prob(V, isg, mu, line, ratio, alpha, a, b, norm):
    """P(under | no push) with minutes = expected x ratio node. ratio (n,k); norm (n,) divides the mean so that a chosen reference distribution keeps the baseline mean"""
    k = ratio.shape[1]; hi = np.zeros(len(mu)); lo = np.zeros(len(mu)); whole = (np.abs(line - np.round(line)) < 1e-6) & ~isg
    for j in range(k):
        m = np.maximum(mu * ratio[:, j] ** alpha / norm, .01); v = np.maximum(a * np.maximum(m, .02) ** b, 1e-4); ph = np.where(isg, np.maximum(v / m, .05), np.maximum(v / m, 1.02))
        x = V.cdf(isg, m, ph, line); hi += NW[j] * x; lo += NW[j] * np.where(whole, V.cdf(isg, m, ph, line - 1), x)
    return np.clip(lo / np.maximum(1 - hi + lo, 1e-6), .001, .999)
def nodes_pred(E):
    q = E[[f"q{int(round(l*100)):02d}" for l in QL]].values.astype(float); lv = np.array(QL); out = np.empty((len(E), len(NM)))
    for j, u in enumerate(NM):
        i = np.clip(np.searchsorted(lv, u) - 1, 0, len(lv) - 2); f = (u - lv[i]) / (lv[i + 1] - lv[i]); f = np.clip(f, -.4, 1.2); out[:, j] = q[:, i] + f * (q[:, i + 1] - q[:, i])
    return np.sort(out, axis=1)
def add_keys(E, CAL, V, DP):
    """all leg probabilities for the leg's own side, conditional on no push"""
    n = len(E); O = (E.side == "O").values; ok = (E.cpos.values >= 0) & np.isfinite(E.full_up4.values); mon = E.d.str[:7].values; key = pd.MultiIndex.from_arrays([mon, E.bp.astype(str).values]); al = np.full(n, np.nan); a = al.copy(); b = al.copy()
    ix = DP.index.get_indexer(key); g = ix >= 0; al[g] = DP.alpha.values[ix[g]]; a[g] = DP.a.values[ix[g]]; b[g] = DP.b.values[ix[g]]; ok &= np.isfinite(al)
    i = E.cpos.values[ok]; e = E[ok]; ex = np.maximum(e.ex.values.astype(float), 1.); rp = np.clip((ex[:, None] + nodes_pred(e)) / ex[:, None], .02, 3.); rc = np.clip((ex[:, None] + e[[f"cn{j:02d}" for j in range(12)]].values.astype(float)) / ex[:, None], .02, 3.)
    A = al[ok]; mu = CAL["mu"][i]; isg = CAL["isg"][i]; ln = CAL["line"][i].astype(float); np_ = lambda r: (r ** A[:, None] * NW).sum(1); nc, npr = np_(rc), np_(rp); eu = np.maximum(e.eu.values.astype(float), 1.)
    pc = mix_prob(V, isg, mu, ln, rc, A, a[ok], b[ok], nc); pp = mix_prob(V, isg, mu, ln, rp, A, a[ok], b[ok], npr); ps = mix_prob(V, isg, mu, ln, rp, A, a[ok], b[ok], nc)
    pa = mix_prob(V, isg, mu * np.clip(ex / eu, .6, 1.6) ** A, ln, rp, A, a[ok], b[ok], nc); s = np.where(O[ok], -1., 1.); base = E.base.values
    for nm, v in (("mixcell", ex_(s * lg(pc))), ("mixpred", ex_(s * lg(pp))), ("mixshift", ex_(s * lg(ps))), ("mixv2", ex_(s * lg(pa))), ("dtail", ex_(lg(base[ok]) + s * (lg(pp) - lg(pc)))), ("dshift", ex_(lg(base[ok]) + s * (lg(ps) - lg(pc))))):
        z = base.copy(); z[ok] = v; E["k_" + nm] = z
    E["k_base"] = base; E["mix_ok"] = ok; return E
KEYS = ["base", "mixcell", "mixpred", "mixshift", "mixv2", "dtail", "dshift"]
def order(E, key):
    """rank score = probability / break-even; ties name key, prop, line (constant break-even on PrizePicks and Betr = the frozen baseline ranking)"""
    k = E["k_" + key].values / E.be.values; return E.assign(k_=k).sort_values(["d", "k_", "nk", "bp", "line"], ascending=[True, False, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
def topn(Z, N): return Z[Z.groupby("d").cumcount() < N]
def drop_risky(T, risk, frac):
    """no refill: remove the ceil(frac x n) legs of the day with the highest risk (missing risk = kept)"""
    r = T[risk].fillna(-1).values; o = np.lexsort((-r, T.d.values)); z = T.iloc[o]; c = z.groupby("d").cumcount().values; n = z.groupby("d").d.transform("size").values; return z[c >= np.ceil(frac * n - 1e-9)].sort_index()
def select(E, key, N, flt):
    """flt: None | ('drop', risk, frac) after top N, no refill | ('gate', risk, q) legs whose risk is above the q quantile of all scored players of earlier months are removed before ranking (refill)"""
    if flt and flt[0] == "gate": E = E[~(E[flt[1]] > E[f"{flt[1]}_t{int(flt[2]*100)}"])]
    T = topn(order(E, key), N); return drop_risky(T, flt[1], flt[2]) if flt and flt[0] == "drop" else T
def dsum(T):
    g = T[T.y.notna()]; return (g.y / g.be - 1).groupby(g.d).agg(["sum", "size"])
class Boot:
    def __init__(s): s.rng = np.random.default_rng(20261224)
    def roi(s, t, n=1500):
        a, c = t["sum"].values, t["size"].values; ix = s.rng.integers(0, len(a), (n, len(a))); v = a[ix].sum(1) / np.maximum(c[ix].sum(1), 1); return np.quantile(v, [.025, .975])
    def diff(s, t, b, n=1500):
        x = t.join(b, how="outer", lsuffix="_a", rsuffix="_b").fillna(0); ix = s.rng.integers(0, len(x), (n, len(x))); f = lambda k: x["sum_" + k].values[ix].sum(1) / np.maximum(x["size_" + k].values[ix].sum(1), 1); v = f("a") - f("b"); d = x.sum_a.sum() / max(x.size_a.sum(), 1) - x.sum_b.sum() / max(x.size_b.sum(), 1); return d, *np.quantile(v, [.025, .975]), float((np.sum(v <= 0) + 1) / (n + 1))
BT = Boot()
def pval0(t):
    s, c = t["sum"].values, t["size"].values; m = s.sum() / c.sum(); e = s - m * c; k = len(s); se = np.sqrt((e ** 2).sum() * k / (k - 1)) / c.sum(); from scipy import stats as st; return float(st.t.sf(m / se, k - 1)) if se > 0 else None
def report(sec, T, B, extra, rand=None):
    for w in ("dev", "val", "final"):
        t = T[T.win == w]; g = t[t.y.notna()]
        if len(g) < 30 or g.d.nunique() < 6: continue
        s = dsum(t); lo, hi = BT.roi(s); r = dict(extra, window=w, n=len(g), days=g.d.nunique(), hit=g.y.mean(), roi=(g.y / g.be - 1).mean(), lo=lo, hi=hi, p=pval0(s)); hf = np.abs(g.line - np.round(g.line)) > 1e-6
        for nm, k in (("half", hf), ("whole", ~hf)):
            if k.sum() >= 20: r["n_" + nm] = int(k.sum()); r["roi_" + nm] = (g.y[k] / g.be[k] - 1).mean()
        a = g[g.after_cut]; r["n_after_cut"] = len(a); r["roi_after_cut"] = (a.y / a.be - 1).mean() if len(a) else None; r["over4"] = float((g.act - g.ex >= 4).mean()); r["mean_p4"] = g.full_up4.mean()
        if B is not None:
            b = B[B.win == w]; bs = dsum(b); r["plain_roi"] = bs["sum"].sum() / bs["size"].sum(); r["d_plain"], r["d_lo"], r["d_hi"], r["d_p"] = BT.diff(s, bs)
        if rand is not None: r.update(rand(w, r["roi"]))
        emit(sec, **r)
def rand_drop(T, D, n=1000):
    """equal number of legs per day dropped at random from the same plain list"""
    def f(w, obs):
        t = T[T.win == w]; k = t.groupby("d").size() - D[D.win == w].groupby("d").size().reindex(t.d.unique()).fillna(0); r = np.where(t.y.notna(), t.y / t.be - 1, 0.); v = t.y.notna().values; code = pd.factorize(t.d)[0]; kk = t.d.map(k).values; o_ = []
        for _ in range(n):
            o = np.lexsort((BT.rng.random(len(t)), code)); c = code[o]; s = np.r_[0, np.flatnonzero(np.diff(c)) + 1]; rk = np.arange(len(o)) - np.repeat(s, np.diff(np.r_[s, len(o)])); q = o[rk >= kk[o]]; o_.append(r[q].sum() / max(v[q].sum(), 1))
        o_ = np.array(o_); return dict(rand_roi=o_.mean(), rand_lo=np.quantile(o_, .025), rand_hi=np.quantile(o_, .975), rand_p=(np.sum(o_ >= obs) + 1) / (n + 1))
    return f
def rand_gate(E, key, N, flt, n=60):
    """the same number of players per day removed at random before ranking (refill)"""
    Z = order(E, key); rk = E[E[flt[1]] > E[f"{flt[1]}_t{int(flt[2]*100)}"]].drop_duplicates(["d", "nk"]).groupby("d").size(); dd = Z.d.values; code = pd.factorize(dd)[0]; kk = Z.d.map(rk).fillna(0).values; r = np.where(Z.y.notna(), Z.y / Z.be - 1, 0.); v = Z.y.notna().values; wn = Z.win.values; res = {}
    for _ in range(n):
        o = np.lexsort((BT.rng.random(len(Z)), code)); c = code[o]; s = np.r_[0, np.flatnonzero(np.diff(c)) + 1]; pos = np.arange(len(o)) - np.repeat(s, np.diff(np.r_[s, len(o)])); keep = np.zeros(len(Z), bool); keep[o[pos >= kk[o]]] = True; cs = np.cumsum(keep); st = np.r_[0, np.flatnonzero(np.diff(code)) + 1]; b0 = np.repeat(np.r_[0, cs[st[1:] - 1]] if len(st) > 1 else np.array([0]), np.diff(np.r_[st, len(code)])); sel = keep & (cs - b0 <= N)
        for w in np.unique(wn): m = sel & (wn == w); res.setdefault(w, []).append(r[m].sum() / max(v[m].sum(), 1))
    return lambda w, obs: dict(rand_roi=np.mean(res[w]), rand_lo=np.quantile(res[w], .025), rand_hi=np.quantile(res[w], .975), rand_p=(np.sum(np.array(res[w]) >= obs) + 1) / (n + 1))
GRID = [("drop", "full_up4", .2), ("drop", "full_up4", .35), ("drop", "full_up4", .5), ("drop", "full_up6", .35), ("gate", "full_up4", .5), ("gate", "full_up4", .65), ("gate", "full_up4", .8), ("gate", "full_up6", .65)]
GRIDO = [("drop", "full_dn4", .2), ("drop", "full_dn4", .35), ("drop", "full_dn4", .5), ("gate", "full_dn4", .5), ("gate", "full_dn4", .65), ("gate", "full_dn4", .8), ("gate", "low_up4", .5), ("drop", "low_up4", .35)]
def fname(f): return "none" if f is None else f"{f[0]}:{f[1]}:{f[2]}"
def pools(E):
    lt = E.ltype
    for app in ("prizepicks", "underdog", "betr", "sleeper", "fliff"):
        for side in ("U", "O"):
            P = E[(E.app == app) & (E.side == side)]; P = P[P.ltype.isin(["regular"])] if app != "underdog" else P
            if len(P): yield app, side, P.drop_duplicates(["d", "nk", "bp", "line"]).reset_index(drop=True)
def part_b():
    if SYN: import syn as SY; E, CAL, V, DP, A = SY.legs(TMP); c = None
    else:
        os.environ["R6"] = "final" if STAGE == "final" else "dev"; import research_x2_r6test as R6; V = R6.V; c = V.C; L, CAL = R6.load_all(); assert L.d.max() <= END
        # Underdog 2024-26 history holds only placeholder multipliers (regular lines, modifier 1.0): kept as "assumed" so that the app has a dev/validation pool. 2026-27 uses captured multipliers only.
        L.loc[(L.app == "underdog") & (L["lt"] == "regular") & (L.mult_src == "default") & (L.d < "2026-07-01"), "mult_src"] = "assumed"; E = R6.eligible(L)
        # ---- THE 10 FROZEN RULES, committed after the dev/validation run (51661497626) and before the only 2026-27 read. Test 1: flat ROI > 0. Test 2 (primary): better than the plain top N of the
        # same app, side and days. Holm over the 10 for each test. A rule survives only if test 2 passes Holm AND its dev and validation differences are positive. None had an interval above zero in both
        # windows; Underdog, Sleeper and Fliff had no dev/validation evidence and copy the PrizePicks form.
        RULES.update({"M1": ("prizepicks", "U", "base", 20, ("drop", "full_up6", .35)), "M2": ("prizepicks", "U", "base", 20, ("gate", "full_up6", .65)), "M3": ("prizepicks", "U", "mixv2", 10, None),
                      "M4": ("betr", "U", "base", 20, ("drop", "full_up6", .35)), "M5": ("betr", "U", "mixshift", 5, None), "M6": ("underdog", "U", "base", 20, ("drop", "full_up6", .35)),
                      "M7": ("sleeper", "U", "base", 20, ("drop", "full_up6", .35)), "M8": ("fliff", "U", "base", 20, ("drop", "full_up6", .35)), "M9": ("prizepicks", "O", "base", 20, ("drop", "full_dn4", .5)),
                      "M10": ("underdog", "U", "mixv2", 10, None)})
        z = R6.U.rule(R6.U.pool(L), "orig")[["d", "nk", "bp", "line"]].drop_duplicates(); del L; A = pickle.load(open(TMP, "rb"))
        DP = V.q("SELECT to_char(month,'YYYY-MM') m, prop, (params->>'alpha')::float8 alpha, (params->>'cond_var_a')::float8 a, (params->>'cond_var_b')::float8 b FROM nba_research.x2_dist_params WHERE run='final' AND family='mix'" + ("" if STAGE == "final" else " AND month<='2026-06-01'")).set_index(["m", "prop"])
    log("legs", len(E), E.d.min(), E.d.max())
    # quantile gates from earlier months only
    A = A.copy(); A["mon"] = A.d.str[:7]; A["low_up4"] = -A.full_up4; ms = sorted(A.mon.unique()); ref = A[(A.ex >= 12) & (A.pplay >= .5)]; rk = ["full_up4", "full_up6", "full_dn4", "low_up4"]; th = []
    for m in ms:
        p = ref[ref.mon < m]; th.append(dict(mon=m, **{f"{k}_t{int(q*100)}": (p[k].quantile(q) if len(p) > 1000 else np.inf) for k in rk for q in (.5, .65, .8)}))
    th = pd.DataFrame(th); emit("gates", **{"table": th.round(4).to_dict("records")}); S = A.drop_duplicates(["d", "pid"]).merge(th, on="mon", how="left"); S["pid"] = S.pid.astype(float)
    keep = ["d", "pid", "ex", "act", "res", "pplay", "cut_at"] + rk + ["cell_up4"] + [c_ for c_ in S.columns if "_t" in c_ and c_[-2:].isdigit() and c_ not in rk] + [f"q{int(round(l*100)):02d}" for l in QL] + [f"cn{j:02d}" for j in range(12)] + ["ot", "blow", "late_abs", "late_abs_q", "late_abs_unl", "mate_exit", "mate_foul", "role_up"]
    E = E.merge(S[keep], on=["d", "pid"], how="left"); first = A.d.min(); E = E[E.d >= first].reset_index(drop=True); E["win"] = window(E.d.values.astype(str)); E["after_cut"] = (pd.to_datetime(E.snap, utc=True, format="ISO8601") >= pd.to_datetime(E.cut_at, utc=True, format="ISO8601")).values; E = add_keys(E, CAL, V, DP); log("keys", float(E.mix_ok.mean()))
    emit("meta_legs", first_day=first, legs=len(E), scored_share=float(E.full_up4.notna().mean()), mix_share=float(E.mix_ok.mean()), after_cut={f"{a}|{w}": float(g.after_cut.mean()) for (a, w), g in E.groupby(["app", "win"])})
    PS = {(a, s): P for a, s, P in pools(E)}
    if not SYN:
        p = topn(order(PS[("prizepicks", "U")], "base"), 20)[["d", "nk", "bp", "line"]]; q = z[z.d >= first]; j = p.merge(q, on=["d", "nk", "bp", "line"]); emit("frozen_check", mine=len(p), r13=len(q), common=len(j))
    # leg-level probability quality and relation of risk to the leg outcome beyond the baseline
    for (app, side), P in PS.items():
        for w, g in P[P.y.notna()].groupby("win"):
            if len(g) < 300: continue
            g = g[g.mix_ok]
            for k in KEYS: p = np.clip(g["k_" + k].values, 1e-3, .999); emit("leg_ll", app=app, side=side, window=w, key=k, n=len(g), ll=-(g.y * np.log(p) + (1 - g.y) * np.log(1 - p)).mean(), auc=auc(p, g.y.values))
        for N in (20, 10):
            T = topn(order(P, "base"), N); T = T[T.y.notna() & T.full_up4.notna()]
            for w, g in T.groupby("win"):
                rk_ = "full_up4" if side == "U" else "full_dn4"; q = g.groupby("d")[rk_].rank(pct=True, method="first"); b = np.minimum((q * 3).astype(int), 2)
                for j in range(3):
                    x = g[b == j]
                    if len(x) >= 30: emit("tercile", app=app, side=side, N=N, window=w, tercile=j, n=len(x), risk=x[rk_].mean(), happened=((x.res >= 4) if side == "U" else (x.res <= -4)).mean(), hit=x.y.mean(), roi=(x.y / x.be - 1).mean(), base=x.base.mean(), ex=x.ex.mean())
                hap = (g.res >= 4) if side == "U" else (g.res <= -4); r = dict(app=app, side=side, N=N, window=w, n=len(g), auc_minutes=auc(g[rk_], hap), auc_loss=auc(g[rk_], g.y == 0), share_happened=hap.mean(), hit_if=g.y[hap].mean(), hit_ifnot=g.y[~hap].mean())
                lo_ = g[(g.y == 0) & hap]; r["big_losers"] = len(lo_); r["losers"] = int((g.y == 0).sum())
                if len(lo_) >= 15:
                    for f in ("ot", "blow", "late_abs", "late_abs_q", "late_abs_unl", "mate_exit", "mate_foul", "role_up"): r["L_" + f] = lo_[f].astype(float).mean(); r["A_" + f] = g[f].astype(float).mean()
                    anyk = lambda x: (x[["ot", "late_abs", "mate_exit", "mate_foul"]].astype(float).max(axis=1) > 0); r["L_any"] = anyk(lo_).mean(); r["A_any"] = anyk(g).mean(); r["L_any_blow"] = (anyk(lo_) | (lo_.blow.astype(float) > 0)).mean(); r["A_any_blow"] = (anyk(g) | (g.blow.astype(float) > 0)).mean(); r["L_flagged_top_risk"] = float((lo_[rk_] >= g[rk_].quantile(.8)).mean())
                emit("losers", **r)
    log("diagnostics")
    if STAGE == "final":
        if SYN: RULES.update(A=("prizepicks", "U", "base", 20, ("drop", "full_up4", .35)), B=("prizepicks", "U", "dtail", 10, None), C=("underdog", "O", "base", 5, ("gate", "full_dn4", .65)))
        assert RULES, "no frozen rules"; ps = []
        for rid, (app, side, key, N, flt) in RULES.items():
            P = PS[(app, side)]; T = select(P, key, N, flt); B0 = topn(order(P, "base"), N); rand = rand_drop(topn(order(P, key), N), T, 2000) if flt and flt[0] == "drop" else rand_gate(P, key, N, flt, 300) if flt else None
            n0 = len(OUT); report("rule", T, B0, dict(rule=rid, app=app, side=side, key=key, N=N, filter=fname(flt)), rand)
            for o in OUT[n0:]:
                d = json.loads(o[-1])
                if d["window"] == "final": ps.append((d["p"], d["d_p"], rid))
        for nm, k in (("roi_above_zero", 0), ("better_than_plain", 1)):
            run = 0.; z_ = sorted(ps, key=lambda x: x[k])
            for i, x in enumerate(z_): run = max(run, min(1., x[k] * (len(z_) - i))); emit("holm", test=nm, rule=x[2], p=x[k], holm=run, tests=len(z_))
        save(c); log("rules done")
    for (app, side), P in PS.items():
        for N in (5, 10, 20):
            B0 = topn(order(P, "base"), N); report("grid", B0, None, dict(app=app, side=side, N=N, key="base", filter="none"))
            for k in KEYS[1:]: report("grid", topn(order(P, k), N), B0, dict(app=app, side=side, N=N, key=k, filter="none"))
            for f in (GRID if side == "U" else GRIDO): T = select(P, "base", N, f); report("grid", T, B0, dict(app=app, side=side, N=N, key="base", filter=fname(f)), rand_drop(B0, T, 300) if f[0] == "drop" else rand_gate(P, "base", N, f, 40))
        log("grid", app, side); save(c)
    save(c); log("part B saved", len(OUT))

if __name__ == "__main__":
    if PART == "A": part_a()
    elif PART == "B": part_b()
    else:
        for p in os.environ.get("PARTS", "A,B").split(","): subprocess.check_call([sys.executable, "-u", os.path.abspath(__file__)], env={**os.environ, "PART": p})
        log("DONE")
