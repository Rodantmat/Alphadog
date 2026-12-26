#!/usr/bin/env python3
"""UDALT7: adversarial check of X2 MULT7 candidate 1 (Underdog alt-Under 2-pick Standard).
Read-only. Input: nba_research.x2_udalt7_pool (leg pool, built from x2_legs, x2_settle_legs,
x2_final2_scores, x2_strict_price), x2_port2_legs, x2_final2_names/props; raw tables for the SQL checks.
Run via nba-research-run.yml with script=research_x2_udalt7.py. Optional env NULL_N (default 500)."""
import os,sys,json
import numpy as np,pandas as pd

CACHE={}
COLS="d nk prop lk side lt sp pm mult ms p_mkt team game is_alt mt status p_base p_win p_win_latest p_strict late".split()

def q(sql):
    import psycopg
    with psycopg.connect(os.environ['DATABASE_URL']) as c, c.cursor() as cur:
        cur.execute(sql); return [x.name for x in cur.description],cur.fetchall()

def load():
    rows=[]
    for (s,) in q("select csv from nba_research.x2_udalt7_pool order by d")[1]:
        rows+=[x.split(',') for x in s.split(';')]
    df=pd.DataFrame(rows,columns=COLS).drop_duplicates()
    for c in "nk prop lk sp pm mult p_mkt is_alt mt p_base p_win p_win_latest p_strict late".split():
        df[c]=pd.to_numeric(df[c],errors='coerce')
    cols,r=q("select d::text d, rank rk, nk, prop, line, side, mult, p, status, team, game from nba_research.x2_port2_legs where app='underdog' and d>='2026-10-01' order by d, rank, nk, prop, line, side")
    CACHE['port']=pd.DataFrame(r,columns=cols)
    CACHE['names']=(dict(q("select nk_id,name_key from nba_research.x2_final2_names")[1]),
                    dict(q("select prop_id::int,prop from nba_research.x2_final2_props")[1]))
    # data defects of X2_CORR7_R1.md: legs with line<0; promo lines stored as regular
    reg=df[df['lt']=='r']; g=reg.groupby(['d','nk','prop']).lk
    span=g.transform('max')-g.transform('min'); nl=g.transform('nunique'); med=g.transform('median')
    bad=set(df.index[df.lk<0])|set(reg.index[(span>=150)&((reg.lk-med).abs()>100)])|set(reg.index[(nl==1)&(reg.p_mkt>=.62)])
    one=df.groupby(['d','nk','prop']).lk.transform('nunique')==1; strict=set(df.index[one&(df.p_mkt>=.62)])
    for tag,drop in [('unfiltered',set()),('filtered (used below)',bad),('sensitivity: also any single line with p_mkt>=.62',bad|strict)]:
        CACHE['pool']=df.drop(index=list(drop))
        P=pool(prep()); S=select(P); print('=====',tag,'dropped',len(drop))
        for per in ['2425','2526','2627','2526dev','2526val']:
            print(per,stats(slips(S[S.per.str.startswith(per)]),sorted(P[P.per.str.startswith(per)].d.unique())))
    CACHE['pool']=df.drop(index=list(bad))
    P=pool(prep()); S=select(P)
    for mo,x in S.groupby(S.d.str[:7]): print('month',mo,stats(slips(x),sorted(P[P.d.str[:7]==mo].d.unique())))
    print('history legs on main lines',int(((P.d<'2026-07-01')&(P.is_alt==0)).sum()),'of',int((P.d<'2026-07-01').sum()))
    for t,m in [('2627 to 11-08',S.d.between('2026-10-01','2026-11-08')),('2627 from 11-09',S.d>='2026-11-09')]: print(t,stats(slips(S[m]),sorted(P[P.per=='2627'].d.unique())))

B35=3.5**-0.5
def prep():
    L=CACHE['pool'].copy(); nm,pn=CACHE['names']
    L['name']=L.nk.map(nm); L['prop_n']=L['prop'].map(pn)
    L=L[L.status.isin(list('WLVT'))].reset_index(drop=True)
    L['per']=np.where(L.d<'2025-07-01','2425',np.where(L.d<'2026-02-01','2526dev',np.where(L.d<'2026-07-01','2526val','2627')))
    L['y']=np.where(L.status=='W',1.,np.where(L.status=='L',0.,np.nan))
    return L
def fam(p):
    p=str(p)
    if 'q1' in p or 'h1' in p or p.startswith('1q') or p.startswith('1h'): return '1Q/1H'
    if p=='steals': return 'steals'
    if p.startswith('threes'): return 'threes'
    if p in ('stocks','blocks'): return 'blocks/stocks'
    return 'other'
def pool(L,side='U',pm=0,nonunit=True):
    m=(L.side==side)&(L.pm==pm)&L.mult.notna()
    if nonunit: m&=(L.mult-1).abs()>1e-6
    return L[m]
def select(P,thr=0.03,N=10,model='p_win',percap=True,onegame=False):
    v=P[model]-B35/P.mult
    S=P.assign(v=v)[v>thr] if thr is not None else P.assign(v=v)[v.notna()]
    S=S.sort_values(['d','v','name'],ascending=[True,False,True],kind='stable')
    S=S.drop_duplicates(['d','name'])
    if onegame: S=S.drop_duplicates(['d','game'])
    S=S.assign(rk=S.groupby('d').cumcount())
    return S[S.rk<N]
def groups(day,k,key='team'):
    free=list(day); out=[]
    while len(free)>=k:
        g=[free[0]]
        for x in free[1:]:
            if len(g)==k: break
            if key=='game' and any(x.game==z.game for z in g): continue
            if len(g)==k-1 and len({z.team for z in g}|{x.team})<2: continue
            g.append(x)
        if len(g)==k:
            out.append(g); ids={id(z) for z in g}; free=[z for z in free if id(z) not in ids]
        else: free=free[1:]
    return out
