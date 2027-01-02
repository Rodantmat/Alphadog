"""(Alphadog copy of loader/flags_job.py: label_reads pre-filtered so the query no longer explodes on 100k+ OCR reads.)
Compute profile flags for every product (scoring/flags.py) and store them in cpdb.product_flags.
Also (re)creates the account-profile schema: cpdb.profile_options (what the settings screen lists),
cpdb.user_profiles (what a user selected) and cpdb.profile_warnings(ean, user_id) (what to show on a product).
Run after load.py / load_labels.py / link_invima.py.  Usage: python loader/flags_job.py
"""
import json, os, sys, time
import psycopg

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scoring"))
sys.path.insert(0, os.path.join(os.getcwd(), "cpdb", "scoring"))   # run from Alphadog: ext/ + public repo checkout in cpdb/
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # ext/flags.py (patched copy) wins
import flags  # noqa: E402

Q = """
WITH lr AS (
  SELECT ean,
         jsonb_agg(DISTINCT c) FILTER (WHERE c IS NOT NULL) AS claims,
         jsonb_agg(DISTINCT a) FILTER (WHERE a IS NOT NULL) AS allergens
  FROM cpdb.label_reads r
  LEFT JOIN LATERAL jsonb_array_elements_text(CASE WHEN jsonb_typeof(r.result->'claims_certifications')='array'
       THEN r.result->'claims_certifications' ELSE '[]' END) c ON true
  LEFT JOIN LATERAL jsonb_array_elements_text(CASE WHEN jsonb_typeof(r.result->'allergens')='array'
       THEN r.result->'allergens' ELSE '[]' END) a ON true
  -- only reads that carry claims/allergen lists (free-tier label reads); our own OCR reads have neither and are large
  WHERE r.result ? 'claims_certifications' OR r.result ? 'allergens'
  GROUP BY ean),
rv AS (SELECT DISTINCT ean FROM cpdb.ingredients_fill_log WHERE source_key LIKE 'revert%%'),
off AS (
  SELECT DISTINCT ON (ean) ean, specs FROM cpdb.listings WHERE source IN ('off','obf','opf','opff') ORDER BY ean, source),
inv AS (
  SELECT pi.ean, string_agg(DISTINCT coalesce(i.grupo, CASE WHEN pi.expediente LIKE 'CUM-%%' THEN 'MEDICAMENTOS' END), ',') grupo
  FROM cpdb.product_invima pi LEFT JOIN cpdb.invima i ON i.expediente = pi.expediente GROUP BY pi.ean)
SELECT p.ean, p.name, p.category, p.ingredients,
       lr.claims, lr.allergens, off.specs, inv.grupo,
       to_jsonb(n) AS nutr, to_jsonb(s) AS seals, rv.ean IS NOT NULL AS reverted, p.brand
FROM cpdb.products p
LEFT JOIN lr USING (ean) LEFT JOIN rv USING (ean) LEFT JOIN off USING (ean) LEFT JOIN inv USING (ean)
LEFT JOIN cpdb.nutrition_100 n USING (ean) LEFT JOIN cpdb.seals_final s USING (ean)
"""


# 2026-12-28: a product row can lose its category (its winning listing has none) although a dozen stores give one; it was then
# filed as 'other', and its nutrition table was never read. The stores' own category is taken before anything is classified.
# Store-internal codes are left out: different stores use them for different products.
FILL_CATEGORY = r"""
UPDATE cpdb.products p SET category = s.cat FROM (
  SELECT DISTINCT ON (l.ean) l.ean, c.cat
  FROM cpdb.listings l JOIN cpdb.products q ON q.ean = l.ean,
       LATERAL (SELECT x AS cat FROM unnest(l.categories) x WHERE x !~ '^[a-z]{2}:' AND length(x) BETWEEN 4 AND 200 ORDER BY length(x) DESC LIMIT 1) c
  WHERE coalesce(q.category, '') = '' AND NOT (length(l.ean) = 13 AND left(l.ean, 1) = '2') AND NOT (length(l.ean) = 8 AND left(l.ean, 1) IN ('0','2'))
    AND l.source NOT IN ('off','obf','opf','opff','usda','web_found','ean_cdn','img_search','img_api')
  ORDER BY l.ean, array_position(ARRAY['carulla','jumbo','olimpica','colsubsidio_mercado','megatiendas','mercacentro','mercaldas','locatel','larebaja'], l.source) NULLS LAST, length(c.cat) DESC
) s WHERE p.ean = s.ean AND coalesce(p.category, '') = ''"""


