-- cpdb.nutrition_100 v2 (2026-12-21): data-fault guards at the view layer, same columns as before.
-- Stateless safety net for future loads; the one-off row repairs are logged in cpdb.nutrition_fix_log.
-- Rules: gram values >100 -> NULL; sodium given in mg inside sodium_100g (>40 g) -> mg; implausible sodium
-- (>5000 mg, or >1000 mg for liquid milk/yogurt/juice/soda/water by NAME, outside seasonings) -> NULL; kJ typed in kcal (>950)
-- -> kcal when the macros agree, else NULL; energy exactly 100 (OCR placeholder) -> Atwater from macros, 0 for explicit
-- zero-macro water/tea/coffee, else NULL; drinks declaring 0 g sugar with >= 40 kcal -> sugar from carbs/added (else NULL).
CREATE OR REPLACE VIEW cpdb.nutrition_100 AS
WITH r AS (
  SELECT p.ean, p.name, p.category, p.nutrition ->> 'source' AS nutr_source,
    COALESCE((x.n ->> 'energy-kcal_100g')::numeric, (x.n ->> 'energy_kcal')::numeric) AS kcal0,
    COALESCE((x.n ->> 'sugars_100g')::numeric, (x.n ->> 'sugars_g')::numeric) AS sugars0,
    CASE WHEN (COALESCE(p.name,'') || ' ' || COALESCE(p.ingredients,'')) ~* '(^|[^a-z])(miel|jarabe|sirope|syrup|agave|panela|melaza|jugo|zumo|concentrado de fruta|n[eé]ctar)'
              AND COALESCE((x.n ->> 'added-sugars_100g')::numeric, (x.n ->> 'added_sugars_g')::numeric, 0) = 0 THEN NULL
         ELSE COALESCE((x.n ->> 'added-sugars_100g')::numeric, (x.n ->> 'added_sugars_g')::numeric) END AS added0,
    COALESCE((x.n ->> 'saturated-fat_100g')::numeric, (x.n ->> 'saturated_fat_g')::numeric) AS sat0,
    COALESCE((x.n ->> 'trans-fat_100g')::numeric, (x.n ->> 'trans_fat_g')::numeric) AS trans0,
    (x.n ->> 'sodium_100g')::numeric AS na_g_raw,
    COALESCE(((x.n ->> 'sodium_100g')::numeric) * 1000, (x.n ->> 'sodium_mg')::numeric) AS na0,
    COALESCE((x.n ->> 'fat_100g')::numeric, (x.n ->> 'fat_g')::numeric) AS fat0,
    COALESCE((x.n ->> 'proteins_100g')::numeric, (x.n ->> 'protein_g')::numeric) AS prot0,
    COALESCE((x.n ->> 'carbohydrates_100g')::numeric, (x.n ->> 'carbohydrates_g')::numeric) AS carb0,
    COALESCE((x.n ->> 'fiber_100g')::numeric, (x.n ->> 'fiber_g')::numeric) AS fib0,
    CASE WHEN COALESCE(x.n ->> 'basis','') ~* 'ml' THEN true
         WHEN p.name ~* '[0-9]\s*(ml|cc|l|lt|lts|litro|litros|oz fl|fl oz)([^a-z]|$)' THEN true
         WHEN p.name ~* '[0-9]\s*(g|gr|grs|gramos|kg|kilo|lb|oz)([^a-z]|$)' THEN false
         ELSE COALESCE(p.category,'') ~* 'bebida|jugo|gaseosa|refresco|energizante|leche l[ií]quida|aguas|agua (mineral|con gas|saborizada)' END AS is_liquid,
    (COALESCE(p.name,'') || ' ' || COALESCE(p.category,'')) ~* '(^|[^a-z])(sal|sales|sazon\w*|condimento\w*|adobo|caldo|salsa\w*|sopa\w*|crema de|cubos?|mccormick|badia|tajin|aceitunas?|pepinill\w*|encurtido\w*|soya|soja|salmuera|vinagre|curry|seasoning|sauce|pepper|garlic|salt|broth|bouillon|consome|sazonador\w*)([^a-z]|$)' AS seas,
    (COALESCE(p.name,'') ~* '(^|[^a-z])(leche|yogur|yogurt|kumis|jugo|n[eé]ctar|gaseosa|refresco|agua|bebida|avena)([^a-z]|$)'
       AND COALESCE(p.name,'') !~* '(snack|queso|deshidrat|pasaboca|arroz|pasta|chicharr|cereal|galleta)') AS wet,
    COALESCE(p.name,'') ~* '(leche|yogur|yogurt|kumis|avena|soya|soja|almendra|caf[eé]|caldo|sopa|crema|kefir|malteada)' AS dairyish
  FROM cpdb.products p,
  LATERAL (SELECT CASE WHEN jsonb_typeof(p.nutrition -> 'per_100') = 'object' THEN p.nutrition -> 'per_100' ELSE NULL::jsonb END AS n) x
  WHERE x.n IS NOT NULL AND COALESCE(p.nutrition ->> 'quality','') <> 'suspect'
), g AS (
  SELECT r.*,
    CASE WHEN fat0 > 100 THEN NULL ELSE fat0 END AS fat1,
    CASE WHEN prot0 > 100 THEN NULL ELSE prot0 END AS prot1,
    CASE WHEN carb0 > 100 THEN NULL ELSE carb0 END AS carb1,
    CASE WHEN fib0 > 100 THEN NULL ELSE fib0 END AS fib1,
    CASE WHEN sat0 > 100 THEN NULL ELSE sat0 END AS sat1,
    CASE WHEN sugars0 > 100 THEN NULL ELSE sugars0 END AS sug1,
    CASE WHEN na_g_raw > 40 AND na_g_raw <= 100000 THEN na_g_raw          -- mg typed in the g field
         WHEN na0 > 40000 THEN NULL ELSE na0 END AS na1
  FROM r
), h AS (
  SELECT g.*, (fat1 IS NOT NULL AND carb1 IS NOT NULL AND prot1 IS NOT NULL) AS hm,
    9*COALESCE(fat1,0) + 4*COALESCE(prot1,0) + 4*COALESCE(carb1,0) AS atw
  FROM g
)
SELECT ean,
  CASE WHEN kcal0 = 100 THEN CASE WHEN hm AND atw >= 20 AND abs(atw-100) > 15 THEN round(atw)
                                   WHEN hm AND atw < 20 AND (COALESCE(name,'')||' '||COALESCE(category,'')) ~* '(agua|[^a-z]te[^a-z]|t[eé] |cafe|caf[eé]|infusi|arom[aá]tica|zero|sin az[uú]car|light)' THEN 0
                                   WHEN hm AND abs(atw-100) <= 15 THEN kcal0 ELSE NULL END
       WHEN kcal0 > 950 THEN CASE WHEN hm AND atw > 0 AND abs(kcal0/4.184 - atw)/atw <= 0.25 THEN round(kcal0/4.184) ELSE NULL END
       ELSE kcal0 END AS kcal,
  CASE WHEN is_liquid AND sug1 = 0 AND kcal0 >= 40 AND kcal0 <= 950 AND COALESCE(prot1,0) <= 1.5 AND COALESCE(fat1,0) <= 1 AND NOT dairyish
       THEN CASE WHEN GREATEST(COALESCE(carb1,0), COALESCE(added0,0)) > 0 AND abs(4*GREATEST(COALESCE(carb1,0), COALESCE(added0,0)) - kcal0)/kcal0 <= 0.3
                 THEN GREATEST(COALESCE(carb1,0), COALESCE(added0,0)) ELSE NULL END
       ELSE sug1 END AS sugars_g,
  added0 AS added_sugars_g,
  sat1 AS sat_fat_g,
  trans0 AS trans_fat_g,
  CASE WHEN (na1 > 5000 AND NOT seas) OR (wet AND NOT seas AND na1 > 1000) THEN NULL ELSE na1 END AS sodium_mg,
  fat1 AS fat_g, prot1 AS protein_g, carb1 AS carbs_g, fib1 AS fiber_g,
  is_liquid, nutr_source
FROM h;
