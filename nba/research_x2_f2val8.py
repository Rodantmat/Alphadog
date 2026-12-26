#!/usr/bin/env python3
"""X2 F2VAL8: the Underdog f2.1 VALUE rule (rank legs by p_win x multiplier) carried to every app and structure.
Research only, paper only, NBA. Reads nba_research only; writes only nba_research.x2_f2val8_out / x2_f2val8_port (aggregates).
Settlement: vectorised copy of the official rules, asserted at start against research_x2_settle.settle_slip (imported, not edited).
Exposure rules = research_x2_slate7.build_app (re-implemented in C++ for speed): one leg per player, different games, each leg `uses`
times, game cap 34% on 3+ game days, ranks N+1..2N only when the cap blocks, player cap 2.
Run: nba-research-run.yml script=research_x2_f2val8.py  env: SMOKE=1 | ONLY=UD,SL | PORT=name:cls-side-ranker-struct-k-N-uses,...+name2:..."""
import ctypes, json, math, os, subprocess, sys, tempfile, time
import multiprocessing as mp
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_settle as SE  # noqa: E402

T0 = time.time()
SMOKE = os.environ.get("SMOKE") == "1"
END = "2026-12-22"; NOV = "2026-11-08"; HALF = "2026-11-24"; UD35 = "2026-02-20"
NS = "nba_research."
G1 = int(os.environ.get("G1", "200")); NPERM = int(os.environ.get("NPERM", "100")); GNULL = 10; GPATH = 50
STAKE = {"prizepicks": 5., "underdog": 2., "fliff": 10., "sleeper": 5., "betr": 2.}
APPID = {"prizepicks": 0, "underdog": 1, "sleeper": 2, "betr": 3, "fliff": 4}
PER = [("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"),
       ("dev", "2024-07-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30"), ("26a", "2026-07-01", NOV),
       ("26b", "2026-11-09", "2027-06-30"), ("h1", "2026-07-01", "2026-11-23"), ("h2", HALF, "2027-06-30"),
       ("pooled", "2024-07-01", "2027-06-30")]
NSIZES = (5, 8, 10, 15, 20)


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


# ================================================================== C++ slip builder (mirror of slate7.build_app)
CPP = r"""
#include <cstdint>
#include <algorithm>
#include <vector>
#include <cmath>
static inline uint64_t mix(uint64_t &s){ s+=0x9e3779b97f4a7c15ULL; uint64_t z=s; z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL; z=(z^(z>>27))*0x94d049bb133111ebULL; return z^(z>>31);}
static void shuf(std::vector<int>&v, uint64_t &s){ for(int i=(int)v.size()-1;i>0;--i){ int j=(int)(mix(s)%(uint64_t)(i+1)); std::swap(v[i],v[j]);} }
// pl = player-day id (0..npl-1), tm = team id, gm = game id (0..ngm-1). tot = G x npl player counts shared across sets/apps.
extern "C" long build(int ndays, const long *off, const int *pl, const int *tm, const int *gm, int npl, int ngm,
                      const int *games, const long *daynum, int N, int k, int uses, int G, int rankpair, int rnd,
                      double share, int player_cap, int8_t *tot, int *out_g, int *out_d, int *out_leg, long maxout){
  std::vector<int> app_pl(npl,0), used(npl,0), game_n(ngm,0);
  long n=0;
  for(int d=0; d<ndays; ++d){
    long a=off[d], b=off[d+1]; if(b<=a) continue;
    for(int g=0; g<G; ++g){
      uint64_t s=(uint64_t)daynum[d]*1000003ULL + (uint64_t)g*7919ULL + 7ULL; mix(s);
      std::vector<int> legs;
      if(rnd){ std::vector<int> all; for(long i=a;i<b;++i) all.push_back((int)i);
        uint64_t s2=s^0x5851f42d4c957f2dULL; shuf(all,s2);
        for(int i:all){ if(!used[pl[i]]){ used[pl[i]]=1; legs.push_back(i);} } for(int i:legs) used[pl[i]]=0; }
      else for(long i=a;i<b;++i) legs.push_back((int)i);
      int8_t *T = tot + (long)g*npl;
      int intended = std::min<int>(N,(int)legs.size())*uses/k; if(!intended) continue;
      long cap = (share>0 && games[d]>=3) ? std::max(1,(int)(share*intended)) : 1000000000L;
      std::vector<int> slips;
      std::vector<int> core,res;
      uint64_t s0=s;
      while(true){
        s=s0; slips.clear(); core.clear(); res.clear();
        for(long i=a;i<b;++i){ app_pl[pl[i]]=0; used[pl[i]]=0; game_n[gm[i]]=0; }
        for(int i:legs){ if(T[pl[i]]<player_cap){ if((int)core.size()<N) core.push_back(i); else if((int)res.size()<N) res.push_back(i); else break; } }
        int target=(int)core.size()*uses/k, made=0;
        std::vector<int> order=core; if(!rankpair) shuf(order,s);
        auto ok=[&](int l, const std::vector<int>&slip)->bool{
          int p=pl[l]; if(used[p]>=uses || app_pl[p]>=uses || T[p]+app_pl[p]>=player_cap) return false;
          bool samegame=false; for(int x:slip){ if(pl[x]==p || tm[x]==tm[l]) return false; if(gm[x]==gm[l]) samegame=true; }
          return samegame || game_n[gm[l]]<cap; };
        for(int r=0;r<uses;++r){
          std::vector<int> o2=order; std::stable_sort(o2.begin(),o2.end(),[&](int x,int y){return used[pl[x]]<used[pl[y]];});
          for(int lead:o2){
            if(made>=target) break;
            std::vector<int> slip; if(!ok(lead,slip)) continue; slip.push_back(lead);
            bool capped=false; for(int c:core){ if(game_n[gm[c]]>=cap && used[pl[c]]<uses){capped=true;break;} }
            auto tryadd=[&](const std::vector<int>&v){ for(int c:v){ if((int)slip.size()==k) break; bool sg=false; for(int x:slip) if(gm[x]==gm[c]) sg=true; if(!sg && ok(c,slip)) slip.push_back(c);} };
            tryadd(order); if(capped) tryadd(res);
            if((int)slip.size()<k) continue;
            std::vector<int> key=slip; std::sort(key.begin(),key.end());
            bool dup=false; for(int m=0;m<made && !dup;++m){ std::vector<int> q(slips.begin()+(long)m*k, slips.begin()+(long)(m+1)*k); std::sort(q.begin(),q.end()); dup=(q==key); }
            if(dup) continue;
            ++made; for(int x:slip){ slips.push_back(x); used[pl[x]]++; app_pl[pl[x]]++; game_n[gm[x]]++; }
          }
        }
        if(!made || cap==1000000000L) break;
        long want=std::max(1,(int)(share*made)); if(want>=cap) break; cap=want;
      }
      int made=(int)slips.size()/k;
      for(int m=0;m<made;++m){ if(n>=maxout) return -1; out_g[n]=g; out_d[n]=d; for(int j=0;j<k;++j){ int x=slips[(long)m*k+j]; out_leg[n*k+j]=x; T[pl[x]]++; } ++n; }
    }
  }
  return n;
}
"""
_LIB = None


def lib():
    global _LIB
    if _LIB is None:
        d = tempfile.mkdtemp()
        src, so = os.path.join(d, "b.cpp"), os.path.join(d, "b.so")
        open(src, "w").write(CPP)
        subprocess.check_call(["g++", "-O3", "-std=c++17", "-shared", "-fPIC", src, "-o", so])
        L = ctypes.CDLL(so)
        L.build.restype = ctypes.c_long
        _LIB = L
    return _LIB


