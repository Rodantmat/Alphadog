#!/usr/bin/env python3
"""SEASON BAR sweep (owner 2026-12-23): 26/27 raw ROI > 30% opening..Nov 8 AND > 45% from Nov 9; 25/26 a plus.
Real legs, real boards, as-of inputs only, void-aware. rank number x app x line type x side x prop x gate x rank band x
composition x exposure x size x structure x slips/day; generations 2-3 mutate the best (in every world, placebo included).
Read-only on production; writes nba_research.x_rerun_bands (phase='season_bar*'), x_rerun_season_counts."""
import os, io, re, json, time, ctypes, subprocess, unicodedata, datetime as dt, random
import numpy as np, pandas as pd, psycopg
import multiprocessing as mp

T0 = time.time()


def log(*a):
    print(f'[{time.time()-T0:7.0f}s]', *a, flush=True)


DSN = os.environ['DATABASE_URL']
END = '2026-12-21'
KEY = ['game_date', 'pid', 'prop', 'line', 'side']
APPS = ['prizepicks', 'underdog', 'sleeper', 'fliff', 'betr']
REG = 1 / .56
NWORLD = 11
NGRID = [1, 3, 6, 10, 15, 20, 30]
G1 = int(os.environ.get('G1', '40000'))

CSRC = r'''
#include <math.h>
#include <string.h>
#include <stdint.h>
#include <stdlib.h>
typedef struct { const int32_t *day, *player, *team, *game, *prop; const uint8_t *side, *ltype, *voided;
  const float *mult; const uint16_t *won; const uint64_t *bits; int ndays; const uint8_t *period; } Data;
typedef struct { double pw[8], fx[8][8], psg[8], fsg[8][8]; double a[8], b[8]; int nfa[8][4]; double fax[8][4][64], fay[8][4][64];
  double udp2, udf[8][8], slb[8], slev[8], sla[8], slbb[8], slpa[8], slpf[8][8], btp[8], btf[8][8], btpl[8], btfl[8][8]; } Rules;

static double grid_down(double x){ return x<3 ? floor(x/0.1+1e-9)*0.1 : floor(x/0.25+1e-9)*0.25; }
static double fa(const Rules*R,int k,int m,double fp){ int n=R->nfa[k][m]; if(!n) return 0; const double*x=R->fax[k][m],*y=R->fay[k][m];
  if(fp<=x[0]) return y[0]; if(fp>=x[n-1]) return y[n-1];
  for(int i=0;i+1<n;i++) if(x[i]<=fp&&fp<=x[i+1]){ if(x[i+1]==x[i]) return y[i]<y[i+1]?y[i]:y[i+1];
     double w=(log(fp)-log(x[i]))/(log(x[i+1])-log(x[i])); return y[i]+(y[i+1]-y[i])*w; }
  return y[n-1]; }

/* payout multiple of 1 unit, or -1 when the structure does not exist for this slip */
static double payout(const Data*D,const Rules*R,int app,int st,int k,const int*L,int w){
  int sg=0, st_pair=0;
  for(int i=0;i<k;i++) for(int j=i+1;j<k;j++){ if(D->game[L[i]]==D->game[L[j]]) sg=1; if(D->team[L[i]]==D->team[L[j]]) st_pair=1; }
  int r=0,h=0,alt=0,allless=1; double fp=1, fph=1, m[8]; int hit[8];
  for(int i=0;i<k;i++){ int x=L[i]; if(D->side[x]) allless=0; if(D->voided[x]) continue;
    double mu=D->mult[x]; m[r]=mu; hit[r]=(D->won[x]>>w)&1; double f= mu*0.56; if(D->ltype[x]==0){ if(app<2) f=1.0; } else alt=1;
    fp*=f; if(hit[r]){fph*=f;h++;} r++; }
  int power = (st==0||st==2);
  if(app==0){ /* PrizePicks */
    if(!power && k==2 && alt) return -1;
    if(r==0) return 1.0;
    if(r==1) return h? 1.5*fp : 0;
    if(r==2 && k>2) return h==2 ? 3.0*fp : 0;
    if(power){ if(h!=r) return 0; if(!alt) return (sg && R->psg[r]>0)? R->psg[r] : R->pw[r];
       if(r==2){ double p=3*fp; return p<=9.1?p:9.1*pow(p/9.1,0.857);} double v=grid_down(R->b[r]*pow(fp,R->a[r])); return v>2000?2000:v; }
    double base=R->fx[r][h]; if(base<=0) return 0; if(alt) return fa(R,r,r-h,fp);
    if(sg && (r==3||r==4)) return R->fsg[r][h]; return base; }
  if(app==1){ /* Underdog: no power above 2, flex 3-6 */
    if(power && k!=2) return -1; if(!power && k<3) return -1;
    if(r<2) return 1.0;
    double stk= st_pair?0.90:1.0, v;
    if(r==2) v = h==2 ? R->udp2*fp : 0;
    else { v=R->udf[r][h]; if(v>0) v*= (h==r?fp:fph); }
    return floor(v*stk*100+1e-9)/100; }
  if(app==2){ /* Sleeper: 0 max(mapped) 1 flex(mapped) 2 all-in published 3 classic published */
    if(st==1 && k<3) return -1;
    if(r<2) return 1.0;
    double stk= st_pair?0.90:1.0;
    if(st==0){ if(h!=r) return 0; double p=stk; for(int i=0;i<r;i++) p*=m[i]; return p*R->slb[r]; }
    if(st==1){ if(r<3){ if(h!=r) return 0; return stk*m[0]*m[1]*R->slb[2]; }
       double u[8], P0=1, e1=0, e2=0; for(int i=0;i<r;i++){ u[i]=1-1/m[i]; P0*=1/m[i]; e1+=u[i]; }
       for(int i=0;i<r;i++) for(int j=i+1;j<r;j++) e2+=u[i]*u[j];
       double P1=0,P2=0; for(int i=0;i<r;i++){ double o=u[i]*m[i]; P1+=P0*o; for(int j=i+1;j<r;j++) P2+=P0*o*u[j]*m[j]; }
       double a=R->sla[r], b=R->slbb[r], two=b*e2, one=a*e1-2*b*e2, full=R->slev[r]-two-one; int miss=r-h;
       if(miss==0) return stk*full/P0; if(miss==1) return stk*one/P1; if(miss==2 && b>0) return stk*two/P2; return 0; }
    double base = st==2 ? (h==r?R->slpa[r]:0) : R->slpf[r][h]; if(base<=0) return 0;
    double p=stk; for(int i=0;i<r;i++) if(hit[i]) p*=m[i]/1.808; return base*p; }
  if(app==3){ /* Fliff: power = product; flex = PrizePicks table as PROXY */
    if(!power && k<3) return -1; if(r<1) return 1.0;
    if(power){ if(h!=r) return 0; double p=1; for(int i=0;i<r;i++) p*=m[i]; return p; }
    if(r<3){ if(h!=r) return 0; double p=1; for(int i=0;i<r;i++) p*=m[i]; return p; }
    double base=R->fx[r][h]; if(base<=0) return 0; return base*fph; }
  /* Betr */
  if(r<2) return 1.0;
  if(power) { if(h!=r) return 0; return allless? R->btpl[r] : R->btp[r]; }
  return allless? R->btfl[r][h] : R->btf[r][h];
}

/* build slips for one selection; returns number of slips */
int build(const Data*D,const int64_t*order,int64_t n,int ltmask,int sidemask,uint64_t propmask,uint64_t req0,uint64_t req1,
          int lo,int hi,int comp,int cap,int balanced,int k,int app,int*slips,int*sday,int*sidx){
  static __thread int stamp[20000]; static __thread int gen=0; int cand[256], uses[256], ord[256]; int ns=0;
  int64_t i=0;
  while(i<n){ int d=D->day[order[i]]; int M=0; gen++;
    for(;i<n && D->day[order[i]]==d;i++){ int64_t x=order[i]; if(M>=hi) continue;
      if(!((ltmask>>D->ltype[x])&1)) continue; if(!((sidemask>>D->side[x])&1)) continue; if(!((propmask>>D->prop[x])&1)) continue;
      if((D->bits[2*x]&req0)!=req0 || (D->bits[2*x+1]&req1)!=req1) continue;
      int p=D->player[x]; if(stamp[p]==gen) continue; stamp[p]=gen; cand[M++]=(int)x; }
    int m=M-(lo-1); if(m<k) continue; int*c=cand+(lo-1);
    memset(uses,0,sizeof(int)*m); int made=0;
    while(made<30){
      int no=0;
      if(balanced){ for(int u=0;u<cap;u++) for(int j=0;j<m;j++) if(uses[j]==u) ord[no++]=j; }
      else for(int j=0;j<m;j++) if(uses[j]<cap) ord[no++]=j;
      if(no<k) break; int found=0; int S[8], Sj[8];
      for(int start=0; start<=no-k && !found; start++){
        int sz=1; Sj[0]=ord[start]; S[0]=c[ord[start]];
        for(int t=start+1;t<no && sz<k;t++){ int x=c[ord[t]]; int ok=1; int newgame=1; for(int q=0;q<sz;q++) if(D->game[S[q]]==D->game[x]) newgame=0;
          int a=S[0], opp = D->game[x]==D->game[a] && D->team[x]!=D->team[a], mate=D->team[x]==D->team[a];
          switch(comp){
            case 1: ok=newgame; break;
            case 2: ok = sz==1 ? opp : newgame; break;
            case 3: if(sz&1){ int z=S[sz-1]; ok = D->game[x]==D->game[z] && D->team[x]!=D->team[z]; } else ok=newgame; break;
            case 4: ok = sz==1 ? mate : newgame; break;
            case 5: ok=newgame; if(ok && sz==k-1){ int same=1; for(int q=0;q<sz;q++) if(D->side[S[q]]!=D->side[S[0]]) same=0; if(same && D->side[x]==D->side[S[0]]) ok=0; } break;
            case 6: ok = sz==1 ? (mate && D->side[x]!=D->side[a]) : newgame; break;
            case 7: ok=newgame; for(int q=0;q<sz;q++) if(D->prop[S[q]]==D->prop[x]) ok=0; break;
            case 8: ok = sz==1 ? (opp && D->side[x]==D->side[a]) : newgame; break;
            default: break; }
          if(ok){ Sj[sz]=ord[t]; S[sz++]=x; } }
        if(sz<k) continue;
        int two=0; for(int q=1;q<k;q++) if(D->team[S[q]]!=D->team[S[0]]) two=1; if(!two) continue;
        int dup=0; for(int s=ns-made;s<ns && !dup;s++){ int same=0; for(int q=0;q<k;q++) for(int z=0;z<k;z++) if(slips[s*6+q]==S[z]) same++; if(same==k) dup=1; }
        if(dup) continue; found=1; }
      if(!found) break;
      for(int q=0;q<k;q++){ slips[ns*6+q]=S[q]; uses[Sj[q]]++; } sday[ns]=d; sidx[ns]=made; ns++; made++; }
  }
  return ns;
}

/* prof[nw][4][7][3], cnt[4][7][3], days[4][7][3], daily[4][7][ndays] (profit of world wl[0]), dcnt same */
void evaluate(const Data*D,const Rules*R,const int*slips,const int*sday,const int*sidx,int ns,int k,int app,const int*wl,int nw,
              double*prof,int*cnt,int*days,double*daily,int*dcnt){
  static const int NG[7]={1,3,6,10,15,20,30};
  memset(prof,0,sizeof(double)*nw*4*7*3); memset(cnt,0,sizeof(int)*4*7*3); memset(days,0,sizeof(int)*4*7*3);
  memset(daily,0,sizeof(double)*4*7*D->ndays); memset(dcnt,0,sizeof(int)*4*7*D->ndays);
  int nst = app==2?4:2;
  for(int s=0;s<ns;s++){ int d=sday[s], per=D->period[d], ix=sidx[s];
    for(int st=0;st<nst;st++){
      for(int wi=0;wi<nw;wi++){ double p=payout(D,R,app,st,k,slips+s*6,wl[wi]); if(p<0) break; double pr=p-1;
        for(int g=0;g<7;g++) if(ix<NG[g]){ prof[((wi*4+st)*7+g)*3+per]+=pr;
            if(wi==0){ cnt[(st*7+g)*3+per]++; int z=(st*7+g)*D->ndays+d; if(!dcnt[z]) days[(st*7+g)*3+per]++; dcnt[z]++; daily[z]+=pr; } } } } }
}
'''

