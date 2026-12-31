import re, requests, robots_rules as RR
r=requests.get("https://jotajotafoods.com/wp-json/wp/v2/media?per_page=100&page=1&mime_type=application/pdf&_fields=source_url,title,date",headers={"User-Agent":RR.UA},timeout=60)
print("DG",r.status_code,r.headers.get("content-type"),dict(r.headers)); print("DG", re.sub(r"\s+"," ",r.text)[:1500])