FLEX={3:{3:3.25,2:1.09},4:{4:7.2,3:1.4},5:{5:10,4:2.5},6:{6:25,5:2.6,4:.25}}
STD={2:3.5,3:6.5,4:12,5:20,6:35}
def fl2(x): return np.floor(x*100+1e-7)/100
def pay(g,kind):
    live=[x for x in g if x.status in ('W','L')]
    n=len(live)
    if n<2: return 1.0
    if len(live)<len(g) and len({x.team for x in live})==1: return 1.0
    w=sum(x.status=='W' for x in live)
    if kind=='std' or n==2:
        return fl2(STD[n]*np.prod([x.mult for x in live])) if w==n else 0.0
    t=FLEX[n].get(w,0)
    return fl2(t*np.prod([x.mult for x in live if x.status=='W'])) if t else 0.0
def slips(S,k=2,kind='std',key='team'):
    rows=[]
    for d,g in S.groupby('d',sort=True):
        for grp in groups(list(g.itertuples(index=False)),k,key):
            rows.append((d,pay(grp,kind),grp))
    return rows
def boot(dsum,dn,B=4000,seed=7):
    rng=np.random.default_rng(seed); ix=rng.integers(0,len(dn),(B,len(dn)))
    r=dsum[ix].sum(1)/dn[ix].sum(1)-1
    return np.quantile(r,[.025,.975])
def stats(rows,slate=None,stake=2,ci=True):
    if not rows: return None
    R=pd.DataFrame([(a,b) for a,b,*_ in rows],columns=['d','v'])
    g=R.groupby('d').v.agg(['sum','size','max'])
    profit=(g['sum']-g['size'])*stake
    eq=np.concatenate([[0],profit.cumsum().values]); dd=float((np.maximum.accumulate(eq)-eq).max())
    s=mx=0
    for v in profit.values:
        s=s+1 if v<0 else 0; mx=max(mx,s)
    wins=set(g.index[g['max']>1]); dr=mdr=0
    for d in (slate if slate is not None else list(g.index)):
        if d<g.index[0] or d>g.index[-1]: continue
        dr=0 if d in wins else dr+1; mdr=max(mdr,dr)
    out=dict(slips=len(R),days=len(g),spd=round(len(R)/len(g),1),roi=round(float(R.v.mean()-1)*100,1),profit=round(float(profit.sum()),1),dd=round(dd,1),lrun=mx,drought=mdr,lose=round(float((profit<0).mean())*100),win=round(float((R.v>1).mean())*100))
    if ci:
        c=boot(g['sum'].values,g['size'].values.astype(float)); out['ci']=[round(float(x)*100) for x in c]
    return out
def flat(S,B=4000):
    s=S[S.y.notna()]
    r=s.y*s.mult/B35
    g=r.groupby(s.d).agg(['sum','size'])
    c=boot(g['sum'].values,g['size'].values.astype(float),B)
    return dict(n=len(s),hit=round(float(s.y.mean())*100,1),be=round(float((B35/s.mult).mean())*100,1),roi=round(float(r.mean()-1)*100,1),ci=[round(float(x)*100,1) for x in c],m=round(float(s.mult.mean()),3))

def reproduce_history():
    print("\n##### reproduce_history",flush=True)
    L=prep()
    P=pool(L)
    print(P.groupby(['per','lt']).size())
    S=select(P)
    for per in ['2425','2526','2627','2526dev','2526val']:
        s=S[S.per.str.startswith(per)]
        slate=sorted(P[P.per.str.startswith(per)].d.unique())
        print(per,stats(slips(s),slate),flat(s))


