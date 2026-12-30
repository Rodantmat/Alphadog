"""Finds stored ingredient lists that are garbled machine readings: many words that no other maker's list uses, or a text that starts in the middle.
Offline, reads the pack of ing_dump.py. Usage: python ing_garbled.py <ing.jgz> <out.json>   Prints counts; output [{ean,name,domain,st,share,unknown,start,text}] worst first."""
import collections, gzip, json, re, sys, unicodedata
no = lambda s: unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
LANG = {"fr": "sucre huile farine lait sel eau arome aromes ble poudre acide naturel tournesol contient", "de": "zucker wasser salz mehl milch und weizenmehl aroma enthalt pflanzliche aus", "it": "zucchero farina olio acqua sale latte frumento aromi uova semi correttore", "pt": "acucar oleo leite agua farinha sal soja acido suco contem estabilizante po nao", "en": "sugar water salt flour milk oil wheat acid natural contains powder and starch flavor", "es": "azucar agua sal harina leche aceite trigo acido natural contiene polvo almidon sabor de"}
LANG = {k: set(v.split()) for k, v in LANG.items()}
def lang(t):
    W = set(re.findall(r"[a-z]{2,}", no(t))); c = {k: len(W & v) for k, v in LANG.items()}; b = max(c, key=c.get); return b if c[b] > c["es"] else "es"
R = json.load(gzip.open(sys.argv[1])); V = collections.defaultdict(set)
tok = lambda t: re.findall(r"[a-z]{3,}", no(t))
for e, n, b, d, s, t in R:
    for w in set(tok(t)): V[w].add(e[:7])
OK = {w for w, m in V.items() if len(m) >= 6}
CORE = {w for w, m in V.items() if len(m) >= 25 and len(w) >= 5}
def near(w):      # one letter wrong, missing or extra compared with a common word, or two common words glued together
    if len(w) < 5: return False
    for i in range(len(w) + 1):
        a, b = w[:i], w[i:]
        if b and a + b[1:] in CORE: return True
        for ch in "abcdefghijklmnopqrstuvwxyz":
            if a + ch + b in CORE or (b and a + ch + b[1:] in CORE): return True
    return any(w[:i] in OK and w[i:] in OK and max(i, len(w) - i) >= 5 for i in range(3, len(w) - 2))
O = []; c = collections.Counter(); tot = collections.Counter()
for e, n, b, d, s, t in R:
    W = tok(t); nm = set(tok((n or "") + " " + (b or ""))); bad = [w for w in W if w not in OK and w not in nm]; share = len(bad) / max(1, len(W)); tot[d] += 1
    x = re.sub(r"^[\s.:;,\-•]+", "", t); i, j = x.find(")"), x.find("(")
    start = (0 <= i and (j < 0 or i < j)) or bool(re.match(r"[a-zñáéíóú]{1,6}[:;]\s", x) and not re.match(r"(agua|es|ing)\b", x))
    if (share >= .12 and len(bad) >= 2) or start:
        l = lang(t); typo = sum(near(w) for w in set(bad))
        c[(d, l if l == "es" else "foreign", "3+" if s >= 3 else "")] += 1; O.append(dict(ean=e, name=n, brand=b, domain=d, st=s, share=round(share, 2), unknown=bad[:12], start=start, lang=l, typo=typo, text=t))
O.sort(key=lambda o: (-o["share"], -o["st"])); json.dump(O, open(sys.argv[2], "w"), ensure_ascii=False); print("GARBLED", len(O), "of", len(R), dict(tot), dict(c))
