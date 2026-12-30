"""One ingredient list or one nutrition table stored on many unrelated products = a shop banner, a 'related products' block or a menu photo read as the label.
Groups of identical stored values are compared by name. Related products (same drink in six sizes) keep theirs; unrelated ones are hidden and logged,
so the readers look for their real label again. Also hides cocktail/kitchen recipes stored as the ingredient list.
Usage: python shared_values.py [--apply]   Env: DATABASE_URL"""
import collections, json, os, re, sys, unicodedata

GENERIC = set("""de del la el los las en con sin para por y o a al x und unds unidad unidades uds g gr grs gramos kg ml lt lts l litro litros cc oz lb caja bolsa botella lata frasco pack paquete sobre sobres
tubo tarro estuche doypack display oferta precio especial gratis nuevo sabor surtido surtida p mini grande pequeno mediano pague lleve ahorro ref und1 cja bot pet tableta tabletas capsula capsulas producto alimento
original premium importado""".split())
RECIPE = re.compile(r"\b\d+\s*(?:ml|g|gr|cucharad\w*|cdas?|cditas?|tazas?|hojas|ramas?|pizcas?)\s+de\s+\w+.{3,80}?\b\d+\s*(?:ml|g|gr|cucharad\w*|cdas?|cditas?|tazas?|hojas|ramas?|pizcas?)\s+de\b|<hr class=|\bal gusto\b.{0,120}\b(?:instrucc|prepar|\d+ )", re.I | re.S)


def words(s):
    s = unicodedata.normalize("NFKD", str(s or "").lower()).encode("ascii", "ignore").decode()
    return [w[:-1] if len(w) > 4 and w.endswith("s") else w for w in re.findall(r"[a-z]{3,}", s)]


def name_words(name, brand=""):
    b = set(words(brand))
    return set(w for w in words(name) if w not in GENERIC and w not in b)


def related(items):
    """items = [(name, brand)] -> share of products that carry the group's most common word (brand and pack words do not count)."""
    c = collections.Counter(w for n, b in items for w in name_words(n, b))
    return (c.most_common(1)[0][1] / len(items)) if c else 0.0


def same_line(items):
    """share of products that carry the most common word of the group, brand names included (Splenda, Royal Canin, Catrice)."""
    c = collections.Counter(w for n, b in items for w in set(words(n) + words(b)) if w not in GENERIC)
    return (c.most_common(1)[0][1] / len(items)) if c else 1.0


def unrelated(items):
    items = [(n, b) for n, b in items if (n or "").strip()]
    if len(items) < 4:
        return False                                              # too few names to judge
    rel = related(items)
    if rel >= 0.6:
        return False
    return same_line(items) < 0.6 or (rel < 0.25 and len(items) >= 8)


def judge_list(text, items):
    """-> set of positions to hide. Product names that repeat two words of the first ingredients keep the list."""
    if not unrelated(items):
        return set()
    first = set(words(" ".join(re.split(r"[,.;]", text)[:2])[:90]))
    return {i for i, (n, b) in enumerate(items) if (n or "").strip() and len(name_words(n, "") & first) < 2}


def key(text):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", str(text or "").lower()).encode("ascii", "ignore").decode())[:160]


def shelf_texts(rows):
    """rows = [(source, text, name)] of shop PAGES -> {(source, key)}: one text printed on pages of unrelated products is a "related products"
    shelf or a template (buffalo-cheese list on sodas, capsule shell list on honey). Three such pages are enough: they are the same shop."""
    g = collections.defaultdict(dict)
    for src, text, name in rows:
        if text and name:
            g[(src, key(text))][" ".join(sorted(name_words(name)))] = (name, "")
    return {k for k, v in g.items() if len(v) >= 3 and related(list(v.values())) < 0.6}


# text that is not a list at all: shop templates, cut-off "Ver mas" texts, what "usually" is in such a product
JUNK = re.compile(r"materiales habituales|^\W*pued[ae]n? contener:?\s+(?:una?\s|bases?\s|ingredientes como|aceites ligeros)|familias generales|\.\.\.\s*ver m[aá]s|procuramos que la informaci|^enlistados\.|producto no alimenticio|"
                  r"no contiene ingredientes nutricionales|suelen (?:contener|incluir)|^\W*(?:fabricad[oa]|hech[oa]|elaborad[oa]) (?:con|en) (?:fibras|pl[aá]stico|acero|madera)", re.I)


def is_recipe(text):
    return not re.match(r"\s*principios activos", text or "", re.I) and bool(RECIPE.search(text or ""))


