#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - FINAL CANDIDATE EVALUATOR. One consistent method for every candidate.
Per day, per bucket (side,prop) top leg(s) by hit_rate_est, distinct team+player; slip skipped if not buildable.
Prints FC| metric line and DAYS| daily series per candidate. Env: ONLY (comma ids), NBOOT."""
import os, datetime as dt
import numpy as np, psycopg
W=[1.0,.25,.25,.1]
def D(s): return dt.date.fromisoformat(s)
def blk(d):
    if d>=D("2026-07-01"): return 0 if d>=D("2026-11-07") else 1
    return 2 if d>=D("2025-07-01") else 3
PROPS=["points","rebounds","assists","threes_made","pra","pts_reb","pts_ast","reb_ast","stocks","steals","blocks","turnovers","oreb"]
UR=("Under","rebounds",1); OP=("Over","points",1); OR=("Over","rebounds",1); ORA=("Over","reb_ast",1)
CANDS=[
 ("U1","underdog",[UR,OP],"UDS2"),("U2","underdog",[UR,OP,OR],"UDF3"),("U3","underdog",[UR,OP,ORA],"UDF3"),("U4","underdog",[UR,OP,OR,ORA],"UDF4"),
 ("P1","prizepicks",[("Over","oreb",2)],"PPW2"),("P2","prizepicks",[("Over","oreb",3)],"PPW3"),
 ("SL2","underdog",[UR,OP],"SLP2"),("SL3","underdog",[UR,OP,ORA],"SLP3"),("SL4","underdog",[UR,OP,OR,ORA],"SLP4"),
 ("FL2","underdog",[UR,OP],"FLP2"),("FL3","underdog",[UR,OP,ORA],"FLP3"),("FL4","underdog",[UR,OP,OR,ORA],"FLP4"),
 ("SO2","sleeper",[UR,OP],"SLP2"),("SO3","sleeper",[UR,OP,ORA],"SLP3"),("SO4","sleeper",[UR,OP,OR,ORA],"SLP4"),
 ("FO2","fliff",[UR,OP],"FLP2"),("FO3","fliff",[UR,OP,ORA],"FLP3"),("FO4","fliff",[UR,OP,OR,ORA],"FLP4"),
 ("PA2","prizepicks",[UR,OP],"PPW2"),("PA3","prizepicks",[UR,OP,ORA],"PPF3"),("PA4","prizepicks",[UR,OP,OR,ORA],"PPF4"),("PA4w","prizepicks",[UR,OP,OR,ORA],"PPW4"),
 ("PO3f","prizepicks",[("Over","oreb",3)],"PPF3"),
 ("BT2","underdog",[UR,OP],"BTP2"),("BT3","underdog",[UR,OP,ORA],"BTP3"),("BT4","underdog",[UR,OP,OR,ORA],"BTP4"),
]
CP=1.788; SLB={2:1.0,3:1.0797,4:1.102}; BETR={2:3.0,3:6.0,4:10.0}
for _o in range(1,7):
    CANDS.append((f"U4o{_o}","underdog",[UR,OP,OR,ORA],"UDF4",_o))
    CANDS.append((f"U2o{_o}","underdog",[UR,OP,OR],"UDF3",_o))
    CANDS.append((f"U1o{_o}","underdog",[UR,OP],"UDS2",_o))
    CANDS.append((f"S4o{_o}","underdog",[UR,OP,OR,ORA],"SLP4",_o))
    CANDS.append((f"S3o{_o}","underdog",[UR,OP,ORA],"SLP3",_o))
def pay(st,legs,won,MM):
    n=len(legs); h=int(sum(won[i] for i in legs))
    if st=="UDS2": return 3.5*np.prod([MM[i] for i in legs]) if h==2 else 0.0
    if st in("UDF3","UDF4"):
        top,sec=(3.25,1.09) if st=="UDF3" else (7.2,1.5)
        if h==n: return top*np.prod([MM[i] for i in legs])
        if h==n-1: return sec*np.prod([MM[i] for i in legs if won[i]==1])
        return 0.0
    if st=="PPW2": return 3.0 if h==2 else 0.0
    if st=="PPW3": return 6.0 if h==3 else 0.0
    if st=="PPW4": return 10.0 if h==4 else 0.0
    if st=="PPF3": return 3.0 if h==3 else (1.0 if h==2 else 0.0)
    if st=="PPF4": return 6.0 if h==4 else (1.5 if h==3 else 0.0)
    M=n
    if st.startswith("SLP"): v=CP**M*SLB[M]
    elif st.startswith("FLP"): v=CP**M
    else: v=BETR[M]
    return v if h==M else 0.0
def main():
    conn=psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    only=[x for x in (os.environ.get("ONLY") or "").split(",") if x]; NB=int(os.environ.get("NBOOT") or 5000)
    tmm={}
    for p_,g_,t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log order by 1,2"): tmm[(p_,g_)]=t_
    cache={}
    def load(app,equiv):
        k=(app,equiv)
        if k in cache: return cache[k]
        rows=conn.execute("""SELECT game_date, side, prop, hit_rate_est, mult, won, replace(player_id,'nba_','') FROM nba_research.legs_graded
          WHERE app=%s AND (line_type='regular' OR (%s::boolean AND line_type='lower_payout' AND game_date < DATE '2025-07-01' AND mult >= 1.75)) AND prop = ANY(%s) AND hit_rate_est IS NOT NULL""",(app,equiv,PROPS)).fetchall()
        g={}
        for i,r in enumerate(rows): g.setdefault((r[0],r[1],r[2]),[]).append(i)
        for k2 in g: g[k2].sort(key=lambda i:-float(rows[i][3]))
        cache[k]=(rows,g); return cache[k]
    for _c in CANDS:
        cid,app,spec,st=_c[:4]; OFF=_c[4] if len(_c)>4 else 0
        if only and cid not in only: continue
        rows,g=load(app,app=="underdog")
        won=[float(r[5]) for r in rows]; MM=[float(r[4])/1.7857 if app=="underdog" and not st[:2] in("SL","FL","BT") else 1.0 for r in rows]
        dates=sorted({d for (d,s,p) in g if (s,p)==(spec[0][0],spec[0][1])})
        out=[]
        for d in dates:
            used_t=set(); used_p=set(); legs=[]; ok=True
            for (s,p,k) in spec:
                c=g.get((d,s,p),[])[OFF:]; got=0
                for i in c:
                    t=tmm.get((rows[i][6],d)); pid=rows[i][6]
                    if t is None or t in used_t or pid in used_p:
                        if k==1: ok=False; break
                        continue
                    legs.append(i); used_t.add(t); used_p.add(pid); got+=1
                    if got==k: break
                if not ok or got<k: ok=False; break
            if ok: out.append((d,pay(st,legs,won,MM)-1.0,blk(d)))
        if len(out)<20: print(f"FC|{cid}|days={len(out)}",flush=True); continue
        ds=[o[0] for o in out]; x=np.array([o[1] for o in out]); bb=np.array([o[2] for o in out])
        def roi(m): return 100*x[m].mean() if m.sum() else float('nan')
        dd_=np.array(ds,dtype=object); m26=np.array([d>=D("2026-07-01") for d in ds]); m1108=np.array([d>=D("2026-11-08") for d in ds])
        cs=np.cumsum(x); dd=float((np.maximum.accumulate(cs)-cs).max()); run=bst=0
        for v in x:
            run=run+1 if v<0 else 0; bst=max(bst,run)
        num=sum(W[k]*x[bb==k].sum() for k in range(4)); den=sum(W[k]*(bb==k).sum() for k in range(4))
        rng=np.random.default_rng(7); bs=np.array([x[rng.integers(0,len(x),len(x))].mean() for _ in range(NB)])*100
        s=np.sort(x)[::-1]; mo={}
        for d,v in zip(ds,x): mo.setdefault(d.strftime("%y-%m"),[]).append(v)
        lomo=min(100*(x.sum()-sum(v))/(len(x)-len(v)) for v in mo.values() if len(x)-len(v)>20) if len(mo)>1 else float('nan')
        w20=min(x[i:i+20].sum() for i in range(max(1,len(x)-19)))
        print(f"FC|{cid}|{st}|days={len(x)}|ROI={x.mean()*100:+.1f}%|W={100*num/den:+.1f}%|units={x.sum():+.0f}|ROI_2627={roi(m26):+.1f}%({int(m26.sum())}d)|ROI_Nov8+={roi(m1108):+.1f}%({int(m1108.sum())}d)|last={roi(bb==2):+.1f}%({int((bb==2).sum())}d)|older={roi(bb==3):+.1f}%({int((bb==3).sum())}d)|lose_days={100*(x<0).mean():.0f}%|lose_run={bst}d|maxDD={dd:.1f}u|worst20d={w20:.1f}u|boot5/95={np.percentile(bs,5):+.1f}/{np.percentile(bs,95):+.1f}|P<=0={np.mean(bs<=0):.3f}|no_best5={100*s[5:].mean():+.1f}%|LOMO_min={lomo:+.1f}%|months_pos={sum(1 for v in mo.values() if sum(v)>0)}/{len(mo)}",flush=True)
        print("DAYS|"+cid+"|"+";".join(f"{d}:{v:.3f}" for d,v in zip(ds,x)),flush=True)
if __name__=="__main__": main()
