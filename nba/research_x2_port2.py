#!/usr/bin/env python3
"""X2 PORT2: portfolio from TOP-OF-RANKING pools only, with cross-app exposure control. Research only, paper only, NBA.
Pools (one leg per player a day, registry R40-R51 definitions): PrizePicks / Underdog / Betr LESS and Betr MORE ranked by the
availability-adjusted baseline (research_x2_final p_adj, as X2_DEPTH 'base'); Fliff / Sleeper = strict-price EV picks
(x2_fs_picks variant A_pub_strict). Slips: 1 leg per game per slip. Caps: u = uses of a leg inside its app, c = slips per player
per day across ALL apps, K = slips touching one game per day, T = total slips a day. Official settlement (research_x2_port.settle).
Every figure is the average over many seeded groupings of the same legs.
env STAGE=dev   : loads nothing after 2026-01-31.
    STAGE=final : all periods; reads the FROZEN list in this file (committed before this stage was ever run).
Writes only nba_research.x2_port2_legs / x2_port2_out / x2_port2_prereg."""
import io, json, math, os, subprocess, sys, tempfile, time, ctypes, warnings
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_pricing as PR      # noqa: E402
import research_x2_port as PT         # noqa: E402  (vectorised certified settlement, Fliff 2-pick survivor rule)

warnings.filterwarnings("ignore")
T0 = time.time()
STAGE = os.environ.get("STAGE", "dev")
DRAWS = int(os.environ.get("DRAWS", "300"))
DEV_END = "2026-01-31"
LEGS_T, OUT_T, PRE_T = "nba_research.x2_port2_legs", "nba_research.x2_port2_out", "nba_research.x2_port2_prereg"
STAKE = {"prizepicks": 5., "underdog": 2., "fliff": 10., "sleeper": 5., "betr": 2.}
# pool code -> (app, side)
POOL = {"PPH": ("prizepicks", "U"), "PPW": ("prizepicks", "U"), "UD": ("underdog", "U"), "BE": ("betr", "U"),
        "BEM": ("betr", "O"), "FL": ("fliff", "X"), "SL": ("sleeper", "X")}
SHOW_N = [5, 7, 10, 12, 15]
TGT = [5, 8, 10, 12, 15, 20, 25, 30]
LADDER = [(1, 1), (1, 2), (2, 2), (1, 3), (2, 3), (3, 3)]
PERIODS = {"2024-25": lambda d: d < "2025-07-01",
           "dev (to 01-31-26)": lambda d: d <= DEV_END,
           "25-26 dev part": lambda d: (d >= "2025-07-01") & (d <= DEV_END),
           "val 25-26 Feb-Jun": lambda d: (d > DEV_END) & (d < "2026-07-01"),
           "2025-26 full": lambda d: (d >= "2025-07-01") & (d < "2026-07-01"),
           "2026-27": lambda d: d >= "2026-10-01",
           "3 seasons pooled": lambda d: np.ones(len(d), bool)}

# ------------------------------------------------------------------ frozen list (name|components|c|K|T), chosen on STAGE=dev only
# component = POOL<N>:<S|F><k>u<u>   S = Power / Standard / Max / Perfect, F = Flex
# Chosen on the STAGE=dev run (data to 2026-01-31 only) and committed before STAGE=final loaded anything later.
# Development, top 10, one use per leg: Underdog Standard 2 +5.0% [-1.8, 12.0]; PrizePicks half-point Flex 5 +38.9% [-10.3, 94.3]
# (about 1 slip a day); Betr NEGATIVE in every structure (Perfect 3 -6.3% [-28.6, 18.3] is the least bad). Fliff / Sleeper have no
# development data: their place in P11 is fixed a priori (top 10, 2-pick Max, one use per leg).
FROZEN = """
P01 best PrizePicks|PPH10:F5u1|99|9999|1000
P02 best Underdog|UD10:S2u1|99|9999|1000
P03 best Betr|BE10:S3u1|99|9999|1000
P04 combined, natural, player once across apps|PPH10:F5u1,UD10:S2u1,BE10:S3u1|1|9999|1000
P05 combined, player up to 2 slips|PPH10:F5u1,UD10:S2u1,BE10:S3u1|2|9999|1000
P06 combined, legs used twice|PPH10:F5u2,UD10:S2u2,BE10:S3u2|2|9999|1000
P07 combined, legs 3x, player 3|PPH10:F5u3,UD10:S2u3,BE10:S3u3|3|9999|1000
P08 Underdog legs used twice|UD10:S2u2|99|9999|1000
P09 PrizePicks Flex4 + Underdog Std2, twice|PPH10:F4u2,UD10:S2u2|2|9999|1000
P10 4-pick Flex, three apps, twice|PPH10:F4u2,UD10:F4u2,BE10:F4u2|2|9999|1000
P11 add-on five apps (Fliff, Sleeper unproven)|PPH10:F5u1,UD10:S2u1,BE10:S3u1,FL10:S2u1,SL10:S2u1|2|9999|1000
P12 diluted to rank 30|PPH30:F4u1,UD30:S2u2,BE30:S3u1|2|9999|1000
"""
DEVBEST = "PPH:F5,UD:S2,BE:S3"


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


