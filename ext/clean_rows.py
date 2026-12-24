"""Make crawl rows safe for loader/load.py: some pages publish JSON-LD objects (brand, seller, description ...) where
the listings table expects plain text, and one such row stopped a whole load. Rewrites out/*.jsonl.gz in place.
Usage: python ext/clean_rows.py out/*.jsonl.gz"""
import gzip, json, os, sys

TEXT = ("source", "source_sku_id", "source_product_id", "ean", "name", "brand", "link", "description", "seller", "crawled_at")


def text(v, keys=("name", "value", "url", "@value", "contentUrl")):
    """Plain text from a JSON-LD value, or None when it holds none (never a dumped object)."""
    if isinstance(v, dict):
        for k in keys:
            if v.get(k) not in (None, ""):
                return text(v[k], keys)
        return None
    if isinstance(v, list):
        return next((t for t in (text(i, keys) for i in v) if t), None)
    return None if v is None else str(v)


def clean(r):
    for k in TEXT:
        if k in r and r[k] is not None and not isinstance(r[k], str):
            r[k] = text(r[k])
    for k, keys in (("categories", ("name", "value")), ("images", ("url", "contentUrl"))):
        v = r.get(k)
        if v is not None:
            r[k] = [t for t in (text(i, keys) for i in (v if isinstance(v, list) else [v])) if t]
    p = r.get("price_cop")
    if isinstance(p, (dict, list)):
        r["price_cop"] = None
    return r


def main(paths):
    for path in paths:
        tmp = path + ".tmp"
        n = changed = 0
        with gzip.open(path, "rt", encoding="utf-8") as src, gzip.open(tmp, "wt", encoding="utf-8") as out:
            for line in src:
                r = json.loads(line.replace("\\u0000", "").replace("\x00", ""))
                before = json.dumps(r, sort_keys=True)
                r = clean(r)
                n += 1
                if not r.get("source") or not r.get("source_sku_id"):
                    changed += 1
                    continue  # no usable identity: skip the row, keep the file
                changed += json.dumps(r, sort_keys=True) != before
                out.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
        if changed:
            print(f"{path}: {changed} of {n} rows cleaned", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