def neighbours():
    print("\n##### neighbours",flush=True)
    L=prep(); P=pool(L); P=P.assign(fam=P.prop_n.map(fam))
    H=P[P.per=='2627']; slate=sorted(H.d.unique())
    def run(S,sl=slate,k=2,kind='std',key='team',ci=True): return stats(slips(S,k,kind,key),sl,ci=ci)
    S=select(H)
    print('BASE',run(S))
    # months
    for mo in ['10','11','12']:
        s=S[S.d.str[5:7]==mo]; print('month',mo,run(s),flat(s))
    # same game share
    r=slips(S); sg=[(a,b,g) for a,b,g in r if g[0].game==g[1].game]; print('samegame',len(sg),len(r),stats([x for x in r if x[2][0].game!=x[2][1].game],slate))
    print('void legs',S.status.isin(['V','T']).sum(),'halfline',((S.lk%100)==50).mean())
    for t in [0,.01,.02,.03,.04,.05,.06]: print('thr',t,run(select(H,thr=t)))
    for n in [5,8,10,15,20]: print('N',n,run(select(H,N=n)))
    for nm,m in [('m<1',H.mult<1),('m>1',H.mult>1),('m<=1.25',H.mult<=1.25),('m<=1.5',H.mult<=1.5),('.7-1.25',(H.mult>=.7)&(H.mult<=1.25)),('m>1.25',H.mult>1.25),('mainonly',H.is_alt==0),('altrung',H.is_alt==1)]:
        s=select(H[m]); print(nm,run(s),flat(s))
    # flat by m bucket within selected
    for b,g in S.groupby(pd.cut(S.mult,[0,.85,1,1.15,1.4,1.8,9])): print('sel bucket',b,flat(g))
    print('samegame-off (different games)',run(S,key='game'))
    print('one leg/game',run(select(H,onegame=True)))
    # random pairing
    def rnd(S,seed,key='team'):
        rng=np.random.default_rng(seed); S=S.copy(); S['rk']=rng.random(len(S)); return slips(S.sort_values(['d','rk']),2,'std',key)
    R=[stats(rnd(S,i),slate,ci=False) for i in range(400)]
    for k in ['roi','dd','lrun','drought','lose','spd']:
        v=np.array([x[k] for x in R]); print('randpair',k,np.quantile(v,[.05,.5,.95]).round(1),v.mean().round(1))
    # best days removed
    rows=slips(S); R0=pd.DataFrame([(d,v) for d,v,_ in rows],columns=['d','v']); g=R0.groupby('d').v.agg(['sum','size']); p=(g['sum']-g['size']).sort_values(ascending=False)
    for k in [1,3,5,8]:
        rr=[x for x in rows if x[0] not in set(p.index[:k])]; print('minus best',k,stats(rr,slate))
    # without best slips
    srt=sorted(rows,key=lambda x:-x[1]); 
    for k in [3,5,10]: print('minus best slips',k,stats(srt[k:] and sorted(srt[k:],key=lambda x:x[0]),slate))
    # first/second half
    for nm,m in [('a',S.d<'2026-11-20'),('b',S.d>='2026-11-20')]: print(nm,run(S[m]),flat(S[m]))
    # structures
    for kind,k in [('std',2),('std',3),('flex',3),('flex',4),('flex',5),('flex',6),('std',4),('std',5),('std',6)]:
        print('struct',kind,k,run(S,k=k,kind=kind))
        for per in ['2425','2526']:
            h=P[P.per.str.startswith(per)]; print('    ',per,stats(slips(select(h),k,kind),sorted(h.d.unique()),ci=False))
    # history dev/val and fire rate
    for per,m in [('dev(2425+2526 to Jan31)',P.per.isin(['2425','2526dev'])),('val',P.per=='2526val')]:
        h=P[m]; s=select(h); print(per,run(s,sorted(h.d.unique())),flat(s),'slate days',h.d.nunique())
    h=P[P.ms=='c']; 
    for per in ['2425','2526','2627']:
        x=h[h.per.str.startswith(per)]; 
        if len(x): print('captured only',per,run(select(x),sorted(x.d.unique())))
    # history: thresholds, and same families present in history
    for per in ['2425','2526']:
        x=P[P.per.str.startswith(per)]
        for t in [0,.01,.02,.03,.06]: print('hist',per,'thr',t,run(select(x,thr=t),sorted(x.d.unique())))
    x=H[H.fam.isin(['other','threes'])]; print('2627 history-like props only', run(select(x)))
    x=H[H.prop_n.isin(['assists','points','pra','pts_ast','pts_reb','reb_ast','rebounds','threes_made'])&(H.is_alt==1)]; print('2627 alt rungs history props',run(select(x)),flat(select(x)))


def families_and_probability():
    print("\n##### families_and_probability",flush=True)
    L=prep(); P=pool(L); P=P.assign(fam=P.prop_n.map(fam)); H=P[P.per=='2627']; slate=sorted(H.d.unique())
    S=select(H)
    def run(x): return stats(slips(x),slate)
    for f in ['steals','1Q/1H','threes','blocks/stocks','other']:
        print(f,'| in set',flat(S[S.fam==f]),'\n   drop',run(select(H[H.fam!=f])),'\n   only',run(select(H[H.fam==f])))
    x=H[~H.fam.isin(['steals','1Q/1H','threes'])]; print('drop all three',run(select(x)),flat(select(x)))
    x=H[~H.fam.isin(['steals','1Q/1H','blocks/stocks'])]; print('only history-like (threes+other)',run(select(x)),flat(select(x)))
    print('history fams',P[P.per!='2627'].groupby(['per','fam']).size())
    # blind candidates and calibration
    def cal(x):
        x=x[x.y.notna()]
        return dict(n=len(x),hit=round(x.y.mean()*100,1),be=round((B35/x.mult).mean()*100,1),base=round(x.p_base.mean()*100,1),f21=round(x.p_win.mean()*100,1),roi=round(((x.y*x.mult/B35).mean()-1)*100,1),nnull=int(x.p_win.isna().sum()))
    print('ALL blind',cal(H))
    H=H.assign(mb=pd.cut(H.mult,[0,.7,.85,1,1.15,1.4,1.8,9]).astype(str),v=H.p_win-B35/H.mult)
    for c in ['fam','mb','lt','is_alt']:
        for k,g in H.groupby(c): print(c,k,'blind',cal(g))
    for c in ['fam','mb']:
        for k,g in H[H.v>0.03].groupby(c): print(c,k,'v>.03',cal(g))
    for k,g in H.groupby(pd.cut(H.v,[-1,-.15,-.1,-.05,0,.03,.06,.1,1])): print('vbin',k,cal(g))
    for k,g in H.groupby(pd.cut(H.p_win,[0,.3,.4,.5,.55,.6,.65,.7,.8,1])): print('pbin',k,cal(g))
    for k,g in H.groupby(['fam','mb']):
        if len(g)>150: print('cell',k,cal(g))
    # log loss f21 vs market-implied from multiplier
    z=H[H.y.notna()&H.p_win.notna()]
    def ll(p): p=np.clip(p,1e-4,1-1e-4); return float(-(z.y*np.log(p)+(1-z.y)*np.log(1-p)).mean())
    k=z.y.mean()/(B35/z.mult).mean()
    print('logloss f21',ll(z.p_win),'price-implied scaled',ll(B35/z.mult*k),'k',k)
    # same selection with random legs of same day/family/mult bucket
    rng=np.random.default_rng(1); H=H.reset_index(drop=True); S=select(H)
    S=S.assign(mb=pd.cut(S.mult,[0,.7,.85,1,1.15,1.4,1.8,9]).astype(str))
    grp={k:g for k,g in H.groupby(['d','fam','mb'])}
    vals=[];fv=[]
    for it in range(300):
        parts=[]
        for k,g in S.groupby(['d','fam','mb']):
            pool_=grp[k]; parts.append(pool_.iloc[rng.choice(len(pool_),min(len(g),len(pool_)),replace=False)])
        R=pd.concat(parts); R=R.assign(rk=rng.random(len(R))).sort_values(['d','rk'])
        R=R.drop_duplicates(['d','name'])
        vals.append(stats(slips(R),slate,ci=False)['roi'])
        r=R[R.y.notna()]; fv.append(((r.y*r.mult/B35).mean()-1)*100)
    print('matched random (day,family,mult bucket) slip roi q',np.quantile(vals,[.05,.5,.95,.99]).round(1),np.mean(vals).round(1),'p(>=35.8)',np.mean(np.array(vals)>=35.8),'flat',np.quantile(fv,[.05,.5,.95]).round(1),'p flat>=13.4',np.mean(np.array(fv)>=13.4))


