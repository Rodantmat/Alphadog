import json, os, collections, psycopg
import nutrition_specs_job as n, listing_ingredients_job as j
con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
for ean, name, sp, nut, miss, pt, dens in con.execute("""SELECT DISTINCT ON (l.ean) l.ean, p.name, l.specs, p.nutrition, cpdb.nut_missing(p.nutrition), t.ptype, p.category FROM cpdb.listings l JOIN cpdb.products p USING(ean) JOIN cpdb.product_flags f USING(ean) LEFT JOIN cpdb.product_ptype t USING(ean)
   WHERE f.domain='food' AND l.source IN ('jumbo','metro','intl_jumbocolombia_com') AND l.specs ? 'Energía (kCal)' ORDER BY l.ean, l.source, l.crawled_at DESC""").fetchall():
    s = {k: n.val(sp.get(v)) for k, v in n.FIELDS.items()}
    print("SD " + json.dumps(dict(e=ean, n=(name or "")[:60], s=s, p=n.val(sp.get("Porción")), pr=str(sp.get("Porción"))[:24], pe=n.val(sp.get("Porciones por envase")), c=str(sp.get("Contenido Neto") or sp.get("Contenido"))[:24], vm=str(sp.get("Valores medios"))[:30], seal=str(sp.get("Etiquetado Nutricional"))[:80],
          miss=miss, t=pt, src=(nut or {}).get("source"), k=(nut or {}).get("per_100"), ps=(nut or {}).get("per_serving")), ensure_ascii=False))
for t, q in con.execute("""SELECT t.ptype, json_agg((p.nutrition->'per_100'->>'energy_kcal')::float) FROM cpdb.products p JOIN cpdb.product_flags f USING(ean) JOIN cpdb.product_ptype t USING(ean) WHERE f.domain='food' AND NOT cpdb.nut_missing(p.nutrition) AND p.nutrition->>'source' NOT IN ('jumbo_specs','usda_reference') GROUP BY 1 HAVING count(*)>=15""").fetchall():
    q = sorted(x for x in q if x is not None); print("PT " + json.dumps([t, len(q)] + [q[int(len(q) * f)] for f in (.01, .05, .5, .95, .99)]))
j.VOCAB.update(w for (w,) in con.execute(r"""SELECT w FROM (SELECT DISTINCT ean, w FROM cpdb.products, regexp_split_to_table(lower(cpdb.unaccent_safe(ingredients)), '[^a-z]+') w WHERE ingredients IS NOT NULL AND length(w) >= 3) x GROUP BY w HAVING count(*) >= 3""").fetchall())
for ean, name, src, v in con.execute("""SELECT l.ean, p.name, l.source, e.value->>0 FROM cpdb.listings l JOIN cpdb.products p USING(ean) JOIN cpdb.product_flags f USING(ean), jsonb_each(l.specs) e WHERE f.domain='food' AND p.ingredients IS NULL AND jsonb_typeof(l.specs)='object' AND jsonb_typeof(e.value)='array'
   AND e.key ~* '^ *(componentes|ingredientes?|composici[oó]n) *:? *$'""").fetchall():
    if v: print("CP " + json.dumps([ean, (name or "")[:50], src, j.check_field(v, name or "", "food")[1], v[:700]], ensure_ascii=False))
