"""Store branch locations in Colombia from OpenStreetMap (ODbL, attribution required), one Overpass request.
Writes cpdb.store_points. The app downloads the points and finds the nearest store on the phone; no user location is sent anywhere.
Usage: python ../ext/osm_stores.py [probe]   (probe = print counts, write nothing)"""
import json, os, re, sys, unicodedata
import requests

UA = "AlphaDogSalud/1.0 (flippingmagic.sales@gmail.com)"
# chain id = the price source id used in cpdb.listings (src/price_rules.json aliases). Order matters.
CHAINS = [("carulla", r"carulla"), ("exito", r"^(almacenes? )?exito\b"), ("surtimax", r"surtimax"), ("superinter", r"super ?inter"),
          ("olimpica", r"olimpica|^sao\b|\bsto\b"), ("jumbo", r"^jumbo\b|^metro\b"), ("d1", r"^(tiendas? )?d1\b"), ("ara", r"^(tiendas? )?ara\b"),
          ("isimo", r"^isimo\b"), ("makro", r"^makro\b"), ("alkosto", r"^alkosto\b"), ("farmatodo", r"farmatodo"), ("cruzverde", r"cruz ?verde"),
          ("larebaja", r"la ?rebaja"), ("locatel", r"locatel"), ("cafam", r"\bcafam\b"), ("colsubsidio", r"colsubsidio"),
          ("mercacentro", r"mercacentro"), ("megatiendas", r"mega ?tiendas"), ("mercaldas", r"mercaldas"), ("lavaquita", r"la ?vaquita"),
          ("pasteur", r"pasteur"), ("unoa", r"un[ -]?o?[ -]?a droguer|droguer[a-z]* (de )?un[oa]")]


def norm(s):
    return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().strip()


def chain_of(tags):
    """Chain from the brand tag first, then the name; pharmacies only count for pharmacy chains."""
    for text in (norm(tags.get("brand")), norm(tags.get("name"))):
        for cid, rx in CHAINS:
            if text and re.search(rx, text):
                if cid in ("cafam", "colsubsidio") and not (tags.get("shop") or tags.get("amenity") == "pharmacy"):
                    return None          # clinics, schools and recreation centres share these names
                if cid == "pasteur" and tags.get("amenity") != "pharmacy" and tags.get("shop") != "chemist":
                    return None
                return cid
    return None


def rows(elements):
    out = []
    for e in elements:
        tags = e.get("tags") or {}
        cid = chain_of(tags)
        lat, lon = e.get("lat", (e.get("center") or {}).get("lat")), e.get("lon", (e.get("center") or {}).get("lon"))
        if cid and lat is not None and lon is not None:
            out.append((f"{e['type']}/{e['id']}", cid, (tags.get("name") or tags.get("brand") or "")[:80], round(lat, 6), round(lon, 6)))
    return out


QUERY = """[out:json][timeout:240];
area["ISO3166-1"="CO"][admin_level=2]->.co;
( nwr(area.co)["shop"~"^(supermarket|convenience|wholesale|department_store|chemist|general|variety_store)$"];
  nwr(area.co)["amenity"="pharmacy"]; );
out center tags;"""


def main():
    r = requests.post("https://overpass-api.de/api/interpreter", data={"data": QUERY}, headers={"User-Agent": UA}, timeout=300)
    r.raise_for_status()
    found = rows(r.json()["elements"])
    counts = {}
    for x in found:
        counts[x[1]] = counts.get(x[1], 0) + 1
    print("STORES", len(found), json.dumps(dict(sorted(counts.items(), key=lambda k: -k[1]))))
    if "probe" in sys.argv[1:]:
        return
    if len(found) < 500:
        raise SystemExit("too few stores; keeping the previous table")
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"]) as con, con.cursor() as cur:
        cur.execute("create table if not exists cpdb.store_points (id text primary key, chain text not null, name text, lat double precision not null, lon double precision not null, updated_at timestamptz not null default now())")
        cur.execute("delete from cpdb.store_points")     # full refresh of this derived table, same transaction as the insert
        cur.executemany("insert into cpdb.store_points (id, chain, name, lat, lon) values (%s,%s,%s,%s,%s) on conflict (id) do nothing", found)
    print("SAVED", len(found))


if __name__ == "__main__":
    main()
