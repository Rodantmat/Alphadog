"""The one gate every discovered shop passes before its records load. judge() is used by discovery_loop.py; run as a script it re-judges shops already
loaded (2026-12-29: a missing import made the old checks crash for every shop from Dec 28 on, so raw files loaded unchecked).
Usage: python store_gate.py [--since 2026-12-28] [--apply]    Env: DATABASE_URL"""
import collections, re, sys

ADULT = re.compile(r"vibrador|dildo|consolador|masturbador|\banal\b|\bplug anal|\bbutt plug|clitor|fetish|bondage|lencer[ií]a|er[oó]tic|\bsexual(?:es)?\b|lubricante (?:intimo|[ií]ntimo)|\bbdsm\b|strap[- ]?on\b|succionador|body ?stocking|pene\b", re.I)
WEAPON = re.compile(r"\bglock\b|pistolera|\bpistolas? (?:9|\.|de aire|semi)|munici[oó]n|holster|escopeta|\brifle\b|carabina|airsoft|\brev[oó]lver|sickinger|silenciador|\bfunda (?:interior|exterior|pistola|glock)", re.I)
FOREIGN_SUB = re.compile(r"^(?:argentina|paraguay|chile|peru|ecuador|mexico|panama|uruguay|bolivia|importados\w*)\.")      # country copies of one import site


def foreign_address(d):
    tld = d.rsplit(".", 1)[-1]
    return (len(tld) == 2 and tld != "co") or bool(re.search(r"\.(com|net|org)\.(?!co$)[a-z]{2}$", d)) or bool(FOREIGN_SUB.search(d))


COLOMBIAN = re.compile(r"\.co$|colombia|bogota|medellin|antioquia|barranquilla|bucaramanga|manizales|villavicencio", re.I)


OUR_KIND = re.compile(r"cafe|coffee|cacao|choco|dulce|candy|food|aliment|gourmet|market|mercad|super|droguer|farmac|pharma|cosmet|bellez|beauty|skin|piel|hair|cabell|perfum|makeup|maquill|natur|organic|salud|health|vital|nutri|suplement|protein|"
                      r"pet|mascot|veterin|canin|felin|leche|lacte|queso|carne|pollo|huevo|fruta|vino|licor|cervez|aseo|limpi|deterg|jabon|bebe|baby|tea\b|miel", re.I)


def num(v):                                                      # JSON-LD offers often give the price as a string ("7.84")
    try:
        x = float(str(v).replace(",", "").strip())
        return x if x > 0 else None
    except (TypeError, ValueError):
        return None


def ours(rec):
    from flags import domain_of
    c = rec.get("categories") or rec.get("category") or ""
    return domain_of({"name": rec.get("name"), "category": " ".join(map(str, c)) if isinstance(c, (list, tuple)) else str(c)}) != "other"


