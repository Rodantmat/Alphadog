"""Analysis only: where Colanta keeps the table behind "Ver tabla nutricional"."""
import re, requests, time, robots_rules as rr
S = requests.Session(); S.headers["User-Agent"] = rr.UA
rp = rr.parse(S.get("https://colanta.com/robots.txt", timeout=30).text)
for u in ("https://colanta.com/productos/salchichon-fino/", "https://colanta.com/productos/yogur-kid-con-cereal-de-fresa/", "https://colanta.com/productos/roscon-de-arequipe-colanta/"):
    print("LOOK", rr.allowed(rp, u)); time.sleep(1); t = S.get(u, timeout=40).text
    for m in list(re.finditer(r"(?i)ver tabla nutricional", t))[:3]: print("LOOK ctx", re.sub(r"\s+", " ", t[max(0, m.start() - 500):m.start() + 120]))
    im = sorted(set(re.findall(r'https?://[^"\'\s)]+?\.(?:jpe?g|png|webp|pdf)', t))); print("LOOK imgs", len(im), [x for x in im if re.search(r"(?i)tabla|nutri", x)][:20], im[:12])
