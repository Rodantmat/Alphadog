"""Take one store out of the catalog without losing anything: its listings, and the products only it sells, move to holding tables
(cpdb.quarantine_listings / cpdb.quarantine_products). Undo = insert them back.
Usage: python quarantine_source.py <listings source id> <reason> [--apply]     Env: DATABASE_URL"""
import os, sys
import psycopg

src, why = sys.argv[1], sys.argv[2]
UNIQUE = "--only-unique" in sys.argv      # keep the shop's listings of products that other shops sell too
con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=False)
cur = con.cursor()
for t in ("listings", "products"):
    cur.execute(f"CREATE TABLE IF NOT EXISTS cpdb.quarantine_{t} AS SELECT t.*, ''::text q_source, ''::text q_why, now() q_at FROM cpdb.{t} t WHERE false")
cur.execute("""CREATE TEMP TABLE gone ON COMMIT DROP AS SELECT DISTINCT p.ean FROM cpdb.products p JOIN cpdb.listings l USING (ean) WHERE l.source = %s
    AND NOT EXISTS (SELECT 1 FROM cpdb.listings x WHERE x.ean = p.ean AND x.source <> %s)""", (src, src))
n = cur.execute("SELECT count(*) FROM gone").fetchone()[0]
names = [r[0] for r in cur.execute("SELECT left(name, 50) FROM cpdb.products JOIN gone USING (ean) ORDER BY md5(ean) LIMIT 12").fetchall()]
a = cur.execute("INSERT INTO cpdb.quarantine_products SELECT p.*, %s, %s, now() FROM cpdb.products p JOIN gone USING (ean)", (src, why)).rowcount
b = cur.execute("INSERT INTO cpdb.quarantine_listings SELECT l.*, %s, %s, now() FROM cpdb.listings l WHERE source = %s" + (" AND ean IN (SELECT ean FROM gone)" if UNIQUE else ""), (src, why, src)).rowcount
d1 = cur.execute("DELETE FROM cpdb.product_flags f USING gone g WHERE f.ean = g.ean").rowcount
d2 = cur.execute("DELETE FROM cpdb.products p USING gone g WHERE p.ean = g.ean").rowcount
d3 = cur.execute("DELETE FROM cpdb.listings WHERE source = %s" + (" AND ean IN (SELECT ean FROM gone)" if UNIQUE else ""), (src,)).rowcount
assert a == n == d2 and b == d3, (n, a, b, d1, d2, d3)
print("QUARANTINE", src, "products", a, "listings", b, "flags rows", d1, "| sample", names, flush=True)
if "--apply" in sys.argv:
    con.commit(); print("QUARANTINE applied", flush=True)
else:
    con.rollback(); print("QUARANTINE dry run, nothing changed", flush=True)