def selection_null_and_meta_walkforward():
    print("\n##### selection_null_and_meta_walkforward",flush=True)
    L=prep()
    # universe of research_x2_mult7 for Underdog: special legs + prediction main lines
    U=L[~((L.lt=='r')&(L.pm==0))].copy()
    U=U[U.mult.notna()&(U.mult>0)].reset_index(drop=True)
    tn={'h':'higher','l':'lower','r':'main'}; U['cat']=[('pm_' if p==1 else '')+tn[t]+'_'+('more' if s=='O' else 'less') for t,s,p in zip(U['lt'],U.side,U.pm)]
    U['late']=U.late.fillna(0).astype(bool)
    U['base']=U.p_base; U['f21']=U.p_win; U['f21L']=U.p_win_latest; U['mktL']=U.p_mkt; U['mkt']=np.where(U.late,U.p_strict,U.p_mkt)
    U['be']=B35/U.mult
    MODELS=['base','f21','f21L','mkt','mktL']
    SPEC=[('diff',1,None),('diff',3,None),('diff',5,None),('diff',10,None),('ratio',1,None),('ratio',3,None),('ratio',5,None),('ratio',10,None),('diff',10,0.),('diff',10,.03),('diff',10,.06),('diff',30,0.),('prob',1,None),('prob',3,None),('prob',5,None),('prob',10,None)]
    cats=sorted(U['cat'].unique())+['ALL_alt','ALL_alt_less','ALL_pm']
    def mask(c):
        s=U['cat']
        if c=='ALL_alt': return s.str.match(r'^(higher|lower)_')
        if c=='ALL_alt_less': return s.isin(['higher_less','lower_less'])
        if c=='ALL_pm': return s.str.startswith('pm_')
        return s==c
    PER=np.asarray(U.per.values,dtype=object); D=np.asarray(U.d.values,dtype=object)
    P27=PER=='2627'; P26=(PER=='2526dev')|(PER=='2526val'); A=P27&(D<'2026-11-20'); B=P27&(D>='2026-11-20')
    day=pd.factorize(U.d)[0]
    rules=[]
    for c in cats:
        G=U[mask(c)]
        if len(G)<100: continue
        for m in MODELS:
            for rank in ['diff','ratio','prob']:
                p=G[m]; v=p-G.be; key={'diff':v,'ratio':p/G.be-1,'prob':p}[rank]
                S=G[['d','name','team','mult']].assign(k=key,v=v)[key.notna()]
                S=S.sort_values(['d','k','name'],ascending=[True,False,True],kind='stable').drop_duplicates(['d','name'])
                S=S.assign(rk=S.groupby('d').cumcount()); S=S[S.rk<30]
                for r2,N,thr in SPEC:
                    if r2!=rank: continue
                    T=S if thr is None else S[S.v>thr]
                    T=T[T.rk<N]
                    if len(T)>=20: rules.append((c,m,rank,N,thr,T.index.values))
    print('underdog rules',len(rules))
    # fixed 2-pick pairs per rule
    team=np.asarray(U.team.values,dtype=object); mult=U.mult.values; be=U.be.values
    def pairs(idx):
        out=[]; d=D[idx]
        start=0
        for i in range(1,len(idx)+1):
            if i==len(idx) or d[i]!=d[start]:
                free=list(idx[start:i])
                while len(free)>=2:
                    a=free[0]; j=next((k for k in range(1,len(free)) if team[free[k]]!=team[a]),None)
                    if j is None: free=free[1:]; continue
                    out.append((a,free[j])); free=[x for n,x in enumerate(free) if n not in (0,j)]
                start=i
        return np.array(out,int).reshape(-1,2)
    # rule index structures
    def prepare():
        R=[]
        for c,m,rank,N,thr,idx in rules:
            e={}
            for nm,mm in [('27',P27),('26',P26),('a',A),('b',B)]:
                e[nm]=idx[mm[idx]]
            e['pair27']=pairs(e['27'])
            R.append(e)
        return R
    R=prepare()
    pool_masks={}
    for c,*_ in rules:
        if c not in pool_masks: pool_masks[c]=np.where(mask(c))[0]
    y0=U.y.values.astype(float)
    def evaluate(y):
        ret=np.where(np.isfinite(y),y/be,np.nan)
        # random-pool control per category and day
        ctl={}
        for c,ix in pool_masks.items():
            r=ret[ix]; ok=np.isfinite(r)
            s=np.bincount(day[ix][ok],weights=r[ok],minlength=day.max()+1); n=np.bincount(day[ix][ok],minlength=day.max()+1)
            ctl[c]=s/np.maximum(n,1)
        out=[]
        for i,(rule,e) in enumerate(zip(rules,R)):
            def st(ix):
                r=ret[ix]; ok=np.isfinite(r); n=ok.sum()
                if n<10: return None
                return n,r[ok].mean()-1,ctl[rule[0]][day[ix][ok]].mean()-1,r,ok
            t=st(e['27'])
            if t is None or t[0]<50: continue
            a,b,h=st(e['a']),st(e['b']),st(e['26'])
            if not (a and b and h): continue
            pr=e['pair27']
            if len(pr)>=50:
                y1,y2=y[pr[:,0]],y[pr[:,1]]
                sv=np.where(np.isfinite(y1)&np.isfinite(y2),np.nan_to_num(y1)*np.nan_to_num(y2)*np.floor(3.5*mult[pr[:,0]]*mult[pr[:,1]]*100+1e-7)/100,1.0).mean()-1
                ANY[1]=max(ANY[1],sv)
            ANY[0]=max(ANY[0],t[1])
            if not (t[1]>0 and a[1]>0 and b[1]>0 and t[1]>t[2] and h[1]>0 and h[1]>h[2]): continue
            pr=e['pair27']
            slip=None
            if len(pr)>=50:
                y1,y2=y[pr[:,0]],y[pr[:,1]]
                v=np.where(np.isfinite(y1)&np.isfinite(y2),np.nan_to_num(y1)*np.nan_to_num(y2)*np.floor(3.5*mult[pr[:,0]]*mult[pr[:,1]]*100+1e-7)/100,1.0)
                slip=v.mean()-1
            out.append((i,t[1],slip,h[1],t[0]))
        return out
    def lower_ci(i,y):
        ix=R[i]['27']; ret=y[ix]/be[ix]; ok=np.isfinite(ret)
        g=pd.DataFrame({'d':day[ix][ok],'r':ret[ok]}).groupby('d').r.agg(['sum','size'])
        return boot(g['sum'].values,g['size'].values.astype(float),2000)[0]
    ANY=[-9,-9]
    real=evaluate(y0)
    print('best over ALL eligible real flat/slip',ANY)
    target=next(i for i,r in enumerate(rules) if r[:5]==('ALL_alt_less','f21','diff',10,.03))
    tr=[x for x in real if x[0]==target]
    print('real survivors',len(real),'target',tr and tr[0][1:], 'best flat',max(x[1] for x in real),'best slip',max(x[2] for x in real if x[2] is not None),'best hist',max(x[3] for x in real))
    sl=sorted([x[2] for x in real if x[2] is not None],reverse=True)
    print('target slip rank among real survivors', 1+sum(s>tr[0][2] for s in sl),'of',len(sl))
    ci_real=[lower_ci(x[0],y0) for x in real]; print('real survivors with lower ci>0',sum(c>0 for c in ci_real))
    # nulls
    graded=np.isfinite(y0)
    mb=pd.cut(U.mult,[0,.6,.7,.8,.85,.9,.95,1,1.05,1.1,1.15,1.25,1.4,1.6,1.8,2.2,3,99]).cat.codes.values
    def groups_(keys):
        g=pd.Series(np.where(graded)[0]).groupby([k[graded] for k in keys]).indices
        ix=np.where(graded)[0]
        return [ix[v] for v in g.values() if len(v)>1]
    G1=groups_([day]); G2=groups_([day,mb])
    k_per={p:np.nanmean(y0[PER==p])/np.mean(be[(PER==p)&graded]) for p in np.unique(PER)}
    q_=np.clip(be*np.array([k_per[p] for p in PER]),0,1)
    rng=np.random.default_rng(11)
    NB=int(os.environ.get('NULL_N','500'))
    def null(kind):
        res=[]; anyv=[]
        for it in range(NB):
            y=y0.copy()
            if kind=='fair':
                y=np.where(graded,(rng.random(len(y))<np.clip(be,0,1)).astype(float),np.nan)
            elif kind=='bern':
                y=np.where(graded,(rng.random(len(y))<q_).astype(float),np.nan)
            else:
                for g in (G1 if kind=='day' else G2): y[g]=y0[rng.permutation(g)]
            ANY[0]=ANY[1]=-9
            o=evaluate(y); anyv.append(tuple(ANY))
            res.append((len(o),max([x[1] for x in o],default=-1),max([x[2] for x in o if x[2] is not None],default=-1),
                        next((x[1] for x in o if x[0]==target),None)))
        av=np.array(anyv); print(f'  {kind} best over ALL eligible: flat q50/95/99 {np.quantile(av[:,0],[.5,.95,.99]).round(3)} p={np.mean(av[:,0]>=tr[0][1]):.3f} | slip q50/95/99 {np.quantile(av[:,1],[.5,.95,.99]).round(3)} p={np.mean(av[:,1]>=tr[0][2]):.3f}')
        a=np.array([r[:3] for r in res],float)
        tflat,tslip=tr[0][1],tr[0][2]
        print(f'NULL {kind} n={NB}: survivors mean {a[:,0].mean():.1f} q95 {np.quantile(a[:,0],.95):.0f} (real {len(real)}) | best flat q50/95/99 {np.quantile(a[:,1],[.5,.95,.99]).round(3)} p(best>=target flat {tflat:.3f})={np.mean(a[:,1]>=tflat):.3f} | best slip q50/95/99 {np.quantile(a[:,2],[.5,.95,.99]).round(3)} p(best>=target slip {tslip:.3f})={np.mean(a[:,2]>=tslip):.3f} p(best>=real best slip)={np.mean(a[:,2]>=sl[0]):.3f} target survives in {sum(r[3] is not None for r in res)}',flush=True)
    for k in ['day','daymb','bern','fair']: null(k)
    # meta walk-forward over all underdog rules: each week take the rule best on PAST 2026-27 weeks
    wk=pd.to_datetime(U.d).dt.strftime('%G-%V').values
    weeks=sorted(set(wk[P27]))
    ret=np.where(graded,y0/be,np.nan)
    for crit,hist in [('flat_past',False),('flat_past_and_hist',True)]:
        tot=[];chosen=[]
        for w in weeks[2:]:
            best=None
            for i,e in enumerate(R):
                ix=e['27']; past=ix[wk[ix]<w]; r=ret[past]; r=r[np.isfinite(r)]
                if len(r)<50: continue
                if hist:
                    h=ret[e['26']]; h=h[np.isfinite(h)]
                    if len(h)<10 or h.mean()<=1: continue
                sc=(r.mean()-1)-1.0*r.std()/np.sqrt(len(r))
                if best is None or sc>best[0]: best=(sc,i)
            i=best[1]; pr=R[i]['pair27']; pr=pr[wk[pr[:,0]]==w]
            for a_,b_ in pr:
                v=1.0 if not (graded[a_] and graded[b_]) else y0[a_]*y0[b_]*np.floor(3.5*mult[a_]*mult[b_]*100+1e-7)/100
                tot.append((D[a_],v))
            chosen.append((w,rules[i][:5],len(pr)))
        print('META',crit,stats(tot),chosen)


