"""Price history from listings: run after every load. For each (ean, store) with a price, extend the open row's
last_seen if the price is unchanged, otherwise open a new row. Storage grows only when a price changes.
Usage: python price_snapshot.py      Env: DATABASE_URL
"""
import os
import psycopg

SQL_EXTEND = """
WITH cur AS (
  SELECT DISTINCT ON (ean, source) ean, source, price_cop::numeric(12,2) p, crawled_at::date d
  FROM cpdb.listings WHERE ean IS NOT NULL AND price_cop > 0 ORDER BY ean, source, crawled_at DESC
), last AS (
  SELECT DISTINCT ON (ean, source) ean, source, first_seen, price_cop, last_seen
  FROM cpdb.price_obs ORDER BY ean, source, first_seen DESC
)
UPDATE cpdb.price_obs o SET last_seen = c.d
FROM cur c JOIN last l USING (ean, source)
WHERE o.ean = l.ean AND o.source = l.source AND o.first_seen = l.first_seen
  AND l.price_cop = c.p AND c.d > l.last_seen
"""
SQL_NEW = """
WITH cur AS (
  SELECT DISTINCT ON (ean, source) ean, source, price_cop::numeric(12,2) p, crawled_at::date d
  FROM cpdb.listings WHERE ean IS NOT NULL AND price_cop > 0 ORDER BY ean, source, crawled_at DESC
), last AS (
  SELECT DISTINCT ON (ean, source) ean, source, first_seen, price_cop, last_seen
  FROM cpdb.price_obs ORDER BY ean, source, first_seen DESC
)
INSERT INTO cpdb.price_obs (ean, source, price_cop, first_seen, last_seen)
SELECT c.ean, c.source, c.p, c.d, c.d FROM cur c LEFT JOIN last l USING (ean, source)
WHERE (l.ean IS NULL OR (l.price_cop <> c.p AND c.d > l.last_seen))
ON CONFLICT DO NOTHING
"""

with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as con:
    cur = con.cursor()
    cur.execute(SQL_EXTEND); ext = cur.rowcount
    cur.execute(SQL_NEW); new = cur.rowcount
    cur.execute("SELECT count(*), count(DISTINCT ean) FROM cpdb.price_obs")
    print(f"price_snapshot: extended {ext}, new price rows {new}; total rows/products {cur.fetchone()}", flush=True)
