"""Marketing text stored as the ingredient list of a cosmetic ("Eficacia anti imperfecciones...") is exchanged for the full INCI list a shop shows for the
same barcode. Only when the stored text is not a list and the new one is a complete INCI list. Every change is logged with the old text.
  python ext/junk_list_swap.py [--apply]   (DATABASE_URL)"""
import collections, os, re, sys
import psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import listing_ingredients_job as L
from shared_values import key, shelf_texts


def not_a_list(t):
    f = L.fold(t)
    prose = len(re.findall(r"\b(?:ayudan?|auxiliam|gracias|piel|pele|cabello|tecnologia|proteccion|eficacia|formula\w*|contiene|ideal|para una?|deja|hidratacion|activos? principales|ativos informados|embalagem|que)\b", f))
    names = len(set(L.INCI.findall(f)))
    return prose >= 2 and names < 4 or L.leaves(t) < 5 and names < 2 or re.match(r"activos:.*inactivos", f) is not None


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); st = collections.Counter()
    L.VOCAB.update(w for (w,) in con.execute(r"""SELECT w FROM (SELECT DISTINCT ean, w FROM cpdb.products, regexp_split_to_table(translate(lower(ingredients), 'áéíóúüñàèìòùâêîôûç', 'aeiouunaeiouaeiouc'), '[^a-z]+') w
      WHERE ingredients IS NOT NULL AND length(w) >= 3) x GROUP BY w HAVING count(*) >= 3""").fetchall())
    rows = con.execute("""SELECT l.source, l.ean, p.name, l.specs->>'ingredients_text', p.ingredients FROM cpdb.listings l JOIN cpdb.products p USING(ean) JOIN cpdb.product_flags f USING(ean)
      WHERE f.domain='personal_care' AND length(l.specs->>'ingredients_text')>=60 AND coalesce(l.specs->>'matched_by','')='' AND p.ingredients IS NOT NULL ORDER BY l.ean, l.source""").fetchall()
    shelf = shelf_texts([(r[0], r[3], r[2]) for r in rows]); done = set()
    for src, ean, name, t, have in rows:
        if ean in done or (src, key(t)) in shelf or not not_a_list(have):
            continue
        got, why = L.check_shop(t, name or "", "personal_care", src)
        if not got:
            st[why] += 1; continue
        done.add(ean); st["swap"] += 1
        if st["swap"] % max(1, 5) == 0 or st["swap"] < 6:
            print("SWAP", src, ean, (name or "")[:40], "| OLD", have[:150].replace("\n", " "), "| NEW", got[:120], flush=True)
        if "--apply" in sys.argv and con.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s AND ingredients=%s", (got, ean, have)).rowcount:
            con.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key) VALUES (%s,%s,%s,%s,'junk_swap')", (ean, have, got, src))
    print("SWAP total", dict(st), "applied" if "--apply" in sys.argv else "dry")


if __name__ == "__main__":
    main()