def walkforward_overlap_risk():
    print("\n##### walkforward_overlap_risk",flush=True)
    L=prep(); P=pool(L); P=P.assign(fam=P.prop_n.map(fam)); H=P[P.per=='2627']; slate=sorted(H.d.unique()); S=select(H)
    wk=lambda d: pd.to_datetime(d).dt.strftime('%G-%V')
    # walk-forward threshold and N by week
    variants={(t,n):select(H,thr=t,N=n) for t in [0,.01,.02,.03,.04,.05,.06] for n in [5,8,10,15]}
    rows={k:slips(v) for k,v in variants.items()}
    W=sorted(set(wk(H.d)))
    for start in [1,2,3]:
        out=[];ch=[]
        for i in range(start,len(W)):
            best=None
            for k,r in rows.items():
                past=[v for d,v,_ in r if pd.Timestamp(d).strftime('%G-%V')<W[i]]
                if len(past)<20: continue
                sc=np.mean(past)-1
                if best is None or sc>best[0]: best=(sc,k)
            if best is None: continue
            out+=[x for x in rows[best[1]] if pd.Timestamp(x[0]).strftime('%G-%V')==W[i]]; ch.append(best[1])
        print('WF start wk',start,stats(out,slate),ch)
        fz=[x for x in rows[(.03,10)] if pd.Timestamp(x[0]).strftime('%G-%V')>=W[start]]; print('   frozen same weeks',stats(fz,slate,ci=False))
    # proven-quote subsets
    for nm,x in [('main lines only',H[H.is_alt==0]),('different game + main',H[H.is_alt==0]),('main no points_q1/h1',H[(H.is_alt==0)&~H.prop_n.isin(['points_q1','points_h1'])]),('no 1Q/1H points',H[~H.prop_n.isin(['points_q1','points_h1','threes_made_q1','assists_q1','assists_h1'])])]:
        s=select(x); key='game' if 'different' in nm else 'team'
        print(nm,stats(slips(s,key=key),slate),flat(s))
        for mo in ['10','11','12']:
            print('    ',mo,stats(slips(s[s.d.str[5:7]==mo],key=key),ci=False))
    # regular top10
    port=CACHE['port'].copy()
    for c in ['rk','mult','p','line']: port[c]=pd.to_numeric(port[c],errors='coerce')
    print(port.side.value_counts(), port.status.value_counts(), port.d.nunique(), len(port))
    R=port[port.status.isin(list('WLVT'))]
    if 'U' in set(R.side): R=R[R.side=='U']
    R=R.sort_values(['d','rk','p'],ascending=[True,True,False],kind='stable').drop_duplicates(['d','nk']); R=R.assign(rk=R.groupby('d').cumcount()); R=R[R.rk<10]
    R=R.rename(columns={'nk':'name'})
    m=S.merge(R[['d','name','prop','line','side','status']],on=['d','name'],how='inner',suffixes=('','_r'))
    print('alt legs',len(S),'regular legs',len(R),'same player-day',len(m),'same prop too',(m.prop_n==m.prop_r).sum(),R.d.nunique())
    rr=slips(R); ra=slips(S)
    print('regular 2pick',stats(rr,slate)); print('alt',stats(ra,slate))
    def both(a,b): return sorted(a+b,key=lambda x:x[0])
    print('both no cap',stats(both(rr,ra),slate))
    # cap 1: alt keeps priority / regular keeps priority with refill
    for pri in ['regular','alt']:
        if pri=='regular':
            key=set(zip(R.d,R['name'])); H2=H[[k not in key for k in zip(H.d,H['name'])]]; s2=select(H2); c=both(rr,slips(s2))
            print('cap1 regular priority alt set',stats(slips(s2),slate)); 
        else:
            key=set(zip(S.d,S['name'])); R2=R[[k not in key for k in zip(R.d,R['name'])]]; c=both(rr:=slips(R2.assign(rk=R2.groupby('d').cumcount())),ra)
            print('cap1 alt priority regular set',stats(rr,slate))
        print(pri,'combined',stats(c,slate))
    # daily correlation
    def daily(rows): return pd.DataFrame([(d,(v-1)*2) for d,v,_ in rows],columns=['d','p']).groupby('d').p.sum()
    J=pd.concat([daily(slips(R)),daily(ra)],axis=1).fillna(0); print('daily profit corr',J.corr().iloc[0,1])
    # drawdown bootstrap
    g=daily(ra).values; rng=np.random.default_rng(5); dd=[]
    for i in range(20000):
        x=rng.choice(g,len(g)); e=np.concatenate([[0],x.cumsum()]); dd.append((np.maximum.accumulate(e)-e).max())
    print('dd boot median/95/99',np.quantile(dd,[.5,.95,.99]))
    # season drawdown bootstrap at true edge 0 and 10pct
    for edge in [0,.1]:
        r=np.array([v for _,v,_ in ra]); r=r*(1+edge)/r.mean(); dd=[]
        for i in range(5000):
            x=(rng.choice(r,600)-1)*2; e=np.concatenate([[0],x.cumsum()]); dd.append((np.maximum.accumulate(e)-e).max())
        print('season 600 slips edge',edge,'dd median/95',np.quantile(dd,[.5,.95]))
    # concentration
    pc=S.groupby('name').size().sort_values(ascending=False); print('players',len(pc),'top',pc.head(8).to_dict(), 'max legs per game/day',S.groupby(['d','game']).size().max(),'mean legs per team-day',S.groupby(['d','team']).size().mean(), 'max team', S.groupby(['d','team']).size().max())
    # logit
    z=H[H.y.notna()&H.p_win.notna()]
    lg=lambda p: np.log(np.clip(p,.01,.99)/(1-np.clip(p,.01,.99)))
    X=np.column_stack([np.ones(len(z)),lg(z.p_win.values.astype(float)),lg((B35/z.mult.values).astype(float).clip(.01,.99))]); y=z.y.values.astype(float); b=np.zeros(3)
    for i in range(30):
        p=1/(1+np.exp(-X@b)); Hs=(X*(p*(1-p))[:,None]).T@X; b+=np.linalg.solve(Hs,X.T@(y-p))
    print('logit b',b.round(3),'se',np.sqrt(np.diag(np.linalg.inv(Hs))).round(3))
    # spot check
    for d,v,g in ra[:3]:
        print(d,v,[(x.name,x.prop_n,x.lk/100,x.mult,x.status) for x in g])


