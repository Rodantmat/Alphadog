"""Price history from listings: run after every load. For each (ean, store) with a price, extend the open row's
last_seen if the price is unchanged, otherwise open a new row. Storage grows only when a price changes.
Also (re)creates the view cpdb.price_summary (average, range, median, cheapest store per EAN).

Rules (audit 2026-12-23):
- only Colombian-peso prices: foreign storefronts (price is in ARS/CLP/MXN/EUR/GBP) are skipped;
- prices under MIN_COP are not real shelf prices (e.g. alpina.com publishes a price per ml/g) and are skipped;
- the summary counts each store once: the same site crawled under two source ids is merged (ALIASES);
- with 3+ stores, a price over OUTLIER_X times the median (or under median / OUTLIER_X) is left out of the
  summary (pack/unit mismatch or typo). Nothing is deleted from price_obs.

Usage: python price_snapshot.py      Env: DATABASE_URL
"""
import os
import psycopg

MIN_COP = 100
OUTLIER_X = 4
FOREIGN_SUFFIX = r"_(ar|cl|mx|es|pe)$"
FOREIGN_SOURCES = ("dl_mecdermafarmacia_com", "dl_caretobeauty_com", "dl_rightangled_com", "dl_mexicum_store")
# source id -> store id, only where both ids were seen crawling the same host
ALIASES = {
    "metro": "jumbo",
    "dl_alpina_com": "alpina",
    "dl_cocinemosjuntos_com_co": "alpina",
    "dl_depelos_co": "depelos",
    "dl_dislicores_com": "dislicores",
    "dl_drogueriasunoa_com": "unoa",
    "dl_farmaciaspasteur_com_co": "pasteur",
    "dl_farmalisto_com_co": "farmalisto",
    "dl_licoresmedellin_com": "licoresmedellin",
    "dl_mercasur_com_co": "mercasur",
    "dl_monterojo_co": "monterojo",
    "dl_super3_co": "super3",
    "dl_surtibaby_com": "surtibaby",
}


def _valid(price_col):
    foreign = ",".join(f"'{s}'" for s in FOREIGN_SOURCES)
    return f"{price_col} >= {MIN_COP} AND source !~ '{FOREIGN_SUFFIX}' AND source NOT IN ({foreign})"


STORE = "CASE source " + " ".join(f"WHEN '{a}' THEN '{b}'" for a, b in ALIASES.items()) + " ELSE source END"

CTES = f"""
WITH cur AS (
  SELECT DISTINCT ON (ean, source) ean, source, price_cop::numeric(12,2) p, crawled_at::date d
  FROM cpdb.listings WHERE ean IS NOT NULL AND {_valid("price_cop")} ORDER BY ean, source, crawled_at DESC
), last AS (
  SELECT DISTINCT ON (ean, source) ean, source, first_seen, price_cop, last_seen
  FROM cpdb.price_obs ORDER BY ean, source, first_seen DESC
)"""

SQL_EXTEND = CTES + """
UPDATE cpdb.price_obs o SET last_seen = c.d
FROM cur c JOIN last l USING (ean, source)
WHERE o.ean = l.ean AND o.source = l.source AND o.first_seen = l.first_seen
  AND l.price_cop = c.p AND c.d > l.last_seen
"""
SQL_NEW = CTES + """
INSERT INTO cpdb.price_obs (ean, source, price_cop, first_seen, last_seen)
SELECT c.ean, c.source, c.p, c.d, c.d FROM cur c LEFT JOIN last l USING (ean, source)
WHERE (l.ean IS NULL OR (l.price_cop <> c.p AND c.d > l.last_seen))
ON CONFLICT DO NOTHING
"""

# Plain subqueries (no CTE used twice) so that "WHERE ean = x" is pushed down to the price_obs index.
SQL_VIEW = f"""
CREATE OR REPLACE VIEW cpdb.price_summary AS
SELECT a.ean, b.n_stores, b.min_cop, b.max_cop, b.avg_cop, b.median_cop, b.cheapest_store, b.last_seen
FROM (
  SELECT ean, count(*) AS n, percentile_cont(0.5) WITHIN GROUP (ORDER BY price_cop::float8) AS med,
         array_agg(store ORDER BY price_cop, store) AS stores,
         array_agg(price_cop ORDER BY price_cop, store) AS prices,
         array_agg(last_seen ORDER BY price_cop, store) AS seen
  FROM (
    SELECT DISTINCT ON (ean, {STORE}) ean, {STORE} AS store, price_cop, last_seen
    FROM cpdb.price_obs
    WHERE last_seen > (CURRENT_DATE - 45) AND {_valid("price_cop")}
    ORDER BY ean, {STORE}, last_seen DESC, first_seen DESC, price_cop
  ) latest
  GROUP BY ean
) a
CROSS JOIN LATERAL (
  SELECT count(*) AS n_stores, min(u.p) AS min_cop, max(u.p) AS max_cop, round(avg(u.p)) AS avg_cop,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY u.p::float8) AS median_cop,
         (array_agg(u.s ORDER BY u.p, u.s))[1] AS cheapest_store, max(u.d) AS last_seen
  FROM unnest(a.stores, a.prices, a.seen) AS u(s, p, d)
  WHERE a.n < 3 OR u.p::float8 BETWEEN a.med / {OUTLIER_X} AND a.med * {OUTLIER_X}
) b
"""


def run(con):
    cur = con.cursor()
    cur.execute(SQL_EXTEND); ext = cur.rowcount
    cur.execute(SQL_NEW); new = cur.rowcount
    try:
        cur.execute(SQL_VIEW)
        view = "price_summary refreshed"
    except psycopg.errors.InsufficientPrivilege:  # only the view's owner may replace it; the history is already saved
        view = "price_summary NOT refreshed (role does not own the view)"
    cur.execute("SELECT count(*), count(DISTINCT ean) FROM cpdb.price_obs")
    totals = cur.fetchone()
    print(f"price_snapshot: extended {ext}, new price rows {new}; total rows/products {totals}; {view}", flush=True)
    return ext, new


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as con:
        run(con)
