#!/usr/bin/env python3
"""X2 UDFLEX8: adversarial re-test of "Underdog Flex on the value pool" from raw rows. Research only, NBA, reads only.
Own slip builder (C++/ctypes), own settlement (numpy), dated Underdog tables, four Flex multiplier rules.
Input: nba_research.x2_legs / x2_settle_legs / x2_final2_scores|names|props / x2_baseline_v2_rows / x2_signals_*.
Set UDF8_JSON=<dir> to read saved query results (files named [0-9]*.json legs, sg.json, sp*.json, ng.json); otherwise it queries the DB.
Env: PARTS=repro,grid,null,theory,y27,rerank,risk,hand (default all)  NSEED=200  NPERM=500  NMODE=drop|void|W|L."""
import ctypes, glob, json, os, subprocess, sys, tempfile, time
import numpy as np
import pandas as pd

T0 = time.time()
END = int(os.environ.get("END", "261222"))
NSEED = int(os.environ.get("NSEED", "200"))
NPERM = int(os.environ.get("NPERM", "500"))
PARTS = os.environ.get("PARTS", "repro,grid,null,theory,y27,rerank,risk,hand").split(",")


def log(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ load
SQL_LEGS = """WITH l AS (SELECT game_date,name_key,player_id,prop,line,side,line_type,mult,team,game_id,snapshot_ts,coalesce(defect,0) dfx
 FROM nba_research.x2_legs WHERE app='underdog' AND game_date>='{a}' AND game_date<'{b}' AND playable IS NOT FALSE AND is_alt IS NOT TRUE
 AND line_type IN ('regular','lower_payout','higher_payout') AND line>0 AND (game_date<'2026-07-01' OR (side_status=1 AND special=0 AND prediction_market IS NOT TRUE))),
cut AS (SELECT DISTINCT ON (game_date,player_id) game_date,player_id,cut_at FROM nba_research.x2_baseline_v2_rows
 WHERE layer='D' AND game_date>='{a}' AND game_date<'{b}' ORDER BY game_date,player_id,(coalesce(status::text,'')='X'),game_id),
j AS (SELECT l.game_date,l.side, concat_ws(',',n.nk_id,p.prop_id,l.line,l.side,left(l.line_type,1),l.mult,coalesce(l.team,''),right(coalesce(l.game_id,''),5),s.status,
 round(f.p_win::numeric,6),round(f.p_base::numeric,4),CASE WHEN c.cut_at IS NULL THEN 'n' WHEN c.cut_at>l.snapshot_ts THEN '1' ELSE '0' END,l.dfx) t,
 row_number() OVER (PARTITION BY l.game_date,l.side ORDER BY f.p_win*l.mult DESC NULLS LAST) rn FROM l
 JOIN nba_research.x2_settle_legs s ON s.game_date=l.game_date AND s.app='underdog' AND s.name_key=l.name_key AND s.prop=l.prop AND s.line=l.line AND s.side=l.side
 LEFT JOIN nba_research.x2_final2_names n ON n.name_key=l.name_key LEFT JOIN nba_research.x2_final2_props p ON p.prop=l.prop
 LEFT JOIN nba_research.x2_final2_scores f ON f.app=1 AND f.game_date=l.game_date AND f.nk_id=n.nk_id AND f.prop_id=p.prop_id AND f.line=l.line AND f.side=l.side
 LEFT JOIN cut c ON c.game_date=l.game_date AND c.player_id=l.player_id)
SELECT to_char(game_date,'YYMMDD') d, string_agg(t,';') t FROM j WHERE side='U' OR rn<=80 GROUP BY 1 ORDER BY 1"""
SQL_SG = """SELECT to_char(game_date,'YYMMDD') d, string_agg(concat_ws(',', right(game_id,5), coalesce(slate_games::text,''), coalesce(crew_homew_vs_lg::text,''),
 coalesce(crew_pf_vs_lg::text,'')), ';') t FROM nba_research.x2_signals_game WHERE game_date BETWEEN '{a}' AND '{b}' GROUP BY 1 ORDER BY 1"""
SQL_SP = """SELECT to_char(u.game_date,'YYMMDD') d, string_agg(concat_ws(',', u.nk_id::text, coalesce(p.venue_alt_ft::text,''), coalesce(p.usg_trend::text,''),
 coalesce(p.pf_per36_l20::text,''), coalesce(p.fg3a_l10::text,'')), ';') t FROM (SELECT DISTINCT l.game_date, n.nk_id, l.player_id FROM nba_research.x2_legs l
 JOIN nba_research.x2_final2_names n ON n.name_key=l.name_key WHERE l.app='underdog' AND l.side='U' AND l.game_date>='{a}' AND l.game_date<'{b}') u
 JOIN nba_research.x2_signals_player p ON p.game_date=u.game_date AND p.player_id=u.player_id::text GROUP BY 1 ORDER BY 1"""
SQL_NG = """WITH x AS (SELECT DISTINCT l.game_date, l.player_id::text pid, n.nk_id, pr.prop_id, l.prop, l.line FROM nba_research.x2_settle_legs s
 JOIN nba_research.x2_legs l ON l.game_date=s.game_date AND l.app=s.app AND l.name_key=s.name_key AND l.prop=s.prop AND l.line=s.line AND l.side=s.side
 JOIN nba_research.x2_final2_names n ON n.name_key=l.name_key JOIN nba_research.x2_final2_props pr ON pr.prop=l.prop WHERE s.status='N' AND s.app='underdog' AND s.side='U'
 AND s.game_date>='2026-10-20' AND l.playable IS NOT FALSE AND l.side_status=1 AND l.special=0 AND l.is_alt IS NOT TRUE AND l.line_type IN ('regular','lower_payout','higher_payout')),
dl AS (SELECT DISTINCT game_date FROM nba_stats.player_period_log WHERE game_date>='2026-10-20'),
a AS (SELECT player_id::text pid, game_date, sum(pts+reb+ast) FILTER (WHERE period<=2) h1pra, sum(pts+reb+ast) FILTER (WHERE period=1) q1pra, sum(min) mn
 FROM nba_stats.player_period_log WHERE game_date>='2026-10-20' GROUP BY 1,2)
SELECT to_char(x.game_date,'YYMMDD') d, string_agg(concat_ws(',', x.nk_id::text, x.prop_id::text, x.line::text, replace(x.prop,',',' '), coalesce(a.h1pra::text,''),
 coalesce(a.q1pra::text,''), coalesce(a.mn::int::text,''), (dl.game_date IS NOT NULL)::int::text), ';') t
FROM x LEFT JOIN a ON a.pid=x.pid AND a.game_date=x.game_date LEFT JOIN dl ON dl.game_date=x.game_date GROUP BY 1 ORDER BY 1"""


def fetch():
    d = os.environ.get("UDF8_JSON")
    if d:
        rd = lambda pat: [r for f in sorted(glob.glob(os.path.join(d, pat))) for r in json.load(open(f))["rows"]]
        return rd("[0-9]*.json"), rd("sg.json"), rd("sp*.json"), rd("ng.json")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import research_x2_settle as SE
    c = SE.conn()
    c.execute("SET statement_timeout='1500s'")
    c.execute("SET max_parallel_workers_per_gather=0")
    months = [str(x)[:10] for x in pd.date_range("2024-10-01", "2027-01-01", freq="MS")]
    legs, sp = [], []
    for a, b in zip(months, months[1:]):
        if a >= "2026-07-01" and a < "2026-10-01":
            continue
        legs += SE.q(c, SQL_LEGS.format(a=a, b=b)).to_dict("records")
        sp += SE.q(c, SQL_SP.format(a=a, b=b)).to_dict("records")
        log("month", a)
    sg = SE.q(c, SQL_SG.format(a="2024-10-01", b="2026-12-31")).to_dict("records")
    return legs, sg, sp, SE.q(c, SQL_NG).to_dict("records")


def load():
    legs, sg, sp, ng = fetch()
    R = []
    for r in legs:
        d = int(r["d"])
        for s in r["t"].split(";"):
            x = s.split(",")
            pw = pb = np.nan
            for v in x[9:-2]:
                if len(v.split(".")[-1]) >= 5:
                    pw = float(v)
                else:
                    pb = float(v)
            R.append((d, int(x[0] or -1), int(x[1] or -1), float(x[2]), x[3], x[4], float(x[5] or 1), x[6], x[7], x[8], pw, pb, x[-2], int(x[-1])))
    L = pd.DataFrame(R, columns="d nk prop line side lt m team game st pw pb cut dfx".split())
    L = L[(L.side == "U") & (L.d <= END) & ~((L.d >= 260901) & (L.d < 261020))].reset_index(drop=True)
    # settlement marks first-half / first-quarter combo legs "N" (not graded); grade them from the period log (Under: below line wins)
    GR = {}
    for r in ng:
        for z in r["t"].split(";"):
            nk, pid, line, prop, h1, q1, mn, _ = z.split(",")
            v = h1 if prop.startswith("1h_pts") else q1 if prop.startswith("1q_pts") else ""
            if v != "":
                GR[(int(r["d"]), int(nk), int(pid), float(line))] = "V" if float(mn or 0) <= 0 else "W" if float(v) < float(line) else "L" if float(v) > float(line) else "T"
    hit = 0
    L["graded_here"] = False
    for i in np.where(L.st.values == "N")[0]:
        k = (int(L.d.iat[i]), int(L.nk.iat[i]), int(L.prop.iat[i]), float(L.line.iat[i]))
        if k in GR:
            L.loc[i, "st"], L.loc[i, "graded_here"] = GR[k], True
            hit += 1
    nleft = int((L.st == "N").sum())
    mode = os.environ.get("NMODE", "drop")    # legs still ungraded: drop (default) | void | W | L
    full = L.groupby("d").st.agg(lambda q: (q == "N").all())
    L = L[~L.d.isin(set(full[full].index))]
    if mode == "drop":
        L = L[L.st != "N"]
    elif mode in ("W", "L"):
        L.loc[L.st == "N", "st"] = mode
    L = L.reset_index(drop=True)
    log("N legs graded from period log:", hit, "; still ungraded:", nleft, "-> NMODE", mode)
    G = {(int(r["d"]), a): (b, c, e) for r in sg for a, b, c, e in (s.split(",") for s in r["t"].split(";"))}
    Pm = {(int(r["d"]), int(a)): v for r in sp for a, *v in (s.split(",") for s in r["t"].split(";"))}
    return L, G, Pm


# ------------------------------------------------------------------ own slip builder
CPP = r"""
#include <cstdint>
#include <algorithm>
#include <vector>
static inline uint64_t mix(uint64_t &s){ s+=0x9e3779b97f4a7c15ULL; uint64_t z=s; z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL; z=(z^(z>>27))*0x94d049bb133111ebULL; return z^(z>>31);}
extern "C" long build(int nd, const long *off, const int *tm, const int *gm, const int *ngames, const long *day,
                      int N, int k, int uses, int pairing, int nseed, int *os_, int *od, int *ol, long maxout){
  long n=0;
  for(int d=0; d<nd; ++d){
    long a=off[d]; int cnt=(int)(off[d+1]-a); if(cnt<=0) continue;
    int core=std::min(N,cnt), rend=std::min(2*N,cnt), m=core*uses/k; if(!m) continue;
    int cap = ngames[d]>=3 ? std::max(1,(int)(0.34*m)) : 1000000;
    for(int g=0; g<(pairing==0?nseed:1); ++g){
      uint64_t s=(uint64_t)day[d]*1000003ULL+(uint64_t)g*7919ULL+11ULL; mix(s);
      std::vector<int> order;
      if(pairing==2){ int m0=core/k; std::vector<char> in(core,0);
        for(int i=0;i<m0;++i) for(int j=0;j<k;++j){ int p=j*m0+((j%2)?(m0-1-i):i); order.push_back(p); in[p]=1; }
        for(int i=0;i<core;++i) if(!in[i]) order.push_back(i); }
      else { for(int i=0;i<core;++i) order.push_back(i);
        if(pairing==0) for(int i=core-1;i>0;--i){ int j=(int)(mix(s)%(uint64_t)(i+1)); std::swap(order[i],order[j]); } }
      std::vector<int> used(rend,0); std::vector<int> gn(4096,0); std::vector<std::vector<int>> made;
      auto ok=[&](int l,const std::vector<int>&sl){ if(used[l]>=uses) return false; bool sg=false;
        for(int x:sl){ if(x==l || tm[a+x]==tm[a+l]) return false; if(gm[a+x]==gm[a+l]) return false; }
        return sg || gn[gm[a+l]]<cap; };
      for(int r=0;r<uses;++r){
        std::vector<int> o2=order; std::stable_sort(o2.begin(),o2.end(),[&](int x,int y){return used[x]<used[y];});
        for(int lead:o2){
          if((int)made.size()>=m) break;
          std::vector<int> sl; if(!ok(lead,sl)) continue; sl.push_back(lead);
          size_t start=0; if(pairing!=1) for(size_t i=0;i<order.size();++i) if(order[i]==lead) start=i;
          for(size_t i=0;i<order.size() && (int)sl.size()<k;++i){ int c=order[(start+i)%order.size()]; if(ok(c,sl)) sl.push_back(c); }
          if((int)sl.size()<k){ bool capped=false; for(int c=0;c<core;++c) if(gn[gm[a+c]]>=cap && used[c]<uses) capped=true;
            if(capped) for(int c=core;c<rend && (int)sl.size()<k;++c) if(ok(c,sl)) sl.push_back(c); }
          if((int)sl.size()<k) continue;
          std::vector<int> key=sl; std::sort(key.begin(),key.end()); bool dup=false;
          for(auto &q:made){ std::vector<int> z=q; std::sort(z.begin(),z.end()); if(z==key){dup=true;break;} }
          if(dup) continue;
          made.push_back(sl); for(int x:sl){ used[x]++; gn[gm[a+x]]++; }
        }
      }
      for(auto &q:made){ if(n>=maxout) return -1; os_[n]=g; od[n]=d; for(int j=0;j<k;++j) ol[n*k+j]=(int)(a+q[j]); ++n; }
    }
  }
  return n;
}
"""
_L = None


def lib():
    global _L
    if _L is None:
        t = tempfile.mkdtemp()
        open(t + "/b.cpp", "w").write(CPP)
        subprocess.check_call(["g++", "-O3", "-std=c++17", "-shared", "-fPIC", t + "/b.cpp", "-o", t + "/b.so"])
        _L = ctypes.CDLL(t + "/b.so")
        _L.build.restype = ctypes.c_long
    return _L


def vp(a):
    return a.ctypes.data_as(ctypes.c_void_p)


class Pool:
    """ranked candidates per day (best leg per player)."""

    def __init__(s, L, key, mask=None):
        X = L if mask is None else L[mask]
        X = X.assign(key=key if mask is None else key[mask])
        X = X[np.isfinite(X.key)]
        X = X.sort_values(["d", "key", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable")
        X = X.drop_duplicates(["d", "nk"])
        X = X.groupby("d", sort=False).head(48)
        s.idx = X.index.values.astype(np.int64)
        d = X.d.values
        s.off = np.array([np.searchsorted(d, x) for x in DAYS] + [len(d)], np.int64)
        s.tm = TEAM[s.idx]
        s.gm = GAME[s.idx]

    def slips(s, N, k, uses, pairing, nseed=1):
        mx = len(DAYS) * (N * uses // k + 1) * (nseed if pairing == 0 else 1) + 10
        og, od, ol = np.empty(mx, np.int32), np.empty(mx, np.int32), np.empty(mx * k, np.int32)
        day = np.array(DAYS, np.int64)
        n = lib().build(len(DAYS), vp(s.off), vp(s.tm), vp(s.gm), vp(NGAMES), vp(day), N, k, uses, pairing, nseed, vp(og), vp(od), vp(ol), ctypes.c_long(mx))
        assert n >= 0
        return Slips(og[:n].copy(), od[:n].copy(), s.idx[ol[:n * k].reshape(n, k)], nseed if pairing == 0 else 1)


class Slips:
    def __init__(s, seed, day, legs, ns):
        s.seed, s.day, s.legs, s.ns, s.k = seed, day, legs, ns, legs.shape[1]


# ------------------------------------------------------------------ pay tables
STD = {"old": {2: 3.0, 3: 6, 4: 10, 5: 20, 6: 35}, "mid": {2: 3.5, 3: 6.5, 4: 10, 5: 20, 6: 35}, "now": {2: 3.5, 3: 6.5, 4: 12, 5: 20, 6: 35}}
FLEX = {"old": {3: (3, 1), 4: (6, 1.5), 5: (10, 2.5), 6: (25, 2.6, .25)},
        "mid": {3: (3.25, 1.09), 4: (6, 1.5), 5: (10, 2.5), 6: (25, 2.6, .25)},
        "now": {3: (3.25, 1.09), 4: (7.2, 1.4), 5: (10, 2.5), 6: (25, 2.6, .25)}}


def eras(table):
    """-> list of (day mask function, std, flex)."""
    if table == "paid":      # as paid by date
        return [(lambda d: d < 260220, STD["old"], FLEX["old"]), (lambda d: (d >= 260220) & (d < 261020), STD["mid"], FLEX["mid"]),
                (lambda d: d >= 261020, STD["now"], FLEX["now"])]
    if table == "now":       # today's table applied to all dates
        return [(lambda d: d > 0, STD["now"], FLEX["now"])]
    f4 = {"f6015": (6, 1.5), "f6014": (6, 1.4), "f7212": (7.2, 1.2), "f7215": (7.2, 1.5)}[table]
    fx = dict(FLEX["now"])
    fx[4] = f4
    return [(lambda d: d > 0, STD["now"], fx)]


def settle(S, table="paid", rule="H", st=None, st_legs=None):
    """multiple returned per slip. rule H: base x product of HIT legs' mults (official help page); M: product of the h largest
    (max display value); N: full hit all mults, partial only mults<1 of hit legs; F: full hit all mults, partial flat base."""
    code = (CODE if st is None else st)[S.legs] if st_legs is None else st_legs
    m = MULT[S.legs]
    d = np.asarray(DAYS)[S.day]
    live = code != 2
    hit = code == 1
    r = live.sum(1)
    h = hit.sum(1)
    out = np.zeros(len(r))
    mh = np.where(hit, m, 1.0).prod(1)
    if rule == "H":
        fac = mh
    elif rule == "M":
        srt = -np.sort(-np.where(live, m, -1.0), axis=1)
        fac = np.where(np.arange(S.k)[None, :] < h[:, None], srt, 1.0).prod(1)
    else:
        part = np.where(hit, np.minimum(m, 1), 1.0).prod(1) if rule == "N" else 1.0
        fac = np.where(h == r, mh, part)
    for fm, std, flx in eras(table):
        em = fm(d)
        for rr in range(2, S.k + 1):
            sel = em & (r == rr)
            if not sel.any():
                continue
            miss = rr - h[sel]
            tab = np.zeros(rr + 1)
            if S.k >= 3 and rr >= 3 and not STDMODE[0]:
                tab[:len(flx[rr])] = flx[rr]
            else:
                tab[0] = std[rr]
            out[sel] = tab[miss]
    out = np.minimum(np.floor(out * fac * 100 + 1e-6) / 100, 5000)
    out[r < 2] = 1.0
    return out


STDMODE = [False]


# ------------------------------------------------------------------ statistics
def per(name):
    d = np.asarray(DAYS)
    return {"24-25": d < 250701, "25-26": (d >= 250701) & (d < 260701), "26-27": d >= 261020, "pooled": d > 0, "dev": d < 260201,
            "val": (d >= 260201) & (d < 260701), "toNov8": (d >= 261020) & (d <= 261108), "Nov9+": d >= 261109,
            "h1": (d >= 261020) & (d < 261124), "h2": d >= 261124}[name]


_W = {}


def boot(mask, B=4000):
    key = (mask.tobytes(), B)
    if key not in _W:
        n = int(mask.sum())
        _W[key] = np.random.default_rng(5).multinomial(n, np.ones(n) / n, size=B).astype(np.float32)
    return _W[key]


def daily(S, pay):
    ret = np.bincount(S.day, pay, len(DAYS)) / S.ns
    n = np.bincount(S.day, minlength=len(DAYS)) / S.ns
    return ret, n


def roi(ret, n, p, ci=False):
    m = per(p)
    if n[m].sum() == 0:
        return (np.nan,) * 3 if ci else np.nan
    v = 100 * (ret[m].sum() / n[m].sum() - 1)
    if not ci:
        return v
    W = boot(m)
    z = 100 * ((W @ ret[m].astype(np.float32)) / np.maximum(W @ n[m].astype(np.float32), 1e-9) - 1)
    return v, np.percentile(z, 2.5), np.percentile(z, 97.5)


def f(x):
    return "n/a" if x != x else f"{x:+.0f}"


def fci(t):
    return f"{f(t[0])} [{f(t[1])},{f(t[2])}]"


PAIR = {0: "rand", 1: "rank", 2: "snake"}
STRUCT = [("std2", 2), ("flex3", 3), ("flex4", 4), ("flex5", 5), ("flex6", 6)]
NS_ = [5, 8, 10, 12, 15, 20]
SEAS = ["24-25", "25-26", "26-27"]


def row(S, table, rule, ps=("24-25", "25-26", "26-27", "pooled"), civ=("pooled",)):
    ret, n = daily(S, settle(S, table, rule))
    return " | ".join(fci(roi(ret, n, p, True)) if p in civ else f(roi(ret, n, p)) for p in ps)


def risk(S, pay, p, stake=2.0, maxseed=40):
    m = per(p)
    days = np.where(m)[0]
    out = []
    for g in range(min(S.ns, maxseed)):
        s = S.seed == g
        pr = np.bincount(S.day[s], (pay[s] - 1) * stake, len(DAYS))[days]
        cnt = np.bincount(S.day[s], minlength=len(DAYS))[days]
        won = np.bincount(S.day[s], (pay[s] > 1).astype(float), len(DAYS))[days]
        act = cnt > 0
        pr, won = pr[act], won[act]
        if not len(pr):
            return None
        eq = np.concatenate([[0], np.cumsum(pr)])
        dd = (np.maximum.accumulate(eq) - eq).max()

        def runs(flag):
            r, c = [], 0
            for x in flag:
                c = c + 1 if x else 0
                if not x and len(r) and r[-1] < 0:
                    r[-1] = -r[-1]
                if x:
                    if c == 1:
                        r.append(-1)
                    else:
                        r[-1] = -c
            return sorted([abs(v) for v in r], reverse=True) + [0, 0]
        lr = runs(pr < -1e-9)
        dr = runs(won == 0)
        ix = np.random.default_rng(g).integers(0, len(pr), (400, len(pr)))
        c = np.concatenate([np.zeros((400, 1)), np.cumsum(pr[ix], 1)], 1)
        dd95 = np.percentile((np.maximum.accumulate(c, 1) - c).max(1), 95)
        out.append((cnt.sum() / len(days), dd, lr[0], lr[1], 100 * (pr < -1e-9).mean(), dr[0], max(dd, dd95) / .25))
    return np.median(np.array(out), 0)


# ------------------------------------------------------------------ main
def main():
    global DAYS, TEAM, GAME, NGAMES, CODE, MULT
    L, G, Pm = load()
    DAYS = sorted(int(x) for x in L.d.unique())
    TEAM = pd.factorize(L.d.astype(str) + L.team)[0].astype(np.int32)
    gcode = L.groupby("d").game.transform(lambda s: pd.factorize(s)[0]).astype(np.int32)
    GAME = gcode.values
    NGAMES = np.array([L.game[L.d == d].nunique() for d in DAYS], np.int32)
    CODE = L.st.map({"W": 1, "L": 0}).fillna(2).values.astype(np.int8)
    MULT = L.m.values.astype(float)
    val = (L.pw * L.m).values
    log("legs", len(L), "days", len(DAYS), {p: int(per(p).sum()) for p in SEAS}, "status", L.st.value_counts().to_dict())
    log("mult!=1 share by season", {p: round(float((L.m[np.isin(L.d, np.array(DAYS)[per(p)])] != 1).mean()), 3) for p in SEAS})
    log("cut-after-board share", {p: round(float((L.cut[np.isin(L.d, np.array(DAYS)[per(p)])] == "1").mean()), 3) for p in SEAS}, "defect", int((L.dfx != 0).sum()))
    PV = Pool(L, val)

    if "repro" in PARTS:
        log("\n## repro f2val8 (today's table all seasons, N=10 uses=1) seasons | pooled")
        for st, k in STRUCT:
            for pg in (0, 1, 2):
                S = PV.slips(10, k, 1, pg, NSEED)
                log(st, PAIR[pg], "now/H:", row(S, "now", "H"), "|| paid/H:", row(S, "paid", "H"), "| slips/day", round(len(S.day) / S.ns / len(DAYS), 2))
        drop = L.st != "N"
        S = Pool(L, val, drop).slips(10, 4, 1, 0, NSEED)
        log("flex4 N dropped (not void) now/H:", row(S, "now", "H"), "paid/H:", row(S, "paid", "H"))

        log("\n## multiplier rules and table stress, flex N=10 uses=1 random: 24-25 | 25-26 | 26-27 | pooled | toNov8 | Nov9+")
        ps = ("24-25", "25-26", "26-27", "pooled", "toNov8", "Nov9+")
        one = L.m == 1
        PB = Pool(L, L.pw.values, one)
        for st, k in STRUCT:
            S, SB = PV.slips(10, k, 1, 0, NSEED), PB.slips(10, k, 1, 0, NSEED)
            for rl in "HMNF":
                log(st, "value pool, rule", rl, "paid:", row(S, "paid", rl, ps, ps[2:]))
            log(st, "1.0x legs only paid:", row(SB, "paid", "H", ps, ps[2:]))
            log(st, "1.0x legs only today table:", row(SB, "now", "H", ps, ps[2:]))
        for t in ("f6015", "f6014", "f7212", "f7215"):
            S = PV.slips(10, 4, 1, 0, NSEED)
            log("flex4 stress", t, "H:", row(S, t, "H", ps, ps[2:]), "|| 1.0x:", row(PB.slips(10, 4, 1, 0, NSEED), t, "H", ps, ps[2:]))

        log("\n## walk-forward check: exclude legs whose baseline injury cut is later than the board (flag 1); N=10 uses=1 random, paid/H then today")
        PC = Pool(L, val, L.cut != "1")
        for st, k in STRUCT:
            S = PC.slips(10, k, 1, 0, NSEED)
            log(st, "paid:", row(S, "paid", "H"), "|| today:", row(S, "now", "H"))
        log("\n## controls N=10 uses=1 random paid/H: p_base x mult ranker; p_base rank; random legs (random key)")
        rng = np.random.default_rng(3)
        for nm, key in (("p_base*m", (L.pb * L.m).values), ("p_win only", L.pw.values), ("random", np.where(np.isfinite(L.pw), rng.random(len(L)), np.nan))):
            P = Pool(L, key)
            for st, k in STRUCT:
                log(nm, st, row(P.slips(10, k, 1, 0, NSEED), "paid", "H"))

    cells = []
    if "grid" in PARTS or "null" in PARTS:
        for st, k in STRUCT:
            for N in NS_:
                for u in (1, 2):
                    for pg in (0, 1, 2):
                        cells.append((st, k, N, u, pg))
    if "grid" in PARTS:
        for table in ("paid", "now"):
            log(f"\n## GRID table={table} rule H: structure N uses pairing | slips/day | 24-25 | 25-26 | 26-27 [ci] | pooled [ci] | dev | val")
            for st, k, N, u, pg in cells:
                S = PV.slips(N, k, u, pg, NSEED)
                ret, n = daily(S, settle(S, table, "H"))
                log(st, N, u, PAIR[pg], f"{len(S.day)/S.ns/len(DAYS):.2f}", "|", " | ".join(f(roi(ret, n, p)) for p in SEAS[:2]), "|",
                    fci(roi(ret, n, "26-27", True)), "|", fci(roi(ret, n, "pooled", True)), "|", f(roi(ret, n, "dev")), "|", f(roi(ret, n, "val")))
        log("\n## std3-6 (not allowed on Underdog by owner rule; information) N=10 random paid: seasons | pooled")
        STDMODE[0] = True
        for k in (3, 4, 5, 6):
            log("std%d" % k, row(PV.slips(10, k, 1, 0, NSEED), "paid", "H"))
        STDMODE[0] = False

    if "null" in PARTS:
        lm = L.m.values
        band = np.digitize(lm, [.85, .95, 1.0 - 1e-6, 1.0 + 1e-6, 1.2])
        grp = pd.factorize(L.d.astype(str) + "_" + pd.Series(band).astype(str))[0]
        order = np.argsort(grp, kind="stable")
        for table in ("paid", "now"):
            SL = [PV.slips(N, k, u, pg, 10) for st, k, N, u, pg in cells]
            keep = [i for i, S in enumerate(SL) if len(S.day) / S.ns >= 100]   # cells with under 100 slips in three seasons left out
            cl = [cells[i] for i in keep]
            SL = [SL[i] for i in keep]

            def stats(code):
                out = np.empty((len(SL), 3))
                for i, S in enumerate(SL):
                    ret, n = daily(S, settle(S, table, "H", st=code))
                    out[i] = [np.nan_to_num(roi(ret, n, p), nan=-100.0) for p in ("pooled",)] + [min(np.nan_to_num(roi(ret, n, p), nan=-100.0) for p in SEAS), np.nan_to_num(roi(ret, n, "26-27"), nan=-100.0)]
                return out
            obs = stats(CODE)
            rng = np.random.default_rng(17)
            nul = np.empty((NPERM, len(SL), 3))
            for b in range(NPERM):
                key = rng.random(len(L))
                perm = np.lexsort((key, grp))
                sh = np.empty_like(CODE)
                sh[order] = CODE[perm]
                nul[b] = stats(sh)
                if b % 50 == 49:
                    log("perm", b + 1, round(time.time() - T0))
            mu, sd = nul.mean(0), nul.std(0) + 1e-9
            z = (obs - mu) / sd
            zn = (nul - mu) / sd
            # reality check against ROI <= 0 (not against random legs): day bootstrap, studentized max over the whole grid
            for p in ("pooled", "24-25", "25-26", "26-27"):
                msk = per(p)
                W = boot(msk, 2000)
                Z, T = [], []
                for S in SL:
                    ret, n = daily(S, settle(S, table, "H"))
                    r = ret[msk].sum() / n[msk].sum() - 1
                    bs = (W @ ret[msk].astype(np.float32)) / np.maximum(W @ n[msk].astype(np.float32), 1e-9) - 1
                    se = bs.std() + 1e-9
                    Z.append((bs - bs.mean()) / se)
                    T.append(r / se)
                mz = np.max(np.array(Z), 0)
                T = np.array(T)
                line = [p, "cells", len(SL), "max-t p (best cell > 0)", round(float((mz >= T.max()).mean()), 3), "best", cl[int(T.argmax())], "95th pct of max z", round(float(np.percentile(mz, 95)), 2)]
                for st, k in STRUCT:
                    i = cl.index((st, k, 10, 1, 0))
                    line += [st, "N10 t=%.2f raw p=%.3f family p=%.3f" % (T[i], float((np.array(Z[i]) >= T[i]).mean()), float((mz >= T[i]).mean()))]
                log("REALITY", table, *line)
            log(f"\n## NULL table={table}, {NPERM} shuffles within day x multiplier band, {len(SL)} cells, random pairing 10 seeds")
            for j, nm in enumerate(("pooled ROI", "worst-season ROI", "26-27 ROI")):
                best = int(np.argmax(obs[:, j]))
                log(nm, "best cell", cl[best], "obs", f(obs[best, j]), "null best-of-grid median", f(np.median(nul[:, :, j].max(1))), "p95",
                    f(np.percentile(nul[:, :, j].max(1), 95)), "FWER p(raw max)", round(float((nul[:, :, j].max(1) >= obs[best, j]).mean()), 3),
                    "| max z", round(float(z[:, j].max()), 2), "p(max-t)", round(float((zn[:, :, j].max(1) >= z[:, j].max()).mean()), 3))
                i = cl.index(("flex4", 4, 10, 1, 0))
                log("   flex4 N10 u1 rand: obs", f(obs[i, j]), "null mean", f(mu[i, j]), "sd", round(float(sd[i, j]), 1), "own p", round(float((nul[:, i, j] >= obs[i, j]).mean()), 3),
                    "family p (z vs max-z)", round(float((zn[:, :, j].max(1) >= z[i, j]).mean()), 3))
                for st, k in STRUCT:
                    i = cl.index((st, k, 10, 1, 0))
                    log("   ", st, "N10: obs", f(obs[i, j]), "null", f(mu[i, j]), "own p", round(float((nul[:, i, j] >= obs[i, j]).mean()), 3),
                        "family p", round(float((zn[:, :, j].max(1) >= z[i, j]).mean()), 3))

    if "theory" in PARTS:
        log("\n## theory vs realised, N=10 uses=1 random")
        top = np.zeros(len(L), bool)
        for a, b in zip(PV.off[:-1], PV.off[1:]):
            top[PV.idx[a:min(a + 10, b)]] = True
        lday = np.searchsorted(DAYS, L.d.values)
        band = np.digitize(MULT, [.85, .95, 1.0 - 1e-6, 1.0 + 1e-6, 1.2])
        hs, hb = {}, {}
        for p in SEAS:
            s = top & per(p)[lday] & (CODE < 2)
            hs[p] = CODE[s].mean()
            hb[p] = {int(b): (CODE[s & (band == b)].mean() if (s & (band == b)).sum() > 30 else hs[p]) for b in range(6)}
            # intraday correlation
            res = {0: [0.0, 0], 1: [0.0, 0]}
            dv = []
            for i in np.where(per(p))[0]:
                ix = np.where(s & (lday == i))[0]
                z = CODE[ix] - hs[p]
                a = [0.0, 0.0]
                for x in range(len(ix)):
                    for y in range(x + 1, len(ix)):
                        sg_ = int(GAME[ix[x]] == GAME[ix[y]])
                        res[sg_][0] += z[x] * z[y]
                        res[sg_][1] += 1
                        if not sg_:
                            a[0] += z[x] * z[y]
                            a[1] += 1
                dv.append(a)
            dv = np.array(dv)
            W = np.random.default_rng(1).multinomial(len(dv), np.ones(len(dv)) / len(dv), size=4000)
            bs = (W @ dv[:, 0]) / (W @ dv[:, 1]) / (hs[p] * (1 - hs[p]))
            v = hs[p] * (1 - hs[p])
            log(p, "h=%.4f n=%d" % (hs[p], s.sum()), "mean mult", round(float(MULT[s].mean()), 3), "rho diff-game %.4f [%.3f,%.3f]" % (res[0][0] / res[0][1] / v, *np.percentile(bs, [2.5, 97.5])),
                "rho same-game %.4f (pairs %d)" % (res[1][0] / max(res[1][1], 1) / v, res[1][1]), "h by mult band", {k_: round(float(x), 3) for k_, x in hb[p].items()},
                "n by band", {int(b): int((s & (band == b)).sum()) for b in range(6)})
        for table in ("paid", "now"):
            for st, k in STRUCT:
                S = PV.slips(10, k, 1, 0, 50)
                code = CODE[S.legs]
                d = np.asarray(DAYS)[S.day]
                seas = np.where(d < 250701, 0, np.where(d < 260701, 1, 2))
                ev = {}
                for kind in ("flat", "band"):
                    pl = np.empty(S.legs.shape)
                    for si, p in enumerate(SEAS):
                        q = seas == si
                        pl[q] = hs[p] if kind == "flat" else np.vectorize(hb[p].get)(band[S.legs[q]])
                    tot = np.zeros(len(d))
                    for pat in range(2 ** k):
                        bits = np.array([(pat >> j) & 1 for j in range(k)])
                        c = np.where(code == 2, 2, bits[None, :]).astype(np.int8)
                        w = np.where(code == 2, .5, np.where(bits[None, :] == 1, pl, 1 - pl)).prod(1)
                        tot += w * settle(S, table, "H", st_legs=c)
                    ev[kind] = tot
                real = settle(S, table, "H")
                log(table, st, " ; ".join("%s real %+.1f, indep(h) %+.1f, indep(h by band) %+.1f" % (p, 100 * (real[seas == i].mean() - 1), 100 * (ev["flat"][seas == i].mean() - 1),
                                                                                          100 * (ev["band"][seas == i].mean() - 1)) for i, p in enumerate(SEAS)))
        log("\n## big days, paid/H N=10 uses=1 random: pooled ROI, without best 3/5/8 days, share of profit from best 5 days; per season without best 5")
        for table in ("paid", "now"):
            for st, k in STRUCT:
                S = PV.slips(10, k, 1, 0, NSEED)
                ret, n = daily(S, settle(S, table, "H"))
                prof = ret - n
                o = np.argsort(-prof)
                out = []
                for drop in (3, 5, 8):
                    m = np.ones(len(DAYS), bool)
                    m[o[:drop]] = False
                    out.append(f(100 * (ret[m].sum() / n[m].sum() - 1)))
                se = []
                for p in SEAS:
                    m = per(p).copy()
                    o2 = np.where(m)[0][np.argsort(-prof[m])]
                    m[o2[:5]] = False
                    se.append("%s %s" % (p, f(100 * (ret[m].sum() / n[m].sum() - 1))))
                tot = prof.sum()
                log(table, st, "all", f(roi(ret, n, "pooled")), "drop3/5/8", out, "top5 share %s" % (f"{100*prof[o[:5]].sum()/tot:.0f}%" if tot > 0 else "n/a (no profit)"), se,
                    "slip-return sd", round(float(settle(S, table, "H").std()), 2))

    if "y27" in PARTS:
        log("\n## 2026-27 detail, N=10 uses=1 random: toNov8 | Nov9+ | h1 | h2")
        ps = ("toNov8", "Nov9+", "h1", "h2")
        base_ok = (L.cut != "1") & (L.dfx == 0)
        variants = [("value pool", None, val), ("1.0x legs only", L.m == 1, val), ("multiplier legs only", L.m != 1, val), ("no cut/defect legs", base_ok, val)]
        for nm, mk, key in variants:
            P = Pool(L, key, mk)
            for st, k in STRUCT:
                log(nm, st, row(P.slips(10, k, 1, 0, NSEED), "now", "H", ps, ps))
        for st, k in STRUCT:
            S = PV.slips(10, k, 1, 0, NSEED)
            pay = settle(S, "now", "H")
            has = (MULT[S.legs] != 1).any(1)
            y = per("26-27")[S.day]
            log(st, "slips with a mult leg %.0f%% ROI %+.1f ; without ROI %+.1f" % (100 * has[y].mean(), 100 * (pay[y & has].mean() - 1), 100 * (pay[y & ~has].mean() - 1) if (y & ~has).any() else float("nan")))
        dd = pd.to_datetime([str(x) for x in DAYS], format="%y%m%d")
        wk = np.array([str((x - pd.Timedelta(days=x.weekday())).date()) for x in dd])
        for st, k in STRUCT:
            S = PV.slips(10, k, 1, 0, NSEED)
            ret, n = daily(S, settle(S, "now", "H"))
            y = per("26-27")
            log(st, "weekly", " ".join("%s:%s(%d)" % (w[5:], f(100 * (ret[y & (wk == w)].sum() / n[y & (wk == w)].sum() - 1)), round(n[y & (wk == w)].sum())) for w in sorted(set(wk[y]))))

    if "rerank" in PARTS:
        rerank(L, G, Pm, PV)

    if "risk" in PARTS:
        log("\n## RISK ($2 a slip). per structure: slips/day, maxDD $, longest losing-day run, 2nd, % losing days, drought (days with no slip above stake), bankroll $")
        PB = Pool(L, L.pw.values, L.m == 1)
        for nm, P in (("value pool", PV), ("1.0x only", PB)):
            for st, k in STRUCT:
                for pg in (0, 1):
                    S = P.slips(10, k, 1, pg, 40)
                    for table in ("paid", "now"):
                        pay = settle(S, table, "H")
                        ret, n = daily(S, pay)
                        log(nm, st, PAIR[pg], table, "ROI", " ".join("%s %s" % (p, fci(roi(ret, n, p, True))) for p in ("24-25", "25-26", "26-27", "toNov8", "Nov9+", "pooled")))
                        for p in ("pooled", "26-27", "25-26"):
                            x = risk(S, pay, p)
                            log("     risk", p, "slips/day %.2f DD %.0f run %d run2 %d losing %.0f%% drought %d bankroll %.0f" % tuple(x))

    if "hand" in PARTS:
        S = PV.slips(10, 4, 1, 1)
        pay = settle(S, "paid", "H")
        log("\n## hand-check slips (flex4 rank pairing, paid)")
        d = np.asarray(DAYS)[S.day]
        for want in (250115, 260112, 261201):
            i = np.where(d >= want)[0]
            full = [j for j in i if (MULT[S.legs[j]] != 1).any() or d[j] < 261020]
            j = full[0]
            log("day", d[j], "pay", pay[j], [(int(L.nk[x]), int(L.prop[x]), float(L.line[x]), float(L.m[x]), L.st[x], round(float(L.pw[x]), 4)) for x in S.legs[j]])
    log("done", round(time.time() - T0), "s")


def rerank(L, G, Pm, PV):
    """sig8 add_top8_w1: v = p_win*mult/sqrt(1/3.5)-1; pool top 40/day one per player; bucket (terciles, dev rows) effects of the
    first 8 survivors summed /sqrt(8). Survivor list is sig8's (selected with dev AND validation, so val is in-sample)."""
    be = np.sqrt(1 / 3.5)
    v = (L.pw * L.m / be - 1).values
    n = len(L)
    F = np.full((8, n), np.nan)
    for i, (d, nk, game, pw, pb) in enumerate(zip(L.d.values, L.nk.values, L.game.values, L.pw.values, L.pb.values)):
        num = lambda x: float(x) if x not in ("", None) else np.nan
        p = Pm.get((d, nk), ["", "", "", ""])
        g = G.get((d, game), ("", "", ""))
        alt, usg, pf, fg3 = (num(x) for x in p)
        sl, hw, cpf = (num(x) for x in g)
        F[:, i] = [pw - pb, fg3, sl, hw, cpf * pf, alt, usg, float((d // 100) % 100 == 4 and d % 100 <= 15)]
    log("\n## sig8 rerank: feature coverage", [round(float(np.isfinite(x).mean()), 3) for x in F])
    pool40 = np.zeros(n, bool)
    for a, b in zip(PV.off[:-1], PV.off[1:]):
        pool40[PV.idx[a:min(a + 40, b)]] = True
    dev = pool40 & (L.d.values < 260201) & (CODE < 2)
    pr = np.where(CODE == 1, MULT / be - 1, np.where(CODE == 0, -1.0, 0.0))
    res = pr - pr[dev].mean()
    tot = np.zeros(n)
    for j in range(8):
        x = F[j]
        y = x[dev & np.isfinite(x)]
        u = np.unique(y)
        if len(u) < 2:
            log("feature", j, "skipped")
            continue
        if len(u) <= 3:
            cuts = (u[:-1] + u[1:]) / 2
        else:
            cuts = np.unique(np.quantile(y, [1 / 3, 2 / 3]))
            if len(cuts) == 1 and cuts[0] >= u[-1]:
                cuts = np.array([(u[-2] + u[-1]) / 2])
            elif cuts[0] <= u[0]:
                cuts[0] = (u[0] + u[1]) / 2
        b = np.searchsorted(cuts, x, side="right")
        b[~np.isfinite(x)] = len(cuts) + 1
        nb = len(cuts) + 2
        cnt = np.bincount(b[dev], minlength=nb)
        eff = np.bincount(b[dev], res[dev], nb) / (cnt + 150.0)
        log("feature", j, "cuts", np.round(cuts, 4).tolist(), "effects", np.round(eff, 3).tolist(), "n", cnt.tolist())
        tot += eff[b]
    score = np.where(pool40, v + tot / np.sqrt(8), np.nan)
    PR = Pool(L, score)
    ps = ("24-25", "25-26", "26-27", "dev", "val", "pooled", "toNov8", "Nov9+")
    for table in ("paid", "now"):
        for st, k in STRUCT:
            A, B = PV.slips(10, k, 1, 0, NSEED), PR.slips(10, k, 1, 0, NSEED)
            ra, na = daily(A, settle(A, table, "H"))
            rb, nb_ = daily(B, settle(B, table, "H"))
            out = []
            for p in ps:
                m = per(p)
                W = boot(m)
                z = 100 * ((W @ rb[m].astype(np.float32)) / (W @ nb_[m].astype(np.float32)) - (W @ ra[m].astype(np.float32)) / (W @ na[m].astype(np.float32)))
                g = 100 * (rb[m].sum() / nb_[m].sum() - ra[m].sum() / na[m].sum())
                out.append("%s: %s -> %s gain %s [%s,%s]" % (p, f(roi(ra, na, p)), fci(roi(rb, nb_, p, True)), f(g), f(np.percentile(z, 2.5)), f(np.percentile(z, 97.5))))
            log(table, st, " ; ".join(out))
    ov = []
    for a, b, c, d_ in zip(PV.off[:-1], PV.off[1:], PR.off[:-1], PR.off[1:]):
        x, y = set(PV.idx[a:min(a + 10, b)]), set(PR.idx[c:min(c + 10, d_)])
        ov.append(len(x & y) / max(len(x), 1))
    log("overlap of top 10 (value vs rerank)", round(float(np.mean(ov)), 3))


if __name__ == "__main__":
    main()