# ================================================================== slip builder (C, compiled on the runner)
CSRC = r"""
#include <stdint.h>
#include <string.h>
#define MC 8
#define ML 64
#define MS 200
static uint64_t mix(uint64_t *s){uint64_t z=(*s+=0x9E3779B97F4A7C15ULL);z=(z^(z>>30))*0xBF58476D1CE4E5B9ULL;z=(z^(z>>27))*0x94D049BB133111EBULL;return z^(z>>31);}
/* off[d*ncomp+c] .. off[d*ncomp+c+1] = legs of component c on day d, rank order. out: per slip 6 flat leg positions (-1 pad),
   meta: grouping, component, day. returns number of slips or -1 on overflow */
long build(int ndays,int ncomp,const int*k,const int*u,int pcap,int gcap,int tcap,int method,int G,uint64_t seed,
           const long*off,const int*pl,const int*gm,int*out,int*meta,long maxout){
  long ns=0;
  static int uses[MC][ML], pc[4096], gc[512], nsl[MC], done[MC];
  static double rnd[MC][ML]; static uint64_t masks[MC][MS]; static int pairs[MC][ML][ML];
  for(int gr=0;gr<G;gr++) for(int d=0;d<ndays;d++){
    uint64_t s=seed+(uint64_t)gr*1000003ULL+(uint64_t)d*7919ULL; mix(&s);
    memset(uses,0,sizeof(uses)); memset(pc,0,sizeof(pc)); memset(gc,0,sizeof(gc)); memset(nsl,0,sizeof(nsl)); memset(done,0,sizeof(done));
    if(method==2) memset(pairs,0,sizeof(pairs));
    int n[MC]; long base[MC]; int any=0;
    for(int c=0;c<ncomp;c++){base[c]=off[d*ncomp+c]; n[c]=(int)(off[d*ncomp+c+1]-base[c]); if(n[c]>ML)n[c]=ML; if(n[c])any=1;
      for(int i=0;i<n[c];i++) rnd[c][i]=(double)(mix(&s)>>11);}
    if(!any) continue;
    int ord[MC]; for(int c=0;c<ncomp;c++)ord[c]=c;
    for(int i=ncomp-1;i>0;i--){int j=(int)(mix(&s)%(uint64_t)(i+1));int t=ord[i];ord[i]=ord[j];ord[j]=t;}
    int total=0;
    if(method==1){ /* rank snake */
      static int B[MC][MS][6], sz[MC][MS]; int K[MC]; static int pc0[4096], gc0[512];
      memset(sz,0,sizeof(sz));
      for(int oc0=0;oc0<ncomp;oc0++){ int c=ord[oc0];
        int Kmax=(n[c]*u[c])/k[c]; if(Kmax>MS)Kmax=MS; if(Kmax<1){K[c]=0;continue;}
        memcpy(pc0,pc,sizeof(pc)); memcpy(gc0,gc,sizeof(gc));
        int bestK=0,bestF=-1;
        /* pass 0 finds the bucket count with most full buckets under the caps, pass 1 rebuilds it */
        for(int pass=0;pass<2;pass++) for(int Kt= pass?bestK:Kmax; Kt>=(pass?bestK:1); Kt--){
          if(Kt<1) break;
          memcpy(pc,pc0,sizeof(pc)); memcpy(gc,gc0,sizeof(gc)); memset(sz[c],0,sizeof(sz[c]));
          int ptr=0, L=2*Kt;
          for(int lv=0;lv<u[c];lv++) for(int q=0;q<n[c];q++){
            int i=(lv%n[c]+q)%n[c]; int p=pl[base[c]+i], g=gm[base[c]+i];
            for(int step=0;step<L;step++){
              int x=(ptr+step)%L; int b= x<Kt?x:L-1-x;
              if(sz[c][b]>=k[c]||pc[p]>=pcap||gc[g]>=gcap) continue;
              int bad=0; for(int m=0;m<sz[c][b];m++) if(gm[base[c]+B[c][b][m]]==g||B[c][b][m]==i){bad=1;break;}
              if(bad) continue;
              B[c][b][sz[c][b]++]=i; pc[p]++; gc[g]++; ptr=(x+1)%L; break;
            }
          }
          int full=0;
          for(int b=0;b<Kt;b++){ if(sz[c][b]<k[c]){ for(int m=0;m<sz[c][b];m++){pc[pl[base[c]+B[c][b][m]]]--; gc[gm[base[c]+B[c][b][m]]]--;} } else full++; }
          K[c]=Kt;
          if(!pass){ if(full>bestF){bestF=full;bestK=Kt;} if(full==Kt||bestF>=Kt) break; }
          else break;
        }
      }
      for(int b=0;b<MS;b++) for(int oc=0;oc<ncomp;oc++){int c=ord[oc];
        if(b>=K[c]||sz[c][b]<k[c]||total>=tcap) continue;
        uint64_t mk=0; for(int m=0;m<k[c];m++) mk|=1ULL<<B[c][b][m];
        int dup=0; for(int j=0;j<nsl[c];j++) if(masks[c][j]==mk){dup=1;break;} if(dup) continue;
        masks[c][nsl[c]++]=mk;
        if(ns>=maxout) return -1;
        for(int m=0;m<6;m++) out[ns*6+m]= m<k[c]?(int)(base[c]+B[c][b][m]):-1;
        meta[ns*3]=gr; meta[ns*3+1]=c; meta[ns*3+2]=d; ns++; total++;
      }
      continue;
    }
    int alive=ncomp;
    while(alive>0 && total<tcap){
      for(int oc=0;oc<ncomp && total<tcap;oc++){
        int c=ord[oc]; if(done[c]) continue;
        int slip[6]; int got=0; uint64_t mk=0;
        if(nsl[c]>=MS || n[c]<k[c]){done[c]=1;alive--;continue;}
        if(method==0){
          int cand[ML]; int m=0;
          for(int i=0;i<n[c];i++) if(uses[c][i]<u[c] && pc[pl[base[c]+i]]<pcap && gc[gm[base[c]+i]]<gcap){
            int j=m++; while(j>0 && (uses[c][cand[j-1]]>uses[c][i] || (uses[c][cand[j-1]]==uses[c][i] && rnd[c][cand[j-1]]>rnd[c][i]))){cand[j]=cand[j-1];j--;}
            cand[j]=i; }
          for(int st=0;st+k[c]<=m && !got;st++){
            int z=0; mk=0;
            for(int a=st;a<m && z<k[c];a++){int i=cand[a]; int g=gm[base[c]+i]; int bad=0;
              for(int q=0;q<z;q++) if(gm[base[c]+slip[q]]==g){bad=1;break;}
              if(!bad){slip[z++]=i; mk|=1ULL<<i;}}
            if(z==k[c]){int dup=0; for(int j=0;j<nsl[c];j++) if(masks[c][j]==mk){dup=1;break;} if(!dup)got=1;}
          }
        } else { /* greedy: keep every new slip as far as possible from the ones already built */
          uint64_t excl=0;
          for(int tr=0;tr<8 && !got;tr++){
            int z=0; mk=0;
            while(z<k[c]){
              int best=-1; double bs=0;
              for(int i=0;i<n[c];i++){
                if(uses[c][i]>=u[c]||pc[pl[base[c]+i]]>=pcap||gc[gm[base[c]+i]]>=gcap||(mk>>i&1)||(excl>>i&1)) continue;
                int g=gm[base[c]+i]; int bad=0, co=0;
                for(int q=0;q<z;q++){ if(gm[base[c]+slip[q]]==g){bad=1;break;} co+=pairs[c][i][slip[q]]; }
                if(bad) continue;
                double sc=co*1e24+uses[c][i]*1e22+gc[g]*1e19+rnd[c][i];
                if(best<0||sc<bs){best=i;bs=sc;}
              }
              if(best<0) break;
              slip[z++]=best; mk|=1ULL<<best;
            }
            if(z<k[c]) break;
            int dup=0; for(int j=0;j<nsl[c];j++) if(masks[c][j]==mk){dup=1;break;}
            if(!dup) got=1; else excl|=1ULL<<slip[z-1];
          }
        }
        if(!got){done[c]=1;alive--;continue;}
        masks[c][nsl[c]++]=mk;
        for(int a=0;a<k[c];a++){int i=slip[a]; uses[c][i]++; pc[pl[base[c]+i]]++; gc[gm[base[c]+i]]++;
          if(method==2) for(int b=0;b<k[c];b++) if(a!=b) pairs[c][i][slip[b]]++;}
        if(ns>=maxout) return -1;
        for(int m=0;m<6;m++) out[ns*6+m]= m<k[c]?(int)(base[c]+slip[m]):-1;
        meta[ns*3]=gr; meta[ns*3+1]=c; meta[ns*3+2]=d; ns++; total++;
      }
    }
  }
  return ns;
}
"""


