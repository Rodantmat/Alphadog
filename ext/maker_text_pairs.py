import json,glob,re,collections,sys
sys.path.insert(0,'/tmp/hs/ext')
from fithub_match import line
g=lambda s:json.load(open(glob.glob(f'/tmp/pk/mk/**/{s}.jgz',recursive=True)[0]))
P=g('products')
ROW=[('energy_kcal',r'(energ|calor)'),('saturated_fat_g',r'gras\w* saturad'),('trans_fat_g',r'gras\w* trans|ácidos grasos trans'),('fat_g',r'gras\w* total|^grasas?$'),('added_sugars_g',r'az(\.|[uú]cares)? *a[ñn]adid'),('sugars_g',r'az[uú]cares( totales)?$'),('carbohydrates_g',r'carbohidratos?'),('fiber_g',r'fibra'),('protein_g',r'prote[ií]na'),('sodium_mg',r'^sodio')]
num=re.compile(r'^(\d+(?:[.,]\d+)?)\s*(kcal|g|mg)?\.?$',re.I)
def table(t):
    m=re.search(r'(?im)^por\s*100\s*(g|ml)\b.*$',t)
    if not m: return None
    L=t[m.end():].split('\n'); h,ps={},{}
    for i,x in enumerate(L[:70]):
        k=next((k for k,r in ROW if re.search(r,re.sub(r'[*\d]|\(.*?\)','',x).strip().lower())),None)
        if not k or k in h: continue
        v=[num.match(y.strip()) for y in L[i+1:i+3]]
        if len(v)<2 or not v[0]: continue
        for d,q in ((h,v[0]),(ps,v[1])):
            if q:
                n=float(q[1].replace(',','.')); u=(q[2] or '').lower()
                if k.endswith('_g') and u=='mg': n=round(n/1000,3)
                if k=='sodium_mg' and u=='g': n*=1000
                d[k]=n
    s=re.search(r'(?i)porci[oó]n[^\n(]*\(\s*(?:aprox\.?\s*)?(\d+(?:[.,]\d+)?)\s*(g|ml)\b',t)
    return m[1].lower(),h,ps,float(s[1].replace(',','.')) if s else None
def ing(t):
    m=re.search(r'(?s)Valores nutricionales\nPrevious\nNext\n(.{30,2500}?)(?=\nContiene|\nProducto elaborado|\n?Contiene leche)',t)
    if m: x=m[1].replace('\n',' ')
    else:
        x=None
        for m in re.finditer(r'(?im)^\W*(?:ingredientes?|composici[oó]n)(?: principales)?\W*[:\n]\s*(.{8,2500})$',t):
            y=re.split(r'(?i)\s*(?:al[eé]rgenos?\s*:|\bcontiene\b|puede contener|elaborado en|\bpuede tener|\*\s?DSM|presentaci[oó]n comercial)',m[1])[0].strip()
            if ',' in y and not re.search(r'(?i)entre otr|informaci[oó]n nutri|seleccionad|sumérgete|disfruta|cucharad|\btazas?\b|en su punto',y) and len(y)<2400: x=y; break
        if not x: return None
    x=re.split(r'\.?\s*INGREDIENTS\s*:',x)[0]
    x=re.sub(r'[¹²³⁴´\u200b®]|\((?:1|2)\)(?:,\(2\))?','',x)
    x=re.sub(r'(?<=[a-zñáéíóú]{3}) ?(?:1,2|[1234])(?=[ ,)(])',' ',x)
    x=re.sub(r'\s+([,.)])',r'\1',re.sub(r'\s+',' ',x)).strip(' .*,-')
    return None if x.lower().startswith('alérg') else x
NES=[('nestum-arroz',r'nestum.*arroz',''),('nestum-trigo-miel',r'(?=.*nestum).*trigo miel','batido'),('nestum-trigo-banano-manzana',r'nestum trigo, banano y manzana',''),('nestum-vainilla',r'nestum vainilla','batido'),('nestum-5-cereales',r'(?=.*nestum).*5 cereales','quinoa'),('cereal-infantil-cerelac',r'cerelac',''),
 ('klim-1-deslactosado',r'(?=.*klim)(?=.*1 ?\+).*deslactosad',''),('klim-2-3-anos',r'klim 1\+','deslact|esencial|fortiprotect|prebio'),('klim-clasica',r'klim cl[aá]sica','milo'),('klim-esencial',r'klim.*esencial','deslact'),('klim-nutriadvance',r'nutri ?advance',''),
 ('nan-comfort-3',r'(?=.*nan)(?=.*comfort).*(etapa 3| 3 )',''),('nan-supreme-3',r'nan supreme.* 3 ',''),('nan-optipro-3',r'nan optipro.*(etapa| ) ?3',''),('nestogeno',r'nest[oó]geno.* 3 ','confortis|lcomfortis|comfortis'),('galletas-gerber',r'galletas gerber.*(infantiles|10 meses)',''),('puffs-gerber-banana-fresa',r'gerber banana fresa',''),('puffs-gerber-banana-naranja',r'banana naranja gerber',''),('compota-gerber-manzana$',r'compota manzana.*gerber','')]
