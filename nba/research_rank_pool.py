#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKING ROUND 2 (front: trailings & rankings): POOL method (research_pool_slips.py logic) with alternative rankers.
MODE=pool    : pool method; ranker used as (a) sort key inside qualified buckets (RS=hre, SK=ranker), (b) bucket rank + sort (RS=SK=ranker), (c) bucket rank only (RS=ranker, SK=hre).
               'is' = owner rule in-sample (v>=T in 25/26 n>=N1 AND 26/27 n>=N2); 'wf' = walk-forward, qualify each month using ONLY earlier data.
MODE=perprop : PP per-prop trailing blend weight / window tuning, walk-forward (choice for month M uses data before M).
MODE=calib   : calibration of hit_rate_est by bin/app/prop/season + walk-forward logistic recalibration.
Env: APP PRICE LTS STRUCT("size:ns:F|S:T:RK") N1 N2 N1W N2W EVAL_START BOOT TAG CAP SHARE PRE."""
import os, datetime as dt, collections, math
import numpy as np, pandas as pd, psycopg
D = dt.date.fromisoformat
MODE = os.environ.get("MODE", "pool"); APP = os.environ.get("APP", "underdog"); PRICE = os.environ.get("PRICE", "UD")
LTS = os.environ["LTS"].split(",") if os.environ.get("LTS") else None
STRUCT = os.environ.get("STRUCT", "4:6:F:.535:4").split(","); N1 = int(os.environ.get("N1", "60")); N2 = int(os.environ.get("N2", "15"))
N1W = int(os.environ.get("N1W", "30")); N2W = int(os.environ.get("N2W", "15")); EVAL_START = D(os.environ.get("EVAL_START", "2025-12-01"))
BOOT = int(os.environ.get("BOOT", "2000")); CAP = int(os.environ.get("CAP", "2")); SHARE = int(os.environ.get("SHARE", "1")); PRE = int(os.environ.get("PRE", "12"))
NSEED = int(os.environ.get("NSEED", "3")); TAG = os.environ.get("TAG", "r2"); SPLIT = D("2026-07-01"); BASEM = (2025, 7)
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
CP, SLB, BETR = 1.788, {2: 1.0, 3: 1.0797, 4: 1.102}, {2: 3.0, 3: 6.0, 4: 10.0}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
_wc = None
def tee(*a):
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    global _wc
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_rank_lines(tag text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_rank_lines(tag,line) values (%s,%s)", (TAG, msg))
    except Exception as e: print("tee-fail", e)
def pay(n, flex, won, mm):
    h = int(sum(won))
    if PRICE == "PP": return PPF[n].get(h, 0.0) if flex else (PPP[n] if h == n else 0.0)
    if PRICE in ("SL", "FL", "BT"):
        if h != n: return 0.0
        return CP ** n * SLB[n] if PRICE == "SL" else (CP ** n if PRICE == "FL" else BETR[n])
    mmall = float(np.prod(mm)); mmw = float(np.prod([m for m, w in zip(mm, won) if w]))
    if not flex: return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]
        return top * mmall if h == n else (sec * mmw if h == n - 1 else 0.0)
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(h, 0.0) * (mmall if h == n else mmw)
def season_idx(d): return d.year if d.month >= 7 else d.year - 1
def lg(p): p = np.clip(p, 1e-3, 1 - 1e-3); return np.log(p / (1 - p))
def midx(d): return (d.year - BASEM[0]) * 12 + d.month - BASEM[1]

# ---------------- trailing variants
AGE = 300
def _wv(cuts, ws):
    w = np.empty(AGE); a = 0
    for c, x in zip(list(cuts) + [AGE], ws):
        w[a:c] = x; a = c
    return w
VARS = {
    "win10_30_60": _wv((10, 30, 60), (1, .25, .25, .1)), "win7_20_40": _wv((7, 20, 40), (1, .25, .25, .1)), "win5_15_30": _wv((5, 15, 30), (1, .25, .25, .1)),
    "win10_30_60b": _wv((10, 30, 60), (1, .5, .25, .1)), "win10_30_60c": _wv((10, 30, 60), (1, .25, .1, .05)), "win15_40_80": _wv((15, 40, 80), (1, .3, .2, .1)),
    "ew5": .5 ** (np.arange(AGE) / 5), "ew10": .5 ** (np.arange(AGE) / 10), "ew20": .5 ** (np.arange(AGE) / 20), "ew40": .5 ** (np.arange(AGE) / 40),
    "L10": _wv((10,), (1, 0)), "L20": _wv((20,), (1, 0)), "L40": _wv((40,), (1, 0)),
}
VN = list(VARS); WM = np.stack([VARS[k] for k in VN]); WC = np.cumsum(WM, axis=1)

def load_log(conn):
    gl = conn.execute("""select replace(player_id,'nba_',''), game_date, team_id, pts, reb, ast, fg3m, stl, blk, dd2, td3
        from nba_stats.player_game_log where coalesce(min,0)>0 and game_date>=date '2024-07-01' order by 1,2""").fetchall()
    P = {}; tmm = {}; tmp = collections.defaultdict(list)
    for r in gl: tmp[r[0]].append(r); tmm[(r[0], r[1])] = r[2]
    for pid, rs in tmp.items():
        a = np.array([[float(x or 0) for x in r[3:]] for r in rs]); ords = np.array([r[1].toordinal() for r in rs])
        pts, reb, ast, fg3, stl, blk, dd, td = a.T
        P[pid] = (ords, {"points": pts, "rebounds": reb, "assists": ast, "threes_made": fg3, "steals": stl, "blocks": blk, "pra": pts + reb + ast, "pts_reb": pts + reb,
                         "pts_ast": pts + ast, "reb_ast": reb + ast, "stocks": stl + blk, "double_double": dd, "triple_double": td})
    return P, tmm

def load_legs(conn):
    q = """select game_date, side, prop, line_type, line, won, mult, hit_rate_est, hit_prob, score_roi, roi_floor, replace(player_id,'nba_','')
           from nba_research.legs_graded where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null"""
    df = pd.DataFrame(conn.execute(q, (APP,)).fetchall(), columns=["d", "side", "prop", "ltp", "line", "won", "mult", "hre", "hp", "sroi", "rfl", "pid"])
    if LTS: df = df[df.ltp.isin(LTS)]
    for c in ["line", "won", "mult", "hre", "hp", "sroi", "rfl"]: df[c] = df[c].astype(float)
    df["mm"] = df.mult / 1.7857 if APP == "underdog" else 1.0
    df["dn"] = [x.toordinal() for x in df.d]; df["b"] = pd.factorize(df.side + "|" + df.prop + "|" + df.ltp)[0]
    df["mi"] = [midx(x) for x in df.d]; df["blk"] = (df.d >= SPLIT).astype(int)
    return df.reset_index(drop=True)

def trailing(df, P):
    """matrix (n, len(VN)) of trailing hit rate of THIS line (games strictly before date), Under flipped; NaN if <8 prior games."""
    n = len(df); F = np.full((n, len(VN)), np.nan); cache = {}
    pid_, prop_, line_, side_, dd_ = df.pid.values, df.prop.values, df.line.values, df.side.values, df.d.values
    for i in range(n):
        pr = P.get(pid_[i])
        if pr is None: continue
        s = pr[1].get(prop_[i])
        if s is None: continue
        key = (pid_[i], prop_[i], line_[i], dd_[i]); f = cache.get(key)
        if f is None:
            k = np.searchsorted(pr[0], dd_[i].toordinal(), "left")
            if k < 8: f = False
            else:
                x = s[max(0, k - AGE):k][::-1]; m = len(x); ln = line_[i]
                h = np.where(x > ln, 1.0, np.where(x == ln, 0.5, 0.0))
                f = (WM[:, :m] @ h) / WC[:, m - 1]
            cache[key] = f
        if f is False: continue
        F[i] = f if side_[i] == "Over" else 1 - f
    return F

# ---------------- pool engine
def stats(x, c, days, blkf, B=0, seed=1):
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()) if len(x) else 0.0; run = bst = 0
    for t in x:
        run = run + 1 if t < 0 else 0; bst = max(bst, run)
    def roi(m): return 100 * x[m].sum() / c[m].sum() if c[m].sum() else float("nan")
    o = dict(spd=c[c > 0].mean() if (c > 0).any() else 0, roi=roi(np.ones(len(x), bool)), r26=roi(~blkf), r27=roi(blkf), lose=100 * (x[c > 0] < 0).mean() if (c > 0).any() else 0, run=bst, dd=mdd, units=x.sum(), days=int((c > 0).sum()))
    return o

def pool_run(df, RS, SK, mode, size, ns, flex, T, RK, team, evdays):
    """returns per-day (units, count) arrays over evdays."""
    d = pd.DataFrame({"dn": df.dn.values, "b": df.b.values, "rs": RS}); d["rs"] = np.where(np.isfinite(d.rs), d.rs, -1e9)
    rk = d.groupby(["dn", "b"])["rs"].rank(method="first", ascending=False).values.astype(int)
    keep = rk <= RK; ix = np.where(keep)[0]
    b = df.b.values[ix]; r = rk[ix]; blk = df.blk.values[ix]; mi = df.mi.values[ix]; v = (df.won.values * df.mm.values)[ix]
    nb = df.b.max() + 1; nm = df.mi.max() + 1
    cnt = np.zeros((nb, RK + 1, 2, nm)); sm = np.zeros((nb, RK + 1, 2, nm))
    np.add.at(cnt, (b, r, blk, mi), 1.0); np.add.at(sm, (b, r, blk, mi), v)
    cnt = np.cumsum(cnt, axis=1); sm = np.cumsum(sm, axis=1)            # cumulative over rank
    qb_m = np.zeros((nm, nb), int)                                       # best rank qualified per bucket, per eval month
    if mode == "is":
        c1, s1, c2, s2 = cnt[:, :, 0].sum(-1), sm[:, :, 0].sum(-1), cnt[:, :, 1].sum(-1), sm[:, :, 1].sum(-1)
        ok = (c1 >= N1) & (c2 >= N2) & (s1 >= T * np.maximum(c1, 1)) & (s2 >= T * np.maximum(c2, 1))
        ok[:, 0] = False
        q = np.array([max([rr for rr in range(1, RK + 1) if ok[bb, rr]] or [0]) for bb in range(nb)])
        qb_m[:] = q
    else:
        cc = np.cumsum(cnt, axis=3) - cnt; ss = np.cumsum(sm, axis=3) - sm   # prior months only (exclusive)
        for m in range(nm):
            c1, s1, c2, s2 = cc[:, :, 0, m], ss[:, :, 0, m], cc[:, :, 1, m], ss[:, :, 1, m]
            ok = (c1 >= N1W) & (s1 >= T * np.maximum(c1, 1)) & ((c2 < N2W) | (s2 >= T * np.maximum(c2, 1)))
            ok[:, 0] = False
            qb_m[m] = [max([rr for rr in range(1, RK + 1) if ok[bb, rr]] or [0]) for bb in range(nb)]
    sk = np.where(np.isfinite(SK), SK, -1e9)
    sel = np.where(keep & (rk <= qb_m[df.mi.values, df.b.values]) & np.array([t is not None for t in team]))[0]
    byday = collections.defaultdict(list)
    for i in sel: byday[df.dn.values[i]].append(i)
    pid_ = df.pid.values; won = df.won.values; mm = df.mm.values
    X = np.zeros(len(evdays)); C = np.zeros(len(evdays))
    for k, dn in enumerate(evdays):
        L = sorted(byday.get(dn, []), key=lambda i: -sk[i]); slips = []; pc = {}
        for _ in range(ns):
            cur = []; ts = set(); ps = set()
            for i in L:
                if len(cur) == size: break
                p = pid_[i]
                if team[i] in ts or p in ps or pc.get(p, 0) >= CAP: continue
                if any(len((ps | {p}) & u) > SHARE for u in slips): continue
                cur.append(i); ts.add(team[i]); ps.add(p)
            if len(cur) < size: break
            slips.append(ps); X[k] += pay(size, flex, [won[i] for i in cur], [mm[i] for i in cur]) - 1.0; C[k] += 1
            for i in cur: pc[pid_[i]] = pc.get(pid_[i], 0) + 1
    return X, C

def boot(X, C, X0, C0, B, seed=7):
    rng = np.random.RandomState(seed); n = len(X); idx = rng.randint(0, n, (B, n))
    r = 100 * X[idx].sum(1) / np.maximum(C[idx].sum(1), 1); d = r - 100 * X0[idx].sum(1) / np.maximum(C0[idx].sum(1), 1)
    return np.percentile(r, [2.5, 97.5]), np.percentile(d, [2.5, 97.5]), (d > 0).mean()

def report(name, X, C, X0, C0, blkf, days):
    s = stats(X, C, days, blkf); (lo, hi), (dlo, dhi), pg = boot(X, C, X0, C0, BOOT)
    tee(f"POOL|{name}|spd={s['spd']:.1f}|days={s['days']}|ROI={s['roi']:+.1f}% [{lo:+.0f},{hi:+.0f}]|25/26={s['r26']:+.1f}|26/27={s['r27']:+.1f}|lose={s['lose']:.0f}%|run={s['run']}|DD={s['dd']:.1f}|u={s['units']:+.0f}|dROI_vs_base 95%CI [{dlo:+.0f},{dhi:+.0f}] P(>0)={pg:.2f}")

def pct_day(df, sc):
    s = pd.Series(sc); return s.groupby(df.dn.values).rank(pct=True).values

def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    if MODE == "calib": return calib(conn)
    P, tmm = load_log(conn); df = load_legs(conn)
    df["team"] = [tmm.get((p, d)) for p, d in zip(df.pid.values, df.d.values)]
    tee(f"LOAD|app={APP}|legs={len(df)}|days={df.dn.nunique()}|{df.d.min()}..{df.d.max()}")
    if APP != "underdog" and PRE > 0:     # prefilter: top PRE per (day,bucket) by hre (trailing only computed there)
        r = df.groupby(["dn", "b"])["hre"].rank(method="first", ascending=False); df = df[r <= PRE].reset_index(drop=True)
        tee(f"PREFILTER|top{PRE}/bucket-day|legs={len(df)}")
    F = trailing(df, P); tee(f"FEAT|coverage={np.isfinite(F[:,0]).mean():.3f}")
    hre = df.hre.values; mmv = df.mm.values; Fi = np.where(np.isfinite(F), F, hre[:, None]); T_ = {k: Fi[:, j] for j, k in enumerate(VN)}
    team = df.team.values
    allday = sorted(df.dn.unique()); evd_wf = [x for x in allday if x >= EVAL_START.toordinal()]; evd_is = [x for x in allday]
    if MODE == "perprop": return perprop(df, hre, T_, team, evd_wf)
    # ---- rankers
    R = {"hre": hre}
    if APP == "underdog":
        R["hre*mm"] = hre * mmv; R["score_roi"] = df.sroi.values; R["roi_floor"] = df.rfl.values
        R["ens_sroi+rfl"] = pct_day(df, df.sroi.values) + pct_day(df, df.rfl.values)
        R["blendEW.2*mm"] = (.8 * hre + .2 * T_["ew10"]) * mmv
        R["ens_sroi+blendmm"] = pct_day(df, df.sroi.values) + pct_day(df, R["blendEW.2*mm"])
        R["sroi_x_hre"] = pct_day(df, df.sroi.values) + pct_day(df, hre * mmv) + pct_day(df, df.rfl.values)
    else:
        R["blendWinW.2"] = .8 * hre + .2 * T_["win10_30_60"]; R["blendWinW.4"] = .6 * hre + .4 * T_["win10_30_60"]
        R["trWinW"] = T_["win10_30_60"]; R["score_roi"] = df.sroi.values; R["blendEW.2"] = .8 * hre + .2 * T_["ew10"]
        R["blendWin7_20_40.2"] = .8 * hre + .2 * T_["win7_20_40"]
    for st in STRUCT:
        size, ns, fx, T, RK = st.split(":"); size, ns, flex, T, RK = int(size), int(ns), fx == "F", float(T), int(RK)
        tee(f"STRUCT|{APP}|size={size}|ns={ns}|flex={flex}|T={T}|RK={RK}")
        for mode, evd in (("is", evd_is), ("wf", evd_wf)):
            Ts = [T] if mode == "is" else [T - .01, T, T + .01]
            for Tq in Ts:
                days = np.array(evd); blkf = days >= SPLIT.toordinal(); res = {}; spread = {}
                for nm, sc in R.items():
                    for var, (rs, sk) in {"SK": (hre, sc), "RS+SK": (sc, sc), "RS": (sc, hre)}.items():
                        if nm == "hre" and var != "SK": continue
                        key = nm if nm == "hre" else f"{nm}/{var}"; Xs = []; Cs = []; rr = []
                        for sd in range(NSEED):
                            rng = np.random.RandomState(100 + sd)
                            nz = lambda a: np.where(np.isfinite(a), a, -1e9) + rng.rand(len(a)) * 1e-6 * (np.nanstd(np.where(np.abs(a) < 1e8, a, np.nan)) or 1)
                            X, C = pool_run(df, nz(rs), nz(sk), mode, size, ns, flex, Tq, RK, team, evd); Xs.append(X); Cs.append(C); rr.append(100 * X.sum() / max(C.sum(), 1))
                        res[key] = (np.mean(Xs, 0), np.mean(Cs, 0)); spread[key] = (min(rr), max(rr))
                X0, C0 = res["hre"]
                for key, (X, C) in res.items(): report(f"{mode}|T={Tq}|{key}|seedROI[{spread[key][0]:+.1f},{spread[key][1]:+.1f}]", X, C, X0, C0, blkf, days)

# ---------------- per-prop tuning (PP trailing blend), walk-forward
def perprop(df, hre, T_, team, evd):
    _r = np.random.RandomState(5); jit = lambda a: a + _r.rand(len(a)) * 1e-7
    size, ns, fx, T, RK = STRUCT[0].split(":"); size, ns, flex, T, RK = int(size), int(ns), fx == "F", float(T), int(RK)
    AS = [0, .1, .2, .3, .5, .7, 1.0]; cands = [(v, a) for v in VN for a in AS if not (a == 0 and v != VN[0])]
    props = sorted(df.prop.unique()); pi = {p: i for i, p in enumerate(props)}; pidx = df.prop.map(pi).values; nm = df.mi.max() + 1
    KEY = np.stack([(1 - a) * hre + a * T_[v] for v, a in cands]); won = df.won.values
    S = np.zeros((len(props), len(cands), nm)); Nn = np.zeros((len(props), len(cands), nm))
    for c in range(len(cands)):
        s = pd.Series(KEY[c]); r = s.groupby([df.dn.values, df.b.values]).rank(method="first", ascending=False).values
        f = r <= RK; np.add.at(S, (pidx[f], c, df.mi.values[f]), won[f]); np.add.at(Nn, (pidx[f], c, df.mi.values[f]), 1.0)
    cS = np.cumsum(S, 2) - S; cN = np.cumsum(Nn, 2) - Nn
    ci = {c: i for i, c in enumerate(cands)}; dflt = ci[("win10_30_60", .2)]; iz = ci[(VN[0], 0)]
    # stability table: per prop, hit rate of top-RK legs: hre vs base blend, by season
    blk = [(df.d < SPLIT).values, (df.d >= SPLIT).values]; msk = [np.array([(m + BASEM[1] - 1) // 12 + BASEM[0] < 2026 or ((m + BASEM[1] - 1) // 12 + BASEM[0] == 2026 and ((m + BASEM[1] - 1) % 12 + 1) < 7) for m in range(nm)])]
    for p in props:
        a0 = S[pi[p], iz].sum(); n0 = Nn[pi[p], iz].sum(); a1 = S[pi[p], dflt].sum(); n1 = Nn[pi[p], dflt].sum()
        tee(f"PROP|{p}|top{RK}_hit hre={a0/max(n0,1):.4f}(n={n0:.0f}) blend_win.2={a1/max(n1,1):.4f}  diff={(a1/max(n1,1)-a0/max(n0,1))*100:+.2f}pts")
    def choose(kind):
        ch = np.full((nm, len(props)), dflt)
        for m in range(nm):
            for p in range(len(props)):
                if kind == "prop_var_a":
                    n = cN[p, :, m]; sc = np.where(n >= 300, cS[p, :, m] / np.maximum(n, 1), -1)
                    ch[m, p] = int(np.argmax(sc)) if sc.max() > 0 else dflt
                elif kind == "prop_a_only":
                    idx = [ci[("win10_30_60", a)] if a else iz for a in AS]; n = cN[p, idx, m]; sc = np.where(n >= 300, cS[p, idx, m] / np.maximum(n, 1), -1)
                    ch[m, p] = idx[int(np.argmax(sc))] if sc.max() > 0 else dflt
                elif kind == "global_var_a":
                    n = cN[:, :, m].sum(0); sc = np.where(n >= 1000, cS[:, :, m].sum(0) / np.maximum(n, 1), -1)
                    ch[m, p] = int(np.argmax(sc)) if sc.max() > 0 else dflt
        return ch
    days = np.array(evd); blkf = days >= SPLIT.toordinal(); res = {}
    res["hre"] = pool_run(df, jit(hre), jit(hre), "wf", size, ns, flex, T, RK, team, evd)
    for nm_, key in (("blend_win.2 (fixed)", KEY[dflt]), ("blend_win.5 (fixed)", KEY[ci[("win10_30_60", .5)]]), ("pure_win10_30_60", KEY[ci[("win10_30_60", 1.0)]])):
        res[nm_] = pool_run(df, jit(key), jit(key), "wf", size, ns, flex, T, RK, team, evd)
    for kind in ("global_var_a", "prop_a_only", "prop_var_a"):
        ch = choose(kind); key = KEY[ch[df.mi.values, pidx], np.arange(len(df))]
        res[f"WF {kind}"] = pool_run(df, jit(key), jit(key), "wf", size, ns, flex, T, RK, team, evd)
        last = ch[nm - 1]; tee(f"CHOICE|{kind}|last month|" + ";".join(f"{props[p]}:{cands[last[p]][0]}@{cands[last[p]][1]}" for p in range(len(props))))
    # in-sample oracle per prop (optimistic): best cand by all-data metric
    n = Nn.sum(2); sc = np.where(n >= 300, S.sum(2) / np.maximum(n, 1), -1); orc = np.argmax(sc, 1); key = KEY[orc[pidx], np.arange(len(df))]
    res["ORACLE in-sample per-prop (biased)"] = pool_run(df, jit(key), jit(key), "wf", size, ns, flex, T, RK, team, evd)
    X0, C0 = res["hre"]
    for k, (X, C) in res.items(): report(f"perprop|{k}", X, C, X0, C0, blkf, days)

# ---------------- calibration
def fit(Xa, ya, l2=1.0):
    mu = Xa.mean(0); sd = Xa.std(0) + 1e-9; Z = np.column_stack([np.ones(len(Xa)), (Xa - mu) / sd]); b = np.zeros(Z.shape[1])
    for _ in range(10):
        p = 1 / (1 + np.exp(-Z @ b)); g = Z.T @ (p - ya) + l2 * np.r_[0, b[1:]]
        H = (Z * (p * (1 - p))[:, None]).T @ Z + l2 * np.eye(len(b)); b = b - np.linalg.solve(H, g)
    return mu, sd, b
def pred(m, Xn): mu, sd, b = m; return 1 / (1 + np.exp(-(np.column_stack([np.ones(len(Xn)), (Xn - mu) / sd]) @ b)))
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())

def calib(conn):
    for app in ("underdog", "prizepicks"):
        q = """select game_date, side, prop, line_type, won, mult, hit_rate_est from nba_research.legs_graded where app=%s and game_date>=date '2024-10-01' and hit_rate_est is not null and won is not null"""
        df = pd.DataFrame(conn.execute(q, (app,)).fetchall(), columns=["d", "side", "prop", "ltp", "won", "mult", "hre"])
        for c in ("won", "hre", "mult"): df[c] = df[c].astype(float)
        df["sea"] = [season_idx(x) for x in df.d]; df["mi"] = [(x.year - 2024) * 12 + x.month - 10 for x in df.d]
        for lab, sub in (("regular", df[df.ltp == "regular"]), ("all", df)):
            sub = sub.reset_index(drop=True)
            tee(f"CAL|{app}|{lab}|legs={len(sub)}")
            bins = [0, .40, .45, .50, .52, .54, .56, .58, .60, .62, .65, .70, .75, 1.01]
            sub["bin"] = pd.cut(sub.hre, bins, right=False)
            for sea in (2024, 2025, 2026):
                t = sub[sub.sea == sea].groupby("bin", observed=True).agg(n=("won", "size"), pred=("hre", "mean"), real=("won", "mean"))
                t["z"] = (t.real - t.pred) / np.sqrt(t.pred * (1 - t.pred) / t.n)
                tee(f"CALBIN|{app}|{lab}|season{sea}|" + " ; ".join(f"{str(i)[1:-1]}: n={int(r.n)} pred={r.pred:.3f} real={r.real:.3f} z={r.z:+.1f}" for i, r in t.iterrows() if r.n >= 50))
            # top decile by prop (per-season decile threshold by app/lab)
            for sea in (2025, 2026):
                s2 = sub[sub.sea == sea]; thr = s2.hre.quantile(.9); top = s2[s2.hre >= thr]
                g = top.groupby("prop").agg(n=("won", "size"), pred=("hre", "mean"), real=("won", "mean")); g["z"] = (g.real - g.pred) / np.sqrt(g.pred * (1 - g.pred) / g.n)
                tee(f"CALTOP|{app}|{lab}|season{sea}|thr={thr:.3f}|all: n={len(top)} pred={top.hre.mean():.3f} real={top.won.mean():.3f}|" + " ; ".join(f"{i}: n={int(r.n)} {r.pred:.3f}/{r.real:.3f} z={r.z:+.1f}" for i, r in g.iterrows() if r.n >= 100))
            # walk-forward logistic recalibration, eval from 2025-12
            X0 = lg(sub.hre.values)[:, None]; y = sub.won.values; mi = sub.mi.values; ev0 = (2025 - 2024) * 12 + 12 - 10
            out = {k: np.full(len(sub), np.nan) for k in ("raw", "glob", "prop", "prop_side")}
            for m in range(ev0, mi.max() + 1):
                tr = np.where(mi < m)[0]; te = np.where(mi == m)[0]
                if len(te) == 0 or len(tr) < 5000: continue
                out["raw"][te] = sub.hre.values[te]; out["glob"][te] = pred(fit(X0[tr], y[tr]), X0[te])
                for key, nm_ in (("prop", ["prop"]), ("prop_side", ["prop", "side"])):
                    grp = sub[nm_].astype(str).agg("|".join, axis=1).values
                    for g_ in np.unique(grp[te]):
                        a = tr[grp[tr] == g_]; b_ = te[grp[te] == g_]
                        out[key][b_] = pred(fit(X0[a], y[a]), X0[b_]) if len(a) >= 2000 else out["glob"][b_]
            ok = np.isfinite(out["raw"]); sea = sub.sea.values
            for nm_, p in out.items():
                for lbl, mk in (("all", ok), ("25/26", ok & (sea == 2025)), ("26/27", ok & (sea == 2026))):
                    top = mk & (out["raw"] >= np.nanquantile(out["raw"][mk], .9)) if mk.sum() else mk
                    tee(f"CALWF|{app}|{lab}|{nm_}|{lbl}|n={mk.sum()}|logloss={ll(p[mk], y[mk]):.5f}|brier={float(((p[mk]-y[mk])**2).mean()):.5f}|top10%(by raw) mean_pred={p[top].mean():.4f} real={y[top].mean():.4f} n={top.sum()}")
            # final map (fit on everything): by prop
            m_all = fit(X0, y); tee(f"CALMAP|{app}|{lab}|global a={m_all[2][0]:.3f} slope_z={m_all[2][1]:.3f}|" + " ; ".join(f"{h:.2f}->{pred(m_all, lg(np.array([[h]]))[:,0:1].reshape(1,1))[0]:.3f}" for h in (.45, .5, .52, .55, .58, .6, .65, .7, .75)))
            for p_ in sorted(sub.prop.unique()):
                msk = (sub.prop == p_).values
                if msk.sum() < 5000: continue
                mm_ = fit(X0[msk], y[msk]); tee(f"CALMAP|{app}|{lab}|{p_}|" + " ; ".join(f"{h:.2f}->{pred(mm_, lg(np.array([[h]]))[:,0:1].reshape(1,1))[0]:.3f}" for h in (.5, .55, .6, .65, .7)))

if __name__ == "__main__": main()