def compile_c():
    td = tempfile.mkdtemp()
    open(td + "/b.c", "w").write(CSRC)
    subprocess.check_call(["gcc", "-O3", "-shared", "-fPIC", "-o", td + "/b.so", td + "/b.c"])
    lib = ctypes.CDLL(td + "/b.so")
    lib.build.restype = ctypes.c_long
    I, L = ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_long)
    lib.build.argtypes = [ctypes.c_int, ctypes.c_int, I, I, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                          ctypes.c_uint64, L, I, I, I, I, ctypes.c_long]
    return lib


def ip(a):
    return a.ctypes.data_as(ctypes.POINTER(ctypes.c_int))


# ================================================================== pools
class Pools:
    """df: app, side, d, rank, nk, pid, prop, line, mult, status, team, game, p. A = global leg arrays."""
    def __init__(self, df):
        df = df.sort_values(["app", "side", "d", "rank"], kind="stable").reset_index(drop=True)
        self.df = df
        fz = lambda s: pd.factorize(s)[0].astype(np.int64)
        pl = fz(np.where(df.pid.notna(), "p" + df.pid.fillna(0).astype(np.int64).astype(str), "n" + df.nk.astype(str)))
        game = df.game.where(df.game.notna(), df.team.fillna("?") + "~" + df.nk)
        g = fz(df.d + "|" + game.astype(str))
        t = fz(df.d + "|" + df.team.where(df.team.notna(), "solo~" + df.nk).astype(str))
        st = df.status.astype(str).values
        line = df.line.values.astype(float)
        self.A = dict(y=np.where(st == "W", 1.0, np.where(st == "L", 0.0, np.nan)), g=g, t=t, mult=df.mult.fillna(1.0).values.astype(float),
                      over=(df.side.values == "O"), pl=pl)
        self.whole = np.abs(line - np.round(line)) < 1e-6
        self.rank = df["rank"].values.astype(int)
        self.d = df.d.values.astype(str)
        self.by = {}
        for (app, side), sub in df.groupby(["app", "side"], sort=False):
            ix = sub.index.values
            days, start = np.unique(self.d[ix], return_index=True)
            self.by[(app, side)] = dict(zip(days, np.split(ix, start[1:])))
        self.days = np.array(sorted(set(self.d)))
        self.cache = {}

    def legs(self, pool, N):
        """dict day -> global indices in rank order."""
        key = (pool, N)
        if key not in self.cache:
            app, side = POOL[pool]
            src = self.by.get((app, "U" if side == "X" else side), {})
            out = {}
            for d, ix in src.items():
                v = ix[self.rank[ix] <= N]
                if pool == "PPH":          # half-point lines only, NOT refilled
                    v = v[~self.whole[v]]
                if len(v):
                    out[d] = v
            self.cache[key] = out
        return self.cache[key]


