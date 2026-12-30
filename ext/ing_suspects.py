import gzip,json,re,collections,unicodedata,random
R=json.load(gzip.open('/tmp/pk/ing/out/pack/ing.jgz','rt'))
no=lambda s:unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower()
D={'food','pet','supplement','alcohol'}
F=[r for r in R if r[3] in D]
V=collections.Counter(); 
for r in F: V.update(set(re.findall(r'[a-z]{3,}',no(r[5]))))
MK=re.compile(r"ideal|perfect|disfrut|delici|nuestr|descubr|calidad|experiencia|beneficio|proposito|modo de|consejo|presentacion|caracteristic|informacion|preparaci|instruccion|taza|cucharad|al gusto|corta |mezcla bien|hornea|favorit|compartir|sabor unic|contribuye|ayuda|proporciona|aporta|elabora|origen|terminos|condiciones|conserv(?:ese|ar en)|vencimiento|registro|fabricad|distribuid|empac|porcion|www|http|\bpara (?:tu|toda|el|la)\b|dise(?:n|)ad|fortalec|energia|\bsin conserv|\bgracias\b|cocin|producto|uso:|incluye|marca|servir|sirve|tamano|mantenga|refriger|tel:|calorias|proteinas? \d|\bkcal\b|\bfincas?\b|cosech|grano a grano|sujeto|consulte|advertenc")
CO=re.compile(r'behentrimonium|methosulfate|cocamidopropyl|laureth|dimethicone|quaternium|parfum|phenoxyethanol|cetearyl|paraben(?!o)|methylisothiazol')
ADJ=re.compile(r'^(?:s\b|es\b|de |del |la |el |los |las |en |con |como |para |que |sin |y |a |al |naturales|selectos|favoritos|esenciales|tropicales|frescos|seleccionad|principales|activos?|por |mas |esta|este|son |funcional)')
S=[];why=collections.Counter()
for r in F:
    t=no(r[5]).strip(); w=re.findall(r'[a-z]{3,}',t); q=set()
    if MK.search(t): q.add('words')
    if CO.search(t) and r[3]!='supplement': q.add('cosmetic')
    if ADJ.search(t): q.add('start')
    bad=[x for x in w if V[x]<4]
    if len(w)>=4 and len(bad)/len(w)>.12: q.add('garbled')
    if ',' not in t and len(t)>70: q.add('nocomma')
    if len(t)<4 or not w: q.add('empty')
    if re.search(r'\d{4,}|[|_~{}<>=«»]',t): q.add('signs')
    if len(t)>1500: q.add('long')
    if q: S.append((r,sorted(q))); why.update(q)
print(len(F),len(S),why, 'chars',sum(len(s[0][5]) for s in S)); print(collections.Counter(s[0][3] for s in S),'3+',sum(s[0][4]>=3 for s in S))
json.dump(S,open('/tmp/pk/sus.json','w'),ensure_ascii=False)
random.seed(3); ok={s[0][0] for s in S}
print('--- not suspected sample'); [print(r[1][:35] if r[1] else None,'|',r[5][:130].replace('\n',' ')) for r in random.sample([r for r in F if r[0] not in ok],40)]