def P(a):
    return a.ctypes.data_as(ctypes.c_void_p)


def build(pool, N, k, uses, G, rankpair, rnd=False, share=.34, player_cap=2, tot=None):
    """pool: dict(off, rows, pl, tm, gm, npl, ngm, games, daynum). -> (g, day, legs[n,k] as global row numbers)."""
    nd = len(pool["off"]) - 1
    if tot is None:
        tot = np.zeros((G, pool["npl"]), np.int8)
    mx = G * nd * (N * uses // k + 1)
    og, od = np.empty(mx, np.int32), np.empty(mx, np.int32)
    ol = np.empty(mx * k, np.int32)
    n = lib().build(nd, P(pool["off"]), P(pool["pl"]), P(pool["tm"]), P(pool["gm"]), pool["npl"], pool["ngm"], P(pool["games"]),
                    P(pool["daynum"]), N, k, uses, G, int(rankpair), int(rnd), ctypes.c_double(share), player_cap, P(tot), P(og), P(od), P(ol), ctypes.c_long(mx))
    assert n >= 0
    return og[:n].copy(), od[:n].copy(), pool["rows"][ol[:n * k].reshape(n, k)]


# ================================================================== settlement, vectorised
PR = SE.PR


def floor2(x):
    return np.floor(x * 100 + 1e-6) / 100


def tab(k, d):
    a = np.zeros(k + 1)
    for h, v in d.items():
        a[h] = v
    return a


def pay(app, st, code, m, less, table="std"):
    """code: 1 win, 0 loss, 2 void/tie; m: leg multiplier; less: leg is Under. -> multiple returned per slip. Different games and teams."""
    n, k = code.shape
    live = code != 2
    r = live.sum(1)
    h = (code == 1).sum(1)
    v = np.ones(n)
    if app == "prizepicks":
        for rr in range(2, k + 1):
            i = r == rr
            if st == "flex" and not (rr < 3 <= k):
                v[i] = tab(rr, PR.PP_FLEX[rr])[h[i]]
            else:
                v[i] = np.where(h[i] == rr, PR.PP_POWER[rr], 0.)
        return v
    if app == "betr":
        red = np.where(live, less, True).all(1) if table == "red" else np.zeros(n, bool)
        for rr in range(2, k + 1):
            i = r == rr
            a = tab(rr, PR.BT_DYN[rr] if st == "flex" else {rr: PR.BT_PERFECT[rr]})
            b = tab(rr, PR.BT_DYN_LESS[rr] if st == "flex" else {rr: PR.BT_PERFECT_LESS[rr]})
            v[i] = np.where(red[i], b[h[i]], a[h[i]])
        return v
    prod_live = np.where(live, m, 1.).prod(1)
    miss = r - h
    if app == "underdog":
        hitprod = np.where(code == 1, m, 1.).prod(1)
        for rr in range(2, k + 1):
            i = r == rr
            if st == "flex" and rr >= 3:
                a = np.zeros(rr + 1)
                a[:len(PR.UD_FLEX[rr])] = PR.UD_FLEX[rr]
                v[i] = np.minimum(PR.UD_CAP, floor2(a[miss[i]] * hitprod[i]))
            else:
                v[i] = np.where(miss[i] == 0, np.minimum(PR.UD_CAP, floor2(PR.UD_STD[rr] * prod_live[i])), 0.)
        return v
    if app == "fliff":
        i = r >= 2
        v[i] = np.where(miss[i] == 0, floor2(prod_live[i]), 0.)
        if k == 2:
            j = r == 1
            v[j] = np.where(h[j] == 1, floor2(prod_live[j]), 1.)
        return v
    # sleeper
    mx = st == "max"
    for rr in range(2, k + 1):
        i = np.flatnonzero(r == rr)
        if not len(i):
            continue
        if mx or rr < 3:
            v[i] = np.where(miss[i] == 0, floor2(prod_live[i]), 0.)
            continue
        order = np.argsort(~live[i], axis=1, kind="stable")[:, :rr]          # live legs first, in slip order
        f = np.take_along_axis(m[i], order, 1)
        q = 1 / f
        pall = q.prod(1)
        a, b = PR.SL_FLEX_SHARE[rr]
        d1 = (f - 1).sum(1)
        e1 = (1 - q).sum(1)
        e2 = (e1 ** 2 - ((1 - q) ** 2).sum(1)) / 2
        d2 = (d1 ** 2 - ((f - 1) ** 2).sum(1)) / 2
        s2 = b * e2
        s1 = a * e1 - 2 * b * e2
        s0 = PR.SL_FLEX_EV[rr] - s1 - s2
        ok = (s0 > 0) & (s1 > 0) & (d1 > 0)
        ms = miss[i]
        with np.errstate(divide="ignore", invalid="ignore"):
            sh = np.where(ms == 0, s0 / pall, np.where(ms == 1, s1 / (pall * d1),
                          np.where((ms == 2) & (b > 0) & (d2 > 0), s2 / (pall * d2), 0.)))
        kk = np.ones(len(i))
        for mm in (0, 1, 2):
            kk[ms == mm] = PR.SL_SHARE_SAFE.get((rr, mm), 1.0)
        if rr == 5:
            kk = np.where(ms == 0, np.minimum(.96, np.maximum(.75, .96 - .15 * np.log(f.prod(1) / 12.0))), kk)
        base = sh * kk
        if not ok.all():                                                    # round robin fallback of the official code
            hit = np.take_along_axis(code[i] == 1, order, 1)
            fp = f.prod(1)
            rb = np.where(ms == 0, (fp[:, None] / f).sum(1) / rr, np.where(ms == 1, np.where(hit, f, 1.).prod(1) / rr, 0.))
            base = np.where(ok, base, rb)
        v[i] = floor2(base)
    return v


OFFICIAL = {"prizepicks": {"power": "power", "flex": "flex"}, "underdog": {"std": "standard", "flex": "flex"},
            "sleeper": {"max": "max", "flex": "flex"}, "fliff": {"max": "max"}, "betr": {"power": "perfect", "flex": "dynamic"}}
STRUCTS = {"prizepicks": [("power", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (2, 3, 4, 5, 6)],
           "underdog": [("std", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (3, 4, 5, 6)],
           "sleeper": [("max", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (3, 4, 5, 6)],
           "fliff": [("max", k) for k in (2, 3, 4, 5, 6)],
           "betr": [("power", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (2, 3, 4, 5, 6)]}


def check_settlement(nrand=1500):
    rng = np.random.default_rng(1)
    total = 0
    for app, ss in STRUCTS.items():
        for st, k in ss:
            code = rng.choice([1, 0, 2], (nrand, k), p=[.6, .3, .1]).astype(np.int8)
            code[:200] = 1
            m = np.round(rng.uniform(1.05, 3.0, (nrand, k)), 2) if app in ("underdog", "sleeper", "fliff") else np.ones((nrand, k))
            less = rng.random((nrand, k)) < .6
            less[:100] = True
            for table in (("std", "red") if app == "betr" else ("std",)):
                got = pay(app, st, code, m, less, table)
                for i in range(nrand):
                    legs = [dict(status={1: "W", 0: "L", 2: "V"}[int(c)], team="t%d" % j, game_id="g%d" % j, mult=float(m[i, j]),
                                 side="less" if (less[i, j] and not (app == "betr" and table == "std")) else "more") for j, c in enumerate(code[i])]
                    exp = float(SE.settle_slip(app, OFFICIAL[app][st], legs, mode="conservative"))
                    assert abs(exp - got[i]) < .0101, (app, st, k, table, code[i].tolist(), m[i].tolist(), less[i].tolist(), exp, got[i])
                    total += 1
    log("settlement check passed on", total, "random slips")


def breakevens():
    """c per (app, structure): a leg with multiplier m breaks even inside that structure (equal legs) at p = c / m."""
    C = {}
    for app, ss in STRUCTS.items():
        for st, k in ss:
            if app == "sleeper" and st == "flex":
                c = PR.breakeven("sleeper", "flex", k, mult=1.86) * 1.86
            elif app in ("sleeper", "fliff"):
                c = 1.0
            else:
                c = PR.breakeven(app, OFFICIAL[app][st], k, mult=1.0)
            C[(app, st, k)] = c
            if app == "betr":
                t = (PR.BT_DYN_LESS[k] if st == "flex" else {k: PR.BT_PERFECT_LESS[k]})
                lo, hi = 0., 1.
                for _ in range(60):
                    p = (lo + hi) / 2
                    ev = sum(math.comb(k, h) * p ** h * (1 - p) ** (k - h) * v for h, v in t.items())
                    lo, hi = (p, hi) if ev < 1 else (lo, p)
                C[("betr_red", st, k)] = hi
    return C


# ================================================================== load
DISC = f"""WITH cons AS (SELECT game_date, name_key, prop, percentile_cont(0.5) WITHIN GROUP (ORDER BY line) AS c FROM {NS}x2_legs
 WHERE app NOT IN ('prizepicks','pick6') AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE AND coalesce(special,0)=0 AND line>0 GROUP BY 1,2,3),
 pp AS (SELECT game_date, name_key, prop, line, max(CASE WHEN side='O' THEN p_mkt ELSE 1-p_mkt END) AS po FROM {NS}x2_legs WHERE app='prizepicks'
 AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE GROUP BY 1,2,3,4),
 r AS (SELECT pp.*, cons.c, max(line) OVER w - min(line) OVER w AS spread, min(abs(line-cons.c)) OVER w AS best FROM pp LEFT JOIN cons
 USING (game_date,name_key,prop) WINDOW w AS (PARTITION BY pp.game_date,pp.name_key,pp.prop))
 SELECT game_date d,name_key nk,prop,line FROM r WHERE po>=0.62 OR line-c<=-3 OR (spread>=1.5 AND abs(line-c)>best+1e-9 AND abs(line-c)>1.0)"""


def load():
    import research_x2_final as F
    c = F.conn()
    d0 = "2026-11-25" if SMOKE else "2024-10-01"
    B = F.load_base(c, f"game_date BETWEEN '{d0}' AND '{END}'")
    PHID = F.phi_defaults(F.load_base(c, "game_date BETWEEN '2024-10-01' AND '2025-06-30'") if SMOKE else B)
    log("base rows", len(B["t"]))
    parts = []
    for m in pd.period_range(d0[:7], END[:7], freq="M"):
        a, b = max(str(m.start_time.date()), d0), min(str(m.end_time.date()), END)
        raw = F.q(c, "SELECT l.game_date d, l.app, l.name_key nk, l.player_id pid, l.prop, l.line, l.side, l.line_type lt, l.is_alt, l.mult, "
                     "l.mult_src, l.mult_model, l.p_mkt, l.n_books, l.team, l.game_id game, s.status::text status, l.side_status ss, l.special sp, "
                     "l.prediction_market::int pm "
                     f"FROM {NS}x2_legs l JOIN {NS}x2_settle_legs s USING (game_date, app, name_key, prop, line, side) "
                     f"WHERE l.game_date BETWEEN '{a}' AND '{b}' AND l.app IN ('underdog','prizepicks','betr','sleeper','fliff') "
                     "AND l.playable IS NOT FALSE AND l.is_alt IS NOT TRUE AND l.line_type IN ('regular','lower_payout','higher_payout') AND l.line>0")
        if not len(raw):
            continue
        raw["d"] = raw.d.astype(str).str[:10]
        raw = raw[~((raw.d >= "2026-09-01") & (raw.d < "2026-10-20"))]
        if not len(raw):
            continue
        sp = F.q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, p_strict ps, 1 hit FROM {NS}x2_strict_price "
                    f"WHERE game_date BETWEEN '{a}' AND '{b}' AND app IN ('underdog','prizepicks','betr','sleeper','fliff')")
        if len(sp):
            sp["d"] = sp.d.astype(str).str[:10]
            for X in (raw, sp):
                X["l2"] = X.line.astype(float).round(2)
            K = ["d", "app", "nk", "prop", "l2", "side"]
            n0 = len(raw)
            raw = raw.merge(sp.drop(columns="line").drop_duplicates(K), on=K, how="left")
            assert len(raw) == n0
            h = raw.hit == 1
            raw.loc[h, "p_mkt"] = raw.loc[h, "ps"]
            raw = raw.drop(columns=["ps", "hit", "l2"])
        raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
        X = F.build(raw, B, PHID)
        parts.append(X[["d", "app", "nk", "prop", "line", "side", "lt", "mult", "team", "game", "status", "ss", "sp", "pm", "p_adj", "p_mkt"]].copy())
        log(m, len(X))
    L = pd.concat(parts, ignore_index=True)
    ids = ",".join(str(APPID[a]) for a in APPID)
    sc = []
    for m in pd.period_range(d0[:7], END[:7], freq="M"):
        a, b = max(str(m.start_time.date()), d0), min(str(m.end_time.date()), END)
        x = F.q(c, f"SELECT s.game_date d, s.app appid, n.name_key nk, p.prop, s.line, s.side::text side, s.p_win pw FROM {NS}x2_final2_scores s "
                   f"JOIN {NS}x2_final2_names n USING (nk_id) JOIN {NS}x2_final2_props p USING (prop_id) WHERE s.app IN ({ids}) AND s.game_date BETWEEN '{a}' AND '{b}'")
        if len(x):
            x["d"] = x.d.astype(str).str[:10]
            sc.append(x)
    sc = pd.concat(sc, ignore_index=True)
    sc["app"] = sc.appid.map({v: k for k, v in APPID.items()})
    for X in (L, sc):
        X["l2"] = X.line.astype(float).round(2)
    K = ["d", "app", "nk", "prop", "l2", "side"]
    n0 = len(L)
    L = L.merge(sc.drop(columns=["line", "appid"]).drop_duplicates(K), on=K, how="left")
    assert len(L) == n0
    slate = F.q(c, f"SELECT game_date d, count(DISTINCT game_id) g FROM {NS}x2_legs WHERE app IN ('underdog','prizepicks') AND game_date<='{END}' GROUP BY 1")
    slate = {str(d)[:10]: int(g) for d, g in zip(slate.d, slate.g)}
    dis = F.q(c, DISC)
    disc = {(str(r.d)[:10], r.nk, r.prop, round(float(r.line), 2)) for r in dis.itertuples()}
    fs = F.q(c, f"""SELECT DISTINCT ON (f.variant,f.app,f.d,f.rk) f.variant, f.app, f.d, f.rk, f.name_key nk, f.prop, f.line, f.side, f.mult, f.status, f.game_id game,
        l.team, l.side_status ss, l.special sp FROM {NS}x2_fs_picks f LEFT JOIN {NS}x2_legs l ON l.game_date=f.d AND l.app=f.app AND l.name_key=f.name_key
        AND l.prop=f.prop AND l.line=f.line AND l.side=f.side WHERE f.variant IN ('A_pub','A_pub_strict') AND f.app IN ('fliff','sleeper') AND f.rk<=40
        AND f.d<='{END}' ORDER BY f.variant,f.app,f.d,f.rk""")
    fs["d"] = fs.d.astype(str).str[:10]
    log("legs", len(L), "scored", int(np.isfinite(L.pw).sum()), "disc keys", len(disc), "fs", len(fs))
    return c, L, slate, disc, fs


# ================================================================== classes (leg universes)
def prep(L, disc, fs):
    L = L.copy()
    L["m"] = L["mult"].astype(float)
    L.loc[~(np.isfinite(L.m) & (L.m > 0)), "m"] = 1.0
    L.loc[L.app.isin(["prizepicks", "betr"]), "m"] = 1.0             # no per-leg price (PrizePicks adjusted_odds: 1.00 ASSUMED)
    L["pa"] = np.where(L.side == "O", L.p_adj, 1 - L.p_adj)
    L["pk"] = np.where(L.side == "O", L.p_mkt, 1 - L.p_mkt)           # p_mkt is over-oriented in x2_legs
    L["line"] = L.line.astype(float)
    for k in ("team", "game"):
        L[k] = L[k].map(lambda x: "" if x is None or x != x else str(x).split(".")[0].lstrip("0"))
    L["team"] = np.where(L.team == "", "solo~" + L.nk, L.team)
    L["game"] = np.where(L.game == "", "solo~" + L.team, L.game)
    L = L[L.status.isin(["W", "L", "T", "V"])].reset_index(drop=True)
    new = (L.d >= "2026-07-01").values
    ss, sp, pm = L.ss.values, L.sp.values, L.pm.values
    whole = (np.abs(L.line - np.round(L.line)) < 1e-6).values
    reg = (L["lt"] == "regular").values
    open0 = ~new | ((ss == 1) & (sp == 0))
    isd = np.zeros(len(L), bool)
    pp = (L.app == "prizepicks").values
    idx = np.flatnonzero(pp)
    isd[idx] = [(d, n, p, round(l, 2)) in disc for d, n, p, l in zip(L.d.values[idx], L.nk.values[idx], L["prop"].values[idx], L.line.values[idx])]
    base = pp & reg & ~isd
    std = base & open0
    adj = base & new & (sp == 3) & (ss == 1)
    stdu = base & (~new | (np.isin(ss, [1, 2]) & (sp == 0)))
    mix = base & (~new | (np.isin(ss, [1, 2]) & np.isin(sp, [0, 3])))
    ud = (L.app == "underdog").values & open0 & (~new | (pm != 1))
    CL = {"PPH": ("prizepicks", std & ~whole), "PPW": ("prizepicks", std & whole), "PPAH": ("prizepicks", adj & ~whole),
          "PPAW": ("prizepicks", adj & whole), "PPU": ("prizepicks", stdu & ~whole), "PPM": ("prizepicks", mix & ~whole),
          "UD": ("underdog", ud), "SL": ("sleeper", (L.app == "sleeper").values & reg & open0),
          "FL": ("fliff", (L.app == "fliff").values & reg & open0), "BE": ("betr", (L.app == "betr").values & reg & open0)}
    CL = {k: (a, L[mask].copy()) for k, (a, mask) in CL.items()}
    return L, CL


def derived(L, CL):
    """Sleeper / Fliff boards derived from PrizePicks + Underdog main lines: log mult = cubic(logit p_mkt) + prop + side, fitted on 2026-27."""
    src = pd.concat([CL["UD"][1][CL["UD"][1]["lt"] == "regular"].assign(pri=0), CL["PPM"][1].assign(pri=1)], ignore_index=True)
    src = src[np.isfinite(src.pk) & np.isfinite(src.pw)].sort_values(["d", "nk", "prop", "line", "side", "pri"], kind="stable")
    src = src.drop_duplicates(["d", "nk", "prop", "line", "side"])
    out, info = {}, {}
    for key, app, grid in (("SL", "sleeper", .01), ("FL", "fliff", .05)):
        R = CL[key][1]
        R = R[np.isfinite(R.pk) & (R.m > 1)]
        props = sorted(R["prop"].unique())

        def X(T):
            z = np.clip(T.pk.values, .02, .98)
            z = np.log(z / (1 - z))
            D = np.zeros((len(T), len(props)))
            ix = pd.Categorical(T["prop"], categories=props).codes
            D[np.arange(len(T))[ix >= 0], ix[ix >= 0]] = 1
            return np.column_stack([z, z ** 2, z ** 3, (T.side == "O").values.astype(float), D]), ix >= 0

        A, _ = X(R)
        y = np.log(R.m.values)
        beta = np.linalg.lstsq(A, y, rcond=None)[0]
        res = y - A @ beta
        sd = float(res.std())
        S = src[src["prop"].isin(props)].reset_index(drop=True)
        A2, ok = X(S)
        mu = A2 @ beta
        info[app] = dict(n_fit=len(R), r2=float(1 - res.var() / y.var()), sd=sd, q05=float(np.quantile(res, .05)), q95=float(np.quantile(res, .95)),
                         derived_rows=len(S))
        S = S.assign(app=app, mu=mu)

        def price(S, seed, sd=sd, grid=grid):
            z = np.random.default_rng(1000 + seed).standard_normal(len(S)) if seed else 0
            return S.assign(m=np.clip(np.round(np.exp(S.mu + sd * z) / grid) * grid, 1.05, 10.0))
        out[key + "d0"] = (app, [price(S, 0)])
        out[key + "dn"] = (app, [price(S, s) for s in range(1, 11)])
    return out, info


# ================================================================== pools
def make_pool(T, key, days, slate, rnd=False):
    """T: legs of one class / side. key: ranking value (higher first), NaN = not eligible."""
    X = T.assign(_k=np.round(np.asarray(key, float), 7))
    X = X[np.isfinite(X._k) & X.d.isin(days)]
    X = X.sort_values(["d", "_k", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable")
    if not rnd:
        X = X.drop_duplicates(["d", "nk"])
    dix = pd.Categorical(X.d, categories=days).codes
    off = np.concatenate([[0], np.cumsum(np.bincount(dix, minlength=len(days)))]).astype(np.int64)
    pl = pd.factorize(X.d + "|" + X.nk)[0].astype(np.int32)
    gm = pd.factorize(X.d + "|" + X.game)[0].astype(np.int32)
    return dict(off=off, rows=X.rid.values.astype(np.int32), pl=pl, tm=pd.factorize(X.team)[0].astype(np.int32), gm=gm,
                npl=int(pl.max()) + 1 if len(pl) else 1, ngm=int(gm.max()) + 1 if len(gm) else 1,
                games=np.array([slate.get(d, 0) for d in days], np.int32),
                daynum=np.array([int(d.replace("-", "")) for d in days], np.int64))


# ================================================================== metrics (as slate7.summarize)
def runs(flag):
    if not len(flag):
        return np.array([0])
    x = np.diff(np.concatenate([[0], np.asarray(flag).astype(np.int8), [0]]))
    a, b = np.flatnonzero(x == 1), np.flatnonzero(x == -1)
    return b - a if len(a) else np.array([0])


def boot_dd95(S_, N_, L=170, blk=7, B=2000):
    rng = np.random.default_rng(11)
    G, D = S_.shape
    g = rng.integers(0, G, B)
    st = rng.integers(0, D, (B, L // blk + 1))
    idx = ((st[:, :, None] + np.arange(blk)) % D).reshape(B, -1)[:, :L]
    eq = np.cumsum(N_[g[:, None], idx], 1)
    return float(np.quantile((np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1), .95))


def summarize(days, onegame, S_, N_, C, W):
    Sm, Nm = S_.mean(0), N_.mean(0)
    on = Sm > 0
    if on.sum() < 3:
        return None
    s, n = Sm[on], Nm[on]
    rng = np.random.default_rng(3)
    ix = rng.integers(0, len(s), (2000, len(s)))
    bs = n[ix].sum(1) / s[ix].sum(1)
    G = min(len(S_), GPATH)
    pl = S_[:G] > 0
    NN = N_[:G]
    eq = np.cumsum(NN, 1)
    mdd = (np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1)
    l1, l2, lose, dr = [], [], [], []
    for g in range(G):
        lr = np.concatenate([np.sort(runs((NN[g] < -1e-9)[pl[g]]))[::-1], [0, 0]])
        l1.append(lr[0]); l2.append(lr[1])
        lose.append((NN[g][pl[g]] < -1e-9).mean() if pl[g].any() else np.nan)
        dr.append(runs(W[g][~onegame] == 0).max())
    m = float(mdd.mean())
    d95 = boot_dd95(S_, N_)
    betting = float((S_ > 0).sum(1).mean())
    # [days, slips/day, ROI%, lo, hi, profit$, maxDD$, run1, run2, losing days%, drought, bootDD95$, bankroll$, slips]
    return [int(round(betting)), round(float(C.sum() / (S_ > 0).sum()), 2), round(100 * float(n.sum() / s.sum()), 1),
            round(100 * float(np.quantile(bs, .025)), 1), round(100 * float(np.quantile(bs, .975)), 1), round(float(Nm.sum())), round(m),
            float(np.median(l1)), float(np.median(l2)), round(100 * float(np.nanmean(lose))), float(np.median(dr)), round(d95),
            round(float(max(m, d95) / .25)), round(float(C.sum(1).mean()))]


def per_summaries(days_a, onegame, Z):
    S_, N_, C, W = Z
    act = np.flatnonzero((S_ > 0).any(0))
    out = {}
    if not len(act):
        return out
    span = (np.arange(len(days_a)) >= act[0]) & (np.arange(len(days_a)) <= act[-1])
    seen = {}
    for per, a, b in PER:
        m = (days_a >= a) & (days_a <= b) & span
        if not m.any() or not (S_[:, m] > 0).any():
            continue
        key = m.tobytes()
        if key not in seen:
            seen[key] = summarize(days_a[m], onegame[m], S_[:, m], N_[:, m], C[:, m], W[:, m])
        if seen[key]:
            out[per] = seen[key]
    return out


# ================================================================== cells
GL = {}


def daily(G, nd, g, d, stake, v):
    ix = g.astype(np.int64) * nd + d
    f = lambda w: np.bincount(ix, weights=w, minlength=G * nd).reshape(G, nd)
    C = f(np.ones(len(g)))
    return C * stake, f(stake * (v - 1)), C, f((v > 1 + 1e-9).astype(float))


def cell_Z(app, st, k, built, G, nd, R, table="std", paid=None):
    """built: list of (g, d, legs) over noise draws; R: list of row tables (code, m, less) per draw."""
    Zs = []
    for (g, d, legs), (code, m, less) in zip(built, R):
        v = pay(app, st, code[legs], m[legs], less[legs], table)
        if paid is not None:
            v = np.where(paid[d] & (v > 1 + 1e-9), np.floor(v * 3.0 / 3.5 * 100 + .5) / 100, v)
        Zs.append(daily(G, nd, g, d, STAKE[app], v))
    return tuple(np.concatenate([z[i] for z in Zs]) for i in range(4))


def arrays(T):
    code = np.where(T.status == "W", 1, np.where(T.status == "L", 0, 2)).astype(np.int8)
    return code, T.m.values.astype(float), (T.side == "U").values


def pool_spec(app, st, k, side, ranker, T):
    """ranking value of every leg of T under `ranker` for structure (st, k)."""
    C = GL["C"]
    pw, pa, pk, m = T.pw.values.astype(float), T.pa.values.astype(float), T.pk.values.astype(float), T.m.values.astype(float)
    both = np.isfinite(pw) & np.isfinite(pa)
    nanif = lambda v, ok: np.where(ok, v, np.nan)
    c = C[(app, st, k)]
    if app == "betr" and ranker == "gate_red":
        c = np.where(T.side == "U", C[("betr_red", st, k)], c)
    if ranker == "val":
        return nanif(pw * m, both)
    if ranker == "edge":
        return nanif(pw - c / m, both)
    if ranker.startswith("gate"):
        return nanif(pw * m, both & (pw - c / m > 0))
    if ranker == "pw":
        return nanif(pw, both)
    if ranker == "pa":
        return nanif(pa, both)
    if ranker == "pam":
        return nanif(pa * m, both)
    if ranker == "mkt":
        return nanif(pk * m, both)
    if ranker == "rnd":
        return nanif(0.0, both)
    raise ValueError(ranker)


def cell_list(cls, app):
    MULT = app in ("underdog", "sleeper", "fliff")
    light = cls in ("PPU", "PPM")
    derived_ = cls[-2:] in ("d0", "dn")
    vals = ["val", "gate"] + (["edge"] if MULT else []) + (["gate_red"] if app == "betr" else [])
    ctr = ["rnd"] if light else (["pa", "mkt", "rnd"] + (["pw", "pam"] if MULT else []))
    if derived_:
        vals, ctr = ["val"], ["pa", "mkt", "rnd"]
    out = []
    for side in ("U", "O", "B"):
        for N in NSIZES:
            for st, k in STRUCTS[app]:
                for r in vals:
                    out.append((side, r, st, k, N, 1, "random", .34))
                    if r == "val" and not derived_:
                        out.append((side, r, st, k, N, 1, "rank", .34))
                for r in ctr:
                    out.append((side, r, st, k, N, 1, "random", .34))
    if app in ("fliff", "sleeper") and not derived_:
        for r in ("pub", "pubs"):
            for N in NSIZES:
                for st, k in STRUCTS[app]:
                    out.append(("P", r, st, k, N, 1, "random", .34))
                    out.append(("P", r, st, k, N, 1, "rank", .34))
    if cls == "UD":
        for side in ("U", "B"):
            for N in (10, 15, 20, 30):
                for st, k in (("std", 2), ("flex", 3), ("flex", 4)):
                    for uses in (1, 2):
                        for share in (.34, 0.):
                            for r in ("val", "pa", "rnd"):
                                if (uses, share) == (1, .34) and N != 30:
                                    continue
                                out.append((side, r, st, k, N, uses, "random", share))
    return out


def cname(cls, side, r, st, k, N, uses, pair, share, table="std"):
    return f"{cls}|{side}|{r}|{st}{k}|{N}|{uses}|{pair}|{'cap' if share else 'nocap'}" + ("|red" if table == "red" else "")


def run_class(cls):
    app, draws = GL["classes"][cls]
    days, slate = GL["days"], GL["slate"]
    days_a = np.array(days)
    onegame = np.array([slate.get(d, 0) <= 1 for d in days])
    nd = len(days)
    paid = days_a < UD35
    multi = len(draws) > 1
    R = [arrays(T) for T in draws]
    pools, builds, rows, keep, nullsl = {}, {}, [], {}, {}

    def pool(i, side, r, st, k):
        per_struct = r in ("edge", "gate", "gate_red")
        key = (i, side, r) + ((st, k) if per_struct else ())
        if key not in pools:
            T = draws[i]
            if r in ("pub", "pubs"):
                T = GL["pub"][(app, r)]
                pools[key] = make_pool(T, -T.rk.values, days, slate)
            else:
                if side != "B":
                    T = T[T.side == side]
                pools[key] = make_pool(T, pool_spec(app, st, k, side, r, T), days, slate, rnd=(r == "rnd"))
        return key, pools[key]

    cl = cell_list(cls, app)
    done = 0
    for side, r, st, k, N, uses, pair, share in cl:
        rnd = r == "rnd"
        G = 1 if pair == "rank" else (G1 // len(draws))
        built, Rr = [], R
        for i in range(len(draws)):
            key, po = pool(i, side, r, st, k)
            bk = (key, k, N, uses, pair, share)
            if bk not in builds:
                builds[bk] = build(po, N, k, uses, G, pair == "rank", rnd, share)
            built.append(builds[bk])
        if r in ("pub", "pubs"):
            Rr = [GL["pubR"][(app, r)]]
        for table in (("std", "red") if app == "betr" else ("std",)):
            Z = cell_Z(app, st, k, built, G, nd, Rr, table)
            out = per_summaries(days_a, onegame, Z)
            if app == "underdog" and st == "std" and k == 2:
                Zp = cell_Z(app, st, k, built, G, nd, Rr, table, paid=paid)
                po_ = per_summaries(days_a, onegame, Zp)
                for p in ("24-25", "25-26", "dev", "pooled"):
                    if p in po_:
                        out["paid_" + p] = po_[p]
            if not out:
                continue
            name = cname(cls, side, r, st, k, N, uses, pair, share, table)
            rows.append(("cell", dict(c=name, p=out)))
            if pair == "random":
                keep[name] = (Z[0].mean(0).astype(np.float32), Z[1].mean(0).astype(np.float32), Z[3].mean(0).astype(np.float32), Z[2].mean(0).astype(np.float32))
            if r in ("val", "edge", "gate", "gate_red") and pair == "random" and uses == 1 and share and not multi:
                g, d, legs = built[0]
                sel = g < GNULL
                nullsl[name] = (st, k, table, legs[sel].astype(np.int32), d[sel])
        done += 1
        if done % 200 == 0:
            log(cls, done, "/", len(cl))
        if len(builds) > 60:
            builds.clear()
    log(cls, "cells done", len(rows))

    # ---- paired day-level difference: value cell minus each control (same side / structure / N)
    rng = np.random.default_rng(5)
    for name in [n for n in keep if n.split("|")[2] in ("val", "edge", "gate", "gate_red")]:
        p = name.split("|")
        for ctl in ("pa", "pam", "pw", "mkt", "rnd", "pub", "pubs"):
            q = list(p)
            q[2] = ctl
            if ctl in ("pub", "pubs"):
                q[1] = "P"
            other = "|".join(q)
            if other not in keep or p[7] != "cap":
                continue
            s1, n1 = keep[name][0], keep[name][1]
            s0, n0 = keep[other][0], keep[other][1]
            res = {}
            for per, lo, hi in PER:
                mk = (days_a >= lo) & (days_a <= hi) & (s1 > 0) & (s0 > 0)
                if mk.sum() < 5:
                    continue
                x = np.stack([s1[mk], n1[mk], s0[mk], n0[mk]]).astype(float)
                ix = rng.integers(0, x.shape[1], (2000, x.shape[1]))
                t = x[:, ix].sum(2)
                dif = t[1] / t[0] - t[3] / t[2]
                res[per] = [int(mk.sum()), round(100 * float(x[1].sum() / x[0].sum() - x[3].sum() / x[2].sum()), 1),
                            round(100 * float(np.quantile(dif, .025)), 1), round(100 * float(np.quantile(dif, .975)), 1)]
            rows.append(("paired", dict(c=name, vs=ctl, p=res)))
    log(cls, "paired done")

    # ---- selection: choose on development (or first half), read validation / 2026-27; weekly walk-forward
    fam = [n for n in keep if n.split("|")[2] in ("val", "edge", "gate", "gate_red") and n.split("|")[5] == "1" and n.split("|")[7] == "cap"]
    if fam:
        S = np.stack([keep[n][0] for n in fam]).astype(float)
        Nn = np.stack([keep[n][1] for n in fam]).astype(float)
        C = np.stack([keep[n][3] for n in fam]).astype(float)
        dev_days = (days_a <= "2026-01-31")
        has_dev = (C[:, dev_days].sum(1) > 100).any()
        train, tests = (("dev", ["val", "26-27", "pooled"]) if has_dev else ("h1", ["h2"]))
        rng_ = {p: (a, b) for p, a, b in PER}
        sel_m = (days_a >= rng_[train][0]) & (days_a <= rng_[train][1])
        pref = np.array([(n.split("|")[3] in ("power2", "power3", "std2", "std3", "max2", "max3", "flex2", "flex3", "flex4")) for n in fam])
        for scope, mask in (("any", np.ones(len(fam), bool)), ("preferred", pref)):
            for side in ("any", "U", "O", "B"):
                msk = mask & (np.array([side == "any" or n.split("|")[1] == side for n in fam]))
                st_ = S[:, sel_m].sum(1)
                roi = np.where(msk & (C[:, sel_m].sum(1) >= (60 if has_dev else 20)), Nn[:, sel_m].sum(1) / np.maximum(st_, 1e-9), -9.)
                if roi.max() <= -9:
                    continue
                best = np.argsort(-roi)[:5]
                for rank_, j in enumerate(best):
                    res = {}
                    for per in [train] + tests:
                        mk = (days_a >= rng_[per][0]) & (days_a <= rng_[per][1])
                        if S[j, mk].sum() > 0:
                            res[per] = [round(100 * float(Nn[j, mk].sum() / S[j, mk].sum()), 1), round(float(C[j, mk].sum()))]
                    rows.append(("select", dict(cls=cls, scope=scope, side=side, rank=rank_, c=fam[j], train=train, p=res, n_tried=int(msk.sum()))))
        # walk-forward by week: best cumulative ROI before the week, scored in the week
        week = np.array([pd.Timestamp(d).to_period("W").start_time.strftime("%Y-%m-%d") for d in days])
        for scope, mask in (("any", np.ones(len(fam), bool)), ("preferred", pref)):
            cs, cn, cc = np.cumsum(S, 1), np.cumsum(Nn, 1), np.cumsum(C, 1)
            tot, picks = {}, []
            for w in sorted(set(week)):
                ix = np.flatnonzero(week == w)
                i0 = ix[0] - 1
                if i0 < 0:
                    continue
                ok = mask & (cc[:, i0] >= 40)
                if not ok.any():
                    continue
                j = int(np.argmax(np.where(ok, cn[:, i0] / np.maximum(cs[:, i0], 1e-9), -9)))
                for d in ix:
                    if S[j, d] > 0:
                        sea = "24-25" if days[d] < "2025-07-01" else "25-26" if days[d] < "2026-07-01" else "26-27"
                        t = tot.setdefault(sea, [0., 0.])
                        t[0] += S[j, d]; t[1] += Nn[j, d]
                picks.append(fam[j])
            rows.append(("walk", dict(cls=cls, scope=scope, weeks=len(picks), roi={s: round(100 * float(v[1] / v[0]), 1) for s, v in tot.items() if v[0]},
                                      top_picks=pd.Series(picks, dtype=object).value_counts().head(4).to_dict())))
    log(cls, "selection done")

    # ---- shuffle null for the search: outcomes permuted within day x side x price band
    if nullsl:
        T = draws[0]
        code, m, less = R[0]
        band = np.digitize(m, [1.2, 1.35, 1.5, 1.7, 1.85, 2.0, 2.3, 3.0]) if app in ("sleeper", "fliff") else np.digitize(m, [.7, .8, .9, .97, 1.001, 1.03, 1.1, 1.2])
        grp = pd.factorize(T.d + T.side + pd.Series(band, index=T.index).astype(str))[0]
        base = np.lexsort((np.arange(len(grp)), grp))
        pers = [(p, a, b) for p, a, b in PER if p in ("dev", "val", "26-27", "h1", "h2", "pooled")]
        names = list(nullsl)
        masks = {}
        for nm in names:
            st, k, table, legs, d = nullsl[nm]
            masks[nm] = [((days_a[d] >= a) & (days_a[d] <= b)) for _, a, b in pers]

        def rois(cd):
            A = np.full((len(names), len(pers)), np.nan)
            for i, nm in enumerate(names):
                st, k, table, legs, d = nullsl[nm]
                v = pay(app, st, cd[legs], m[legs], less[legs], table) - 1
                for j, mk in enumerate(masks[nm]):
                    if mk.sum() >= 300:
                        A[i, j] = v[mk].mean()
            return A

        obs = rois(code)
        rg = np.random.default_rng(17)
        A = []
        for _ in range(NPERM):
            o = np.lexsort((rg.random(len(grp)), grp))
            cd = code.copy()
            cd[base] = code[o]
            A.append(rois(cd))
        A = np.stack(A)
        for j, (per, _, _) in enumerate(pers):
            if not np.isfinite(obs[:, j]).any():
                continue
            mx = np.nanmax(A[:, :, j], 1)
            i = int(np.nanargmax(obs[:, j]))
            rows.append(("null_best", dict(cls=cls, period=per, cells=int(np.isfinite(obs[:, j]).sum()), best=names[i], observed=round(100 * float(obs[i, j]), 1),
                                           null_best_med=round(100 * float(np.median(mx)), 1), null_best_p95=round(100 * float(np.quantile(mx, .95)), 1),
                                           fw_p=float((mx >= obs[i, j] - 1e-12).mean()))))
        for i, nm in enumerate(names):
            p = nm.split("|")
            if p[2] != "val" or p[4] not in ("5", "10", "20"):
                continue
            res = {}
            for j, (per, _, _) in enumerate(pers):
                if np.isfinite(obs[i, j]):
                    res[per] = [round(100 * float(obs[i, j]), 1), round(100 * float(np.nanmean(A[:, i, j])), 1), float((A[:, i, j] >= obs[i, j] - 1e-12).mean()),
                                float((np.nanmax(A[:, :, j], 1) >= obs[i, j] - 1e-12).mean())]
            rows.append(("null_cell", dict(c=nm, p=res)))
    log(cls, "null done")

    # ---- per-leg statistics and spot slips
    for side in ("U", "O", "B"):
        for r in ("val", "pa", "mkt"):
            key = (0, side, r)
            if key not in pools:
                continue
            po = pools[key]
            code, m, _ = R[0]
            for N in (5, 10, 20):
                sel = np.concatenate([po["rows"][po["off"][j]:po["off"][j + 1]][:N] for j in range(nd)] or [[]]).astype(int)
                if not len(sel):
                    continue
                d = draws[0].d.values[sel]
                res = {}
                for per, a, b in PER:
                    mk = (d >= a) & (d <= b)
                    w, l = int((code[sel][mk] == 1).sum()), int((code[sel][mk] == 0).sum())
                    if w + l:
                        res[per] = [w + l, round(100 * w / (w + l), 1), round(float(m[sel][mk].mean()), 3)]
                rows.append(("legs", dict(cls=cls, side=side, r=r, N=N, p=res, days=len(set(d)),
                                          props=draws[0]["prop"].iloc[sel].value_counts().head(8).to_dict())))
    st, k = ("std", 2) if app == "underdog" else (("max", 2) if app in ("sleeper", "fliff") else ("power", 2))
    for key, po in list(pools.items()):
        if len(key) == 3 and key[0] == 0 and key[1] == "U" and key[2] == "val":
            g, d, legs = build(po, 10, k, 1, 1, True)
            T = draws[0]
            code, m, less = R[0]
            v = pay(app, st, code[legs], m[legs], less[legs])
            for want in ("2024-12-04", "2025-12-01", "2026-12-01", "2026-11-18"):
                j = np.flatnonzero(days_a[d] >= want)
                if len(j):
                    j = j[0]
                    rows.append(("spot", dict(cls=cls, d=str(days_a[d[j]]), net=round(float(STAKE[app] * (v[j] - 1)), 2),
                                              legs=[[str(T.nk.iat[x]), str(T["prop"].iat[x]), float(T.line.iat[x]), str(T.side.iat[x]), round(float(m[x]), 3),
                                                     str(T.status.iat[x]), round(float(T.pw.iat[x]), 3)] for x in legs[j]])))
    return rows


# ================================================================== portfolio
def run_port(spec):
    """spec: name:cls-side-ranker-st-k-N-uses,cls...+name2:...  Sets built in the listed order with a shared player cap of 2."""
    days, slate = GL["days"], GL["slate"]
    days_a = np.array(days)
    onegame = np.array([slate.get(d, 0) <= 1 for d in days])
    nd = len(days)
    rows = []
    G = G1
    names_all = pd.Series(np.concatenate([(T.d + "|" + T.nk).values for a, ds in GL["classes"].values() for T in ds[:1]] + [(T.d + "|" + T.nk).values for T in GL["pub"].values()])).drop_duplicates()
    pidx = pd.Series(np.arange(len(names_all)), index=names_all.values)
    for one in spec.split("+"):
        pname, sets = one.split(":")
        tot = np.zeros((G, len(pidx)), np.int8)
        Zt, parts, exp = None, {}, []
        for sidx, s in enumerate(sets.split(",")):
            cls, side, r, st, k, N, uses = s.split("-")
            k, N, uses = int(k), int(N), int(uses)
            app, draws = GL["classes"][cls]
            T = draws[0]
            if r in ("pub", "pubs"):
                T = GL["pub"][(app, r)]
                key = -T.rk.values
                R = GL["pubR"][(app, r)]
            else:
                R = arrays(T)
                keymask = (T.side == side).values if side != "B" else np.ones(len(T), bool)
                key = np.where(keymask, pool_spec(app, st, k, side, r, T), np.nan)
            po = make_pool(T, key, days, slate, rnd=(r == "rnd"))
            rid_to = (T.d + "|" + T.nk).values                       # player ids shared across sets (rid = row position in T)
            po = dict(po, pl=pidx.loc[rid_to[po["rows"]]].values.astype(np.int32), npl=len(pidx))
            g, d, legs = build(po, N, k, uses, G, False, r == "rnd", .34, 2, tot)
            code, m, less = R
            table = "red" if (app == "betr" and side == "U") else "std"
            v = pay(app, st, code[legs], m[legs], less[legs], table)
            Z = daily(G, nd, g, d, STAKE[app], v)
            Zt = Z if Zt is None else tuple(a + b for a, b in zip(Zt, Z))
            label = f"{sidx}:{s}"
            parts[label] = per_summaries(days_a, onegame, Z)
            for j in range(k):
                x = legs[:, j]
                exp.append(pd.DataFrame(dict(g=g, d=d, app=app, slip=np.arange(len(g)) + sidx * 10 ** 8, nk=T.nk.values[x], gm=T.game.values[x],
                                             st=code[x], net=STAKE[app] * (v - 1))))
        rows.append(("port", dict(name=pname, spec=sets, p=per_summaries(days_a, onegame, Zt))))
        for lab, p in parts.items():
            rows.append(("part", dict(name=pname, set=lab, p=p)))
        E = pd.concat(exp, ignore_index=True)
        E = E[E.g < 30]
        for per, a, b in (("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30")):
            Q = E[(days_a[E.d.values] >= a) & (days_a[E.d.values] <= b)]
            if not len(Q):
                continue
            pl = Q.drop_duplicates(["g", "d", "slip", "nk"]).groupby(["g", "d", "nk"]).size()
            gm = Q.drop_duplicates(["g", "d", "slip", "gm"]).groupby(["g", "d", "gm"]).size()
            ns = Q.drop_duplicates(["g", "d", "slip"]).groupby(["g", "d"]).size()
            nsg = ns.reindex(gm.index.droplevel(2)).values
            sh = gm / nsg
            lost = Q[Q.net < 0]
            wp = lost.drop_duplicates(["g", "d", "slip", "nk"]).groupby(["g", "d", "nk"]).net.sum().groupby(level=0).min()
            wg = lost.drop_duplicates(["g", "d", "slip", "gm"]).groupby(["g", "d", "gm"]).net.sum().groupby(level=0).min()
            rows.append(("expo", dict(name=pname, period=per, max_slips_player=int(pl.max()), p95_player=float(pl.quantile(.95)),
                                      max_slips_game=int(gm.max()), p95_game=float(gm.quantile(.95)),
                                      max_game_share_10slips=float(sh[nsg >= 10].max()) if (nsg >= 10).any() else None,
                                      med_game_share_max=float(sh.groupby(level=[0, 1]).max().median()),
                                      worst_day_one_player=round(float(wp.min()), 1), worst_day_one_game=round(float(wg.min()), 1),
                                      med_slips_day=float(ns.median()), max_slips_day=int(ns.max()))))
        log("port", pname, "done")
    return rows


# ================================================================== main
def save(conn, table, rows, first=False):
    with conn.cursor() as cur:
        if first:
            cur.execute(f"DROP TABLE IF EXISTS {NS}{table}")
            cur.execute(f"CREATE TABLE {NS}{table} (id serial, section text, data jsonb)")
        with cur.copy(f"COPY {NS}{table} (section, data) FROM STDIN") as cp:
            for sec, r in rows:
                cp.write_row((sec, json.dumps(r, default=lambda x: None if x != x else (float(x))).replace("NaN", "null")))
        cur.execute(f"SELECT count(*), pg_total_relation_size('{NS}{table}')/1048576 FROM {NS}{table}")
        log("saved", table, cur.fetchone())


def setup(L, slate, disc, fs):
    L, CL = prep(L, disc, fs)
    D, info = derived(L, CL)
    days = sorted(d for d in slate if "2024-07-01" <= d <= END)
    classes = {}

    def tag(T):
        T = T.reset_index(drop=True)
        T["rid"] = np.arange(len(T))
        return T
    for k, (a, T) in CL.items():
        classes[k] = (a, [tag(T)])
    for k, (a, ds) in D.items():
        classes[k] = (a, [tag(T) for T in ds])
    pub, pubR = {}, {}
    for var, nm in (("A_pub", "pub"), ("A_pub_strict", "pubs")):
        for app in ("fliff", "sleeper"):
            T = fs[(fs.variant == var) & (fs.app == app) & fs.status.isin(["W", "L", "T", "V"]) & (fs.line.astype(float) > 0)]
            T = T[(T.ss.isna() | (T.ss == 1)) & (T.sp.isna() | (T.sp == 0))].copy()
            for k in ("team", "game"):
                T[k] = T[k].map(lambda x: "" if x is None or x != x else str(x).split(".")[0].lstrip("0"))
            T["team"] = np.where(T.team == "", "solo~" + T.nk, T.team)
            T["game"] = np.where(T.game == "", "solo~" + T.team, T.game)
            T["m"] = T["mult"].astype(float)
            T["line"] = T.line.astype(float)
            T = tag(T)
            pub[(app, nm)] = T
            pubR[(app, nm)] = arrays(T)
    GL.update(classes=classes, days=days, slate=slate, C=breakevens(), pub=pub, pubR=pubR)
    meta = dict(derived_fit=info, breakeven={"|".join(map(str, k)): round(v, 4) for k, v in GL["C"].items()}, end=END, G1=G1, nperm=NPERM,
                classes={k: {"legs": len(ds[0]), "days": int(ds[0].d.nunique()), "with_pw": int(np.isfinite(ds[0].pw).sum()),
                             "with_pmkt": int(np.isfinite(ds[0].pk).sum()), "under": int((ds[0].side == "U").sum())} for k, (a, ds) in classes.items()})
    return meta


def main(loaded=None):
    lib()
    check_settlement(200 if SMOKE else 1500)
    conn, L, slate, disc, fs = loaded or load()
    meta = setup(L, slate, disc, fs)
    log(json.dumps(meta, default=float)[:3000])
    port = os.environ.get("PORT")
    if port:
        rows = run_port(port)
        if conn is not None:
            save(conn, "x2_f2val8_port", rows, first=os.environ.get("APPEND") != "1")
        return rows
    allrows = [("meta", meta)]
    if conn is not None:
        save(conn, "x2_f2val8_out", allrows, first=os.environ.get("APPEND") != "1")
    order = ["UD", "PPM", "PPH", "PPU", "BE", "SL", "FL", "PPW", "PPAH", "PPAW", "SLd0", "FLd0", "SLdn", "FLdn"]
    if SMOKE:
        order = ["UD", "PPH", "BE", "SL", "FL", "FLdn"]
        global NSIZES
        NSIZES = (10,)
    if os.environ.get("ONLY"):
        order = os.environ["ONLY"].split(",")
    lib()
    with mp.get_context("fork").Pool(min(4, os.cpu_count() or 1), maxtasksperchild=1) as pool:
        for rows in pool.imap_unordered(run_class, order, chunksize=1):
            allrows += rows
            if conn is not None:
                import research_x2_final as F
                c2 = F.conn()
                save(c2, "x2_f2val8_out", rows)
                c2.close()
    log("DONE rows", len(allrows))
    return allrows


# ------------------------------------------------------------------ fix (x2_legs.p_mkt is the probability of the row's OWN side)
# Market control: strict price, side-oriented. Strict has no on-time price from 2026-11-22 on (X2_STRICT_R1), so that control is empty there.
# Derived Sleeper / Fliff boards: the app's pricing FUNCTION is fitted and applied on the STORED price (pks).
_prep0, _derived0 = prep, derived


def prep(L, disc, fs):
    if "pks" not in L.columns:
        import research_x2_final as F
        c = F.conn()
        x = F.q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, p_mkt pks FROM {NS}x2_legs WHERE game_date>='2026-10-20' AND p_mkt IS NOT NULL "
                   "AND app IN ('underdog','prizepicks','betr','sleeper','fliff') AND playable IS NOT FALSE AND is_alt IS NOT TRUE "
                   "AND line_type IN ('regular','lower_payout','higher_payout')")
        c.close()
        x["d"] = x.d.astype(str).str[:10]
        L = L.copy()
        L["l2"] = L.line.astype(float).round(2)
        x["l2"] = x.line.astype(float).round(2)
        K = ["d", "app", "nk", "prop", "l2", "side"]
        n0 = len(L)
        L = L.merge(x.drop(columns="line").drop_duplicates(K), on=K, how="left").drop(columns="l2")
        assert len(L) == n0
        L.loc[L.d < "2026-07-01", "pks"] = L.p_mkt
        log("stored prices joined", int(L.pks.notna().sum()), "strict", int(L.p_mkt.notna().sum()))
    L2, CL = _prep0(L, disc, fs)
    for T in [L2] + [v[1] for v in CL.values()]:
        T["pk"] = T.p_mkt.astype(float)
    return L2, CL


def derived(L, CL):
    out, info = _derived0(L, {k: (a, T.assign(pk=T.pks.astype(float))) for k, (a, T) in CL.items()})
    return {k: (a, [T.assign(pk=T.p_mkt.astype(float)) for T in ds]) for k, (a, ds) in out.items()}, info


if __name__ == "__main__":
    main()
