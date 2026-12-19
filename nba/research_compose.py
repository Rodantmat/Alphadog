#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - PHASE 4 COMPOSITION GRID (owner directive 2026-12-17, season weights 1.0/0.25/0.25/0.1).
Real legs only (nba_research.legs_graded). Per day, per (side,prop) bucket, take the best leg by rank R (hit_rate_est|score_roi|roi|hit_prob).
Compositions:
  POOL: top-M buckets of the day by R value, distinct team + player, bucket-top K in (1,2), side filter (Under|Over|Both).
  PAIR: fixed pair of buckets (b1,b2) both present that day, distinct team/player (M=2).
Structures: Power (PP/derived 2-5), UD Standard 2 (real modifiers MM), Flex (PP/derived table, UD UFX table). UD: no Power above 2.
Metrics per composition and structure: weighted ROI (cur_post/cur_pre/last/older), no-bet day = 0 for RC, units, DD, longest losing run, ROI without best 5 days.
Reality Check + SPA-like over ALL compositions x structures tried. Env: APPS, LT, DERIVE, RCB, MODE(pool|pair|both), RANKS.
Prints CP| lines (composition), CD| (day-risk), RC|, RCTOP|.
"""
import os, sys, itertools, datetime as dt
import numpy as np, psycopg
APP = (os.environ.get("APPS") or "underdog").split(",")[0]
LT = os.environ.get("LT") or "regular"
DER = os.environ.get("DERIVE") or ""
MODE = os.environ.get("MODE") or "both"
RANKS = (os.environ.get("RANKS") or "hit_rate_est,score_roi,roi,hit_prob").split(",")
W = [float(os.environ.get(k) or d) for k, d in (("W_POST", 1.0), ("W_PRE", 0.25), ("W_LAST", 0.25), ("W_OLD", 0.1))]
PROPS = ["points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast", "stocks", "steals", "blocks", "turnovers"]
def D(s): return dt.date.fromisoformat(s)
def blk(d):
    if d >= D("2026-07-01"): return 0 if d >= D("2026-11-07") else 1
    return 2 if d >= D("2025-07-01") else 3
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    rows = conn.execute("""SELECT game_date, side, prop, hit_prob, hit_rate_est, score_roi, roi, mult, won, replace(player_id,'nba_','')
        FROM nba_research.legs_graded WHERE app=%s AND (line_type=%s OR (%s::boolean AND line_type='lower_payout' AND game_date < DATE '2025-07-01' AND mult >= 1.75)) AND prop = ANY(%s)""", (APP, LT, os.environ.get("EQUIV") == "1", PROPS)).fetchall()
    print(f"CFG|app={APP}|lt={LT}|derive={DER}|rows={len(rows)}", flush=True)
    dates = [r[0] for r in rows]; udates = sorted(set(dates)); dix = {d: i for i, d in enumerate(udates)}
    di = np.array([dix[d] for d in dates]); bl = np.array([blk(d) for d in dates])
    side = np.array([r[1] for r in rows]); prop = np.array([r[2] for r in rows])
    f = lambda i: np.array([np.nan if r[i] is None else float(r[i]) for r in rows])
    RK = {"hit_prob": f(3), "hit_rate_est": f(4), "score_roi": f(5), "roi": f(6)}
    mult = f(7); won = np.array([float(r[8]) for r in rows]); pids = [str(r[9]) for r in rows]
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log order by 1,2"):
        tmm[(p_, g_)] = t_
    TEAM = [tmm.get((p_, d_)) for p_, d_ in zip(pids, dates)]
    MM = mult / 1.7857
    PWR = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0}
    if APP == "underdog" and not DER: PWR = {2: 3.5, 3: 6.5, 4: 12.0, 5: 20.0}
    FLX = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}}
    UFX = {3: (3.25, 1.09), 4: (7.2, 1.5), 5: (10.0, 2.5, 0.5), 6: (25.0, 2.6, 0.25)}
    SLB = {2: 1.0, 3: 1.0797, 4: 1.102, 5: 1.1742, 6: 1.2755}
    CP = float(os.environ.get("CPRICE") or 1.788)
    ud = APP == "underdog" and not DER
    def pwr(lg, M, h):
        if h != M: return 0.0
        if DER in ("sleeper", "fliff"): return (CP ** M) * (SLB.get(M, 1.0) if DER == "sleeper" else 1.0)
        if DER == "betr": return {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0}.get(M, 0.0)
        return PWR[M] * float(np.prod(MM[lg])) if ud else PWR.get(M, 0.0)
    def flx(lg, M, h):
        if ud:
            if M not in UFX: return 0.0
            t = UFX[M]; k = M - h
            if k >= len(t): return 0.0
            return t[k] * float(np.prod(MM[lg][won[lg] == 1] if k > 0 else MM[lg]))
        if DER in ("sleeper", "fliff", "betr"):
            return FLX.get(M, {}).get(h, 0.0)
        return FLX.get(M, {}).get(h, 0.0)
    # best leg per (day, side, prop, rank)
    best = {r: {} for r in RANKS}
    for i in range(len(rows)):
        for r in RANKS:
            v = RK[r][i]
            if np.isnan(v): continue
            k = (di[i], side[i], prop[i]); cur = best[r].setdefault(k, [])
            cur.append((v, i))
    for r in RANKS:
        for k in best[r]: best[r][k].sort(key=lambda x: -x[0])
    days = sorted(set(k[0] for k in best[RANKS[0]]))
    buckets = [(s, p) for s in ("Under", "Over") for p in PROPS]
    def choose(cands, M):
        got_t = set(); got_p = set(); out = []
        for v, i in cands:
            t = TEAM[i]; p = pids[i]
            if t is None or t in got_t or p in got_p: continue
            got_t.add(t); got_p.add(p); out.append(i)
            if len(out) == M: break
        return out if len(out) == M else None
    RCM = {}; INFO = {}; BLKM = {}; WFM = {}
    def evaluate(name, picks, M):
        # picks: dict day -> list of leg idx (len M)
        structs = []
        if M == 2: structs = ["P2"]
        elif ud: structs = [f"F{M}"] if M in UFX else []
        else: structs = [f"P{M}"] + ([f"F{M}"] if M in FLX else [])
        if not picks: return
        for stn in structs:
            per = {}; blkv = {}
            for d, lg in picks.items():
                lg = np.array(lg); h = int(won[lg].sum())
                v = (pwr(lg, M, h) if stn[0] == "P" else flx(lg, M, h)) - 1.0
                per[d] = v; blkv[d] = int(bl[lg[0]])
            key = f"{name}|{stn}"; RCM[key] = {d: (per[d], W[blkv[d]]) for d in per}
            ks = sorted(per); x = np.array([per[d] for d in ks]); bb = np.array([blkv[d] for d in ks])
            num = sum(W[k] * x[bb == k].sum() for k in range(4)); den = sum(W[k] * (bb == k).sum() for k in range(4))
            parts = " ".join(f"{nm}={100*x[bb==k].mean():+.1f}%/{int((bb==k).sum())}d" if (bb == k).sum() else f"{nm}=-" for k, nm in enumerate(["cur_post", "cur_pre", "last", "older"]))
            cs = np.cumsum(x); dd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
            for v in x:
                run = run + 1 if v < 0 else 0; bst = max(bst, run)
            nb5 = np.sort(x)[::-1][5:]
            INFO[key] = (100 * num / max(den, 1e-9), len(x))
            if os.environ.get("GATE") and os.environ["GATE"] in key:
                g_ = np.random.default_rng(7); bs = np.array([x[g_.integers(0, len(x), len(x))].mean() for _ in range(5000)])
                mo_ = {}
                for i_, d_ in enumerate(ks): mo_.setdefault(udates[d_].strftime("%y-%m"), []).append(x[i_])
                w20 = min(x[i:i + 20].sum() for i in range(0, max(len(x) - 19, 1)))
                peak = np.maximum.accumulate(cs); under = 0; longest_dd = 0
                for i_ in range(len(cs)):
                    under = under + 1 if cs[i_] < peak[i_] else 0; longest_dd = max(longest_dd, under)
                print(f"GATE|{key}|boot95=[{100*np.percentile(bs,2.5):+.1f}%,{100*np.percentile(bs,97.5):+.1f}%]|P(ROI<=0)={float((bs<=0).mean()):.3f}|losing_day_share={100*(x<0).mean():.0f}%|worst20d={w20:+.1f}u|longest_dd_days={longest_dd}|months_pos={sum(np.mean(v)>0 for v in mo_.values())}/{len(mo_)}|monthly=" + " ".join(f"{k}:{100*np.mean(v):+.0f}%/{len(v)}" for k, v in sorted(mo_.items())), flush=True)
            cm = (bb == 0) | (bb == 1)
            BLKM[key] = (x[bb == 3].mean() if (bb == 3).sum() >= 60 else np.nan, x[bb == 2].mean() if (bb == 2).sum() >= 60 else np.nan, x[cm].mean() if cm.sum() >= 30 else np.nan)
            WFM[key] = (x[bb >= 2].mean() if (bb >= 2).sum() >= 100 else np.nan, x[cm].mean() if cm.sum() >= 20 else np.nan, int(cm.sum()))
            print(f"CP|{key}|days={len(x)}|Wroi={100*num/max(den,1e-9):+.1f}%|unw={100*x.mean():+.1f}%|no_best5={100*nb5.mean() if len(nb5) else 0:+.1f}%|units={x.sum():+.1f}|maxDD={dd:.1f}u|losing_run={bst}d|{parts}", flush=True)
    for r in RANKS:
        if MODE in ("pool", "both"):
            for sf in ("Under", "Over", "Both"):
                for K in (1, 2):
                    for M in (2, 3, 4):
                        picks = {}
                        for d in days:
                            c = []
                            for (s, p) in buckets:
                                if sf != "Both" and s != sf: continue
                                c.extend(best[r].get((d, s, p), [])[:K])
                            c.sort(key=lambda x: -x[0]); ch = choose(c, M)
                            if ch: picks[d] = ch
                        evaluate(f"POOL|{r}|{sf}|K{K}|M{M}", picks, M)
        if MODE in ("pair", "both"):
            for b1, b2 in itertools.combinations(buckets, 2):
                picks = {}
                for d in days:
                    a = best[r].get((d,) + b1, []); b = best[r].get((d,) + b2, [])
                    if not a or not b: continue
                    c = choose([a[0], b[0]], 2)
                    if c: picks[d] = c
                if len(picks) >= 60: evaluate(f"PAIR|{r}|{b1[0]}.{b1[1]}+{b2[0]}.{b2[1]}", picks, 2)
    if os.environ.get("TRIPLE"):
        for spec in os.environ["TRIPLE"].split(","):
            b1s, b2s = spec.split("+"); b1 = tuple(b1s.split(".", 1)); b2 = tuple(b2s.split(".", 1))
            for r in RANKS:
                for b3 in buckets:
                    if b3 in (b1, b2): continue
                    picks = {}
                    for d in days:
                        a = best[r].get((d,) + b1, []); b = best[r].get((d,) + b2, []); c3 = best[r].get((d,) + b3, [])
                        if not a or not b or not c3: continue
                        ch = choose([a[0], b[0], c3[0]], 3)
                        if ch: picks[d] = ch
                        if os.environ.get("QUAD") and ch:
                            for b4 in buckets:
                                pass
                    if len(picks) >= 60: evaluate(f"TRIPLE|{r}|{b1[0]}.{b1[1]}+{b2[0]}.{b2[1]}+{b3[0]}.{b3[1]}", picks, 3)
    if os.environ.get("QUAD") and os.environ.get("TRIPLE"):
        for spec in os.environ["TRIPLE"].split(","):
            b1s, b2s = spec.split("+"); b1 = tuple(b1s.split(".", 1)); b2 = tuple(b2s.split(".", 1))
            others = [b for b in buckets if b not in (b1, b2)]
            for r in RANKS:
                for b3, b4 in itertools.combinations(others, 2):
                    picks = {}
                    for d in days:
                        L = [best[r].get((d,) + b, []) for b in (b1, b2, b3, b4)]
                        if any(not l for l in L): continue
                        ch = choose([l[0] for l in L], 4)
                        if ch: picks[d] = ch
                    if len(picks) >= 80: evaluate(f"QUAD|{r}|{b1[0]}.{b1[1]}+{b2[0]}.{b2[1]}+{b3[0]}.{b3[1]}+{b4[0]}.{b4[1]}", picks, 4)
    if os.environ.get("ALLQUAD"):
        top_b = [b for b in buckets if b[1] in ("points", "rebounds", "assists", "pra", "pts_reb", "pts_ast", "reb_ast", "threes_made", "stocks")]
        for r in RANKS:
            for combo in itertools.combinations(top_b, 4):
                picks = {}
                for d in days:
                    L = [best[r].get((d,) + b, []) for b in combo]
                    if any(not l for l in L): continue
                    ch = choose([l[0] for l in L], 4)
                    if ch: picks[d] = ch
                if len(picks) >= 100: evaluate(f"QUAD|{r}|" + "+".join(f"{b[0]}.{b[1]}" for b in combo), picks, 4)
    def rnk(v): return np.argsort(np.argsort(v)).astype(float)
    for fam in ("POOL", "PAIR", "TRIPLE", "QUAD"):
        ks_ = [k for k in WFM if k.startswith(fam + "|") and not np.isnan(WFM[k][0]) and not np.isnan(WFM[k][1])]
        if len(ks_) >= 8:
            pre = np.array([WFM[k][0] for k in ks_]); cur = np.array([WFM[k][1] for k in ks_]); ncur = np.array([WFM[k][2] for k in ks_])
            o_ = np.argsort(-pre)[:5]
            print(f"WF|{fam}|comps={len(ks_)}|select on older+last, test on 2026-27 (never seen): top5 pre-ROI {np.round(100*pre[o_],1).tolist()} -> current ROI {np.round(100*cur[o_],1).tolist()} (days {ncur[o_].tolist()})|top5 mean current={100*cur[o_].mean():+.1f}%|family mean current={100*cur.mean():+.1f}%|corr(pre,cur)={float(np.corrcoef(pre,cur)[0,1]):+.3f}", flush=True)
    for rr in RANKS:
        ks_ = [k for k in BLKM if k.startswith(f"PAIR|{rr}|") and not any(np.isnan(BLKM[k]))]
        if len(ks_) >= 20:
            o = np.array([BLKM[k][0] for k in ks_]); l_ = np.array([BLKM[k][1] for k in ks_]); c = np.array([BLKM[k][2] for k in ks_])
            sp = lambda a, b: float(np.corrcoef(rnk(a), rnk(b))[0, 1]); q = max(len(ks_) // 10, 1)
            io = np.argsort(-o)[:q]; il = np.argsort(-l_)[:q]
            print(f"REPL|{rr}|pairs={len(ks_)}|spearman older~last={sp(o,l_):+.3f}|older~cur={sp(o,c):+.3f}|last~cur={sp(l_,c):+.3f}|top_decile_older: older={100*o[io].mean():+.1f}% last={100*l_[io].mean():+.1f}% cur={100*c[io].mean():+.1f}% (all last={100*l_.mean():+.1f}% cur={100*c.mean():+.1f}%)|top_decile_last: last={100*l_[il].mean():+.1f}% older={100*o[il].mean():+.1f}% cur={100*c[il].mean():+.1f}% (all older={100*o.mean():+.1f}%)", flush=True)
    keys = list(RCM)
    if not keys: print("RC|none"); return
    alld = sorted(set(d for k in keys for d in RCM[k])); T = len(alld); ix = {d: i for i, d in enumerate(alld)}
    Fm = np.zeros((T, len(keys))); wt = np.ones(T)
    dayw = {}
    for j, k in enumerate(keys):
        for d, (p_, w_) in RCM[k].items(): Fm[ix[d], j] = p_ * w_; dayw[d] = w_
    for d, w_ in dayw.items(): wt[ix[d]] = w_
    sw = wt.sum(); mu = Fm.sum(0) / sw
    sdv = np.array([np.sqrt(max(((Fm[:, j] / wt - mu[j]) ** 2 * wt).sum() / sw, 1e-12)) for j in range(len(keys))])
    tstat = mu / (sdv / np.sqrt(T)); bi = int(np.argmax(mu)); bs = int(np.argmax(tstat))
    B = int(os.environ.get("RCB") or 1000); q = 0.2; g = np.random.default_rng(5); rv = np.zeros(B); sv = np.zeros(min(B, 300))
    for b in range(B):
        ids = np.empty(T, dtype=int); ids[0] = g.integers(T)
        for t in range(1, T): ids[t] = g.integers(T) if g.random() < q else (ids[t - 1] + 1) % T
        mb = Fm[ids].sum(0) / wt[ids].sum() - mu; rv[b] = np.sqrt(T) * mb.max()
        if b < len(sv):
            sb = np.sqrt(np.maximum(((Fm[ids] / wt[ids][:, None] - (mb + mu)) ** 2 * wt[ids][:, None]).sum(0) / wt[ids].sum(), 1e-12)); sv[b] = (np.sqrt(T) * mb / sb).max()
    p_rc = float((rv >= np.sqrt(T) * mu[bi]).mean()); p_spa = float((sv >= tstat[bs]).mean())
    print(f"RC|comps={len(keys)}|days={T}|best_by_mean={keys[bi]}|mean={100*mu[bi]:+.1f}%|p_RC={p_rc:.4f}|best_by_t={keys[bs]}|t={tstat[bs]:.2f}|p_SPA_like={p_spa:.4f}", flush=True)
    for j in np.argsort(-mu)[:15]: print(f"RCTOP|{keys[j]}|mean={100*mu[j]:+.1f}%|t={tstat[j]:.2f}", flush=True)
if __name__ == "__main__": main()