def judge(d, recs, known):
    """-> (verdict, records to load, note). Verdicts: ok | adult | weapon (load nothing, block the shop) | foreign (only products we know, no prices) |
    mixed (a shop that mostly sells other things: only food, care, cleaning, pet, health products and barcodes we know)."""
    n = len(recs)
    if n >= 20:
        for kind, rx in (("adult", ADULT), ("weapon", WEAPON)):
            k = sum(bool(rx.search(r.get("name") or "")) for r in recs)
            if k >= 0.12 * n:
                return kind, [], f"out of scope: {kind} shop ({k} of {n} names)"
    eans = [r["ean"] for r in recs if r.get("ean")]
    co = sum(e.startswith("770") for e in eans) / max(1, len(eans))
    kn = sum(e in known for e in eans) / max(1, len(eans))
    prices = sorted(x for x in (num(r.get("price_cop")) for r in recs) if x)
    # Colombian peso prices are in the thousands; a median under 500 means another currency
    other_currency = len(prices) >= 20 and prices[len(prices) // 2] < 500
    if foreign_address(d) or other_currency or (not COLOMBIAN.search(d) and len(eans) >= 50 and co < 0.05 and kn < 0.3):
        keep = [{k: v for k, v in r.items() if k not in ("price_cop", "price", "list_price")} for r in recs if r.get("ean") in known]
        return "foreign", keep, f"foreign: kept {len(keep)} known, no prices"
    # below 5% only: at 30% it also dropped real chocolates, lipsticks and sprinkles whose names say nothing (Adro, Cyzone, Mundo Huevo)
    if n >= 20 and not OUR_KIND.search(d):
        mine = [ours(r) for r in recs]
        if sum(mine) < 0.05 * n:
            keep = [r for r, m in zip(recs, mine) if m or r.get("ean") in known or str(r.get("ean") or "").startswith("770")]      # a Colombian barcode always stays
            return "mixed", keep, f"mixed shop: kept {len(keep)} of {n}"
    return "ok", recs, ""


def main():
    from db_retry import Conn
    apply = "--apply" in sys.argv
    since = sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else "2026-12-28"
    con = Conn()
    con.execute("SET statement_timeout='15min'")
    dom = {}
    for (d,) in con.execute("SELECT domain FROM cpdb.domain_registry").fetchall():
        dom["dl_" + re.sub(r"[^a-z0-9]+", "_", d)[:40]] = d
    srcs = [s for (s,) in con.execute("SELECT source FROM cpdb.listings WHERE source LIKE 'dl\\_%%' AND crawled_at >= %s GROUP BY source", (since,)).fetchall()]
    only = collections.defaultdict(set)                           # products that one shop alone brought in
    for ean, s in con.execute("SELECT ean, min(source) FROM cpdb.listings WHERE ean IS NOT NULL GROUP BY ean HAVING count(DISTINCT source)=1 AND min(source) LIKE 'dl\\_%%'").fetchall():
        only[s].add(ean)
    con.execute("CREATE TABLE IF NOT EXISTS cpdb.price_removed (source text, source_sku_id text, ean text, price_cop numeric, why text, at timestamptz DEFAULT now())")
    stats = collections.Counter()
    for s in sorted(srcs):
        d = dom.get(s)
        if not d:
            stats["no domain"] += 1; continue
        recs = [dict(ean=e, name=n, categories=c, price_cop=p) for e, n, c, p in con.execute("SELECT ean, name, categories, price_cop FROM cpdb.listings WHERE source=%s", (s,)).fetchall()]
        uniq = only.get(s, set())
        known = {r["ean"] for r in recs if r["ean"] and r["ean"] not in uniq}
        v, keep, note = judge(d, recs, known)
        stats[v] += 1
        if v == "ok":
            continue
        kept = {r.get("ean") for r in keep}
        gone = sorted(e for e in uniq if e not in kept)
        np = sum(1 for r in recs if r["price_cop"]) if v == "foreign" else 0
        nm = {r["ean"]: r["name"] for r in recs}
        stats["products out"] += len(gone); stats["prices out"] += np
        print("GATE", v, d, "records", len(recs), "unique", len(uniq), "out", len(gone), "prices out", np, "|", [(nm.get(e) or "")[:28] for e in gone[::max(1, len(gone) // 5)]][:5], flush=True)
        if not apply:
            continue
        with con.con.transaction():
            c = con.con.cursor()
            why = "gate:" + v
            if gone:
                c.execute("INSERT INTO cpdb.quarantine_products SELECT p.*, %s, %s, now() FROM cpdb.products p WHERE ean = ANY(%s)", (s, why, gone)); a = c.rowcount
                c.execute("INSERT INTO cpdb.quarantine_listings SELECT l.*, %s, %s, now() FROM cpdb.listings l WHERE source=%s AND ean = ANY(%s)", (s, why, s, gone)); b = c.rowcount
                c.execute("DELETE FROM cpdb.product_flags WHERE ean = ANY(%s)", (gone,))
                c.execute("DELETE FROM cpdb.products WHERE ean = ANY(%s)", (gone,)); assert c.rowcount == a, (s, a, c.rowcount)
                c.execute("DELETE FROM cpdb.listings WHERE source=%s AND ean = ANY(%s)", (s, gone)); assert c.rowcount == b, (s, b, c.rowcount)
            if np:
                c.execute("INSERT INTO cpdb.price_removed SELECT source, source_sku_id, ean, price_cop, %s, now() FROM cpdb.listings WHERE source=%s AND price_cop IS NOT NULL", (why, s))
                c.execute("UPDATE cpdb.listings SET price_cop=NULL WHERE source=%s AND price_cop IS NOT NULL", (s,))
            c.execute("UPDATE cpdb.domain_registry SET note=%s, status=CASE WHEN %s THEN 'blocked' ELSE status END WHERE domain=%s", (note, v in ("adult", "weapon"), d))
    print("GATE total", dict(stats), "applied" if apply else "dry", flush=True)


if __name__ == "__main__":
    main()
