import os,sys,re,json
sys.argv=["x","0","1","0"]; os.environ["ORT_THREADS"]="4"; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import psycopg, ocr_batch as ob, ocr_block as bl, ing_lines_job as il
con=psycopg.connect(os.environ["DATABASE_URL"],autocommit=True); ob.load_refused(con); cur=con.cursor(); ob.build_vocab(cur)
rows=con.execute(r"""select p.ean,p.name,f.domain,r.image_url,r.result->'v6'->'tried' from cpdb.label_reads r join cpdb.products p using(ean) join cpdb.product_flags f using(ean)
 where f.domain='food' and p.ingredients is null and r.result->'v6'->>'lines' ~* 'ngredientes?\s*:' order by md5(p.ean||'z') limit 140""").fetchall()
for e,n,d,u,tr in rows:
    b=ob.fetch(u)
    if b is None: print("DBG nofetch",e); continue
    a=bl.decode(b); bx=bl.boxes(a,"small"); hd=[x["t"][:50] for x in bx if bl.HEAD.search(bl.fold(x["t"]))]
    cand,crop,_=bl.read_ingredients(a,"small")
    if not cand: print("DBG NOCAND",e,n[:30]); continue
    full,conf=cand[0][0],cand[0][1]; c=crop[0][0] if crop else None
    print("DBG","KEEP" if il.refine(full,c,conf,n,d,ob.VOCAB) else "no  ",e,n[:34],round(conf,2),"|",(il.refine(full,c,conf,n,d,ob.VOCAB) or ("<"+str(il.judge(c,n,d,ob.VOCAB,il._V.get("b",{}))[1])+"> "+il.tidy(full)))[:330],flush=True)
