import json,re,sys,collections,unicodedata,gzip
sys.path.insert(0,'/tmp/hs/ext')
F=json.load(open('/tmp/pk/tw/out/pack/fill.json')); sus={s[0][0] for s in json.load(open('/tmp/pk/sus.json'))}
no=lambda s:unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower()
SENS=re.compile(r'\b(sin|con|cero|zero|light|diet|deslactosad\w*|reducid\w*|bajo|integral|organic\w*|stevia|descafeinad\w*|picante|sal|azucar)\b')
c=collections.Counter(); K=[]
for f in F:
    if f['level']<2: c['words differ']+=1; continue
    if f['src'] in sus: c['source list suspicious']+=1; continue
    if f['agree'] is not None and f['agree']<.6: c['sources disagree']+=1; continue
    a,b=set(SENS.findall(no(f['name']))),set(SENS.findall(no(f['src_name'])))
    if (a^b)-{'con','sal','azucar'}: c['sensitive word']+=1; continue
    c['kept']+=1; K.append(f)
print(c,collections.Counter(f['level'] for f in K),'3+',sum(f['st']>=3 for f in K)); json.dump(K,open('/tmp/pk/twk.json','w'),ensure_ascii=False)
for i,f in enumerate(K): print(i,f['level'],f['name'][:62],'<-',f['src_name'][:62])
