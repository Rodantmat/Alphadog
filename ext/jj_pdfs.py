"""Data sheets (PDF text) published by Jota Jota Foods, importer of Colombian food in Spain. robots.txt respected, 1 request a second, stops at the first refusal.
Usage: python jj_pdfs.py <out>   -> out/jj.jgz [{url,title,text}]  and catalogue pages"""
import gzip, io, json, os, re, sys, time, requests
from pypdf import PdfReader
import robots_rules as RR
H = {"User-Agent": RR.UA}; B = "https://jotajotafoods.com"; out = sys.argv[1]; os.makedirs(out, exist_ok=True)
rp = RR.parse(requests.get(B + "/robots.txt", headers=H, timeout=30).text); M = []
for pg in range(1, 12):
    r = requests.get(B + f"/wp-json/wp/v2/media?per_page=100&page={pg}&mime_type=application/pdf&_fields=source_url,title,date", headers=H, timeout=60); time.sleep(1)
    if r.status_code != 200: print("JJ list", pg, r.status_code); break
    try: J = r.json()
    except ValueError:
        i = r.text.find("[{"); print("JJ odd answer", pg, r.headers.get("content-type"), repr(r.text[:120])); J = json.loads(r.text[i:]) if i >= 0 else []
        if not J: break
    M += [(m["source_url"], m["title"]["rendered"], m["date"]) for m in J]
print("JJ media", len(M), flush=True); R, st, cat = [], {}, 0
for u, t, d in M:
    if re.search(r"(?i)cat[aá]logo", u):
        cat += 1
        if cat > 1: continue
    if not RR.allowed(rp, u): continue
    try: r = requests.get(u, headers=H, timeout=60)
    except requests.RequestException: continue
    time.sleep(1); st[r.status_code] = st.get(r.status_code, 0) + 1
    if r.status_code in (403, 429): print("JJ stopped", r.status_code, u); break
    if r.status_code != 200 or len(r.content) > 80e6: continue
    try: x = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages[:300])
    except Exception as e: x = "ERR " + type(e).__name__
    R.append(dict(url=u, title=t, date=d, text=x[:400000], size=len(r.content)))
json.dump(R, gzip.open(out + "/jj.jgz", "wt"), ensure_ascii=False)
print("JJ read", len(R), st, "with ingredients", sum("INGREDIENTES" in x["text"].upper() for x in R), "with table", sum("NUTRICIONAL" in x["text"].upper() for x in R), "with barcode", sum(bool(re.search(r"(?<!\d)770\d{10}(?!\d)", x["text"])) for x in R))
