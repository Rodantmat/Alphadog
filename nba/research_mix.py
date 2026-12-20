#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - PHASE 6 CROSS-APP MIX with shared exposure caps (owner 2026-12-19 15:00).
Legs: nba_research.legs_graded (real). Per app config: AP:THR:MIXSPEC:N[:SKIPOLD][:DERIVE]  e.g. underdog:0.58:4:6:0 ; prizepicks:0.54:4:6:1 ; sleeper:0.54:4:6:1:sleeper
Env: CFGS (comma-separated configs, ':' inside), XPCAP (player slips/day across all apps), XTCAP (team slips/day across all apps), SORT.
Slips built per app in listed order, sharing per-day player/team exposure counters across apps; within an app any two slips share <=1 player.
Prints MIX| lines: periods all/since2025-07-01/since2026-11-07 with ROI, slips/day, DD, losing days, losing run, worst day, plus per-app breakdown and daily correlation.
"""
import os, datetime as dt
import numpy as np, psycopg
SORT=os.environ.get("SORT") or "score_roi"
XP=int(os.environ.get("XPCAP") or 99); XT=int(os.environ.get("XTCAP") or 99)
PROPS=["points","rebounds","assists","threes_made","pra","pts_reb","pts_ast","reb_ast","stocks","steals","blocks","turnovers"]
def D(s): return dt.date.fromisoformat(s)
def blk(d):
    if d>=D("2026-07-01"): return 0 if d>=D("2026-11-07") else 1
    return 2 if d>=D("2025-07-01") else 3
CP=1.788; SLB={2:1.0,3:1.0797,4:1.102}
conn=psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
tmm={}
for p_,g_,t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log order by 1,2"): tmm[(p_,g_)]=t_
idx={"hit_prob":3,"hit_rate_est":4,"score_roi":5,"roi":6}[SORT]
cache={}
def legs(app,derive,skipold):
    key=(app,derive,skipold)
    if key in cache: return cache[key]
    src="underdog" if derive else app
    rows=conn.execute("""SELECT game_date, side, prop, hit_prob, hit_rate_est, score_roi, roi, mult, won, replace(player_id,'nba_','')
      FROM nba_research.legs_graded WHERE app=%s AND (line_type='regular' OR (%s::boolean AND line_type='lower_payout' AND game_date < DATE '2025-07-01' AND mult >= 1.75)) AND prop = ANY(%s) AND hit_rate_est IS NOT NULL""",(src,src=="underdog",PROPS)).fetchall()
    days={}
    for r in rows:
        v=r[idx]
        if v is None: continue
        if skipold and r[0]<D("2025-07-01"): continue
        t=tmm.get((str(r[9]),r[0]))
        if t is None: continue
        days.setdefault(r[0],[]).append(dict(s=r[1],p=r[2],v=float(v),m=(1.0 if derive else float(r[7])/1.7857),w=float(r[8]),pid=str(r[9]),t=t))
    cache[key]=days; return days
def payout(app,derive,legs_,M):
    h=int(sum(l["w"] for l in legs_)); ud=(app=="underdog" and not derive)
    if M==2:
        if ud: return 3.5*float(np.prod([l["m"] for l in legs_])) if h==2 else 0.0
        return 3.0 if h==2 else 0.0
    if ud:
        t={3:(3.25,1.09),4:(7.2,1.5)}[M]; k=M-h
        if k>=len(t): return 0.0
        return t[k]*float(np.prod([l["m"] for l in legs_ if (l["w"]==1 or k==0)]))
    return {3:{3:3.0,2:1.0},4:{4:6.0,3:1.5}}[M].get(h,0.0) if M in (3,4) else 0.0
def parse(c):
    a=c.split(":"); app=a[0]; thr=float(a[1]); mix=[int(x) for x in a[2].split("+")]; N=int(a[3]); skip=len(a)>4 and a[4]=="1"; der=a[5] if len(a)>5 else ""
    return app,thr,mix,N,skip,der
cfgs=[parse(c) for c in os.environ["CFGS"].split(",")]
elig=[]
for app,thr,mix,N,skip,der in cfgs:
    days=legs(app,der,skip); bs={}
    for d,ls in days.items():
        if blk(d)<2: continue
        top={}
        for l in ls: top.setdefault((l["s"],l["p"]),[]).append(l)
        for k,v in top.items():
            v.sort(key=lambda x:-x["v"]); bs.setdefault(k,[]).extend(x["w"] for x in v[:3])
    e={k for k,v in bs.items() if len(v)>=150 and np.mean(v)>=thr}; elig.append(e)
    print(f"ELIG|{app}|{der}|thr={thr}|{sorted(f'{a}.{b}' for a,b in e)}",flush=True)
alld=sorted(set(d for c in cfgs for d in legs(c[0],c[4],c[5])) ) if False else None
dayset=set()
for app,thr,mix,N,skip,der in cfgs: dayset|=set(legs(app,der,skip))
res=[{} for _ in cfgs]; nsl=[{} for _ in cfgs]
for d in sorted(dayset):
    pc={}; tc={}
    for ci,(app,thr,mix,N,skip,der) in enumerate(cfgs):
        ls=legs(app,der,skip).get(d)
        if not ls: continue
        cand=sorted([l for l in ls if (l["s"],l["p"]) in elig[ci]],key=lambda x:-x["v"]); slips=[]; prof=0.0
        for si in range(N):
            M=mix[si%len(mix)]; cur=[]
            for l in cand:
                if len(cur)==M: break
                if any(l["pid"]==c["pid"] or l["t"]==c["t"] for c in cur): continue
                if pc.get(l["pid"],0)>=XP or tc.get(l["t"],0)>=XT: continue
                ids={c["pid"] for c in cur}|{l["pid"]}
                if any(len(ids&{c["pid"] for c in S})>=2 for S in slips): continue
                cur.append(l)
            if len(cur)<M: continue
            slips.append(cur)
            for c in cur: pc[c["pid"]]=pc.get(c["pid"],0)+1; tc[c["t"]]=tc.get(c["t"],0)+1
        if slips:
            res[ci][d]=sum(payout(app,der,S,len(S))-1.0 for S in slips); nsl[ci][d]=len(slips)
def stats(x,n,nm):
    if len(x)==0: print(f"MIX|{nm}|none"); return
    x=np.array(x); n=np.array(n); cs=np.cumsum(x); dd=float((np.maximum.accumulate(cs)-cs).max()); run=bst=0
    for v in x: run=run+1 if v<0 else 0; bst=max(bst,run)
    w20=min(x[i:i+20].sum() for i in range(0,max(len(x)-19,1)))
    print(f"MIX|{nm}|days={len(x)}|slips/day={n.mean():.1f}|ROI={100*x.sum()/n.sum():+.1f}%|units={x.sum():+.0f}|losing_days={100*(x<0).mean():.0f}%|maxDD={dd:.0f}u|losing_run={bst}d|worst_day={x.min():+.1f}u|worst20d={w20:+.0f}u",flush=True)
allp=sorted(dayset)
for pname,lo in (("since2025-07",D("2025-07-01")),("since2026-11-07",D("2026-11-07"))):
    ds=[d for d in allp if d>=lo]
    for ci,c in enumerate(cfgs):
        xs=[(res[ci][d],nsl[ci][d]) for d in ds if d in res[ci]]
        stats([a for a,b in xs],[b for a,b in xs],f"{pname}|{c[0]}{('-'+c[5]) if c[5] else ''}|thr={c[1]}|N={c[3]}")
    xs=[(sum(res[ci].get(d,0) for ci in range(len(cfgs))),sum(nsl[ci].get(d,0) for ci in range(len(cfgs)))) for d in ds if any(d in res[ci] for ci in range(len(cfgs)))]
    stats([a for a,b in xs],[b for a,b in xs],f"{pname}|COMBINED|xpcap={XP}|xtcap={XT}")
    if len(cfgs)>=2:
        both=[d for d in ds if all(d in res[ci] for ci in range(len(cfgs)))]
        if len(both)>10:
            M_=np.array([[res[ci][d] for d in both] for ci in range(len(cfgs))]); print(f"MIX|{pname}|corr_matrix|n={len(both)}|"+str(np.round(np.corrcoef(M_),2).tolist()),flush=True)
