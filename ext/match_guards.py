"""Identity guards shared by the OCR batch and the page matchers. A rejected picture is never deleted, only not used."""
import re, unicodedata

SHARED_MIN = 5   # one picture on listings of this many different barcodes is store artwork or a related-product picture


def _plain(t):
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def ean13_ok(code):
    return (len(code) == 13 and code.isdigit() and code != "0" * 13
            and sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(code)) % 10 == 0)


def printed_barcodes(text):
    """EAN-13 numbers printed in a label's OCR text: 13 digits together, or in the 1-6-6 layout under the bars."""
    found = re.findall(r"(?<!\d)(\d{13}|\d[ \t]\d{6}[ \t]\d{6})(?!\d)", text or "")
    return {c for c in (re.sub(r"\s", "", f) for f in found) if ean13_ok(c)}


def barcode_mismatch(ean, text):
    """The label prints a barcode and none of the printed ones is this product's."""
    codes = printed_barcodes(text)
    return bool(codes) and str(ean).zfill(13) not in codes


def process_of(text):
    t = _plain(text)
    if re.search(r"\buht\b|ultra[\s-]*pasteuri[sz]|larga vida", t):
        return "uht"
    return "pasteurized" if re.search(r"pasteuri[sz]", t) else None


def process_conflict(product_name, page_title, page_text=""):
    """Pasteurized and UHT versions of a line carry different tables. Milk: what one side declares, both must declare."""
    a = process_of(product_name)
    if re.match(r"\s*leche\b", _plain(product_name)) or re.match(r"\s*leche\b", _plain(page_title)):
        return a != (process_of(page_title) or process_of(page_text))
    b = process_of(page_title)
    return bool(a and b and a != b)


def other_product_ean(ean, url, known_eans):
    """The picture's file name carries the barcode of a different product in the database."""
    name = (url or "").split("?")[0].rsplit("/", 1)[-1]
    codes = [c for c in re.findall(r"(?<!\d)\d{13}(?!\d)", name) if ean13_ok(c)]
    return bool(codes) and str(ean) not in codes and any(c in known_eans for c in codes)


def bad_images(cur, pairs):
    """Of (ean, url) pairs, those that must not be read as this product's label."""
    if not pairs:
        return set()
    urls = list({u for _, u in pairs})
    cur.execute("""SELECT u.url FROM cpdb.listings l, unnest(l.images) u(url)
                   WHERE l.ean IS NOT NULL AND u.url = ANY(%s) GROUP BY u.url HAVING count(DISTINCT l.ean) >= %s""",
                (urls, SHARED_MIN))
    shared = {r[0] for r in cur.fetchall()}
    cur.execute("SELECT ean FROM cpdb.products")
    known = {r[0] for r in cur.fetchall()}
    return {(e, u) for e, u in pairs if u in shared or other_product_ean(e, u, known)}
