"""Do maker product pages print ingredients/tables we do not hold? Prints robots answer and the text around 'ingredientes'. No writes.  python maker_probe.py <url> ..."""
import re, sys, time, urllib.robotparser
from urllib.parse import urlsplit
import requests
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
for u in sys.argv[1:]:
    h = urlsplit(u); r = requests.get(f"{h.scheme}://{h.netloc}/robots.txt", headers={"User-Agent": UA}, timeout=20)
    rp = urllib.robotparser.RobotFileParser(); rp.parse(r.text.splitlines() if r.status_code == 200 else [])
    ai = re.findall(r"(?im)^user-agent:\s*((?:claude|anthropic|gpt|ccbot)\S*)", r.text)
    if not rp.can_fetch(UA, u) or ai:
        print("MP", u, "robots says no", ai); continue
    p = requests.get(u, headers={"User-Agent": UA}, timeout=30); t = re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", p.text))
    print("MP", u, p.status_code, len(p.text), "words:", [t[max(0, m.start() - 60):m.start() + 260] for m in re.finditer(r"(?i)ingrediente|informaci.n nutri", t)][:3])
    print("MPIMG", [x for x in dict.fromkeys(re.findall(r'https?://[^"\' )\\]+\.(?:jpg|png|webp|pdf)', p.text)) if re.search(r"(?i)nutri|tabla|ingred|reverso|back|ficha", x)][:6]); time.sleep(2)
