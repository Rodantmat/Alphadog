import os,sys,re,json
sys.argv=["x","0","1","0"]; os.environ["ORT_THREADS"]="4"; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import psycopg, ocr_batch as ob, ocr_block as bl
con=psycopg.connect(os.environ["DATABASE_URL"],autocommit=True); ob.load_refused(con); cur=con.cursor(); ob.build_vocab(cur)
rows=con.execute(r"""select p.ean,p.name,f.domain,r.image_url,r.result->'v6'->'tried' from cpdb.label_reads r join cpdb.products p using(ean) join cpdb.product_flags f using(ean)
 where f.domain='food' and p.ingredients is null and r.result->'v6'->>'lines' ~* 'ngredientes?\s*:' order by md5(p.ean||'z') limit 16""").fetchall()
for e,n,d,u,tr in rows:
    b=ob.fetch(u)
    if b is None: print("DBG nofetch",e); continue
    a=bl.decode(b); bx=bl.boxes(a,"small"); hd=[x["t"][:50] for x in bx if bl.HEAD.search(bl.fold(x["t"]))]
    cand,crop,_=bl.read_ingredients(a,"small")
    if not cand: print("DBG NOCAND",e,n[:30],tr,len(bx),hd,[x["t"][:40] for x in bx if "ngred" in bl.fold(x["t"])][:3]); continue
    full,conf=cand[0][0],cand[0][1]; t=bl.cut_tail(full); c=crop[0][0] if crop else None
    f=bl.fold(full); w=re.findall(r"[a-z]{3,}",f)
    print("DBG",e,n[:30],tr,"conf",round(conf,2),"junk",bool(bl.JUNK.search(f)) and bl.JUNK.search(f).group(),"commas",len(re.findall(r"[,;]",full)),"agree",round(bl.agree(t,bl.cut_tail(c)),2),"vocab",round(sum(x in ob.VOCAB for x in w)/max(1,len(w)),2),"good",ob.good_ingredients(t,"food"),"|",full[:260],flush=True)
