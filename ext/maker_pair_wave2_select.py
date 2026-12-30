import json,re,collections
O=json.load(open('/tmp/pk/w2.json')); N=json.load(open('/tmp/pk/w2near.json'))
MISS=set('porcionado porcionada familia snack pasaboca margarina esparcible congelado cong grm sku est alfresco trozo pague lleve maqueta emp vas grms und unds kg frozen prom gt pechug congelada premezcla estuche tarrina galleta mix familiar'.split())
SITE={'mccain.com.co':{'papa','croqueta','triangular'},'monterojo.co':{'mini'},'www.milo.com.co':{'leche','malteada','polvo'},'konfyt.com':{'dietetico'},'pasco.com.co':{'dulce'}}
EXT=set('n1 n3 n6 n12 n4 n5 n24 pack six uht superlitro abeja estilo multiempaque estuche unidade grm n250 n500 n600 bolsa producto xl mamaia'.split())
seen={o['ean'] for o in O}; add=[]
for o in N:
    if o['ean'] in seen or 'adro' in o['site']: continue
    if set(o['miss'])<=MISS|SITE.get(o['site'],set()) and set(o['extra'])<=EXT and (o['ing'] or o['tab'] or o['pics']):
        seen.add(o['ean']); o['pages']=[o['url']]; o['titles']=[o['title']]; add.append(o); print(o['site'][:14],'|',o['name'][:60],'|',o['title'][:50],'|-',*o['miss'],'|+',*o['extra'])
A=[o for o in O if 'adro' not in o['site'] and not re.search(r'(?i)surtido|combo',(o['name'] or '')+o['titles'][0])]+add
print(len(O),len(add),len(A)); need=collections.Counter()
for o in A:
    o['pics']=[re.sub(r'_?\{width\}x?','',u) for u in o['pics']][:2] if (o['ni'] and not o['ing']) or (o['nn'] and not o['tab']) else []
    need['pic']+=bool(o['pics']); need['text']+=bool(o['ing'] or o['tab'])
U=collections.defaultdict(list)
for o in A:
    for u in o['pics']: U[u].append(o['ean'])
print(need,'unique pictures',len(U)); json.dump(A,open('/tmp/pk/w2sel.json','w'),ensure_ascii=False)
print('\n'.join(f"{o['site'][:12]} | {o['name'][:40]} | {o['ing'][:200]}" for o in A if o['ing']))
