#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - PHASE 5/6 PORTFOLIO SIMULATION (owner 2026-12-19 15:00: 6-30 slips/day, strongest per-prop-line legs, exposure caps).
Real legs only (nba_research.legs_graded). Eligible buckets (side,prop) chosen on TRAIN blocks (older+last) by top-3/day hit rate >= THR;
per day legs ranked by hit_rate_est; greedy slips of mixed structure with caps: player<=PCAP slips, team<=TCAP slips, any two slips share <=1 player (owner rule).
Env: APPS, LT, EQUIV, THR(list), NS(list), MIX(list like 4+4+3+3+2 ; sep ;), PCAP, TCAP, SORT (hit_rate_est|score_roi|roi|hit_prob), TRAINALL=1 (in-sample).
Prints PF| lines.
"""
import os, itertools, datetime as dt
import numpy as np, psycopg
APP=(os.environ.get("APPS") or "underdog").split(",")[0]; DER=os.environ.get("DERIVE") or ""; LT=os.environ.get("LT") or "regular"
SORT=os.environ.get("SORT") or "hit_rate_est"
THRS=[float(x) for x in (os.environ.get("THR") or "0.52,0.55,0.58").split(",")]
NS=[int(x) for x in (os.environ.get("NS") or "6,10,15,20,30").split(",")]
MIXES=(os.environ.get("MIX") or "4:3:2:4+3:4+4+3+3+2").split(":")
PCAP=int(os.environ.get("PCAP") or 3); TCAP=int(os.environ.get("TCAP") or 6)
PROPS=["points","rebounds","assists","threes_made","pra","pts_reb","pts_ast","reb_ast","stocks","steals","blocks","turnovers"]
def D(s): return dt.date.fromisoformat(s)
def blk(d):
    if d>=D("2026-07-01"): return 0 if d>=D("2026-11-07") else 1
    return 2 if d>=D("2025-07-01") else 3
W=[1.0,0.25,0.25,0.1]
def main():
    conn=psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    rows=conn.execute("""SELECT game_date, side, prop, hit_prob, hit_rate_est, score_roi, roi, mult, won, replace(player_id,'nba_',''), line
      FROM nba_research.legs_graded WHERE app=%s AND (line_type=%s OR (%s::boolean AND line_type='lower_payout' AND game_date < DATE '2025-07-01' AND mult >= 1.75)) AND prop = ANY(%s) AND hit_rate_est IS NOT NULL""",(("underdog" if DER else APP),LT,os.environ.get("EQUIV")=="1",PROPS)).fetchall()
    print(f"CFG|app={APP}|derive={DER}|lt={LT}|rows={len(rows)}|sort={SORT}|pcap={PCAP}|tcap={TCAP}",flush=True)
    idx={"hit_prob":3,"hit_rate_est":4,"score_roi":5,"roi":6}[SORT]
    tmm={}
    for p_,g_,t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log order by 1,2"): tmm[(p_,g_)]=t_
    L=[]
    for r in rows:
        v=r[idx]
        if v is None: continue
        if os.environ.get('SKIPOLD')=='1' and r[0]<D('2025-07-01'): continue
        t=tmm.get((str(r[9]),r[0]))
        if t is None: continue
        L.append(dict(d=r[0],s=r[1],p=r[2],v=float(v),m=(1.0 if DER else float(r[7])/float(os.environ.get("MDIV") or 1.7857)),w=float(r[8]),pid=str(r[9]),ln=float(r[10]),t=t,b=blk(r[0])))
    if os.environ.get("REALM")=="1":
        rr=conn.execute("""with m as (select * from (values ('points','player_points'),('rebounds','player_rebounds'),('assists','player_assists'),('threes_made','player_threes'),('pra','player_points_rebounds_assists'),('pts_reb','player_points_rebounds'),('pts_ast','player_points_assists'),('reb_ast','player_rebounds_assists'),('stocks','player_blocks_steals'),('blocks','player_blocks'),('steals','player_steals'),('turnovers','player_turnovers')) v(prop,mk)),
        b as (select distinct on (game_date, lower(player), market_key, line, lower(side)) game_date, lower(player) pl, market_key, line, lower(side) sd, multiplier from nba_market.board_snapshots where bookmaker=%s and multiplier is not null and game_date>=DATE '2024-10-22' order by game_date, lower(player), market_key, line, lower(side), snapshot_ts desc)
        select g.game_date, replace(g.player_id,'nba_',''), g.prop, g.line, g.side, b.multiplier from nba_research.legs_graded g join nba_ref.players p on replace(p.player_id,'nba_','')=replace(g.player_id,'nba_','') join m on m.prop=g.prop join b on b.game_date=g.game_date and b.pl=lower(p.full_name) and b.market_key=m.mk and b.line=g.line and b.sd=lower(g.side) where g.app=%s""",(APP,APP)).fetchall()
        rm={(r[0],str(r[1]),r[2],float(r[3]),r[4]):float(r[5]) for r in rr}
        hit=0
        for l in L:
            v=rm.get((l["d"],l["pid"],l["p"],l["ln"],l["s"]))
            if v is not None:
                l["m"]=v if APP=="underdog" else v/1.7857; hit+=1
        print(f"REALM|app={APP}|legs={len(L)}|matched={hit}",flush=True)
    if os.environ.get("CONS")=="1":
        CT=float(os.environ.get("CTHR") or 0.55); CB=int(os.environ.get("CBOOKS") or 2)
        cr=conn.execute("""with m as (select * from (values ('points','player_points'),('rebounds','player_rebounds'),('assists','player_assists'),('threes_made','player_threes'),('pra','player_points_rebounds_assists'),('pts_reb','player_points_rebounds'),('pts_ast','player_points_assists'),('reb_ast','player_rebounds_assists'),('stocks','player_blocks_steals')) v(prop,mk)),
        c as (select game_date, lower(player) pl, market_key, line, p_over_mean p, books from nba_market.market_consensus where snapshot_label='window' and books>=%s)
        select g.game_date, replace(g.player_id,'nba_',''), g.prop, g.line, g.side, case when g.side='Over' then c.p else 1-c.p end
        from nba_research.legs_graded g join nba_ref.players p on replace(p.player_id,'nba_','')=replace(g.player_id,'nba_','') join m on m.prop=g.prop
        join c on c.game_date=g.game_date and c.pl=lower(p.full_name) and c.market_key=m.mk and c.line=g.line
        where g.app=%s and g.line_type=%s""",(CB,APP,LT)).fetchall()
        cm={(r[0],str(r[1]),r[2],float(r[3]),r[4]):float(r[5]) for r in cr}
        L2=[]
        for l in L:
            ps=cm.get((l["d"],l["pid"],l["p"],l["ln"],l["s"]))
            if ps is None or ps<CT: continue
            l["v"]=ps; L2.append(l)
        L=L2; print(f"CONS|app={APP}|lt={LT}|legs={len(L)}|days={len({l['d'] for l in L})}",flush=True)
    days={}
    for l in L: days.setdefault(l["d"],[]).append(l)
    ud=APP=="underdog" and not DER
    CP=1.788; SLB={2:1.0,3:1.0797,4:1.102}
    PWR={2:3.5 if ud else 3.0,3:6.0,4:10.0};
    if DER in ("sleeper","fliff"): PWR={M:(CP**M)*(SLB[M] if DER=="sleeper" else 1.0) for M in (2,3,4)}
    UFX={3:(3.25,1.09),4:(7.2,1.5),5:(10.0,2.5),6:(25.0,float(os.environ.get('F6B1') or 2.6),float(os.environ.get('F6B2') or 0.25))}; FLX={3:{3:float(os.environ.get('F3TOP') or 3.0),2:1.0},4:{4:float(os.environ.get('F4TOP') or 6.0),3:1.5},5:{5:10.0,4:2.0,3:0.4},6:{6:25.0,5:2.0,4:0.4}}
    def payout(legs,M,st):
        h=sum(l["w"] for l in legs); h=int(h)
        if os.environ.get("USEMULT")=="1" and not ud:
            if st=="P": return 0.0 if h!=M else PWR[M]*float(np.prod([l["m"] for l in legs]))
            base=FLX[M].get(h,0.0)
            if base==0.0: return 0.0
            return base*float(np.prod([l["m"] for l in legs if (l["w"]==1 or h==M)]))
        if st=="P":
            if h!=M: return 0.0
            return PWR[M]*float(np.prod([l["m"] for l in legs])) if ud else PWR[M]
        if ud:
            t=UFX[M]; k=M-h
            if k>=len(t): return 0.0
            return t[k]*float(np.prod([l["m"] for l in legs if (l["w"]==1 or k==0)]))
        return FLX[M].get(h,0.0)
    def struct(M): return "P" if M==2 else "F"
    # train bucket stats
    train=os.environ.get("TRAINALL")=="1"
    for THR in THRS:
        bs={}
        for d,ls in days.items():
            if not train and blk(d)<2: continue
            top={}
            for l in ls: top.setdefault((l["s"],l["p"]),[]).append(l)
            for k,v in top.items():
                v.sort(key=lambda x:-x["v"])
                bs.setdefault(k,[]).extend(x["w"] for x in v[:3])
        elig={k for k,v in bs.items() if len(v)>=150 and np.mean(v)>=THR}
        if os.environ.get('CONS')=='1': elig={(l['s'],l['p']) for ls in days.values() for l in ls}
        LSEL=float(os.environ.get("LSEL") or 0); LMIN=int(os.environ.get("LMIN") or 150)
        eligL=None
        if LSEL>0 and os.environ.get('WF')!='1':
            ls_={}
            for d,ls in days.items():
                if d>=D("2026-07-01"): continue
                for l in ls: ls_.setdefault((l["s"],l["p"],l["ln"]),[]).append(l["w"])
            eligL={k for k,v in ls_.items() if len(v)>=LMIN and np.mean(v)>=LSEL}
            print(f"LELIG|lsel={LSEL}|n={len(eligL)}",flush=True)
        print(f"ELIG|thr={THR}|train={'all' if train else 'older+last'}|{sorted(f'{a}.{b}' for a,b in elig)}",flush=True)
        for mix in MIXES:
            Ms=[int(x) for x in mix.split("+")]
            for N in NS:
                per={}; cnt={}; legc={}
                WF=os.environ.get("WF")=="1"; cum={}; WSEAS=[1.0,0.25,0.25,0.1]
                for d in sorted(days):
                    if WF:
                        eligL={k for k,(a,b) in cum.items() if b>=LMIN and a/b>=LSEL}
                    cand=sorted([l for l in days[d] if (eligL is not None and (l["s"],l["p"],l["ln"]) in eligL) or (eligL is None and (l["s"],l["p"]) in elig)],key=lambda x:-x["v"])
                    slips=[]; pc={}; tc={}
                    for si in range(N):
                        M=Ms[si%len(Ms)]; cur=[]
                        for l in cand:
                            if len(cur)==M: break
                            if any(l["pid"]==c["pid"] for c in cur) or any(l["t"]==c["t"] for c in cur): continue
                            if pc.get(l["pid"],0)>=PCAP or tc.get(l["t"],0)>=TCAP: continue
                            ids={c["pid"] for c in cur}|{l["pid"]}
                            if any(len(ids&{c["pid"] for c in S})>=2 for S in slips): continue
                            cur.append(l)
                        if len(cur)<M: continue
                        slips.append(cur)
                        for c in cur: pc[c["pid"]]=pc.get(c["pid"],0)+1; tc[c["t"]]=tc.get(c["t"],0)+1
                    if WF:
                        for l in days[d]:
                            a=cum.setdefault((l["s"],l["p"],l["ln"]),[0.0,0.0]); a[0]+=l["w"]*WSEAS[l["b"]]; a[1]+=WSEAS[l["b"]]
                    if slips:
                        pr=[payout(S,len(S),struct(len(S)))-1.0 for S in slips]
                        per[d]=(sum(pr),len(slips),blk(d))
                if not per: continue
                if os.environ.get("DUMP")=="1": print("DAYS|"+APP+"|"+str(THR)+"|"+mix+"|"+str(N)+"|"+";".join(f"{d.isoformat()}:{per[d][0]:.3f}:{per[d][1]}" for d in sorted(per)),flush=True)
                ks=sorted(per); x=np.array([per[k][0] for k in ks]); n=np.array([per[k][1] for k in ks]); bb=np.array([per[k][2] for k in ks])
                tot=x.sum()/n.sum(); cs=np.cumsum(x); dd=float((np.maximum.accumulate(cs)-cs).max()); run=bst=0
                for v in x: run=run+1 if v<0 else 0; bst=max(bst,run)
                parts=" ".join(f"{nm}={100*x[bb==k].sum()/n[bb==k].sum():+.1f}%/{int((bb==k).sum())}d" if (bb==k).sum() else f"{nm}=-" for k,nm in enumerate(["post","pre","last","old"]))
                w20=min(x[i:i+20].sum() for i in range(0,max(len(x)-19,1)))
                print(f"PF|thr={THR}|mix={mix}|N={N}|days={len(x)}|slips/day={n.mean():.1f}|ROI={100*tot:+.1f}%|units={x.sum():+.0f}|losing_days={100*(x<0).mean():.0f}%|maxDD={dd:.0f}u|losing_run={bst}d|worst_day={x.min():+.1f}u|worst20d={w20:+.0f}u|{parts}",flush=True)
main()
