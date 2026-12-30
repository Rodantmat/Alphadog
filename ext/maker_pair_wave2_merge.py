import json,glob,os,collections,random,re
from PIL import Image,ImageDraw
SRC={}
for pre,d in (('','mp2'),('x','mp3')):
    f=glob.glob(f'/tmp/pk/{d}/**/list.json',recursive=True)[0]
    for o in json.load(open(f)):
        if o['files']: SRC[pre+o['files'][0][0]]=(o,os.path.dirname(f)+'/'+o['files'][0][0])
RD={}
for f in glob.glob('/tmp/pk/read/m/m_*.jsonl'):
    for l in open(f): r=json.loads(l); RD[r['id']]=r
print(len(SRC),len(RD))
by=collections.defaultdict(list); info={}
for i,(o,p) in SRC.items():
    r=RD.get(i)
    if not r or r['match']!='yes': continue
    for e,n,ni,nn,st in o['eans']: by[e].append((r,o,p)); info[e]=(n,ni,nn,st)
txt={o['ean']:o for o in json.load(open('/tmp/pk/w2text.json'))}
out=[]; conf=0; shots=[]
for e in set(by)|set(txt):
    t=txt.get(e); n,ni,nn,st=info.get(e) or (t['name'],t['ni'],t['nn'],t['st'])
    T=[x for x in by[e] if (x[0].get('per_100') or x[0].get('per_serving'))]; I=[x for x in by[e] if x[0].get('ingredients')]
    k={json.dumps(x[0].get('per_100') or x[0].get('per_serving'),sort_keys=True) for x in T}
    if len(k)>1: conf+=1; print('two tables',n,[x[2][-10:] for x in T]); T=[]
    li=t['ing'] if t and t.get('ing') else (I[0][0]['ingredients'] if I and len({x[0]['ingredients'] for x in I})==1 else None)
    r=T[0][0] if T else {}
    note=str(r.get('note') or '')
    if re.search(r'(?i)prepar',note) and not r.get('per_100'): r={}
    o=dict(ean=e,match='yes',basis=r.get('basis'),per_100=r.get('per_100') if nn else None,per_serving=r.get('per_serving') if nn else None,serving_g=r.get('serving_g'),serving_unit=r.get('serving_unit'),ingredients=(li or '').replace('[','(').replace(']',')') or None if ni else None,not_significant=r.get('not_significant'),note=note,urls=[x[1]['pics'][0] for x in (T or I)][:1] or (t or {}).get('pages',[])[:1],src='maker:'+(t or by[e][0][1])['site'].replace('www.',''))
    if o['per_100'] or o['per_serving'] or o['ingredients']: out.append(o); shots.append((o,n,(T or I or [(0,0,None)])[0][2]))
open('/tmp/hs/ext/vision_in/makerw2_1230.jsonl','w').write(''.join(json.dumps(o,ensure_ascii=False)+'\n' for o in out)); json.dump(shots,open('/tmp/pk/w2shots.json','w'))
print(len(out),sum(bool(o['per_100'] or o['per_serving']) for o in out),sum(bool(o['ingredients']) for o in out),'conflicts',conf)
random.seed(11); P=[s for s in shots if s[2]]; u={}
for s in P: u.setdefault(s[2],s)
S=random.sample(list(u.values()),24)
for k in range(0,24,6):
    W=Image.new('RGB',(1950,1560),'white')
    for j,(o,n,p) in enumerate(S[k:k+6]):
        im=Image.open(p).convert('RGB'); z=min(645/im.width,770/im.height); W.paste(im.resize((int(im.width*z),int(im.height*z))),((j%3)*650,(j//3)*780))
        print(k//6,j,n,'|',json.dumps(o['per_100'] or o['per_serving']).replace('"',''),o['basis'],o['serving_g'],'| ING',(o['ingredients'] or '')[:150],'|',o['note'][:100])
    W.save(f'/tmp/pk/w2_{k//6}.jpg',quality=88)