open('/tmp/x_slip.c', 'w').write(CSRC)
subprocess.check_call(['gcc', '-O3', '-shared', '-fPIC', '-o', '/tmp/x_slip.so', '/tmp/x_slip.c', '-lm'])
LIB = ctypes.CDLL('/tmp/x_slip.so')


def P(a):
    return a.ctypes.data_as(ctypes.c_void_p)


class CData(ctypes.Structure):
    _fields_ = [(n, ctypes.c_void_p) for n in ['day', 'player', 'team', 'game', 'prop', 'side', 'ltype', 'voided', 'mult', 'won', 'bits']] + \
               [('ndays', ctypes.c_int), ('period', ctypes.c_void_p)]


d8 = ctypes.c_double * 8


class CRules(ctypes.Structure):
    _fields_ = [('pw', d8), ('fx', d8 * 8), ('psg', d8), ('fsg', d8 * 8), ('a', d8), ('b', d8), ('nfa', (ctypes.c_int * 4) * 8),
                ('fax', ((ctypes.c_double * 64) * 4) * 8), ('fay', ((ctypes.c_double * 64) * 4) * 8), ('udp2', ctypes.c_double), ('udf', d8 * 8),
                ('slb', d8), ('slev', d8), ('sla', d8), ('slbb', d8), ('slpa', d8), ('slpf', d8 * 8), ('btp', d8), ('btf', d8 * 8), ('btpl', d8), ('btfl', d8 * 8)]


def q(sql):
    for attempt in range(3):
        try:
            buf = io.BytesIO()
            with psycopg.connect(DSN) as c, c.cursor() as cur:
                with cur.copy(f'COPY ({sql}) TO STDOUT WITH (FORMAT csv, HEADER true)') as cp:
                    for chunk in cp:
                        buf.write(chunk)
            buf.seek(0)
            d = pd.read_csv(buf, dtype={'pid': str, 'player_id': str}, low_memory=False)
            for c_ in d.columns:
                if d[c_].dtype == 'float64' and c_ not in ('line', 'cline', 'pt'):
                    d[c_] = d[c_].astype('float32')
            if 'game_date' in d:
                d['game_date'] = d.game_date.astype(str).str[:10]
            if 'line' in d:
                d['line'] = d.line.astype(float).round(2)
            return d
        except psycopg.OperationalError as e:
            log('retry', type(e).__name__)
            time.sleep(20)
    raise RuntimeError('query failed')


