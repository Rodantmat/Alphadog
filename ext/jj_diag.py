import requests, time, robots_rules as RR
H={"User-Agent":RR.UA}
for u in ("https://jotajotafoods.com/wp-json/wp/v2/media?per_page=100&page=1&mime_type=application/pdf&_fields=source_url,title,date","https://jotajotafoods.com/wp-json/wp/v2/media?per_page=100&page=1&mime_type=application/pdf"):
    r=requests.get(u,headers=H,timeout=60); print("DG",r.status_code,r.headers.get("content-type"),r.headers.get("server"),len(r.text),repr(r.text[:300])); time.sleep(3)
