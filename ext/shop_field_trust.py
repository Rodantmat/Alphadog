"""How far can a shop's own ingredient field be trusted? For products that already have a list from a photo of the label or another source, compare it with
what the shop typed, for the fields that pass the gate. Reads only.   python ext/shop_field_trust.py"""
import collections, os, sys
import psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import listing_ingredients_job as L
from shared_values import key, shelf_texts
con = psycopg.connect(os.environ["DATABASE_URL"], options="-c default_transaction_read_only=on")
L.VOCAB.update(w for (w,) in con.execute(r"""SELECT w FROM (SELECT DISTINCT ean, w FROM cpdb.products, regexp_split_to_table(translate(lower(ingredients), 'áéíóúüñàèìòùâêîôûç', 'aeiouunaeiouaeiouc'), '[^a-z]+') w
  WHERE ingredients IS NOT NULL AND length(w) >= 3) x GROUP BY w HAVING count(*) >= 3""").fetchall())
rows = con.execute("""SELECT l.source, l.ean, p.name, l.specs->>'ingredients_text', p.ingredients, f.domain, (SELECT g.source FROM cpdb.ingredients_fill_log g WHERE g.ean=p.ean AND g.new_ingredients=p.ingredients ORDER BY applied_at DESC LIMIT 1)
  FROM cpdb.listings l JOIN cpdb.products p USING(ean) JOIN cpdb.product_flags f USING(ean) WHERE length(l.specs->>'ingredients_text')>=12 AND coalesce(l.specs->>'matched_by','')='' AND l.source<>'off'""").fetchall()
shelf = shelf_texts([(r[0], r[3], r[2]) for r in rows])
T = collections.defaultdict(collections.Counter); shown2 = collections.Counter(); st = collections.defaultdict(collections.Counter); shown = collections.Counter()
for src, ean, name, t, have, dom, hs in rows:
    if (src, key(t)) in shelf: st[src]["shelf"] += 1; continue
    got, why = (L.extract(t) if L.HEAD.search(L.fold(t)) else L.check_shop(t, name or "", dom))
    if not got: st[src]["no:" + why] += 1; continue
    if not have:
        st[src]["NEW " + ("food" if dom == "food" else "other")] += 1; shown[src] += 1
        if shown[src] <= (45 if src == "makro" else 2): print("NEW", src, ean, (name or "")[:45], "|", got[:260], flush=True)
        continue
    if hs == src: continue
    x, y = L.toks(got), L.toks(have); cont = len(x & y) / max(1, min(len(x), len(y)))
    style = ("head" if L.HEAD.search(L.fold(t)) else "plain") + (" long" if L.leaves(got) >= 9 else " short"); grp = "food" if dom == "food" else "other"
    if src in ("makro", "dl_perfumeriasavenida_com", "dl_sanapiel_com_mx", "dl_healthana_co", "dl_skin1004_com"):
        T[(src, grp, style, "label" if hs in ("vision-read",) or str(hs).startswith("ocr") else "any")][">=.8" if cont >= .8 else ">=.6" if cont >= .6 else "<.6"] += 1
        if cont < .6 and shown2[(src, grp)] < 14:
            shown2[(src, grp)] += 1; print("LOW", src, grp, style, ean, (name or "")[:36], hs, "| SHOP", got[:170], "| HAVE", have[:170], flush=True)
    s = L.similar(got, have); st[src]["same" if s >= .75 else "close" if s >= .5 else "DIFFERENT"] += 1
    if s < .5 and src == "makro": print("DIFF", ean, (name or "")[:40], hs, "| SHOP", got[:230], "| HAVE", have[:230], flush=True)
for s, c in sorted(st.items(), key=lambda x: -sum(v for k, v in x[1].items() if k.startswith("NEW")))[:60]: print("TRUST", s, dict(c))
print("TRUST all", dict(sum(st.values(), collections.Counter())))

for k, c in sorted(T.items()): print("TAB", k, dict(c))