def main():
    import psycopg
    apply = "--apply" in sys.argv
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    stats = collections.Counter()
    rows = con.execute("""WITH g AS MATERIALIZED (SELECT md5(lower(ingredients)) h FROM cpdb.products WHERE length(ingredients) > 12 GROUP BY 1 HAVING count(*) >= 4)
        SELECT md5(lower(p.ingredients)), p.ean, p.name, p.brand, p.ingredients, coalesce(f.domain,'other') FROM cpdb.products p JOIN g ON g.h = md5(lower(p.ingredients)) LEFT JOIN cpdb.product_flags f USING (ean)""").fetchall()
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r[0]].append(r)
    hide = []
    for h, rs in groups.items():
        if rs[0][4].startswith("Principios activos") or sum(r[5] == "medicine" for r in rs) > len(rs) / 2:
            continue                                              # INVIMA active ingredients: many brands of one medicine is normal
        bad = judge_list(rs[0][4], [(r[2], r[3]) for r in rs])
        if len(bad) >= 3:
            stats["list groups"] += 1
            print(f"LIST n={len(rs)} hide={len(bad)} rel={related([(r[2], r[3]) for r in rs]):.2f} || {rs[0][4][:80]!r} || {[(r[2] or "")[:28] for i, r in enumerate(rs) if i in bad][:5]}", flush=True)
            hide += [(rs[i][1], rs[i][4], "hidden:shared_unrelated") for i in bad]
    for ean, name, ing in con.execute("SELECT ean, name, ingredients FROM cpdb.products WHERE ingredients ~* '(cucharad|tazas? de|ml de |al gusto|<hr class|hojas de )'").fetchall():
        if is_recipe(ing):
            stats["recipe"] += 1
            if stats["recipe"] <= 12:
                print("RECIPE", ean, (name or "")[:35], "||", ing[:110].replace("\n", " "), flush=True)
            hide.append((ean, ing, "hidden:recipe"))
    for ean, name, ing in con.execute("SELECT ean, name, ingredients FROM cpdb.products WHERE ingredients ~* '(habituales|contener|familias generales|ver m[aá]s|procuramos|enlistados|no alimenticio|nutricionales|suelen|fibras|pl[aá]stico|acero|madera)'").fetchall():
        if JUNK.search(ing):
            stats["not a list"] += 1
            if stats["not a list"] <= 25:
                print("JUNK", ean, (name or "")[:35], "||", ing[:140].replace("\n", " "), flush=True)
            hide.append((ean, ing, "hidden:not_a_list"))
    seen = set()
    for ean, ing, why in hide:
        if ean in seen:
            continue
        seen.add(ean); stats["lists hidden"] += 1
        if apply:
            with con.transaction():
                if con.execute("UPDATE cpdb.products SET ingredients=NULL, updated_at=now() WHERE ean=%s AND ingredients=%s", (ean, ing)).rowcount:
                    con.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key, applied_at) VALUES (%s,%s,NULL,'clean',%s,now())", (ean, ing, why))
    rows = con.execute("""WITH n AS MATERIALIZED (SELECT ean, name, brand, nutrition, (nutrition->'per_100')::text t FROM cpdb.products WHERE jsonb_typeof(nutrition->'per_100')='object' AND nutrition->>'quality' IS DISTINCT FROM 'suspect'
          AND coalesce(nutrition->>'source','') !~* '(plain_water|invima|usda|tcac)' AND coalesce((nutrition#>>'{per_100,energy_kcal}')::numeric,0) > 5
          AND (SELECT count(*) FROM jsonb_object_keys(nutrition->'per_100')) >= 4),
        g AS (SELECT t FROM n GROUP BY t HAVING count(*) >= 4) SELECT n.t, ean, name, brand, nutrition FROM n JOIN g USING (t)""").fetchall()
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r[0]].append(r)
    shared = set(e for (e,) in con.execute("""WITH s AS MATERIALIZED (SELECT image_url FROM cpdb.label_reads GROUP BY image_url HAVING count(DISTINCT ean) > 6)
        SELECT DISTINCT ean FROM cpdb.label_reads JOIN s USING (image_url)""").fetchall())
    for t, rs in groups.items():
        items = [(r[2], r[3]) for r in rs]; rel = related(items)
        if rel >= 0.6:
            continue
        brands = len(set((r[3] or "").lower() for r in rs)); inshared = sum(r[1] in shared for r in rs) / len(rs)
        src = collections.Counter(str(r[4].get("source"))[:24] for r in rs).most_common(2)
        maker = all(str(r[4].get("source") or "").startswith("maker") for r in rs)
        act = not maker and (inshared >= 0.6 and len(rs) >= 5 and rel < 0.5)
        print(f"TABLE {'HIDE' if act else 'keep'} n={len(rs)} rel={rel:.2f} brands={brands} shared={inshared:.2f} {src} kcal={(rs[0][4].get('per_100') or {}).get('energy_kcal')} || {[(r[2] or "")[:28] for r in rs][:6]}", flush=True)
        if act:
            stats["table groups"] += 1
            for _, ean, _, _, nut in rs:
                stats["tables hidden"] += 1
                if apply:
                    new = dict(nut, quality="suspect", why_suspect="shared_unrelated")
                    with con.transaction():
                        if con.execute("UPDATE cpdb.products SET nutrition=%s::jsonb, updated_at=now() WHERE ean=%s AND nutrition=%s::jsonb", (json.dumps(new), ean, json.dumps(nut))).rowcount:
                            con.execute("INSERT INTO cpdb.nutrition_fill_log (ean, old_nutrition, new_nutrition, source, applied_at) VALUES (%s,%s::jsonb,%s::jsonb,'shared_values',now())", (ean, json.dumps(nut), json.dumps(new)))
    print("SHARED total", dict(stats), "applied" if apply else "dry", flush=True)


if __name__ == "__main__":
    main()
