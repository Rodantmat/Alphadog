import requests, json, time
S=requests.Session(); S.headers["User-Agent"]="ColombiaProductDB/1.0 (+https://github.com/Rodantmat/colombia-product-db)"
c=S.get("https://index.commoncrawl.org/collinfo.json",timeout=60).json(); print([x["id"] for x in c[:5]])
api=c[0]["cdx-api"]
for u in ("*.com.co","*.co"):
    r=S.get(api,params={"url":u,"output":"json","showNumPages":"true"},timeout=120); print(u,r.status_code,r.text[:200]); time.sleep(3)
for flt in (r"~url:.*/(products|producto|productos)/[^/]+/?$", ):
    t=time.time(); r=S.get(api,params={"url":"*.com.co","output":"json","fl":"url","filter":["=status:200",flt],"page":5},timeout=300)
    l=r.text.splitlines(); print(r.status_code,len(l),time.time()-t,l[:3],l[-2:])
