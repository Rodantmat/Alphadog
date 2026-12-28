"""Official Coca-Cola Colombia product pages: robots check, then print the page text (tables and ingredients are plain text)."""
import re, sys, time, urllib.robotparser as rp
import requests
UA = "ColombiaProductDB/1.0 (+https://github.com/Rodantmat/colombia-product-db)"
S = requests.Session(); S.headers["User-Agent"] = UA
r = S.get("https://www.coca-cola.com/robots.txt", timeout=30); print("robots", r.status_code)
if r.status_code != 200:
    sys.exit("robots not readable: stop")
R = rp.RobotFileParser(); R.parse(r.text.splitlines())
B = "https://www.coca-cola.com/co/es/brands"
seen, todo = set(), [B] + [f"{B}/{b}{s}" for b in ("coca-cola", "sprite", "quatro", "powerade", "del-valle", "brisa", "fuze-tea", "schweppes", "kola-roman", "manantial", "premio", "fanta") for s in ("/productos", "")]
while todo and len(seen) < 60:
    u = todo.pop(0)
    if u in seen:
        continue
    seen.add(u)
    if not R.can_fetch(UA, u):
        print("ROBOTS-NO", u); continue
    x = S.get(u, timeout=40); time.sleep(2)
    print("\nPAGE", u, x.status_code, len(x.text))
    if x.status_code in (403, 429):
        sys.exit("blocked: stop")
    if x.status_code != 200:
        continue
    h = x.text
    for l in re.findall(r'href="(?:https://www\.coca-cola\.com)?(/co/es/brands/[^"#?]+)"', h):
        v = "https://www.coca-cola.com" + l
        if v not in seen and v not in todo:
            todo.append(v)
    t = re.sub(r"(?s)<(script|style|noscript).*?</\1>", " ", h); t = re.sub(r"<[^>]+>", "\n", t)
    import html
    t = re.sub(r"\n\s*\n+", "\n", html.unescape(t))
    if re.search("(?i)calor", t):
        print(re.sub(r"\n+", " | ", t)[:9000])