def tolist(x):
    if x is None:
        return []
    if isinstance(x, list):
        return [str(i) for i in x if i is not None]
    return [str(x)]


def main():
    t0 = time.time()
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c0:
        print("categories taken from the stores:", c0.execute(FILL_CATEGORY).rowcount, flush=True)
        c0.execute("create table if not exists cpdb.domain_moves (at timestamptz default now(), was text, now text, n int)")
        before = dict(c0.execute("select ean, domain from cpdb.product_flags").fetchall())
    moves = {}
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        cur = con.cursor()
        cur.execute("""CREATE TABLE IF NOT EXISTS cpdb.product_flags (ean text PRIMARY KEY, domain text, has_ingredients boolean,
            claims text[], flags jsonb, version text, computed_at timestamptz DEFAULT now())""")
        cur.execute("CREATE TEMP TABLE pf_stage (LIKE cpdb.product_flags INCLUDING DEFAULTS) ON COMMIT DROP")
        n = 0
        # read on a SECOND connection: a named cursor cannot be fetched on the connection that is inside COPY
        rcon = psycopg.connect(os.environ["DATABASE_URL"])
        rd = rcon.cursor(name="pf_read")
        rd.itersize = 5000
        rd.execute(Q)
        with cur.copy("COPY pf_stage (ean, domain, has_ingredients, claims, flags, version) FROM STDIN") as cp:
            for ean, name, cat, ingr, claims, lal, specs, grupo, nutr, seals, reverted, brand in rd:
                specs = specs or {}
                # a list rejected on review must not come back through the raw Open*Facts text
                ing = ingr or (None if reverted else specs.get("ingredients_text"))
                nu = None
                if nutr:
                    nu = {k: (float(v) if isinstance(v, (int, float)) or (isinstance(v, str) and v.replace('.', '', 1).isdigit()) else v)
                          for k, v in nutr.items() if k != "ean"}
                o = flags.compute({
                    "ean": ean, "name": name, "brand": brand, "category": cat, "ingredients": ing, "invima_group": grupo,
                    "claims": tolist(claims), "label_allergens": tolist(lal),
                    "off_allergens": tolist(specs.get("allergens")), "off_traces": tolist(specs.get("traces")),
                    "off_labels": tolist(specs.get("labels")), "off_analysis": tolist(specs.get("analysis")),
                    "nova": specs.get("nova"), "nutrition": nu, "seals": seals or {},
                })
                cp.write_row((ean, o["domain"], o["has_ingredients"], o["claims"], json.dumps(o["flags"], ensure_ascii=False), o["version"]))
                n += 1
                if before.get(ean) and before[ean] != o["domain"]:
                    k = (before[ean], o["domain"]); moves.setdefault(k, []).append((ean, (name or "")[:45], (cat or "")[:50]))
                if n % 20000 == 0:
                    print(n, "products", round(time.time() - t0), "s", flush=True)
        rd.close(); rcon.close()
        for k, v in sorted(moves.items(), key=lambda x: -len(x[1])):
            print("MOVED", k[0], "->", k[1], len(v), v[:: max(1, len(v) // 6)][:6], flush=True)
            cur.execute("insert into cpdb.domain_moves (was, now, n) values (%s,%s,%s)", (k[0], k[1], len(v)))
        cur.execute("TRUNCATE cpdb.product_flags")
        cur.execute("INSERT INTO cpdb.product_flags SELECT * FROM pf_stage")
        cur.execute("CREATE INDEX IF NOT EXISTS product_flags_gin ON cpdb.product_flags USING gin (flags jsonb_path_ops)")

        # ---- profile options (settings screen) ----
        cur.execute("""CREATE TABLE IF NOT EXISTS cpdb.profile_options (layer text, key text, label_es text, applies_to text[],
            PRIMARY KEY (layer, key))""")
        cur.execute("TRUNCATE cpdb.profile_options")
        food = ["food", "supplement", "alcohol", "other"]
        pc = ["personal_care"]
        rows = []
        for k, lab in flags.TAXONOMY["diets"].items():
            applies = pc if k in ("clean_beauty", "vegan_cosmetics", "cruelty_free", "fragrance_free", "paraben_free", "sulfate_free",
                                  "silicone_free", "mineral_oil_free") else food
            rows.append(("diet", k, lab, applies))
        for k, lab in flags.TAXONOMY["allergies"].items():
            applies = pc + ["cleaning"] if k in ("fragrance_allergens", "isothiazolinones", "formaldehyde", "parabens", "ppd_hair_dye",
                                                 "lanolin", "nickel", "propylene_glycol", "cocamidopropyl_betaine") else food + pc
            rows.append(("allergy", k, lab, applies))
        for k, lab in flags.TAXONOMY["intolerances"].items():
            rows.append(("intolerance", k, lab, food))
        skin = ("atopic_dermatitis", "contact_dermatitis", "psoriasis", "rosacea", "acne", "sensitive_skin", "photosensitivity",
                "seborrheic_dermatitis")
        for k, lab in flags.TAXONOMY["conditions"].items():
            applies = pc + ["cleaning"] if k in skin else (food + pc + ["cleaning"] if k in ("pregnancy", "breastfeeding", "infant",
                                                                                              "young_children", "asthma") else food)
            rows.append(("condition", k, lab, applies))
        cur.executemany("INSERT INTO cpdb.profile_options VALUES (%s,%s,%s,%s)", rows)

        # ---- user profiles (account settings) ----
        cur.execute("""CREATE TABLE IF NOT EXISTS cpdb.user_profiles (
            user_id text PRIMARY KEY,
            diets text[] DEFAULT '{}',          -- layer 1: diets / lifestyle preferences
            allergies text[] DEFAULT '{}',      -- layer 2a: allergies (strict: contains AND traces are warned)
            intolerances text[] DEFAULT '{}',   -- layer 2b: intolerances / sensitivities (softer warnings)
            conditions text[] DEFAULT '{}',     -- layer 3: diseases, syndromes, life stages, skin conditions
            health_consent boolean DEFAULT false, health_consent_at timestamptz,  -- Ley 1581/2012: health data is sensitive
            updated_at timestamptz DEFAULT now())""")

        # ---- warnings for one product and one profile ----
        cur.execute(r"""
CREATE OR REPLACE FUNCTION cpdb.profile_warnings(p_ean text, p_user text)
RETURNS TABLE (layer text, key text, label_es text, level text, status text, reasons jsonb) LANGUAGE sql STABLE AS $f$
  WITH pf AS (SELECT flags FROM cpdb.product_flags WHERE ean = p_ean),
       up AS (SELECT * FROM cpdb.user_profiles WHERE user_id = p_user),
       sel AS (
         SELECT 'diet' layer, unnest(up.diets) k, 'd_' pre FROM up UNION ALL
         SELECT 'allergy', unnest(up.allergies), 'al_' FROM up UNION ALL
         SELECT 'intolerance', unnest(up.intolerances), 'in_' FROM up UNION ALL
         SELECT 'condition', unnest(CASE WHEN up.health_consent THEN up.conditions ELSE '{}' END), 'c_' FROM up)
  SELECT sel.layer, sel.k, o.label_es,
    CASE sel.layer
      -- allergies: only a declared 'free' is ok; 'not found in the listed ingredients' still asks the user to check the label
      WHEN 'allergy' THEN CASE f->>0 WHEN 'contains' THEN 'danger' WHEN 'traces' THEN 'danger' WHEN 'free' THEN 'ok' ELSE 'check' END
      WHEN 'intolerance' THEN CASE f->>0 WHEN 'contains' THEN 'warning' WHEN 'traces' THEN 'notice' WHEN 'reduced' THEN 'notice'
                                         WHEN 'unknown' THEN 'check' ELSE 'ok' END
      WHEN 'diet' THEN CASE f->>0 WHEN 'no' THEN 'warning' WHEN 'caution' THEN 'notice' WHEN 'unknown' THEN 'check' ELSE 'ok' END
      ELSE CASE f->>0 WHEN 'avoid' THEN 'danger' WHEN 'caution' THEN 'warning' WHEN 'unknown' THEN 'check' ELSE 'ok' END END,
    coalesce(f->>0, 'not_applicable'), coalesce(f->1, '[]'::jsonb)
  FROM sel CROSS JOIN pf
  LEFT JOIN LATERAL (SELECT pf.flags -> (sel.pre || sel.k) f) x ON true
  LEFT JOIN cpdb.profile_options o ON o.layer = sel.layer AND o.key = sel.k
  WHERE f IS NOT NULL
$f$""")
        con.commit()
        cur.execute("SELECT count(*), count(*) FILTER (WHERE has_ingredients) FROM cpdb.product_flags")
        print("product_flags:", cur.fetchone(), "options:", len(rows), "in", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
