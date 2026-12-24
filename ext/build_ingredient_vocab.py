"""Build ext/vocab/ingredient_names.txt.gz for ext/vocab_gate.py from high-quality lists only:
  1. Open Beauty Facts beauty taxonomy (EU CosIng inventory + OBF names)   2. Open Food Facts food ingredient taxonomy (es/en/la/xx/pt)
  3. items found on >= MIN_N distinct products of lists already in the database (none of today's gated fills).
Sources 1-2: (c) Open Food Facts contributors, ODbL.   python build_ingredient_vocab.py <beauty.txt> <food.txt> <db_items.txt>... <out.gz>"""
import gzip, re, sys
from vocab_gate import key

names = set()
for path, langs in ((sys.argv[1], None), (sys.argv[2], "en|es|la|xx|pt")):
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"(?:< ?|synonyms:)?(en|es|la|xx|pt|fr):(.*)", line.strip())
            if not m or (m.group(1) == "fr" and langs):
                continue
            for n in re.split(r"(?<!\\)(?<!\d),|(?<=\d),(?!\d)", m.group(2)):
                n = key(n)
                if 2 <= len(n) <= 250 and re.search(r"[a-z]", n):
                    names.add(n)
names |= {"vitamin %s" % v for v in "a b c d e k".split()} | set("a c e k b1 b2 b3 b5 b6 b12 d3 k3".split())
for path in sys.argv[3:-1]:
  with open(path, encoding="utf-8") as f:
    for line in f:
        n = key(line)
        if 3 <= len(n) <= 70 and re.match(r"[a-z]", n) and len(n.split()) <= 6:
            names.add(n)
with open(sys.argv[-1], "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as z:
    z.write(("\n".join(sorted(names)) + "\n").encode())
print(len(names), "names")