def months(a, b):
    d, end = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    while d <= end:
        n = (d.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
        yield d.isoformat(), min(n - dt.timedelta(days=1), end).isoformat()
        d = n


def load_rules():
    R = CRules()
    rj = {}
    with psycopg.connect(DSN) as c:
        for k_, v in c.execute("select rule_key, rule_json from nba_config.pp_slip_rules"):
            rj[k_] = v if isinstance(v, dict) else json.loads(v)
    for k_, v in {2: 3, 3: 6, 4: 10, 5: 20, 6: 37.5}.items():
        R.pw[k_] = v
    for (k_, h), v in {(2, 2): 2, (2, 1): .5, (3, 3): 3, (3, 2): 1, (4, 4): 6, (4, 3): 1.5, (5, 5): 10, (5, 4): 2, (5, 3): .4, (6, 6): 25, (6, 5): 2, (6, 4): .4}.items():
        R.fx[k_][h] = v
    for n, v in rj['power_alt_v3'].items():
        if n.isdigit():
            R.a[int(n)], R.b[int(n)] = float(v['a']), float(v['b'])
    for n, v in rj['power_same_game_v3'].items():
        if n.isdigit():
            R.psg[int(n)] = float(v)
    for n, t in rj['flex_same_game_v3'].items():
        if n.isdigit():
            for h, x in t.items():
                if h.isdigit():
                    R.fsg[int(n)][int(h)] = float(x)
    for n, t in rj['flex_alt_tiers']['tiers'].items():
        for m_, pts in t.items():
            pts = pts[:64]
            R.nfa[int(n)][int(m_)] = len(pts)
            for i, (x, y) in enumerate(pts):
                R.fax[int(n)][int(m_)][i], R.fay[int(n)][int(m_)][i] = float(x), float(y)
    R.udp2 = 3.5
    for (k_, h), v in {(3, 3): 3.25, (3, 2): 1.09, (4, 4): 7.2, (4, 3): 1.4, (5, 5): 10, (5, 4): 2.5, (6, 6): 25, (6, 5): 2.6, (6, 4): .25}.items():
        R.udf[k_][h] = v
    for k_, v in {2: 1.0, 3: 1.0797, 4: 1.04, 5: 1.123, 6: 1.12}.items():
        R.slb[k_] = v
    for k_, ev, a, b in ((3, 1.0011, .3341, 0), (4, 1.0801, .2698, 0), (5, 1.1461, .3266, .0723), (6, 1.1969, .1995, .0402)):
        R.slev[k_], R.sla[k_], R.slbb[k_] = ev, a, b
    for k_, v in {2: 3, 3: 6, 4: 10, 5: 20, 6: 35}.items():
        R.slpa[k_], R.btp[k_] = v, v
    for (k_, h), v in {(2, 2): 2, (2, 1): .5, (3, 3): 3, (3, 2): 1, (4, 4): 5, (4, 3): 1.5, (5, 5): 10, (5, 4): 2, (6, 6): 20, (6, 5): 2.5}.items():
        R.slpf[k_][h] = v
    for k_, v in {2: 2.75, 3: 5.5, 4: 9, 5: 18, 6: 31.5}.items():
        R.btpl[k_] = v
    for k_, t in {2: {1: .5, 2: 2}, 3: {2: 1, 3: 3}, 4: {3: 1.5, 4: 6}, 5: {3: .4, 4: 2, 5: 10}, 6: {4: 1, 5: 1.5, 6: 20}}.items():
        for h, v in t.items():
            R.btf[k_][h] = v
    for k_, t in {2: {1: .5, 2: 1.75}, 3: {2: 1, 3: 2.75}, 4: {3: 1.25, 4: 5.5}, 5: {3: .25, 4: 1.75, 5: 9}, 6: {4: 1, 5: 1.25, 6: 18}}.items():
        for h, v in t.items():
            R.btfl[k_][h] = v
    return R


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?', '', s)
    return re.sub(r'[^a-z0-9]', '', s)


PROP2MKT = {'points': 'player_points', 'rebounds': 'player_rebounds', 'assists': 'player_assists', 'threes_made': 'player_threes',
            'steals': 'player_steals', 'blocks': 'player_blocks', 'turnovers': 'player_turnovers', 'stocks': 'player_blocks_steals',
            'pra': 'player_points_rebounds_assists', 'pts_reb': 'player_points_rebounds', 'pts_ast': 'player_points_assists',
            'reb_ast': 'player_rebounds_assists', 'points_q1': 'player_points_q1', 'rebounds_q1': 'player_rebounds_q1',
            'assists_q1': 'player_assists_q1', 'points_h1': 'player_points_h1', 'pra_h1': 'player_1h_pts_+_rebs_+_asts',
            'fantasy_score': 'player_fantasy_points', 'double_double': 'player_to_record_a_double_double', 'triple_double': 'triple_double'}
NAMES = dict(zip('Atlanta Hawks|Boston Celtics|Brooklyn Nets|Charlotte Hornets|Chicago Bulls|Cleveland Cavaliers|Dallas Mavericks|Denver Nuggets|Detroit Pistons|Golden State Warriors|Houston Rockets|Indiana Pacers|Los Angeles Clippers|Los Angeles Lakers|Memphis Grizzlies|Miami Heat|Milwaukee Bucks|Minnesota Timberwolves|New Orleans Pelicans|New York Knicks|Oklahoma City Thunder|Orlando Magic|Philadelphia 76ers|Phoenix Suns|Portland Trail Blazers|Sacramento Kings|San Antonio Spurs|Toronto Raptors|Utah Jazz|Washington Wizards'.split('|'),
                 'ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAS TOR UTA WAS'.split()))
COLS = 'hit_prob,score_certified,hit_rate_est,hit_rate_d,roi,roi_floor,score_roi,mult,sample_n'
PID = "regexp_replace(player_id,'^nba_','') pid"


def cat(parts):
    return pd.concat([d for d in parts if len(d)] or [parts[0]], ignore_index=True)


def load_season(a, b, gl, STATM):
    bd, g = [], []
    for x, y in months(a, b):
        bd.append(q(f"select game_date,app,{PID},prop,line::float8 line,side,line_type,{COLS} from nba_score.board_roi where game_date between '{x}' and '{y}'"))
        g.append(q(f"select game_date,app,{PID},prop,line::float8 line,side,line_type,won::int won,0 src from nba_research.legs_graded where game_date between '{x}' and '{y}'"))
        g.append(q(f"select game_date,app,{PID},prop,line::float8 line,side,line_type,case when coalesce(voided,false) then null else won::int end won,1 src from nba_research.legs_graded_live where game_date between '{x}' and '{y}'"))
    bd = cat(bd)
    g = cat(g).sort_values('src', kind='stable').drop_duplicates(['app', 'line_type'] + KEY)
    U = bd.drop_duplicates(['app', 'line_type'] + KEY).merge(g.drop(columns='src'), on=['app', 'line_type'] + KEY, how='left')
    U = U[U.game_date.isin(set(g.game_date))]
    del bd, g
    log(a, 'universe', len(U), U.groupby('app').size().to_dict())
    inj = q(f"select game_date,player_name,status from nba_research.x_online_inj_t where anchor='P3' and game_date between '{a}' and '{b}' and status in ('Out','Doubtful')")
    pl = q('select player_id, full_name from nba_ref.players')
    pl['pid'] = pl.player_id.astype(str).str.replace('^nba_', '', regex=True)
    nm = dict(zip(pl.pid, pl.full_name.map(norm)))
    U['nm'] = U.pid.map(nm)
    if len(inj):
        inj['nm'] = inj.player_name.map(lambda s: norm(' '.join(reversed([p.strip() for p in str(s).split(',', 1)]))))
        inj = inj[['game_date', 'nm']].drop_duplicates().assign(out=1)
        U = U.merge(inj, on=['game_date', 'nm'], how='left')
        log('injury removed', int(U.out.notna().sum()))
        U = U[U.out.isna()].drop(columns='out')
    U['mk'] = U['prop'].map(PROP2MKT)
    fl = []
    for x, y in months(a, b):
        fl.append(q(f"select distinct on (game_date,player,base_market,line) game_date,player,base_market mk,line::float8 line,(coalesce(prediction_market::text,'f') in ('t','true','1') or coalesce(hide::text,'f') in ('t','true','1'))::int flag from nba_market.ud_line_flags where game_date between '{x}' and '{y}' order by game_date,player,base_market,line,fetched_at desc"))
    fl = cat(fl)
    if len(fl):
        fl['nm'] = fl.player.map(norm)
        fl = fl[fl.flag == 1][['game_date', 'nm', 'mk', 'line']].drop_duplicates().assign(flag=1)
        U = U.merge(fl, on=['game_date', 'nm', 'mk', 'line'], how='left')
        drop = (U.app == 'underdog') & (U.flag == 1)
        log('UD flagged legs removed', int(drop.sum()), 'of', int((U.app == 'underdog').sum()))
        U = U[~drop].drop(columns='flag')
    for sql, cols in (("nba_score.final_hp_all", ['baseline_hp', 'final_hp', 'score', 'confidence', 'edge', 'c_quality', 'c_market']),
                      ("nba_score.board_true_hp", ['true_hp', 'market_hp', 'true_score', 'true_edge'])):
        parts = []
        for x, y in months(a, b):
            parts.append(q(f"select game_date,{PID},prop,line::float8 line,side,{','.join(cols)} from {sql} where game_date between '{x}' and '{y}'"))
        f = cat(parts).drop_duplicates(KEY)
        for c_ in cols:
            f[c_] = pd.to_numeric(f[c_], errors='coerce').astype('float32')
        U = U.merge(f, on=KEY, how='left')
        del f, parts
        log('joined', sql)
    mc = []
    for x, y in months(a, b):
        mc.append(q(f"select game_date,player,market_key,line::float8 cline,books,p_over_mean from nba_market.market_consensus where snapshot_label='window' and game_date between '{x}' and '{y}'"))
    mc = cat(mc)
    mc['nm'] = mc.player.map(norm)
    mc['mk'] = mc.market_key.astype(str).str.replace('_alternate$', '', regex=True)
    mc = mc.sort_values('books', ascending=False).drop_duplicates(['game_date', 'nm', 'mk'])
    U = U.merge(mc[['game_date', 'nm', 'mk', 'cline', 'books', 'p_over_mean']], on=['game_date', 'nm', 'mk'], how='left')
    over = U.side == 'Over'
    U['cline'] = U.cline.astype(float)
    U['p_over_mean'] = U.p_over_mean.astype('float32')
    U['mktp'] = np.where((U.cline - U.line).abs() < .01, np.where(over, U.p_over_mean, 1 - U.p_over_mean), np.nan).astype('float32')
    U['linediff'] = (np.where(over, U.cline - U.line, U.line - U.cline) / np.maximum(U.line, 1)).astype('float32')
    del mc
    gm = q(f"select game_date,home_team,away_team,market,outcome,percentile_cont(0.5) within group (order by point) pt from nba_market.game_lines_snapshots where snapshot_label='morning' and market in ('spreads','totals') and game_date between '{a}' and '{b}' group by 1,2,3,4,5")
    ctx = []
    for r in gm.itertuples():
        if r.market == 'spreads' and r.outcome in NAMES:
            ctx.append((r.game_date, NAMES[r.outcome], r.pt, np.nan))
        elif r.market == 'totals' and r.outcome == 'Over':
            ctx += [(r.game_date, NAMES[t], np.nan, r.pt) for t in (r.home_team, r.away_team) if t in NAMES]
    ctx = pd.DataFrame(ctx, columns=['game_date', 'ab', 'spread', 'total']).groupby(['game_date', 'ab']).first().reset_index()
    # team / opponent: the player's latest game on or before the date (team identity is known pre-game)
    t = gl[['pid', 'd', 'team_id', 'matchup', 'game_date']].sort_values('d')
    U['d'] = (pd.to_datetime(U.game_date) - pd.Timestamp('2023-01-01')).dt.days.astype('int64')
    U = U.sort_values('d', kind='stable').reset_index(drop=True)
    U = pd.merge_asof(U, t[['pid', 'd', 'team_id']], on='d', by='pid', direction='backward')
    sched = {}
    for r in t.itertuples():
        m = str(r.matchup)
        sched[(r.game_date, r.team_id)] = (m[:3], m[-3:], 'vs' in m)
    info = [sched.get(k_, (None, None, None)) for k_ in zip(U.game_date, U.team_id)]
    U['ab'] = [i[0] for i in info]
    U['game'] = ['|'.join(sorted(i[:2])) if i[0] else f'?{p}' for i, p in zip(info, U.pid)]
    U['team'] = U.team_id.fillna('?' + U.pid)
    U['opp'] = [i[1] for i in info]
    U['home'] = np.array([np.nan if i[2] is None else float(i[2]) for i in info], 'float32')
    U = U.merge(ctx, on=['game_date', 'ab'], how='left')
    U['spread'] = U.spread.astype('float32')
    U['total'] = U.total.astype('float32')
    # trailings, strictly prior games
    gd, gmin = gl.d.to_numpy(), gl['min'].to_numpy(float)
    grng = {p: (int(i.min()), int(i.max()) + 1) for p, i in gl.groupby('pid').indices.items()}
    N = len(U)
    TR = {k_: np.full(N, np.nan, 'float32') for k_ in ['tr5', 'tr10', 'tr20', 'trz10', 'trz20', 'min5', 'mintrend', 'rest']}
    lines, ov, ud = U.line.to_numpy(float), (U.side.to_numpy() == 'Over'), U.d.to_numpy()
    for (pid, prop), idx in U.groupby(['pid', 'prop'], sort=False).indices.items():
        if pid not in grng or prop not in STATM:
            continue
        lo, hi = grng[pid]
        dd, st = gd[lo:hi], STATM[prop][lo:hi]
        pos = np.searchsorted(dd, ud[idx], 'left')
        sign = np.where(ov[idx], 1.0, -1.0)[:, None]
        cols = pos[:, None] - np.arange(1, 21)[None, :]
        val = np.where(cols >= 0, st[np.clip(cols, 0, None)], np.nan)
        diff = (val - lines[idx][:, None]) * sign
        for k_ in (5, 10, 20):
            dk = diff[:, :k_]
            cnt = (cols[:, :k_] >= 0).sum(1)
            okk = cnt >= 5
            with np.errstate(invalid='ignore'):
                TR[f'tr{k_}'][idx] = np.where(okk, (dk > 0).sum(1) / np.maximum(cnt, 1), np.nan)
            if k_ > 5:
                mean = np.nansum(dk, 1) / np.maximum(cnt, 1)
                sd = np.sqrt(np.nansum((dk - mean[:, None]) ** 2, 1) / np.maximum(cnt - 1, 1))
                TR[f'trz{k_}'][idx] = np.where(okk, mean / np.maximum(sd, .5), np.nan)
        mins = np.where(cols >= 0, gmin[lo:hi][np.clip(cols, 0, None)], 0)
        m5 = mins[:, :5].sum(1) / np.clip(pos, 1, 5)
        m20 = mins.sum(1) / np.clip(pos, 1, 20)
        TR['min5'][idx] = np.where(pos >= 3, m5, np.nan)
        TR['mintrend'][idx] = np.where(pos >= 6, m5 - m20, np.nan)
        TR['rest'][idx] = np.where(pos >= 1, ud[idx] - dd[np.clip(pos - 1, 0, None)], np.nan)
    for k_, v in TR.items():
        U[k_] = v
    log('trailings done')
    # opponent softness for this prop: opponent's allowed total over its prior 20 games, ranked within prop-day
    g2 = gl[['game_date', 'd', 'matchup']].copy()
    g2['def'] = g2.matchup.astype(str).str[-3:]
    U['oppallow'] = np.nan
    for prop, st in STATM.items():
        m_ = (U['prop'] == prop).to_numpy()
        if not m_.any():
            continue
        tot = g2.assign(v=st).groupby(['def', 'd']).v.sum().reset_index().sort_values('d')
        tot['oa'] = tot.groupby('def').v.transform(lambda s: s.shift(1).rolling(20, min_periods=5).mean())
        tot = tot.dropna(subset=['oa']).rename(columns={'def': 'opp'})[['opp', 'd', 'oa']]
        sub = U.loc[m_, ['opp', 'd']].copy()
        sub['_i'] = sub.index
        sub = sub.dropna().sort_values('d')
        if len(sub) and len(tot):
            j = pd.merge_asof(sub, tot, on='d', by='opp', direction='backward', allow_exact_matches=True)
            U.loc[j['_i'].to_numpy(), 'oppallow'] = j.oa.to_numpy()
    U['opprank'] = U.groupby(['d', 'prop']).oppallow.rank(pct=True).astype('float32')
    U.loc[U.side == 'Under', 'opprank'] = 1 - U.loc[U.side == 'Under', 'opprank']
    return U.drop(columns=['nm', 'mk', 'cline', 'team_id', 'ab', 'opp', 'oppallow', 'p_over_mean'], errors='ignore')


BINS = np.array([0, .35, .4, .45, .48, .5, .52, .54, .57, .6, .65, .7, .8, 1.01])


def derive(U, table):
    """Sleeper / Fliff prices for seasons without their boards: median native multiplier by (prop, side, hit_prob bin)"""
    src = U[(U.line_type == 'regular') & U.app.isin(['prizepicks', 'underdog'])].sort_values('app', kind='stable').drop_duplicates(KEY)
    out = []
    for app, (t1, t2) in table.items():
        d = src.copy()
        b = np.digitize(d.hit_prob, BINS)
        a = t1.reindex(pd.MultiIndex.from_arrays([d['prop'], d.side, b])).to_numpy()
        c = t2.reindex(pd.MultiIndex.from_arrays([d.side, b])).to_numpy()
        d['mult'] = np.where(np.isnan(a), c, a).astype('float32')
        d = d[d['mult'].notna()]
        d['app'] = app
        out.append(d)
    return out


def price_table(U):
    t = {}
    for app in ('sleeper', 'fliff'):
        n = U[U.app == app][['prop', 'side', 'hit_prob', 'mult']].copy()
        n['b'] = np.digitize(n.hit_prob, BINS)
        t[app] = (n.groupby(['prop', 'side', 'b'])['mult'].median(), n.groupby(['side', 'b'])['mult'].median())
    return t


METRICS = ['hit_prob', 'score_certified', 'hit_rate_est', 'hit_rate_d', 'roi', 'roi_floor', 'score_roi', 'baseline_hp', 'final_hp', 'score',
           'confidence', 'edge', 'true_hp', 'market_hp', 'true_score', 'true_edge', 'ev_hit_prob', 'ev_hit_rate_est', 'ev_final_hp',
           'ev_baseline_hp', 'ev_true_hp', 'tr10', 'tr20', 'trz10', 'trz20', 'blend_est_tr20', 'blend_hp_mkt', 'mktp', 'linediff', 'opprank', 'mult', 'neg_mult']


def atom_list(A, filt=True):
    at = []

    def add(n, v):
        v = np.asarray(v, bool)
        if len(at) < 128 and (not filt or .03 < v.mean() < .97):
            at.append((n, v))
    for c, ts in (('hit_prob', (.5, .545, .57, .6, .65)), ('hit_rate_est', (.5, .545, .57, .6, .65)), ('final_hp', (.52, .57, .62)),
                  ('baseline_hp', (.52, .57, .62)), ('true_hp', (.54, .58)), ('mktp', (.52, .55, .58))):
        for t in ts:
            add(f'{c}>={t}', A[c] >= t)
    for c, ts in (('tr5', (.6, .8)), ('tr10', (.5, .6, .7, .8)), ('tr20', (.5, .55, .6, .65))):
        for t in ts:
            add(f'{c}>={t}', A[c] >= t - 1e-6)
    add('tr10<=0.4', A.tr10 <= .4)
    for c in ('trz10', 'trz20'):
        add(f'{c}>0', A[c] > 0)
        add(f'{c}>0.35', A[c] > .35)
    add('ev>1.0', A.ev_final_hp > 1.0)
    add('ev_est>1.05', A.ev_hit_rate_est > 1.05)
    add('roi>0', A.roi > 0)
    add('roi>0.08', A.roi > .08)
    add('roi_floor>0', A.roi_floor > 0)
    add('true_edge>0', A.true_edge > 0)
    add('edge>0', A.edge > 0)
    add('linediff>0', A.linediff > 0)
    add('linediff>=0', A.linediff >= 0)
    add('linediff<0', A.linediff < 0)
    add('books>=5', A.books >= 5)
    add('confidence>=0.9', A.confidence >= .9)
    add('opp_helps', A.opprank >= .66)
    add('opp_not_hurting', A.opprank >= .33)
    add('home', A.home == 1)
    add('away', A.home == 0)
    add('b2b', A.rest == 1)
    add('rested(>=2)', A.rest >= 2)
    add('not_returning(rest<=4)', A.rest <= 4)
    add('min5>=30', A.min5 >= 30)
    add('min5>=24', A.min5 >= 24)
    add('min5<24', A.min5 < 24)
    add('min_up', A.mintrend > 1.5)
    add('min_stable', A.mintrend.abs() <= 3)
    add('min_down', A.mintrend < -1.5)
    add('spread_close', A.spread.abs() <= 5)
    add('spread_big', A.spread.abs() >= 9)
    add('fav', A.spread < 0)
    add('dog', A.spread > 0)
    add('total_hi', A.total >= 232)
    add('total_lo', A.total <= 225)
    add('line<=2.5', A.line <= 2.5)
    add('line>=10', A.line >= 10)
    add('factor<0.9', A['mult'] < 1.6)
    add('factor>1.1', A['mult'] > 1.96)
    add('factor>1.4', A['mult'] > 2.5)
    add('slate>=8', A.slate >= 8)
    add('slate<=5', A.slate <= 5)
    return at


def prepare(A, app, worlds_rng=None, atoms_ref=None):
    A = A.reset_index(drop=True)
    for c in ['hit_prob', 'hit_rate_est', 'final_hp', 'baseline_hp', 'true_hp']:
        A[f'ev_{c}'] = (A[c] * A['mult']).astype('float32')
    A['blend_est_tr20'] = (A.hit_rate_est + A.tr20) / 2
    A['blend_hp_mkt'] = (A.final_hp + A.mktp) / 2
    A['neg_mult'] = -A['mult']
    day, days = pd.factorize(A.game_date, sort=True)
    game = pd.factorize(A.game)[0]
    A['slate'] = pd.Series(game).groupby(day).transform('nunique').to_numpy()
    n = len(A)
    lts = ['regular'] + sorted(set(A.line_type) - {'regular'})
    ltype = A.line_type.map({l: i for i, l in enumerate(lts)}).to_numpy('uint8')
    props = sorted(A['prop'].unique())[:63]
    prop = A['prop'].map({p: i for i, p in enumerate(props)}).fillna(63).to_numpy('int32')
    side = (A.side.to_numpy() == 'Over').astype('uint8')
    void = A.won.isna().to_numpy().astype('uint8')
    mult = np.nan_to_num(A['mult'].to_numpy('float32'), nan=1.7857).astype('float32')
    won0 = (A.won.fillna(0).to_numpy() > 0.5).astype('uint16')
    won = won0.copy()
    if worlds_rng is not None:
        gi = np.flatnonzero(void == 0)
        g1 = (day * 16 + ltype)[gi]
        mb = np.round(np.log(mult) * 8).astype(int)
        g2 = pd.factorize(pd.MultiIndex.from_arrays([day[gi], ltype[gi], side[gi], prop[gi], mb[gi]]))[0]
        for w in range(1, NWORLD):
            g = g1 if w <= 5 else g2
            order = np.lexsort((worlds_rng.random(len(gi)), g))
            base = np.argsort(g, kind='stable')
            v = np.empty(len(gi), 'uint16')
            v[base] = won0[gi][order]
            won[gi] |= (v << w).astype('uint16')
    if atoms_ref is None:
        atoms = atom_list(A)
    else:
        have = dict(atom_list(A, False))
        atoms = [(nm_, have[nm_]) for nm_ in atoms_ref]
    bits = np.zeros((n, 2), 'uint64')
    for i, (_, v) in enumerate(atoms):
        bits[:, i // 64] |= v.astype('uint64') << np.uint64(i % 64)
    mmdd = pd.Series(days).str[5:].to_numpy()
    period = np.where((mmdd >= '10-01') & (mmdd < '11-09'), 0, np.where((mmdd >= '11-09') & (mmdd <= '11-30'), 1, 2)).astype('uint8')
    arr = dict(day=day.astype('int32'), player=pd.factorize(A.pid)[0].astype('int32'), team=pd.factorize(A.team)[0].astype('int32'),
               game=game.astype('int32'), prop=prop, side=side, ltype=ltype, voided=void, mult=mult, won=won, bits=np.ascontiguousarray(bits), period=period)
    cd = CData(ndays=len(days), **{k_: P(v) for k_, v in arr.items()})
    orders = {}
    tie = A.hit_prob.fillna(0).to_numpy()
    for m in METRICS:
        x = A[m].to_numpy(float)
        ii = np.flatnonzero(~np.isnan(x))
        if len(ii) < 500:
            continue
        orders[m] = np.ascontiguousarray(ii[np.lexsort((-mult[ii], -tie[ii], -x[ii], day[ii]))], 'int64')
    return dict(app=APPS.index(app), arr=arr, cd=cd, orders=orders, lts=lts, props=props, atoms=[a for a, _ in atoms], days=list(days), n=n)


PROPGROUPS = {'bigs': ['pra', 'pts_reb', 'pts_ast', 'reb_ast'], 'core': ['points', 'rebounds', 'assists'], 'defense': ['steals', 'blocks', 'stocks', 'turnovers'],
              'noPTS': ['rebounds', 'assists', 'threes_made', 'steals', 'blocks', 'stocks', 'turnovers', 'reb_ast'], 'low_count': ['threes_made', 'steals', 'blocks', 'stocks', 'turnovers'],
              'rebfam': ['rebounds', 'pts_reb', 'reb_ast'], 'astfam': ['assists', 'pts_ast', 'reb_ast'], 'ptsfam': ['points', 'pra', 'pts_reb', 'pts_ast']}
BANDS = [(1, 2), (1, 3), (1, 4), (1, 5), (1, 6), (1, 8), (1, 10), (1, 12), (1, 15), (1, 20), (1, 30), (1, 45), (1, 70), (1, 200),
         (2, 6), (3, 10), (4, 12), (5, 15), (6, 20), (8, 25), (11, 30), (16, 40), (21, 60)]
STYLES = [(1, 0), (2, 1), (3, 1), (3, 0), (4, 0), (8, 0), (12, 0)]
COMPS = [0, 1, 2, 3, 4, 5, 6, 7, 8]
COMPNAME = ['any', 'all_diff_games', 'one_opp_pair', 'stacked_opp_pairs', 'teammate_pair', 'mixed_over_under', 'teammates_opposite_sides', 'all_diff_props', 'opp_pair_same_side']
STRUCT = {0: ['power', 'flex'], 1: ['power', 'flex'], 2: ['max_mapped', 'flex_mapped', 'allin_published', 'classic_published'], 3: ['power', 'flex_PPproxy'], 4: ['perfect', 'dynamic']}


def space(D):
    cnt = pd.Series(D['arr']['prop']).value_counts()
    props = [(D['props'][i],) for i, c in cnt.items() if c > .004 * D['n'] and i < 63]
    groups = [('ALL', tuple(D['props']))] + [(p[0], p) for p in props] + [(k_, tuple(v)) for k_, v in PROPGROUPS.items()]
    lts = D['lts']
    ltsets = [(l,) for l in lts]
    if len(lts) > 1:
        ltsets += [tuple(lts)] + [(lts[0], l) for l in lts[1:]] + ([tuple(lts[1:])] if len(lts) > 2 else [])
    return dict(groups=dict(groups), gnames=[g for g, _ in groups], ltsets=ltsets, sides=['both', 'Under', 'Over'], metrics=list(D['orders']), na=len(D['atoms']))


def rand_spec(S, r):
    g = r.random()
    na = S['na']
    gates = () if g < .22 else (r.randrange(na),) if g < .68 else tuple(sorted(r.sample(range(na), 2))) if g < .93 else tuple(sorted(r.sample(range(na), 3)))
    group = 'ALL' if r.random() < .45 else r.choice(S['gnames'])
    return (r.choice(S['ltsets']), r.choices(S['sides'], [4, 4, 2])[0], group, r.choice(S['metrics']), gates, r.choice(BANDS),
            r.choices(COMPS, [30, 16, 9, 7, 7, 9, 5, 9, 8])[0], r.choice(STYLES), r.choices([2, 3, 4, 5, 6], [2, 3, 3, 2.5, 2.5])[0])


def mutate(s, S, r):
    s = list(s)
    for _ in range(1 if r.random() < .7 else 2):
        i = r.randrange(9)
        if i == 4:
            g = list(s[4])
            u = r.random()
            if g and u < .3:
                g.pop(r.randrange(len(g)))
            elif g and u < .65:
                g[r.randrange(len(g))] = r.randrange(S['na'])
            elif len(g) < 4:
                g.append(r.randrange(S['na']))
            s[4] = tuple(sorted(set(g)))
        elif i == 5:
            j = BANDS.index(s[5]) if s[5] in BANDS else 3
            s[5] = BANDS[max(0, min(len(BANDS) - 1, j + r.choice([-3, -2, -1, 1, 2, 3])))]
        else:
            s[i] = rand_spec(S, r)[i]
    return tuple(s)


G = {}
RULES = None


def run_one(D, S, spec, worlds, want_daily=False):
    lt, side, group, metric, gates, band, comp, (cap, bal), k = spec
    order = D['orders'].get(metric)
    if order is None:
        return None
    ltmask = sum(1 << D['lts'].index(l) for l in lt)
    sidemask = 3 if side == 'both' else 2 if side == 'Over' else 1
    pm = 0
    for p in S['groups'][group]:
        if p in D['props']:
            pm |= 1 << D['props'].index(p)
    req = [0, 0]
    for g in gates:
        req[g // 64] |= 1 << (g % 64)
    nd = D['cd'].ndays
    slips = np.zeros((nd * 30, 6), 'int32')
    sday = np.zeros(nd * 30, 'int32')
    sidx = np.zeros(nd * 30, 'int32')
    ns = LIB.build(ctypes.byref(D['cd']), P(order), ctypes.c_int64(len(order)), ltmask, sidemask, ctypes.c_uint64(pm), ctypes.c_uint64(req[0]), ctypes.c_uint64(req[1]),
                   band[0], band[1], comp, cap, bal, k, D['app'], P(slips), P(sday), P(sidx))
    if ns < 15:
        return None
    wl = np.array(worlds, 'int32')
    prof = np.zeros((len(worlds), 4, 7, 3))
    cnt = np.zeros((4, 7, 3), 'int32')
    days = np.zeros((4, 7, 3), 'int32')
    daily = np.zeros((4, 7, nd))
    dcnt = np.zeros((4, 7, nd), 'int32')
    LIB.evaluate(ctypes.byref(D['cd']), ctypes.byref(RULES), P(slips), P(sday), P(sidx), ns, k, D['app'], P(wl), len(worlds), P(prof), P(cnt), P(days), P(daily), P(dcnt))
    extra = (daily, dcnt, slips[:ns], sday[:ns], sidx[:ns]) if want_daily else None
    return prof, cnt, days, extra


def screen_batch(job):
    app, worlds, specs, holdout = job
    D = G[app]
    S = D['space']
    out = {w: [] for w in worlds}
    hold = {w: np.zeros(5) for w in worlds}
    tested = 0
    for spec in specs:
        res = run_one(D, S, spec, worlds)
        if res is None:
            continue
        prof, cnt, days, _ = res
        nA = cnt[..., 0]
        nB = cnt[..., 1] + cnt[..., 2]
        vol = (nA >= 15) & (days[..., 0] >= 8) & (nB >= 30) & (days[..., 1] + days[..., 2] >= 15)
        if not vol.any():
            continue
        dupN = np.zeros_like(vol)
        dupN[:, 1:] = (cnt[:, 1:] == cnt[:, :-1]).all(-1)      # a larger N that adds no slip is not another strategy
        vol &= ~dupN
        tested += int(vol.sum())
        with np.errstate(invalid='ignore', divide='ignore'):
            ra = prof[..., 0] / nA
            rb = (prof[..., 1] + prof[..., 2]) / nB
            r1 = prof[..., 1] / cnt[..., 1]
            r2 = prof[..., 2] / cnt[..., 2]
        for wi, w in enumerate(worlds):
            score = np.minimum(ra[wi] - .30, rb[wi] - .45)
            if holdout:
                m = vol & (ra[wi] > .30) & (r1[wi] > .45) & (cnt[..., 1] >= 20) & (cnt[..., 2] >= 20)
                if m.any():
                    hold[w] += [m.sum(), (r2[wi][m] > 0).sum(), (r2[wi][m] > .45).sum(), prof[wi, ..., 2][m].sum(), cnt[..., 2][m].sum()]
            near = vol & (ra[wi] > .20) & (rb[wi] > .20)
            for st, gi in zip(*np.nonzero(near)):
                key = hash((app, int(st), round(float(prof[wi, st, gi, 0]), 3), round(float(prof[wi, st, gi, 1] + prof[wi, st, gi, 2]), 3), int(nA[st, gi]), int(nB[st, gi])))
                out[w].append((key, float(score[st, gi]), spec, int(st), int(gi), float(ra[wi, st, gi]), float(rb[wi, st, gi])))
    return app, out, hold, tested


def describe(app, spec, st, gi):
    lt, side, group, metric, gates, band, comp, (cap, bal), k = spec
    D = G[app]
    return dict(app=app, line_types='+'.join(lt), side=side, props=group, rank_by=metric, gates=' & '.join(D['atoms'][g] for g in gates),
                band=f'{band[0]}-{band[1]}', composition=COMPNAME[comp], exposure=f'cap{cap}{"bal" if bal else ""}', size=k,
                structure=STRUCT[APPS.index(app)][st], max_per_day=NGRID[gi])


def full_metrics(app, spec, st, gi):
    D = G[app]
    prof, cnt, days, ex = run_one(D, D['space'], spec, [0], want_daily=True)
    daily, dcnt, slips, sday, sidx = ex
    m = dcnt[st, gi] > 0
    p, c = daily[st, gi][m], dcnt[st, gi][m]
    cum = np.concatenate([[0], p.cumsum()])
    streak = best = 0
    for v in p:
        streak = streak + 1 if v < 0 else 0
        best = max(best, streak)
    top = np.argsort(-p)[:3]
    nA, n1, n2 = (int(cnt[st, gi, i]) for i in range(3))
    pA, p1, p2 = (float(prof[0, st, gi, i]) for i in range(3))
    use = slips[sidx < NGRID[gi]][:, :spec[8]]
    return dict(slips_A=nA, slips_B=n1 + n2, per_day=round((nA + n1 + n2) / max(len(p), 1), 1), roi_A=pA / nA, roi_B=(p1 + p2) / (n1 + n2),
                roi_B1=p1 / n1 if n1 else np.nan, roi_B2=p2 / n2 if n2 else np.nan, roi_season=(pA + p1 + p2) / (nA + n1 + n2),
                roi_ex_best3=float((p.sum() - p[top].sum()) / max(c.sum() - c[top].sum(), 1)), losing_days_pct=float((p < 0).mean() * 100),
                longest_losing_run=best, max_dd_units=float((np.maximum.accumulate(cum) - cum).max()),
                void_pct=float(D['arr']['voided'][use].mean() * 100), top_player_share=float(pd.Series(D['arr']['player'][use].ravel()).value_counts().iloc[0] / len(use) * 100))


def neighbours(app, spec, st, gi):
    lt, side, group, metric, gates, band, comp, style, k = spec
    D = G[app]
    S = D['space']
    j = BANDS.index(band)
    nb = [(spec, st, g) for g in (gi - 1, gi + 1) if 0 <= g < 7]
    nb += [((lt, side, group, metric, gates, BANDS[b], comp, style, k), st, gi) for b in (j - 2, j - 1, j + 1, j + 2) if 0 <= b < len(BANDS)]
    si = STYLES.index(style)
    nb += [((lt, side, group, metric, gates, band, comp, STYLES[x], k), st, gi) for x in (si - 1, si + 1) if 0 <= x < len(STYLES)]
    nb += [((lt, side, group, metric, gates, band, comp, style, x), st, gi) for x in (k - 1, k + 1) if 2 <= x <= 6]
    nb += [((lt, side, group, metric, tuple(z for z in gates if z != g), band, comp, style, k), st, gi) for g in gates]
    nb += [((lt, side, group, m, gates, band, comp, style, k), st, gi) for m in ('hit_prob', 'hit_rate_est', 'final_hp') if m != metric]
    if comp != 1:
        nb.append(((lt, side, group, metric, gates, band, 1, style, k), st, gi))
    ok = tot = 0
    for s, t, g in nb:
        res = run_one(D, S, s, [0])
        if res is None:
            continue
        prof, cnt = res[0], res[1]
        nA, nB = cnt[t, g, 0], cnt[t, g, 1] + cnt[t, g, 2]
        if nA < 10 or nB < 20:
            continue
        tot += 1
        ok += bool(prof[0, t, g, 0] / nA > .30 and (prof[0, t, g, 1] + prof[0, t, g, 2]) / nB > .45)
    return ok, tot


def finalize_one(job):
    app, spec, st, gi, sc = job
    m = full_metrics(app, spec, st, gi)
    ok, tot = neighbours(app, spec, st, gi)
    return dict(describe(app, spec, st, gi), **m, nb_pass=int(ok), nb_tested=int(tot),
                spec=json.dumps([list(spec[0]), spec[1], spec[2], spec[3], list(spec[4]), list(spec[5]), spec[6], list(spec[7]), spec[8], st, gi]))


def write(name, df, replace=True):
    types = {c: 'double precision' if df[c].dtype.kind == 'f' else 'bigint' if df[c].dtype.kind in 'iu' else 'boolean' if df[c].dtype.kind == 'b' else 'text' for c in df.columns}
    with psycopg.connect(DSN) as con:
        if replace and name != 'x_rerun_bands':
            con.execute(f'DROP TABLE IF EXISTS nba_research.{name}')
        con.execute(f'CREATE TABLE IF NOT EXISTS nba_research.{name} (' + ','.join(f'"{c}" {t}' for c, t in types.items()) + ')')
        for c, t in types.items():
            con.execute(f'ALTER TABLE nba_research.{name} ADD COLUMN IF NOT EXISTS "{c}" {t}')
        if replace and name == 'x_rerun_bands':      # shared table: only my own rows are ever removed
            con.execute("DELETE FROM nba_research.x_rerun_bands WHERE phase LIKE 'season_bar%'")
        with con.cursor() as cur, cur.copy(f'COPY nba_research.{name} ({",".join(chr(34)+c+chr(34) for c in df.columns)}) FROM STDIN WITH (FORMAT csv)') as cp:
            cp.write(df.to_csv(index=False, header=False))
    log('wrote', name, len(df))


def main():
    global RULES
    RULES = load_rules()
    gl = q("select regexp_replace(player_id,'^nba_','') pid, game_date, team_id, matchup, min, pts, reb, ast, fg3m, fg3a, fgm, fga, ftm, fta, oreb, dreb, stl, blk, tov, pf, dd2, td3 from nba_stats.player_game_log where game_date >= '2025-04-01'")
    gl = gl.drop_duplicates(['pid', 'game_date']).sort_values(['pid', 'game_date']).reset_index(drop=True)
    gl['d'] = (pd.to_datetime(gl.game_date) - pd.Timestamp('2023-01-01')).dt.days.astype('int64')
    num = [c for c in gl.columns if c not in ('pid', 'game_date', 'team_id', 'matchup', 'd')]
    gl[num] = gl[num].fillna(0).astype('float32')
    f = lambda *c: sum(gl[x] for x in c).to_numpy(float)
    STATM = {'points': f('pts'), 'rebounds': f('reb'), 'assists': f('ast'), 'threes_made': f('fg3m'), 'steals': f('stl'), 'blocks': f('blk'), 'turnovers': f('tov'),
             'stocks': f('stl', 'blk'), 'pra': f('pts', 'reb', 'ast'), 'pts_reb': f('pts', 'reb'), 'pts_ast': f('pts', 'ast'), 'reb_ast': f('reb', 'ast'), 'dreb': f('dreb'), 'oreb': f('oreb'),
             'fg3a': f('fg3a'), 'fga': f('fga'), 'fgm': f('fgm'), 'ftm': f('ftm'), 'fta': f('fta'), 'personal_fouls': f('pf'), 'two_pointers_made': f('fgm') - f('fg3m'),
             'two_pointers_attempted': f('fga') - f('fg3a'), 'double_double': f('dd2'), 'triple_double': f('td3'),
             'fantasy_score': (gl.pts + 1.2 * gl.reb + 1.5 * gl.ast + 3 * gl.stl + 3 * gl.blk - gl.tov).to_numpy(float)}
    U = load_season('2026-10-20', END, gl, STATM)
    table = price_table(U)
    betr = U[(U.app == 'prizepicks') & (U.line_type == 'regular')].copy()
    betr['app'] = 'betr'
    betr['mult'] = np.float32(REG)
    U = pd.concat([U, betr], ignore_index=True)
    del betr
    U.loc[(U.app == 'underdog') & ((U['mult'] - REG).abs() < .002), 'line_type'] = 'regular'
    rng = np.random.default_rng(20261223)
    seed = random.Random(7)
    jobs = []
    for app in APPS:
        D = prepare(U[U.app == app], app, worlds_rng=rng)
        D['space'] = space(D)
        G[app] = D
        S = D['space']
        core = set()
        for lt in S['ltsets']:
            for side in S['sides']:
                for metric in ('hit_prob', 'hit_rate_est', 'final_hp', 'baseline_hp', 'roi', 'score', 'tr20', 'ev_final_hp', 'mktp', 'linediff'):
                    if metric not in S['metrics']:
                        continue
                    for gname in S['gnames']:
                        core.add((lt, side, gname, metric, (), seed.choice(BANDS[:12]), seed.choice([0, 1]), seed.choice(STYLES), seed.choice([2, 3, 4, 5, 6])))
        specs = seed.sample(sorted(core), min(len(core), G1 // 4))
        while len(specs) < G1:
            specs.append(rand_spec(S, seed))
        specs.sort(key=lambda s: s[3])
        for i in range(0, len(specs), 250):
            jobs.append((app, list(range(NWORLD)), specs[i:i + 250], True))
        log(app, 'prepared', D['n'], 'days', len(D['days']), 'atoms', len(D['atoms']), 'metrics', len(D['orders']), 'line types', D['lts'])
    seed.shuffle(jobs)
    KEYS = {(a, w): set() for a in APPS for w in range(NWORLD)}
    PASS = {(a, w): set() for a in APPS for w in range(NWORLD)}
    POOL = {(a, w): [] for a in APPS for w in range(NWORLD)}
    HOLD = {(a, w): np.zeros(5) for a in APPS for w in range(NWORLD)}
    TESTED = {a: 0 for a in APPS}
    BEST = {a: {} for a in APPS}

    def absorb(app, out, hold, tested):
        TESTED[app] += tested
        for w, rows in out.items():
            HOLD[(app, w)] += hold[w]
            for key, score, spec, st, gi, ra, rb in rows:
                if key in KEYS[(app, w)]:
                    continue
                KEYS[(app, w)].add(key)
                POOL[(app, w)].append((score, spec))
                if ra > .30 and rb > .45:
                    PASS[(app, w)].add((st, key))
                if w == 0:
                    BEST[app][key] = (score, spec, st, gi, ra, rb)
            if len(POOL[(app, w)]) > 6000:
                POOL[(app, w)] = sorted(POOL[(app, w)], key=lambda x: -x[0])[:1500]

    def run_jobs(pool, jobs, label):
        done = 0
        for app, out, hold, tested in pool.imap_unordered(screen_batch, jobs):
            absorb(app, out, hold, tested)
            done += 1
            if done % 100 == 0:
                log(label, done, '/', len(jobs), 'real passes', {a: len(PASS[(a, 0)]) for a in APPS}, 'placebo mean', {a: round(np.mean([len(PASS[(a, w)]) for w in range(1, NWORLD)])) for a in APPS})

    def counts(gen):
        rows = []
        for a in APPS:
            for w in range(NWORLD):
                st = pd.Series([s for s, _ in PASS[(a, w)]], dtype=int)
                for s, name in enumerate(STRUCT[APPS.index(a)]):
                    h = HOLD[(a, w)]
                    rows.append(dict(gen=gen, app=a, world=w, kind='real' if w == 0 else 'placebo_daylt' if w <= 5 else 'placebo_strict', structure=name, passes=int((st == s).sum()),
                                     tested_app=int(TESTED[a]), hold_chosen=float(h[0]), hold_dec_pos=float(h[1]), hold_dec_45=float(h[2]), hold_dec_profit=float(h[3]), hold_dec_slips=float(h[4])))
        return pd.DataFrame(rows)

    def summary(C):
        return C.groupby(['app', 'kind']).passes.sum().div(C.groupby(['app', 'kind']).world.nunique()).round(1).to_string()

    def finalize(pool, per_app):
        fj = []
        for a in APPS:
            win = [v for v in BEST[a].values() if v[4] > .30 and v[5] > .45]
            win.sort(key=lambda v: -v[0])
            seen, pick = {}, []
            for v in win:
                sp = v[1]
                fam = (v[2], sp[8], sp[3], sp[6], sp[2])
                if seen.get(fam, 0) >= 2:
                    continue
                seen[fam] = seen.get(fam, 0) + 1
                pick.append(v)
                if len(pick) >= per_app:
                    break
            if len(pick) < 25:
                near = sorted(BEST[a].values(), key=lambda v: -v[0])
                pick += [v for v in near if v not in pick][:25]
            fj += [(a, v[1], v[2], v[3], v[0]) for v in pick]
        return pd.DataFrame(list(pool.imap_unordered(finalize_one, fj, chunksize=4)))

    def finish(F, phase, verdict):
        F.insert(0, 'phase', phase)
        F['roi_2526'] = np.nan
        F['slips_2526'] = 0
        F['pass_bar'] = (F.roi_A > .30) & (F.roi_B > .45)
        F['verdict'] = verdict
        return F

    ctx = mp.get_context('fork')
    log('gen 1:', sum(len(j[2]) for j in jobs), 'slip builds')
    with ctx.Pool(os.cpu_count()) as pool:
        run_jobs(pool, jobs, 'gen1')
        log('gen1 done; strategies evaluated', TESTED)
        C = counts(1)
        log('GEN1 passes\n' + summary(C))
        write('x_rerun_season_counts', C)
        F = finalize(pool, 80)
        if len(F):
            F = finish(F, 'season_bar_g1', 'gen1_pre2526')
            write('x_rerun_bands', F)
            log('GEN1 top\n' + F.sort_values('roi_season', ascending=False).groupby('app').head(5)[['app', 'structure', 'size', 'rank_by', 'gates', 'band', 'props', 'side', 'roi_A', 'roi_B', 'slips_A', 'slips_B', 'nb_pass', 'nb_tested']].to_string(index=False))
        for gen in (2, 3):
            jobs = []
            for a in APPS:
                S = G[a]['space']
                for w in range(NWORLD):
                    top = sorted(POOL[(a, w)], key=lambda x: -x[0])
                    parents, seen = [], {}
                    for sc, sp in top:
                        fam = (sp[8], sp[3], sp[6])
                        if seen.get(fam, 0) < 3 and sp not in parents:
                            seen[fam] = seen.get(fam, 0) + 1
                            parents.append(sp)
                        if len(parents) >= 120:
                            break
                    r = random.Random(1000 * gen + w)
                    kids = [mutate(p, S, r) for p in parents for _ in range(50)]
                    for _ in range(1500 if len(parents) > 1 else 0):
                        x, y = r.sample(parents, 2)
                        kids.append((x[0], x[1], x[2], x[3], tuple(sorted(set(x[4][:2] + y[4][:2]))), x[5], y[6], x[7], x[8]))
                    for i in range(0, len(kids), 250):
                        jobs.append((a, [w], kids[i:i + 250], False))
            log('gen', gen, sum(len(j[2]) for j in jobs), 'slip builds')
            run_jobs(pool, jobs, f'gen{gen}')
            C = counts(gen)
            log(f'GEN{gen} cumulative passes\n' + summary(C))
            write('x_rerun_season_counts', C, replace=False)
        log('strategies evaluated', TESTED, 'total', sum(TESTED.values()))
        F = finalize(pool, 250)
    if not len(F):
        log('nothing evaluable')
        return
    F = finish(F, 'season_bar_final', 'pre2526')
    write('x_rerun_bands', F.assign(phase='season_bar_final_pre2526'), replace=False)

    log('2025-26 replay')
    names = {a: (G[a]['atoms'], G[a]['lts'], G[a]['space']) for a in APPS}
    G.clear()
    del U
    U = load_season('2025-10-21', '2026-04-12', gl, STATM)
    der = derive(U, table)
    betr = U[(U.app == 'prizepicks') & (U.line_type == 'regular')].copy()
    betr['app'] = 'betr'
    betr['mult'] = np.float32(REG)
    U = pd.concat([U] + der + [betr], ignore_index=True)
    U.loc[(U.app == 'underdog') & ((U['mult'] - REG).abs() < .002), 'line_type'] = 'regular'
    for a in APPS:
        A = U[U.app == a]
        if not len(A):
            continue
        atoms, lts, S = names[a]
        D = prepare(A, a, atoms_ref=atoms)
        for i in F.index[F.app == a]:
            s = json.loads(F.at[i, 'spec'])
            spec = (tuple(l for l in s[0] if l in D['lts']), s[1], s[2], s[3], tuple(s[4]), tuple(s[5]), s[6], tuple(s[7]), s[8])
            if not spec[0]:
                continue
            res = run_one(D, S, spec, [0])
            if res is None:
                continue
            prof, cnt = res[0], res[1]
            n = cnt[s[9], s[10]].sum()
            F.at[i, 'slips_2526'] = int(n)
            if n:
                F.at[i, 'roi_2526'] = float(prof[0, s[9], s[10]].sum() / n)
        log(a, '2025-26 done; positive', int((F[F.app == a].roi_2526 > 0).sum()), 'of', int((F.app == a).sum()))
    solid = F.pass_bar & (F.roi_B1 > 0) & (F.roi_B2 > 0) & (F.roi_ex_best3 > 0) & (F.nb_pass >= .5 * F.nb_tested) & (F.roi_2526 > 0) & (F.slips_B >= 60)
    F['verdict'] = np.where(~F.pass_bar, 'near-miss', np.where(solid, 'PASS-SOLID', 'PASS-FRAGILE'))
    write('x_rerun_bands', F, replace=False)
    log('FINAL verdicts\n' + F.groupby(['app', 'verdict']).size().to_string())
    log('DONE')


main()
