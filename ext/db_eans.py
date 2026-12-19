"""Write every barcode in cpdb.products (except in-store 2xx codes) to a text file - input for dump matchers.
Usage: python db_eans.py out.txt      Env: DATABASE_URL"""
import os, sys
import psycopg
with psycopg.connect(os.environ["DATABASE_URL"]) as con:
    rows = con.execute("SELECT ean FROM cpdb.products WHERE NOT (left(ean,1)='2' AND length(ean)=13)").fetchall()
open(sys.argv[1], "w").write("\n".join(r[0] for r in rows))
print(len(rows), "barcodes")
