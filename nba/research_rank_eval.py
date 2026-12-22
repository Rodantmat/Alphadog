#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - RANKER COMPARISON inside qualified buckets (front: trailings & rankings).
Universe = legs in (side,prop,line_type) buckets whose per-leg value v=avg(won*MM) >= TU (MODE=is: both seasons in-sample;
MODE=wf: re-qualified each month using ONLY earlier data = walk-forward). Rankers order legs inside each day; metrics:
top-k v per season (distinct players) with paired day t-stat vs baseline hre, and greedy slip ROI (pool-method builder).
Env: APP LTS PRICE (UD/PP/SL/FL) MODE TU N1 K (e.g. 3,6) SLIPS ("2:3:S,4:6:F") EVAL_START CAP SHARE LR (1=walk-forward logistic).
Trailing features come from nba_stats.player_game_log (games strictly BEFORE the leg date)."""
import os, datetime as dt, collections, math
import numpy as np, pandas as pd, psycopg
D = dt.date.fromisoformat
APP = os.environ.get("APP", "underdog"); PRICE = os.environ.get("PRICE", "UD")
LTS = os.environ["LTS"].split(",") if os.environ.get("LTS") else None
MODE = os.environ.get("MODE", "is"); TU = float(os.environ.get("TU", ".525")); N1 = int(os.environ.get("N1", "80"))
KS = [int(x) for x in os.environ.get("K", "3,6").split(",")]
SLIPS = [tuple(x.split(":")) for x in os.environ.get("SLIPS", "2:3:S,4:6:F").split(",")]
EVAL_START = D(os.environ.get("EVAL_START", "2025-11-01" if MODE == "wf" else "2025-07-01"))
CAP = int(os.environ.get("CAP", "2")); SHARE = int(os.environ.get("SHARE", "1")); DOLR = os.environ.get("LR", "1") == "1"
SPLIT = D("2026-07-01")
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
CP, SLB, BETR = 1.788, {2: 1.0, 3: 1.0797, 4: 1.102}, {2: 3.0, 3: 6.0, 4: 10.0}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}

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

TAG = os.environ.get("TAG", "run")
_wc = None
def tee(*a, **k):
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    global _wc
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_rank_lines(tag text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_rank_lines(tag,line) values (%s,%s)", (TAG, msg))
    except Exception as e: print("tee-fail", e)

def season_idx(d): return d.year if d.month >= 7 else d.year - 1
def lg(p): p = np.clip(p, 1e-3, 1 - 1e-3); return np.log(p / (1 - p))

def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    # ---- game log
    gl = conn.execute("""select replace(player_id,'nba_',''), game_date, team_id, pts, reb, ast, fg3m, stl, blk, dd2, td3
        from nba_stats.player_game_log where coalesce(min,0)>0 and game_date>=date '2024-07-01' order by 1,2""").fetchall()
    P = {}; tmm = {}
    tmp = collections.defaultdict(list)
    for r in gl: tmp[r[0]].append(r); tmm[(r[0], r[1])] = r[2]
    for pid, rs in tmp.items():
        a = np.array([[float(x or 0) for x in r[3:]] for r in rs]); ords = np.array([r[1].toordinal() for r in rs])
        seas = np.array([season_idx(r[1]) for r in rs])
        pts, reb, ast, fg3, stl, blk, dd, td = a.T
        P[pid] = (ords, seas, {"points": pts, "rebounds": reb, "assists": ast, "threes_made": fg3, "steals": stl, "blocks": blk,
                               "pra": pts + reb + ast, "pts_reb": pts + reb, "pts_ast": pts + ast, "reb_ast": reb + ast, "stocks": stl + blk,
                               "double_double": dd, "triple_double": td})
    tee(f"LOG|players={len(P)}|games={len(gl)}", flush=True)
    # ---- legs
    q = """select game_date, side, prop, line_type, line, won, mult, hit_rate_est, hit_prob, score_certified, score_roi, roi_floor, replace(player_id,'nba_','')
           from nba_research.legs_graded where app=%s and game_date>=date '2024-10-01' and hit_rate_est is not null and won is not null and mult is not null"""
    df = pd.DataFrame(conn.execute(q, (APP,)).fetchall(), columns=["d", "side", "prop", "ltp", "line", "won", "mult", "hre", "hp", "sc", "sroi", "rfl", "pid"])
    if LTS: df = df[df.ltp.isin(LTS)]
    df = df.reset_index(drop=True)
    for c in ["line", "won", "mult", "hre", "hp", "sc", "sroi", "rfl"]: df[c] = df[c].astype(float)
    df["mm"] = df.mult / 1.7857 if APP == "underdog" else 1.0
    df["v"] = df.won * df.mm
    tee(f"LEGS|n={len(df)}|{df.d.min()}..{df.d.max()}", flush=True)
    # ---- trailing features (computed for Over orientation, flipped for Under)
    n = len(df); NF = 9
    F = np.full((n, NF), np.nan); cache = {}
    dd_ = df.d.values; pid_ = df.pid.values; prop_ = df.prop.values; line_ = df.line.values; side_ = df.side.values
    for i in range(n):
        pid = pid_[i]; pr = P.get(pid)
        if pr is None: continue
        s = pr[2].get(prop_[i])
        if s is None: continue
        d = dd_[i]; key = (pid, prop_[i], line_[i], d)
        f = cache.get(key)
        if f is None:
            ords, seas, _ = pr; do = d.toordinal(); k = np.searchsorted(ords, do, "left")
            if k < 8: cache[key] = f = False
            else:
                x = s[:k]; sx = seas[:k]; ln = line_[i]; ds = season_idx(d)
                h = np.where(x > ln, 1.0, np.where(x == ln, 0.5, 0.0)); m = min(k, 40); w = 0.5 ** (np.arange(m)[::-1] / 10)
                wa = np.where(sx == ds, 1.0, np.where(sx == ds - 1, .25, .1))
                ww = np.full(k, .1); ww[-60:] = .25; ww[-30:] = .25; ww[-10:] = 1.0
                sd = max(x[-20:].std(), 0.5)
                f = np.array([h[-5:].mean(), h[-10:].mean(), h[-20:].mean(), (h[-m:] * w).sum() / w.sum(), (h * wa).sum() / wa.sum(), (h * ww).sum() / ww.sum(),
                              (x[-10:].mean() - ln) / sd, (x[-20:].mean() - ln) / sd, min(k, 20)])
            cache[key] = f
        if f is False: continue
        F[i] = f if side_[i] == "Over" else np.array([1 - f[0], 1 - f[1], 1 - f[2], 1 - f[3], 1 - f[4], 1 - f[5], -f[6], -f[7], f[8]])
    cache.clear()
    tee(f"FEAT|coverage={np.isfinite(F[:,1]).mean():.3f}", flush=True)
    hre = df.hre.values; hp = df.hp.values
    Fi = F.copy()
    for j in range(6): Fi[:, j] = np.where(np.isfinite(F[:, j]), F[:, j], hre)   # fallback to hre when no trailing
    for j in (6, 7): Fi[:, j] = np.where(np.isfinite(F[:, j]), F[:, j], 0.0)
    Fi[:, 8] = np.where(np.isfinite(F[:, 8]), F[:, 8], 0.0)
    nn = Fi[:, 8]
    days = np.array([x.toordinal() for x in df.d.values]); mmv = df.mm.values; won = df.won.values; v = df.v.values
    # ---- universe
    bk = (df.side + "|" + df.prop + "|" + df.ltp).values
    codes, uniq = pd.factorize(bk); df["bk"] = codes
    inU = np.zeros(n, bool)
    s26 = days >= D("2025-07-01").toordinal(); s27 = days >= SPLIT.toordinal()
    if MODE == "is":
        for b in range(len(uniq)):
            m = codes == b; a1 = m & s26 & ~s27; a2 = m & s27
            if a1.sum() >= N1 and a2.sum() >= 15 and v[a1].mean() >= TU and v[a2].mean() >= TU: inU[m] = True
    else:
        months = sorted({(x.year, x.month) for x in df.d.values if x >= EVAL_START})
        for (y, mth) in months:
            st = dt.date(y, mth, 1).toordinal(); en = (dt.date(y + (mth == 12), mth % 12 + 1, 1)).toordinal()
            prior = days < st; sel = (days >= st) & (days < en)
            sums = np.bincount(codes[prior], weights=v[prior], minlength=len(uniq)); cnt = np.bincount(codes[prior], minlength=len(uniq))
            ok = (cnt >= N1) & (sums / np.maximum(cnt, 1) >= TU)
            inU[sel] = ok[codes[sel]]
    ev = days >= EVAL_START.toordinal(); U = inU & ev
    tee(f"UNIVERSE|mode={MODE}|TU={TU}|legs={U.sum()}|v2526={v[U & ~s27].mean():.3f}|v2627={v[U & s27].mean():.3f}|days={len(set(days[U]))}", flush=True)
    # ---- scores
    S = {}
    S["hre"] = hre; S["hit_prob"] = hp; S["score_certified"] = df.sc.values; S["score_roi"] = df.sroi.values; S["roi_floor"] = df.rfl.values
    if APP == "underdog": S["hre*mm"] = hre * mmv; S["hp*mm"] = hp * mmv
    names = ["tr5", "tr10", "tr20", "trEW", "trSeasonW", "trWinW"]
    for j, nm in enumerate(names): S[nm] = Fi[:, j]
    S["gap10"] = Fi[:, 6]; S["gap20"] = Fi[:, 7]; S["trSeasonCur"] = np.where(np.isfinite(F[:, 4]), F[:, 4], hre)
    for a in (.1, .2, .3, .5):
        S[f"blend_hre_trEW_{a}"] = (1 - a) * hre + a * Fi[:, 3]; S[f"blend_hre_tr20_{a}"] = (1 - a) * hre + a * Fi[:, 2]
        S[f"blend_hre_trWinW_{a}"] = (1 - a) * hre + a * Fi[:, 5]
    for k in (10, 30, 60): S[f"bayes_k{k}"] = (k * hre + nn * Fi[:, 2]) / (k + nn)
    for c in (.02, .05, .1): S[f"hre+gap10*{c}"] = hre + c * np.tanh(Fi[:, 6])
    if APP == "underdog":
        for a in (.2,): S[f"blendEW{a}*mm"] = ((1 - a) * hre + a * Fi[:, 3]) * mmv
    # rank-average ensembles (day percentile)
    dayidx = collections.defaultdict(list)
    for i in np.where(U)[0]: dayidx[days[i]].append(i)
    dayidx = {d: np.array(ix) for d, ix in dayidx.items()}
    def pct(sc):
        out = np.full(n, np.nan)
        for d, ix in dayidx.items():
            r = pd.Series(sc[ix]).rank(pct=True).values; out[ix] = r
        return out
    P0 = {k: pct(S[k]) for k in ("hre", "hit_prob", "score_roi", "trEW", "trWinW", "tr20", "gap10", "gap20", "roi_floor")}
    S["ens_hre+trEW"] = P0["hre"] + P0["trEW"]; S["ens_hre+hp"] = P0["hre"] + P0["hit_prob"]
    S["ens_hre+hp+sroi"] = P0["hre"] + P0["hit_prob"] + P0["score_roi"]; S["ens_hre+trWinW+gap10"] = P0["hre"] + P0["trWinW"] + P0["gap10"]
    S["ens_hre+tr20+gap20"] = P0["hre"] + P0["tr20"] + P0["gap20"]; S["ens_2hre+trEW+gap10"] = 2 * P0["hre"] + P0["trEW"] + P0["gap10"]
    S["ens_hre+hp+trEW+rfl"] = P0["hre"] + P0["hit_prob"] + P0["trEW"] + P0["roi_floor"]
    if APP == "underdog":
        P0["hre*mm"] = pct(S["hre*mm"]); P0["blendEW0.2*mm"] = pct(S["blendEW0.2*mm"])
        S["ens_sroi+hremm"] = P0["score_roi"] + P0["hre*mm"]; S["ens_sroi+blendmm"] = P0["score_roi"] + P0["blendEW0.2*mm"]
        S["ens_sroi+rfl+blendmm"] = P0["score_roi"] + P0["roi_floor"] + P0["blendEW0.2*mm"]
        S["ens_sroi+rfl"] = P0["score_roi"] + P0["roi_floor"]
        S["ens_sroi+trEW"] = P0["score_roi"] + P0["trEW"]; S["ens_sroi+gap20"] = P0["score_roi"] + P0["gap20"]
        S["sroi+0.1*trEW"] = S["score_roi"] + 10 * (Fi[:, 3] - hre)
    else:
        for a in (.7, 1.0): S[f"blend_hre_trWinW_{a}"] = (1 - a) * hre + a * Fi[:, 5]
        S["ens_hre+trWinW"] = P0["hre"] + P0["trWinW"]; S["ens_trWinW+gap20"] = P0["trWinW"] + P0["gap20"]; S["ens_sroi+trWinW"] = P0["score_roi"] + P0["trWinW"]
    # ---- walk-forward logistic (monthly expanding refit)
    if DOLR:
        X = np.column_stack([lg(hre), lg(hp), df.rfl.values, Fi[:, 1], Fi[:, 3], Fi[:, 4], Fi[:, 5], np.tanh(Fi[:, 6]), np.tanh(Fi[:, 7])])
        X = np.nan_to_num(X); Xs = {"LRfull": list(range(9)), "LRsmall": [0, 3, 7], "LRnotrail": [0, 1, 2]}
        def fit(Xa, ya, l2=1.0):
            mu = Xa.mean(0); sd = Xa.std(0) + 1e-9; Z = np.column_stack([np.ones(len(Xa)), (Xa - mu) / sd]); b = np.zeros(Z.shape[1])
            for _ in range(8):
                p = 1 / (1 + np.exp(-Z @ b)); g = Z.T @ (p - ya) + l2 * np.r_[0, b[1:]]
                H = (Z * (p * (1 - p))[:, None]).T @ Z + l2 * np.eye(len(b)); b = b - np.linalg.solve(H, g)
            return mu, sd, b
        months = sorted({(x.year, x.month) for x in df.d.values if x >= EVAL_START})
        for nm in Xs: S[nm] = np.full(n, np.nan)
        for (y, mth) in months:
            st = dt.date(y, mth, 1).toordinal(); en = dt.date(y + (mth == 12), mth % 12 + 1, 1).toordinal()
            tr = np.where(days < st)[0]; te = np.where((days >= st) & (days < en))[0]
            if len(tr) < 5000: continue
            if len(tr) > 400000: tr = np.random.RandomState(1).choice(tr, 400000, replace=False)
            for nm, cols in Xs.items():
                mu, sd, b = fit(X[tr][:, cols], won[tr]); Z = np.column_stack([np.ones(len(te)), (X[te][:, cols] - mu) / sd]); S[nm][te] = 1 / (1 + np.exp(-Z @ b))
        if APP == "underdog":
            for nm in list(Xs): S[nm + "*mm"] = S[nm] * mmv
    # ---- evaluation
    def order_day(sc, ix):
        s_ = sc[ix]; s_ = np.where(np.isfinite(s_), s_, -1e9); return ix[np.argsort(-s_, kind="stable")]
    base = {}
    def topk(sc, k):
        sel = {}
        for d, ix in dayidx.items():
            if not np.isfinite(sc[ix]).any(): continue
            o = order_day(sc, ix); seen = set(); pick = []
            for i in o:
                if pid_[i] in seen: continue
                seen.add(pid_[i]); pick.append(i)
                if len(pick) == k: break
            sel[d] = np.array(pick)
        return sel
    def tstat(a, b):
        ds_ = [a[d] - b[d] for d in a if d in b]
        if len(ds_) < 5: return float("nan")
        ds_ = np.array(ds_); return ds_.mean() / (ds_.std() / math.sqrt(len(ds_)) + 1e-12)
    tee("RANKER|name|k|v2526|v2627|hit2526|hit2627|n2526|n2627|dv_vs_hre2526(t)|dv_vs_hre2627(t)", flush=True)
    results = {}
    for nm, sc in S.items():
        if nm.startswith("LR") and not np.isfinite(sc[U]).any(): continue
        for k in KS:
            sel = topk(sc, k); allv = np.concatenate([x for x in sel.values()]) if sel else np.array([], int)
            if len(allv) == 0: continue
            a1 = allv[~s27[allv]]; a2 = allv[s27[allv]]
            perday = {d: (v[ix].mean(), d >= SPLIT.toordinal()) for d, ix in sel.items()}
            if nm == "hre": base[k] = perday
            b = base.get(k)
            def ts(flag):
                if not b: return float("nan"), float("nan")
                da = {d: x[0] for d, x in perday.items() if x[1] == flag}; db = {d: x[0] for d, x in b.items() if x[1] == flag}
                com = [d for d in da if d in db]
                if not com: return float("nan"), float("nan")
                return np.mean([da[d] - db[d] for d in com]), tstat(da, db)
            d1, t1 = ts(False); d2, t2 = ts(True)
            tee(f"RANKER|{nm}|{k}|{v[a1].mean():.3f}|{v[a2].mean():.3f}|{won[a1].mean():.3f}|{won[a2].mean():.3f}|{len(a1)}|{len(a2)}|{d1:+.3f}({t1:+.1f})|{d2:+.3f}({t2:+.1f})", flush=True)
    # ---- slips
    tee("SLIP|name|size|ns|slips/day|ROI|ROI2526|ROI2627|lose%|run|maxDD|days", flush=True)
    team = np.array([tmm.get((p, d), None) for p, d in zip(pid_, df.d.values)], dtype=object)
    for nm, sc in S.items():
        if nm.startswith("LR") and not np.isfinite(sc[U]).any(): continue
        for size, ns, st in SLIPS:
            size = int(size); ns = int(ns); flex = st == "F"; res = []
            for d, ix in sorted(dayidx.items()):
                o = order_day(sc, ix); slips = []; pc = {}
                for _ in range(ns):
                    cur = []; ts_ = set(); ps = set()
                    for i in o:
                        if len(cur) == size: break
                        p = pid_[i]
                        if team[i] is None or team[i] in ts_ or p in ps or pc.get(p, 0) >= CAP: continue
                        if any(len((ps | {p}) & u) > SHARE for u in slips): continue
                        cur.append(i); ts_.add(team[i]); ps.add(p)
                    if len(cur) < size: break
                    slips.append(ps); res.append((d, pay(size, flex, [won[i] for i in cur], [mmv[i] for i in cur]) - 1.0))
                    for i in cur: pc[pid_[i]] = pc.get(pid_[i], 0) + 1
            if len(res) < 20: continue
            dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
            for d, x in res: dd[d] += x; cnt[d] += 1
            ds = sorted(dd); x = np.array([dd[d] for d in ds]); c = np.array([cnt[d] for d in ds]); m27 = np.array([d >= SPLIT.toordinal() for d in ds])
            def roi(m): return 100 * x[m].sum() / c[m].sum() if c[m].sum() else float("nan")
            cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
            for t in x: run = run + 1 if t < 0 else 0; bst = max(bst, run)
            tee(f"SLIP|{nm}|{size}|{ns}|{c.mean():.1f}|{roi(np.ones(len(ds), bool)):+.1f}%|{roi(~m27):+.1f}%|{roi(m27):+.1f}%|{100*(x<0).mean():.0f}%|{bst}|{mdd:.1f}|{len(ds)}", flush=True)

if __name__ == "__main__": main()
