-- Undo every repair in cpdb.nutrition_fix_log (newest first matters when one EAN has several rows).
-- Whole run:  run once per log row id DESC, or for a single rule/EAN filter the CTE.
-- Example for one rule (rows of one EAN with several rules: revert newest rule first):
WITH l AS (SELECT DISTINCT ON (ean) id, ean, old_per100 FROM cpdb.nutrition_fix_log
           WHERE rule = 'kcal100_recomputed' AND reverted_at IS NULL ORDER BY ean, id)
, u AS (UPDATE cpdb.products p SET nutrition = jsonb_set(p.nutrition, '{per_100}', l.old_per100), updated_at = now()
        FROM l WHERE p.ean = l.ean RETURNING l.id)
UPDATE cpdb.nutrition_fix_log f SET reverted_at = now() FROM u WHERE f.id = u.id;