def logit_and_pool():
    print("\n##### logit_and_pool",flush=True)
    L=prep(); P=pool(L); P=P.assign(fam=P.prop_n.map(fam))
    lg=lambda p: np.log(np.clip(p,.01,.99)/(1-np.clip(p,.01,.99)))
    def logit(z):
        z=z[z.y.notna()&z.p_win.notna()]
        X=np.column_stack([np.ones(len(z)),lg(z.p_win.values.astype(float)),lg((B35/z.mult.values.astype(float)).clip(.01,.99))]); y=z.y.values.astype(float); b=np.zeros(3)
        for i in range(30):
            p=1/(1+np.exp(-X@b)); Hs=(X*(p*(1-p))[:,None]).T@X; b+=np.linalg.solve(Hs,X.T@(y-p))
        return len(z),b.round(3).tolist(),np.sqrt(np.diag(np.linalg.inv(Hs))).round(3).tolist()
    for per in ['2425','2526','2627']:
        x=P[P.per.str.startswith(per)]; print(per,logit(x), 'main',logit(x[x.is_alt==0]) if (x.is_alt==0).sum()>100 else '', 'alt',logit(x[x.is_alt==1]))
    x=P[P.per=='2627']
    for f,g in x.groupby('fam'): print(f,logit(g))
    # same quantile selection within history: top 10 by value without threshold, days fired
    for per in ['2425','2526','2627']:
        x=P[P.per.str.startswith(per)]
        s=select(x,thr=None); print(per,'no-thr top10',flat(s),'share days>=2 legs passing .03',round((select(x).groupby('d').size()>=2).sum()/x.d.nunique(),2), 'pool per day',round(len(x)/x.d.nunique()), 'mean pool v',round(float((x.p_win-B35/x.mult).mean()),3))


