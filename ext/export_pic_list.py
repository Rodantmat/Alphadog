"""Download list for the laptop: the pictures filled by exact barcode, in the list format (code, EAN, link, name, brand).

Usage: python export_pic_list.py out.tsv   (needs DATABASE_URL)
"""
import os, sys


def rows(products, refused):
    for ean, name, brand, *imgs in products:
        for n, url in enumerate(imgs, 1):
            if url and url.split("/")[2].split(":")[0].lower() not in refused:
                clean = [" ".join(str(v or "").split()) for v in (url, name, brand)]
                yield "\t".join([f"{ean}_{n:02d}", ean, *clean])


if __name__ == "__main__":
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        refused = {r[0] for r in con.execute("select host from cpdb.refused_hosts")}
        products = con.execute("""select p.ean, p.name, p.brand, p.img1, p.img2, p.img3 from cpdb.products p
            where p.ean in (select ean from cpdb.img_bak_barcode_pics) order by p.ean""").fetchall()
    lines = list(rows(products, refused))
    open(sys.argv[1], "w", encoding="utf-8").write("".join(line + "\n" for line in lines))
    print(len(products), "products,", len(lines), "pictures")
