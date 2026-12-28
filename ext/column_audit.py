"""Check every stored label table against the label's own second column (per 100 | per portion).
Queso Reyma (2026-12-28): label 'Grasa saturada 20g | 3,6g' at a 30 g portion = 12 g per 100; stored 2 g, because two readings slipped alike.
A stored value that differs from the per-100 column AND from portion x 100 / grams, while the portion column is proven by 3+ other rows, is
hidden (quality 'suspect') until a re-read settles it. Usage: python column_audit.py [--apply]     Env: DATABASE_URL"""
import collections, json, os, re, sys

KEYS = (("saturated_fat_g", r"gras\w*\s+satur"), ("trans_fat_g", r"gras\w*\s+trans"), ("fat_g", r"gras\w*\s+total"), ("added_sugars_g", r"az\S*\s+a[nñ]ad"),
        ("sugars_g", r"az[uú]car\w*(?:\s+total\w*)?"), ("carbohydrates_g", r"carbohidratos?"), ("fiber_g", r"fibra"), ("protein_g", r"prote[ií]na"), ("sodium_mg", r"sodio"))
VAL = re.compile(r"^\s*(\d{1,4}(?:[.,]\d{1,2})?)\s*(m?g)\s*$", re.I)
PORTION = re.compile(r"porci[oó]n\s*:?[^\n]{0,60}?\(?\b(\d{1,3}(?:[.,]\d)?)\s*(?:g|ml)\b", re.I)


def table(text):
    """-> {key: (per100, portion, decimals of the portion value)} for rows that print two values, and the portion grams."""
    m = PORTION.search(text)
    if not m:
        return None, {}
    g = float(m.group(1).replace(",", "."))
    out = {}
    for line in text.split("\n"):
        cells = line.split("|")
        for i, c in enumerate(cells[:-2]):
            k = next((k for k, rx in KEYS if re.match(r"\s*" + rx, c, re.I)), None)
            a, b = VAL.match(cells[i + 1]), VAL.match(cells[i + 2])
            if not (k and a and b) or k in out:
                continue
            v = []
            for x in (a, b):
                n, u = float(x.group(1).replace(",", ".")), x.group(2).lower()
                step = 10 ** -len(re.split(r"[.,]", x.group(1))[1]) if re.search(r"[.,]", x.group(1)) else 1
                f = 1 if (u == "mg") == k.endswith("_mg") else (0.001 if u == "mg" else 1000)
                v += [n * f, step * f]
            out[k] = v
    return g, out


def conflicts(n100, text):
    """-> {key: (stored, per100 on label, portion on label, grams)} or {}"""
    g, t = table(text)
    if not g or not 5 <= g <= 90 or len(t) < 4:
        return {}
    ok, bad = [], {}
    for k, (a, sa, p, sp) in t.items():
        lo, hi = (p - sp * 0.6) * 100 / g - sa, (p + sp * 0.6) * 100 / g + sa
        if lo * 0.97 <= a <= hi * 1.03 and p > 0:
            ok.append(k)
        s = n100.get(k)
        if isinstance(s, (int, float)) and not lo * 0.93 - 0.05 <= s <= hi * 1.07 + 0.05 and abs(s - a) > max(0.06, 0.03 * a) and p > 0:
            bad[k] = (s, a, p, g)
    return bad if len(ok) >= 3 else {}


def main():
    import psycopg
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    rows = con.execute("""select p.ean, p.name, p.nutrition, r.result->'v6'->>'lines' from cpdb.products p join cpdb.label_reads r on r.ean = p.ean
        where p.nutrition ? 'per_100' and coalesce(p.nutrition->>'quality','') <> 'suspect' and (p.nutrition->>'source' = 'consensus' or p.nutrition->>'source' like 'ocr%')
          and r.result->'v6'->>'lines' ~* 'porci'""").fetchall()
    seen, bad, tested, keys = {}, {}, set(), collections.Counter()
    for ean, name, n, text in rows:
        seen[ean] = (name, n)
        if len(table(text)[1]) >= 4:
            tested.add(ean)
        c = conflicts(n["per_100"], text)
        if c:
            bad.setdefault(ean, {}).update(c)
    print("AUDIT stored tables with label text", len(seen), "| with two readable columns", len(tested), "| contradicted", len(bad), flush=True)
    for ean, c in bad.items():
        keys.update(list(c))
    print("AUDIT by nutrient", dict(keys), flush=True)
    for ean, c in list(bad.items())[:60]:
        print("  CONFLICT", ean, seen[ean][0][:44], seen[ean][1].get("source"), {k: v for k, v in c.items()}, flush=True)
    if "--apply" in sys.argv:
        for ean, c in bad.items():
            why = "column " + json.dumps({k: list(v) for k, v in c.items()})
            con.execute("update cpdb.products set nutrition = nutrition || jsonb_build_object('quality','suspect','suspect_why',%s::text), updated_at = now() where ean = %s and nutrition = %s::jsonb",
                        (why, ean, json.dumps(seen[ean][1])))
        print("AUDIT hidden", len(bad), flush=True)


if __name__ == "__main__":
    main()