# ---- SQL checks against raw tables (playability, payout, anchor, daily job, spot check) ----
MK="""case prop when 'stocks' then 'player_blocks_steals' when 'threes_made' then 'player_threes' when 'pra' then 'player_points_rebounds_assists'
 when 'pts_ast' then 'player_points_assists' when 'pts_reb' then 'player_points_rebounds' when 'reb_ast' then 'player_rebounds_assists'
 when 'threes_made_q1' then 'player_threes_q1' else 'player_'||prop end"""
BOARD="""b as materialized (select game_date, regexp_replace(lower(player),'[^a-z]','','g') nk, market_key, round(line*100)::int lk, multiplier::float mult,
 snapshot_ts, commence_time from nba_market.board_snapshots where bookmaker='underdog' and side='Under' and game_date between '2026-10-20' and '2026-12-23')"""
def sql_checks():
    load_sel()
    S=CACHE['sel']
    vals=','.join("('%s'::date,'%s','%s',%d,%r::float,%r::float)"%(r.d,r['name'],r.prop_n,int(r.lk),float(r.mult),float(r.p_win)) for _,r in S.iterrows())
    sel=f"sel(d,name_key,prop,lk,mult,p_win) as (values {vals})"
    def show(tag,sql):
        cols,rows=q(sql); print('\n##',tag); print(pd.DataFrame(rows,columns=cols).to_string(index=False),flush=True)
    show('board at capture (same line and multiplier; alternate market key)',f"""with {sel}, s as materialized (select sel.*, l.snapshot_ts, {MK.replace('prop','sel.prop')} mk from sel join nba_research.x2_legs l on l.game_date=sel.d and l.app='underdog' and l.name_key=sel.name_key and l.prop=sel.prop and round(l.line::numeric*100)::int=sel.lk and l.side='U' and l.playable and abs(l.mult-sel.mult)<1e-4 and l.special<>4 and not coalesce(l.prediction_market,false)), {BOARD}
 select count(*) selected, count(*) filter (where c.hit) at_capture, count(*) filter (where c.same) same_mult, count(*) filter (where c.hit and c.alt) alternate_key from s left join lateral
 (select count(*)>0 hit, bool_or(abs(b.mult-s.mult)<1e-4) same, bool_and(b.market_key like '%%alternate') alt from b where b.game_date=s.d and b.nk=s.name_key and b.lk=s.lk and b.snapshot_ts=s.snapshot_ts and b.market_key in (s.mk,s.mk||'_alternate')) c on true""")
    show('multiplier at last pre-tip snapshot vs selected',f"""with {sel}, s as materialized (select sel.*, {MK} mk from sel), {BOARD},
 c as (select s.*, (select b.mult from b where b.game_date=s.d and b.nk=s.name_key and b.lk=s.lk and b.market_key in (s.mk,s.mk||'_alternate') and b.snapshot_ts<b.commence_time order by b.snapshot_ts desc limit 1) close from s)
 select case when prop ~ '(q1|h1)' then '1Q/1H' when prop in ('steals','stocks','threes_made') then prop else 'other' end fam, count(close) found, count(*) filter (where abs(close-mult)<1e-4) same,
 count(*) filter (where close<mult-1e-4) lower, count(*) filter (where close>mult+1e-4) higher, round(avg(close/mult)::numeric,3) mean_ratio from c group by rollup(1) order by 1""")
    show('stored 2-pick quotes vs 3.5*m1*m2',"""with x as (select standard_mult sm, same_game, (picks->0->>'m')::float m1, (picks->1->>'m')::float m2,
 (picks->0->>'kind'='prediction' or picks->1->>'kind'='prediction' or coalesce((picks->0->>'pm')='true',false) or coalesce((picks->1->>'pm')='true',false)) pm from nba_market.ud_payout_quotes where n=2)
 select coalesce(pm,false) has_prediction, same_game, count(*) n, count(sm) priced, count(*) filter (where abs(sm-3.5*m1*m2)<=0.0101) formula_ok, count(*) filter (where sm is not null and (abs(m1-1)>1e-6 or abs(m2-1)>1e-6)) priced_modified, min(least(m1,m2)) min_m, max(greatest(m1,m2)) max_m from x group by 1,2 order by 1,2""")
    show('Lower legs of the new families in stored quotes',"""select p->>'stat' stat, count(*) filter (where q.n=2 and q.standard_mult is not null) in_priced_2pick, count(*) filter (where q.n>2) in_3plus, count(*) filter (where p->>'line_type'<>'balanced') not_balanced
 from nba_market.ud_payout_quotes q cross join lateral jsonb_array_elements(q.picks) p where p->>'stat' ~* '(steal|1q|1h|3-point|block)' and lower(p->>'choice')='lower' group by 1 order by 1""")
    show('f2.1 anchor of selected legs',f"""with {sel} select f.anchor::text anchor, count(*) n, round(avg((st.status='W')::int) filter (where st.status in ('W','L'))::numeric,3) hit from sel
 join nba_research.x2_final2_names nm on nm.name_key=sel.name_key join nba_research.x2_final2_props pr on pr.prop=sel.prop
 join nba_research.x2_final2_scores f on f.app=1 and f.game_date=sel.d and f.nk_id=nm.nk_id and f.prop_id=pr.prop_id and round(f.line::numeric*100)::int=sel.lk and f.side::text='U'
 left join nba_research.x2_settle_legs st on st.game_date=sel.d and st.app='underdog' and st.name_key=sel.name_key and st.prop=sel.prop and round(st.line::numeric*100)::int=sel.lk and st.side='U' group by 1 order by 1""")
    show('daily job p_win on selected legs',f"""with {sel} select sel.d, count(*) selected, count(f.p_win) in_daily, max(abs(f.p_win-sel.p_win)) max_diff, count(*) filter (where f.p_win-power(3.5,-0.5)/sel.mult>0.03) still_pass, bool_or(f.pre_tip) pre_tip from sel
 left join nba_research.x2_daily_final2 f on f.game_date=sel.d and f.app='underdog' and f.name_key=sel.name_key and f.prop=sel.prop and round(f.line::numeric*100)::int=sel.lk and f.side='U' where sel.d in (select game_date from nba_research.x2_daily_final2) group by 1 order by 1""")
    ex=slips(S)[:3]
    first=pd.DataFrame([{'d':d,'name':x.name,'prop_n':x.prop_n,'lk':x.lk} for d,v,g in ex for x in g])
    cond=' or '.join("(l.game_date='%s' and l.name_key='%s' and l.prop='%s' and round(l.line::numeric*100)=%d)"%(r.d,r['name'],r.prop_n,int(r.lk)) for _,r in first.iterrows())
    show('spot check raw rows (legs of the first 3 slips)',f"""select l.game_date, l.name_key, l.prop, l.line, l.mult, l.side_status, l.special, l.prediction_market, l.stat_actual, s.status from nba_research.x2_legs l
 left join nba_research.x2_settle_legs s on s.game_date=l.game_date and s.app=l.app and s.name_key=l.name_key and s.prop=l.prop and s.line=l.line and s.side=l.side where l.app='underdog' and l.side='U' and l.playable and ({cond}) order by 1,2""")
    for d,v,g in ex: print('slip',d,v,[(x.name,x.prop_n,x.lk/100,x.mult,x.status) for x in g])

def load_sel():
    L=prep(); P=pool(L); CACHE['sel']=select(P[P.per=='2627'])

if __name__=='__main__':
    load()
    for f in (reproduce_history,neighbours,families_and_probability,selection_null_and_meta_walkforward,walkforward_overlap_risk,logit_and_pool):
        f()
    sql_checks()