def parse(comp):
    """'PPH10:F5u1' -> (pool, N, 'flex'|'power', k, u)."""
    a, b = comp.split(":")
    pool = a.rstrip("0123456789")
    N = int(a[len(pool):])
    st = "flex" if b[0] == "F" else "power"
    k, u = b[1:].split("u")
    return pool, N, st, int(k), int(u)


def sname(pool, st, k):
    app = POOL[pool][0]
    n = {"prizepicks": ("Power", "Flex"), "underdog": ("Standard", "Flex"), "betr": ("Perfect", "Flex"),
         "sleeper": ("Max", "-"), "fliff": ("Max", "-")}[app]
    return f"{n[0] if st == 'power' else n[1]} {k}"


def structures(pool):
    app = POOL[pool][0]
    if app == "underdog":
        return [("power", 2)] + [("flex", k) for k in (3, 4, 5, 6)]
    if app in ("fliff", "sleeper"):
        return [("power", k) for k in (2, 3, 4, 5, 6)]
    return [("power", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (2, 3, 4, 5, 6)]


class Sim:
    def __init__(self, P, lib):
        self.P, self.lib = P, lib

    def build(self, comps, c=99, K=9999, T=10 ** 6, method=0, draws=DRAWS):
        """comps = parsed list. -> slips x 6 global idx (-1 pad), grouping, component, day position, day list."""
        P = self.P
        legs = [P.legs(x[0], x[1]) for x in comps]
        days = sorted({d for l in legs for d in l})
        nc = len(comps)
        assert nc <= 8 and days
        off = np.zeros(len(days) * nc + 1, np.int64)
        flat = []
        n = 0
        for di, d in enumerate(days):
            for j in range(nc):
                v = legs[j].get(d)
                if v is not None:
                    flat.append(v); n += len(v)
                off[di * nc + j + 1] = n
        flat = np.concatenate(flat)
        # day-local player / game codes, shared across components
        dayrow = np.repeat(np.arange(len(days)), np.diff(off[::nc]))

        def local(codes):
            key = dayrow * 10 ** 7 + codes
            u_, inv = np.unique(key, return_inverse=True)
            first = np.searchsorted(u_ // 10 ** 7, u_ // 10 ** 7)
            return (np.arange(len(u_)) - first)[inv].astype(np.int32)
        pl = np.ascontiguousarray(local(P.A["pl"][flat]))
        gm = np.ascontiguousarray(local(P.A["g"][flat]))
        assert pl.max() < 4096 and gm.max() < 512
        k = np.array([x[3] for x in comps], np.int32); u = np.array([x[4] for x in comps], np.int32)
        G = 1 if method == 1 else draws
        per_day = sum(min(200, (x[1] * x[4]) // x[3] + 1) for x in comps)
        mx = min(G * len(days) * per_day, G * len(days) * min(T, 10 ** 5)) + 10
        out = np.empty((mx, 6), np.int32); meta = np.empty((mx, 3), np.int32)
        ns = self.lib.build(len(days), nc, ip(k), ip(u), int(c), int(K), int(min(T, 10 ** 6)), method, G, 12345,
                            off.ctypes.data_as(ctypes.POINTER(ctypes.c_long)), ip(pl), ip(gm), ip(out), ip(meta), mx)
        assert ns >= 0, "slip buffer overflow"
        out, meta = out[:ns], meta[:ns]
        I = np.where(out >= 0, flat[np.maximum(out, 0)], -1)
        return dict(I=I, gr=meta[:, 0], comp=meta[:, 1], day=meta[:, 2], days=np.array(days), G=G, comps=comps)

    def settle(self, B, j, st=None, betr_normal=False, ud41=None):
        """component j of a build -> (stake matrix, net matrix, count matrix) G x days."""
        pool, N, st0, k, u = B["comps"][j]
        st = st or st0
        app = POOL[pool][0]
        m = B["comp"] == j
        I = B["I"][m, :k]
        G, nd = B["G"], len(B["days"])
        code = B["gr"][m].astype(np.int64) * nd + B["day"][m]
        v = np.empty(len(I))
        keep = PT.UDF[4, 1]
        if ud41 is not None:
            PT.UDF[4, 1] = ud41
        for a in range(0, len(I), 1_000_000):
            v[a:a + 1_000_000] = PT.settle(app, st, self.P.A, I[a:a + 1_000_000], betr_normal)
        PT.UDF[4, 1] = keep
        stake = STAKE[app]
        C = np.bincount(code, minlength=G * nd).reshape(G, nd).astype(float)
        N_ = np.bincount(code, weights=stake * (v - 1), minlength=G * nd).reshape(G, nd)
        return stake * C, N_, C

    def exposure(self, B, mask_days):
        """distinct legs / players / games a day and the top exposures (grouping 0)."""
        m = (B["gr"] == 0) & mask_days[B["day"]]
        I, day = B["I"][m], B["day"][m]
        nd = len(np.unique(day))
        if not nd:
            return {}
        flat = I.ravel(); d = np.repeat(day, 6)
        d, flat = d[flat >= 0], flat[flat >= 0]
        cnt = lambda a: len(np.unique(d * 10 ** 7 + a)) / nd
        mx = lambda a: float(np.mean(pd.Series(a).groupby([d, a]).size().groupby(level=0).max()))
        gm = self.P.A["g"][flat]
        return dict(legs_d=round(cnt(flat), 1), players_d=round(cnt(self.P.A["pl"][flat]), 1), games_d=round(cnt(gm), 1),
                    max_player_slips=round(mx(self.P.A["pl"][flat]), 2), max_game_legs=round(mx(gm), 1))


# ================================================================== metrics
class Boot:
    def __init__(self):
        self.c = {}

    def __call__(self, nd):
        if nd not in self.c:
            self.c[nd] = np.random.default_rng(7).multinomial(nd, np.full(nd, 1.0 / nd), size=2000).astype(float)
        return self.c[nd]


BOOT = Boot()


def runs_max(flag):
    cur = np.zeros(flag.shape[0]); best = np.zeros(flag.shape[0])
    for j in range(flag.shape[1]):
        cur = (cur + 1) * flag[:, j]
        best = np.maximum(best, cur)
    return best


def metrics(S, N, C, days, mask, full=True):
    """S, N, C: G x days on the day list `days`."""
    if not mask.any():
        return None
    Sm, Nm = S[:, mask].mean(0), N[:, mask].mean(0)
    on = Sm > 0
    nd = int(on.sum())
    if nd < 5:
        return None
    s, n = Sm[on], Nm[on]
    roi = n.sum() / s.sum()
    W = BOOT(nd)
    bs = (W @ n) / (W @ s)
    slips = float(C[:, mask][:, on].sum(1).mean())
    r = dict(days=nd, slips=round(slips), spd=round(slips / nd, 2), staked=round(float(s.sum())), profit=round(float(n.sum())),
             roi=round(float(roi), 4), lo=round(float(np.quantile(bs, .025)), 4), hi=round(float(np.quantile(bs, .975)), 4),
             stake_day=round(float(s.mean()), 1), p_le0=round(float((bs <= 0).mean()), 3))
    if full:
        Sg, Ng = S[:, mask][:, on], N[:, mask][:, on]
        tot = Sg.sum(1)
        rg = Ng.sum(1)[tot > 0] / tot[tot > 0]
        eq = np.cumsum(Ng, 1)
        peak = np.maximum.accumulate(np.concatenate([np.zeros((len(eq), 1)), eq], 1), 1)
        dd = (peak[:, 1:] - eq).max(1)
        new_high = eq > peak[:, :-1] + 1e-9
        per_slip = s.sum() / max(slips, 1e-9)
        r.update(roi_p05=round(float(np.quantile(rg, .05)), 4), roi_p95=round(float(np.quantile(rg, .95)), 4),
                 lose_share=round(float((Ng < -1e-9).sum(1).mean() / nd), 3), streak=round(float(runs_max(Ng < -1e-9).mean()), 1),
                 maxdd=round(float(dd.mean())), maxdd_p95=round(float(np.quantile(dd, .95))),
                 maxdd_stakes=round(float(dd.mean() / per_slip), 1), drought=round(float(runs_max(~new_high).mean()), 1))
    return r


class Out:
    def __init__(self, conn):
        self.conn, self.rows = conn, []

    def emit(self, section, **r):
        def cl(v):
            if isinstance(v, np.generic):
                v = v.item()
            if isinstance(v, float) and not math.isfinite(v):
                v = None
            return v
        self.rows.append((STAGE, section, json.dumps({k: cl(v) for k, v in r.items()})))
        if len(self.rows) >= 500:
            self.flush()

    def flush(self):
        if not self.rows or self.conn is None:
            return
        with self.conn.cursor() as cur, cur.copy(f"COPY {OUT_T} (stage, section, data) FROM STDIN") as cp:
            for r in self.rows:
                cp.write_row(r)
        self.rows = []


# ================================================================== loading
KEY = ["d", "app", "nk", "prop", "line", "side"]


def load_ranked(conn, hi):
    """PrizePicks / Underdog / Betr regular legs ranked by the availability-adjusted baseline (same code path as X2_DEPTH)."""
    import research_x2_final as F
    c = F.conn()
    B = F.load_base(c, f"game_date BETWEEN '2024-10-01' AND '{hi}'")
    PHID = F.phi_defaults(B)
    games = F.q(c, f"SELECT game_date d, player_id pid, game_id FROM nba_research.x2_base2 WHERE game_date<='{hi}'").drop_duplicates(["d", "pid"])
    games["pid"] = games.pid.astype(float)
    parts = []
    for m in pd.period_range("2024-10", hi[:7], freq="M"):
        a, b = str(m.start_time.date()), min(str(m.end_time.date()), hi)
        raw = F.q(c, "SELECT l.game_date d, l.app, l.name_key nk, l.player_id pid, l.prop, l.line, l.side, l.line_type lt, l.is_alt, l.mult, "
                     "l.mult_src, l.mult_model, l.p_mkt, l.n_books, l.team, l.game_id game_leg, s.status::text status "
                     "FROM nba_research.x2_legs l JOIN nba_research.x2_settle_legs s USING (game_date, app, name_key, prop, line, side) "
                     f"WHERE l.game_date BETWEEN '{a}' AND '{b}' AND l.playable IS NOT FALSE AND l.line_type='regular' AND l.is_alt IS NOT TRUE "
                     "AND l.app IN ('prizepicks','underdog','betr') AND l.player_id IS NOT NULL")
        if not len(raw):
            continue
        raw["d"] = raw.d.astype(str).str[:10]
        raw = raw[~((raw.d >= "2026-09-01") & (raw.d < "2026-10-20"))]
        if not len(raw):
            continue
        raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
        L = F.build(raw, B, PHID)
        L = L[np.isfinite(L.p_adj) & ((L.side == "U") | (L.app == "betr"))].copy()
        L["p"] = np.where(L.side == "O", L.p_adj, 1 - L.p_adj)
        L = L.sort_values(["d", "app", "side", "p", "nk", "prop", "line"], ascending=[True, True, True, False, True, True, True], kind="stable")
        L = L.drop_duplicates(["d", "app", "side", "nk"])
        L["rank"] = L.groupby(["d", "app", "side"]).cumcount() + 1
        parts.append(L[L["rank"] <= 40][["app", "side", "d", "rank", "nk", "pid", "prop", "line", "mult", "p", "status", "team", "game_leg"]])
        log("ranked", m, sum(len(x) for x in parts))
    X = pd.concat(parts, ignore_index=True)
    X["pid"] = X.pid.astype(float)
    X = X.merge(games, on=["d", "pid"], how="left")
    X["game"] = X.game_id.where(X.game_id.notna(), X.game_leg)
    c.close()
    return X.drop(columns=["game_id", "game_leg"])


def load_fs(conn):
    """Fliff / Sleeper strict-price EV top 30 (X2_FS_R1 picks), one leg per player."""
    import research_x2_final as F
    X = F.q(conn, "SELECT p.app, p.side, p.d::text d, p.rk, p.name_key nk, l.player_id pid, p.prop, p.line, p.mult, p.p_pub_strict p, p.status, "
                  "l.team, l.game_id game FROM nba_research.x2_fs_picks p LEFT JOIN nba_research.x2_legs l ON l.game_date=p.d AND l.app=p.app "
                  "AND l.name_key=p.name_key AND l.prop=p.prop AND l.line=p.line AND l.side=p.side WHERE p.variant='A_pub_strict'")
    X = X.sort_values(["app", "d", "rk", "nk"], kind="stable").drop_duplicates(["app", "d", "rk"]).copy()
    X["ou"] = X.side
    X["rank"] = X.groupby(["app", "d"]).cumcount() + 1
    X["side"] = X.ou
    return X.drop(columns=["rk", "ou"])


def norm_game(df):
    df["game"] = df.game.map(lambda v: None if pd.isna(v) else str(v).split(".")[0].lstrip("0"))
    return df


def make_pools(df):
    """Fliff / Sleeper keep both sides in one list: they are filed under side 'U' with their true side in `over`."""
    df = df.copy()
    fs = df.app.isin(["fliff", "sleeper"])
    over = (df.side == "O").values.copy()
    df.loc[fs, "side"] = "U"
    df["_over"] = over
    P = Pools(df)
    P.A["over"] = P.df["_over"].values.astype(bool)
    return P


# ================================================================== studies
def per_list(days):
    for name, f in PERIODS.items():
        m = f(days)
        if m.any():
            if STAGE == "dev" and name not in ("2024-25", "25-26 dev part", "dev (to 01-31-26)"):
                continue
            yield name, m


def combo(sim, B, **kw):
    mats = [sim.settle(B, j, **kw) for j in range(len(B["comps"]))]
    return tuple(sum(m[i] for m in mats) for i in range(3)), mats


def parse_frozen():
    out = []
    for line in FROZEN.strip().splitlines():
        name, comps, c, K, T = line.split("|")
        out.append((name, [parse(x) for x in comps.split(",")], int(c), int(K), int(T)))
    return out


def study_legs(P, out):
    for pool in POOL:
        for N in (5, 7, 10, 12, 15, 20, 30):
            legs = P.legs(pool, N)
            if not legs:
                continue
            ix = np.concatenate(list(legs.values()))
            d = P.d[ix]; y = P.A["y"][ix]
            days = np.array(sorted(legs))
            for per, m in per_list(days):
                sel = np.isin(d, days[m]) & np.isfinite(y)
                if sel.sum() < 50:
                    continue
                g = pd.DataFrame(dict(d=d[sel], y=y[sel], mu=P.A["mult"][ix][sel]))
                a = g.groupby("d").y.agg(["sum", "count"])
                W = BOOT(len(a))
                bs = (W @ a["sum"].values) / (W @ a["count"].values)
                out.emit("legs", pool=pool, N=N, period=per, days=len(a), legs=int(sel.sum()), per_day=round(float(sel.sum() / len(a)), 1),
                         p=float(g.y.mean()), se=float(bs.std()), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)),
                         mult=float(g.mu.mean()), flat_dec=float((g.y * g.mu - 1).mean()))


def study_struct(sim, out, pools):
    """every structure of every app: pool size 5..15 at one use per leg; top 10 also with each leg used 2 and 3 times."""
    for pool in pools:
        for N, u in [(n, 1) for n in SHOW_N] + [(10, 2), (10, 3)]:
            built = {}
            for st, k in structures(pool):
                if k not in built:
                    built[k] = sim.build([(pool, N, st, k, u)])
                B = built[k]
                if not len(B["I"]):
                    continue
                variants = [("", {})]
                if POOL[pool][0] == "betr" and N == 10 and u == 1:
                    variants.append(("normal table", dict(betr_normal=True)))
                if POOL[pool][0] == "underdog" and st == "flex" and k == 4:
                    variants += [("3of4=1.2", dict(ud41=1.2)), ("3of4=1.5", dict(ud41=1.5))]
                for tag, kw in variants:
                    S, Nn, C = sim.settle(B, 0, st=st, **kw)
                    for per, m in per_list(B["days"]):
                        r = metrics(S, Nn, C, B["days"], m, full=(N == 10 and not tag))
                        if r:
                            out.emit("struct", pool=pool, N=N, u=u, s=sname(pool, st, k), tag=tag, period=per, **r)
            out.flush()
        log("struct", pool)


def report_port(sim, out, name, comps, c, K, T, section="port", full_extras=True):
    for method, mname, draws in ((0, "random", DRAWS), (1, "snake", 1), (2, "max-distance", 100)):
        if method and not full_extras:
            break
        B = sim.build(comps, c, K, T, method, draws)
        if not len(B["I"]):
            continue
        (S, N, C), mats = combo(sim, B)
        for per, m in per_list(B["days"]):
            r = metrics(S, N, C, B["days"], m)
            if not r:
                continue
            out.emit(section, name=name, method=mname, period=per, **r, **sim.exposure(B, m))
            if method == 0 and full_extras and len(comps) > 1:
                for j, x in enumerate(comps):
                    rj = metrics(*mats[j], B["days"], m)
                    if rj:
                        out.emit(section + "_app", name=name, period=per, app=x[0], N=x[1], s=sname(x[0], x[2], x[3]), u=x[4], **rj)
        if method == 0 and any(POOL[x[0]][0] == "betr" for x in comps):
            (S2, N2, C2), _ = combo(sim, B, betr_normal=True)
            for per, m in per_list(B["days"]):
                r = metrics(S2, N2, C2, B["days"], m, full=False)
                if r:
                    out.emit(section + "_bnormal", name=name, period=per, roi=r["roi"], lo=r["lo"], hi=r["hi"], profit=r["profit"])
        if method == 0 and section == "port":
            bankroll(out, name, S, N, B["days"])
    out.flush()


def bankroll(out, name, S, N, days, L=170):
    """season of L slate days resampled from the pooled days: bankroll so that the 95th percentile drawdown is 25% of it."""
    for per, m in per_list(days):
        if per not in ("3 seasons pooled", "dev (to 01-31-26)", "2026-27"):
            continue
        on = S[:, m].mean(0) > 0
        if on.sum() < 20:
            continue
        s = S[:, m][:, on]; n = N[:, m][:, on]
        roi = n.sum() / s.sum()
        rng = np.random.default_rng(3)
        g = rng.integers(0, s.shape[0], (4000, L)); d = rng.integers(0, s.shape[1], (4000, L))
        x, sx = n[g, d], s[g, d]
        sm, nm = s.mean(0), n.mean(0)
        W = BOOT(len(sm)); lo = float(np.quantile((W @ nm) / (W @ sm), .025))
        for tag, shift in (("measured edge", 0.0), ("zero edge", roi), ("lower-95 edge", roi - lo)):
            y = x - shift * sx
            eq = np.cumsum(y, 1)
            peak = np.maximum.accumulate(np.concatenate([np.zeros((len(eq), 1)), eq], 1), 1)
            dd = (peak[:, 1:] - eq).max(1)
            q = float(np.quantile(dd, .95))
            out.emit("bank", name=name, period=per, case=tag, roi_used=float(roi - shift), dd95=round(q), bankroll=round(q / .25),
                     stake_day=round(float(s.mean())), season_profit=round(float(y.sum(1).mean())), p_season_loss=float((y.sum(1) < 0).mean()))


def study_expo(sim, out, families):
    """one grid: leg uses u x player cap c across apps x game cap K, top 10 pools."""
    for fam, comps0 in families.items():
        for u in (1, 2, 3):
            comps = [(p, n, st, k, u) for p, n, st, k, _ in comps0]
            for c in (1, 2, 3):
                for K in (9999, 8, 5):
                    B = sim.build(comps, c, K, draws=100)
                    (S, N, C), _ = combo(sim, B)
                    for per, m in per_list(B["days"]):
                        r = metrics(S, N, C, B["days"], m)
                        if r:
                            out.emit("expo", fam=fam, u=u, c=c, K=K, period=per, **r, **sim.exposure(B, m))
        out.flush()
        log("expo", fam)


def study_frontier(sim, out, families):
    """mechanical: for T slips a day take the FIRST (u, c) of the ladder that reaches 0.9T slips a day on development DAYS
    (slip counts only, no outcomes); strict = top 10, dil20 / dil30 = deeper pools; +FLSL = Fliff and Sleeper added (2026-27 only)."""
    fl = [("FL", 10, "power", 2, 1), ("SL", 10, "power", 2, 1)]
    for fam, comps0 in families.items():
        for route, N, extra in (("top10", 10, []), ("top20", 20, []), ("top30", 30, []), ("top10+FLSL", 10, fl)):
            for T in TGT:
                pick = None
                for u, c in LADDER:
                    comps = [(p, N, st, k, u) for p, _, st, k, _ in comps0] + [(p, n, st, k, u) for p, n, st, k, _ in extra]
                    B = sim.build(comps, c, 9999, T, draws=20)
                    ref = B["days"] >= "2026-10-01" if extra else B["days"] <= DEV_END
                    if not ref.any():
                        break
                    cnt = np.bincount(B["day"], minlength=len(B["days"])) / B["G"]
                    spd = cnt[ref & (cnt > 0)].mean()
                    pick = (u, c, comps, spd)
                    if spd >= .9 * T:
                        break
                if pick is None:
                    continue
                u, c, comps, spd = pick
                B = sim.build(comps, c, 9999, T)
                (S, Nn, C), _ = combo(sim, B)
                for per, m in per_list(B["days"]):
                    if extra and per != "2026-27":
                        continue
                    r = metrics(S, Nn, C, B["days"], m)
                    if r:
                        out.emit("frontier", fam=fam, route=route, T=T, u=u, c=c, reached=bool(spd >= .9 * T), ref_spd=float(spd), period=per,
                                 **r, **sim.exposure(B, m))
            out.flush()
            log("frontier", fam, route)


def families():
    fam = {"2-3 pick (PP Power3, UD Std2, BE Perfect3)": [parse(x) for x in ("PPH10:S3u1", "UD10:S2u1", "BE10:S3u1")],
           "4-pick Flex (PP, UD, BE)": [parse(x) for x in ("PPH10:F4u1", "UD10:F4u1", "BE10:F4u1")]}
    fam["Underdog only, Standard 2"] = [parse("UD10:S2u1")]
    if DEVBEST:
        fam["dev-best per app"] = [parse(x.split(":")[0] + "10:" + x.split(":")[1] + "u1") for x in DEVBEST.split(",")]
    return fam


def study_overlap(P, out):
    """how often the top-10 players of the apps are the same people."""
    for pools in (("PPW", "UD", "BE"), ("PPW", "UD", "BE", "FL", "SL")):
        rows = []
        for p in pools:
            for d, ix in P.legs(p, 10).items():
                rows += [(d, int(x), p) for x in P.A["pl"][ix]]
        t = pd.DataFrame(rows, columns=["d", "pl", "pool"]).drop_duplicates()
        g = t.groupby(["d", "pl"]).size()
        for per, f in PERIODS.items():
            m = f(g.index.get_level_values(0).values.astype(str))
            if m.any():
                x = g[m]
                out.emit("overlap", pools="+".join(pools), period=per, player_days=int(len(x)), on_2plus=float((x >= 2).mean()),
                         distinct_per_day=float(x.groupby(level=0).size().mean()))


def main():
    import research_x2_final as F
    hi = DEV_END if STAGE == "dev" else "2026-12-31"
    conn = F.conn()
    with conn.cursor() as cur:
        cur.execute(f"CREATE TABLE IF NOT EXISTS {OUT_T} (stage text, section text, data jsonb)")
        cur.execute(f"DELETE FROM {OUT_T} WHERE stage=%s", (STAGE,))
    out = Out(conn)
    if STAGE != "dev":
        assert FROZEN.strip(), "no frozen list: run dev, commit the list, then run final"
        with conn.cursor() as cur:
            cur.execute(f"CREATE TABLE IF NOT EXISTS {PRE_T} (created_at timestamptz default now(), frozen text, devbest text)")
            cur.execute(f"INSERT INTO {PRE_T} (frozen, devbest) VALUES (%s, %s)", (FROZEN, DEVBEST))
    lib = compile_c()
    log("builder compiled")
    df = load_ranked(conn, hi)
    if STAGE != "dev":
        df = pd.concat([df, load_fs(conn)], ignore_index=True)
    df = norm_game(df)
    conn = F.conn(); out.conn = conn
    P = make_pools(df)
    with conn.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {LEGS_T}")
        cur.execute(f"CREATE TABLE {LEGS_T} (app text, side text, d date, rank int, nk text, pid double precision, prop text, line real, "
                    "mult real, p double precision, status text, team text, game text)")
        buf = io.StringIO()
        P.df.assign(side=np.where(P.A["over"], "O", "U"))[["app", "side", "d", "rank", "nk", "pid", "prop", "line", "mult", "p", "status",
                                                             "team", "game"]].to_csv(buf, index=False, header=False, na_rep="")
        with cur.copy(f"COPY {LEGS_T} FROM STDIN (FORMAT csv)") as cp:
            cp.write(buf.getvalue())
    log("pool legs stored", len(P.df))
    sim = Sim(P, lib)
    # settlement check: certified vectorised payout against research_x2_pricing / settle on random slips
    CA = dict(P.A); CA["app"] = P.df.app.values; CA["d"] = P.d
    rng = np.random.default_rng(1)
    for app in sorted(set(CA["app"])):
        log("settlement check", app, PT.check_pay(CA, app, rng), "slips equal")
    study_legs(P, out)
    study_overlap(P, out)
    out.flush()
    pools = [p for p in ("PPH", "PPW", "UD", "BE", "BEM", "FL", "SL") if P.legs(p, 10)]
    if STAGE != "dev":
        for name, comps, c, K, T in parse_frozen():
            report_port(sim, out, name, comps, c, K, T)
            if any(x[0] == "PPH" for x in comps):
                report_port(sim, out, name + " [PP whole lines]", [("PPW",) + x[1:] if x[0] == "PPH" else x for x in comps], c, K, T,
                            section="port_alt", full_extras=False)
            log("port", name)
        study_frontier(sim, out, families())
    study_struct(sim, out, pools)
    study_expo(sim, out, families())
    out.flush()
    log("DONE")


if __name__ == "__main__":
    main()