out=[]; tabs=[]
def add(site,r,e,n,ni,nn,st,t100=True):
    t=table(r['text']) if t100 else None; i=ing(r['text'])
    if t and 'energy_kcal' in t[1] and site=='www.nestlefamilynes.co' and t[1]['energy_kcal']<250 and 'compota' not in r['url']: t=None   # table of the prepared drink
    o={'ean':e,'match':'yes','basis':('100'+t[0]) if t else None,'per_100':t[1] if t and nn else None,'per_serving':t[2] if t and nn else None,'serving_g':t[3] if t else None,'serving_unit':'g','ingredients':i if ni else None,'note':'','urls':[r['url']],'src':'maker:'+site.replace('www.','')}
    if o['per_100'] or o['ingredients']: out.append((o,n,r,st))
for site in ('www.nestlefamilynes.co',):
    S=g(site.replace('.','_'))
    for slug,rx,no in NES:
        R=[r for r in S if re.search('/producto/'+slug,r['url'])]
        if not R: print('no page',slug); continue
        if len(R)>1: R=[min(R,key=lambda r:len(r['url']))]
        for e,n,b,ni,nn,st in P[site]:
            if (ni or nn) and re.search(rx,(n or '')+' ',re.I) and not(no and re.search(no,n,re.I)): add(site,R[0],e,n,ni,nn,st)
DV=[('queso-pera',r'queso pera|6u 228g pera|del pera','picc|light|bocadillo|bloque'),('trenza',r'trenza',''),('ghee',r'ghee',''),('1923',r'1923',''),('mozzarella',r'mozzarella semiduro bloque',''),('parmesano',r'parmesano','')]
S=g('delvecchio_com_co')
for r in S: print('DV',r['url'][33:],r['title'][:50],table(r['text']),'|',(ing(r['text']) or '')[:200])
for slug,rx,no in DV:
    R=[r for r in S if slug in r['url']]
    for e,n,b,ni,nn,st in P['delvecchio.com.co']:
        if R and (ni or nn) and re.search(rx,n or '',re.I) and not(no and re.search(no,n,re.I)): add('delvecchio.com.co',R[0],e,n,ni,nn,st)

D=[r for r in g('dulcesdelvalle_com') if '/feed/' not in r['url'] and ing(r['text'])]
DU=[('brevas rellenas',r'brevas',''),('bugue.itas de leche',r'bugue.itas',''),('desamargado',r'desamargado',''),('cortado de leche',r'cortado','cero|stevia'),('marqueta combinada',r'marqueta combinada|marqueta.*combinada',''),('bocadillo relleno',r'bocadillo relleno',''),('panelitas? de leche dura',r'panelita.*dura',''),('panelitas? .*blanda',r'panelita.*blanda',''),('panelitas de leche x',r'panelita.*x ?(100|10 ?un)',''),('manjarblanco mini ?mates',r'minimates|mini mates',''),('manjar ?blanco.*lechera',r'manjar ?blanco.*lechera',''),('manjarblanco mate',r'(mate.*manjar|mate solo manjar)',''),('obleas con dulce de leche',r'obleas.*dulce de leche',''),('gelatina blanca',r'gelatina blanca',''),('arequipe.*stevia',r'arequipe.*stevia',''),('bocadillo.*stevia',r'bocadillo.*stevia',''),('dulcecitos surtidos',r'dulcecitos.*surtidos',''),('marqueta.*jale|jale',r'jale',''),('cocadas? .*',r'cocadas? dulces del valle',''),('sellitos',r'sellitos',''),('zzz','zzz','')]
for slug,rx,no in DU:
    R=[r for r in D if re.search(slug,r['title'],re.I)]; L=collections.Counter(ing(r['text']) for r in R)
    print('DU',slug,len(R),[ (v,k[:230]) for k,v in L.most_common(4)])
    if len(L)!=1: continue
    for e,n,b,ni,nn,st in P['dulcesdelvalle.com']:
        if e.startswith('7704872') and ni and re.search(rx,n or '',re.I) and not(no and re.search(no,n,re.I)) and e not in {o['ean'] for o,*_ in out}: add('dulcesdelvalle.com',R[0],e,n,ni,nn,st)
print()
for o,n,r,st in out: print(o['ean'],'|',n,'|',r['url'].rsplit('/producto',1)[-1],'|',o['basis'],o['per_100'],o['serving_g'],'| L:',(o['ingredients'] or '')[:260])
json.dump([o for o,*_ in out],open('/tmp/pk/mkout1.json','w'),ensure_ascii=False)
