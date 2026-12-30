import json,glob,re,collections,sys,unicodedata
sys.path.insert(0,'/tmp/hs/ext'); sys.argv=['x']
src=open('/tmp/pk/mkbuild.py').read(); a=src.index('ROW='); b=src.index('NES=['); exec("import re\n"+src[a:b])
from fithub_match import line
from name_match_all import sizes
P=json.load(open(glob.glob('/tmp/pk/mk3/**/products.jgz',recursive=True)[0])); M=json.load(open('/tmp/hs/ext/data/maker_sites_3.json'))
DROP=set('producto natural bolsa frasco caja botella paquete tarro doypack unidades und uds familiar nuevo lata sobre vaso tajado tajada bloque x dp pet zipper display precio especial gr grs kg lb ml oz de la el los las en con y a'.split())
no=lambda s:unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower()
def core(s,rx):
    s=re.sub(rx,' ',no(s)); return frozenset(w for w in line(s,'') if w not in DROP and len(w)>1)
def tabpics(r):
    B={}
    for u,a in r['pics']:
        f=u.split('?')[0].rsplit('/',1)[-1]
        if re.search(r'(?i)tabla|nutri[ct]|nutri-?fact|informaci|_ing|ingredient',f+' '+a) and not re.search(r'(?i)medidas|logo|icon|cantidades',f):
            k=re.sub(r'[-_]\{?(\d{2,4}|width)?\}?x\d*(?=\.)|-scaled(?=\.)','',f); m=re.search(r'[-_](\d+)x\d*\.',f); w=int(m[1]) if m else 9999
            if k not in B or w>B[k][0]: B[k]=(w,u)
    return [u for w,u in B.values()]
NEAR=[]
def near(d,e,name,st,ni,nn,k,by):
    c=[]
    for q,v in by.items():
        if not q or not k: continue
        i=k&q; 
        if len(i)>=max(1,.5*len(k|q)): c.append((len(i)/len(k|q),q))
    c.sort(key=lambda x:-x[0])
    for sc,q in c[:2]:
        r,i,t,p=next(iter(by[q].values())); NEAR.append(dict(site=d,ean=e,name=name,st=st,ni=ni,nn=nn,url=r['url'],title=r['title'].replace('\n',' '),ing=i,tab=t,pics=p[:3],miss=sorted(k-q),extra=sorted(q-k)))
OUT=[]; tot=collections.Counter()
for d in M:
    f=glob.glob(f'/tmp/pk/mk3/**/{d.replace(".","_")}.jgz',recursive=True)
    if not f: continue
    BR=collections.Counter(no(x[2]) for x in P.get(d,[]) if x[2]); rx='|'.join([no(M[d][0])]+[r'\b'+re.escape(b)+r'\b' for b in BR if len(b)>2]); R=[r for r in json.load(open(f[0])) if '/wp-json/' not in r['url'] and not r['url'].endswith('/feed/') and '/en/' not in r['url']]
    by=collections.defaultdict(dict); common=collections.Counter(u for r in R for u in tabpics(r))
    tpl=collections.Counter(ing(r['text']) for r in R)
    for r in R:
        i,t=ing(r['text']),table(r['text']); p=[u for u in tabpics(r) if common[u]<=max(2,len(R)*.25)]
        if i and tpl[i]>max(3,len(R)*.12): i=None      # one text on many pages belongs to the page frame
        if t and len(t[1])<4: t=None
        if i or t or p: by[core(r['title'].replace('\n',' '),rx)][r['url']]=(r,i,t,p)
    n=0; un=[]
    for e,name,brand,ni,nn,st in P.get(d,[]):
        if not(ni or nn): continue
        k=core(name,rx); h=by.get(k) if k else None
        if not h: un.append((st,name or '')); near(d,e,name,st,ni,nn,k,by); continue
        H=list(h.values()); z=sizes(name); same=[x for x in H if z and sizes(x[0]['title'])&z] or H
        L={x[1] for x in same if x[1]}; T={json.dumps(x[2]) for x in same if x[2]}
        o=dict(site=d,ean=e,name=name,st=st,ni=ni,nn=nn,pages=[x[0]['url'] for x in same],titles=[x[0]['title'] for x in same],ing=next(iter(L)) if len(L)==1 and ni else None,tab=json.loads(next(iter(T))) if len(T)==1 and nn else None,pics=[u for x in same for u in x[3]][:4])
        if o['ing'] or o['tab'] or o['pics']: OUT.append(o); n+=1; tot['pairs']+=1; tot['list']+=bool(o['ing']); tot['table']+=bool(o['tab']); tot['pic only']+=bool(o['pics'] and not(o['ing'] or o['tab']))
    print('##',d,'pages',len(R),'useful',sum(len(v) for v in by.values()),'gaps',len([1 for x in P.get(d,[]) if x[3] or x[4]]),'paired',n,'| unpaired:',[x[1][:45] for x in sorted(un,reverse=True)[:0]],'| pages:',[next(iter(v.values()))[0]['title'].replace('\n',' ')[:40] for k,v in list(by.items())[:5] if v])
print(tot,len(NEAR)); json.dump(NEAR,open('/tmp/pk/w3near.json','w'),ensure_ascii=False); json.dump(OUT,open('/tmp/pk/w3.json','w'),ensure_ascii=False)
