import json,re,collections
O=json.load(open('w3.json')); N=json.load(open('w3near.json')); out=[]; seen=set()
BAD=re.compile(r'(?i)^con extractos|gracias a|ideal para|ayuda|suaviza|\brico en\b|permite|tamaño molecular|promov|descubre|compra|\bpiel\b.*\bcabello\b')
def good(t):
    if not t: return None
    t=re.sub(r'(?i)^ingredientes?\s*:\s*','',t.replace('\n',' ')).strip(' .')
    if BAD.search(t) or t.count(',')<2 or ': ' in t[:60]: return None
    if re.search(r'(?i)aqua|water|glycer|parf|sulf',t) and t.count(',')<5: return None
    return t.replace('[','(').replace(']',')')
DRO=set('humectante sku body polvo fragancia hidratante capilar mascarilla flexible endulzante gramo refrescante frasco tubo jarabe sin_sal spf bolsa caja'.split())
EX=set('feel corporal extra sabor suero aceite nada chocolate oscuro para'.split())
for o in O:
    t=good(o['ing']); 
    if o['ni'] and t: seen.add(o['ean']); out.append(dict(ean=o['ean'],name=o['name'],title=o['titles'][0].strip(),url=o['pages'][0],ing=t,kind='exact'))
C=[]
for o in N:
    if o['ean'] in seen or not o['ni']: continue
    t=good(o['ing'])
    if t and set(o['miss'])<=DRO|{'cholcolate','gramo','n60'} and len(o['extra'])<=1: seen.add(o['ean']); C.append(dict(ean=o['ean'],name=o['name'],title=o['title'].strip(),url=o['url'],ing=t,kind='near',extra=o['extra'],miss=o['miss']))
print(len(out),len(C)); 
for i,c in enumerate(C): print(i,c['name'][:60],'|',c['title'][:55],'|+',*c['extra'],'|-',*c['miss'],'|',c['ing'][:60],'…',c['ing'][-30:])
json.dump([out,C],open('w3cand.json','w'),ensure_ascii=False)
print('EXACT'); [print(o['name'][:50],'|',o['ing'][:70],'…',o['ing'][-50:]) for o in out]
pp=collections.Counter()
for o in O:
    if o['pics'] and not o['ing']: pp[o['site']]+=1
print(pp); s=set()
for o in O:
    if o['pics'] and o['site'] not in s: s.add(o['site']); print(o['site'],o['pics'][0])
