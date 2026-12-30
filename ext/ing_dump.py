"""All stored ingredient lists (ean, name, brand, domain, stores, text) for an offline quality check. Usage: python ing_dump.py <out>   Env: DATABASE_URL"""
import gzip, json, os, sys
from db_retry import Conn
o = sys.argv[1]; os.makedirs(o, exist_ok=True); con = Conn(); cur = con.cursor()
cur.execute("SELECT ean, n_stores FROM cpdb.price_summary"); S = dict(cur.fetchall())
cur.execute("SELECT p.ean, p.name, p.brand, f.domain, p.ingredients::text FROM cpdb.products p JOIN cpdb.product_flags f USING(ean) WHERE p.ingredients IS NOT NULL")
R = [[*r[:4], S.get(r[0], 0), r[4]] for r in cur.fetchall()]
json.dump(R, gzip.open(o + "/ing.jgz", "wt"), ensure_ascii=False); print("ING", len(R))
