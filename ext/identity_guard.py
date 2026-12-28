"""Hide data that belongs to another product, and keep it hidden (owner rule: suspect data is hidden, then validated first).
1) Store-internal codes (EAN-8 starting 0/2, EAN-13 starting 2) are reused by different stores. When listings under one code are
   plainly different products, ingredients / nutrition stay only if the listing that supplied them has this product's name.
2) Tables that are another size's table times exactly (portion / 100): per-portion numbers stored as per 100 g -> quality 'suspect'
   (hidden in the app, first in line for a new read).
Old values: cpdb.identity_bak. Lock: cpdb.data_block + trigger zz_data_block. Undo: delete the block row, restore from the backup.
Usage: python identity_guard.py [--apply]     Env: DATABASE_URL"""
import collections, json, os, re, sys
import psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from identity_audit import key, per, plain, words  # noqa: E402
from nut_rules import nut_missing  # noqa: E402

APPLY = "--apply" in sys.argv
SETUP = """
create table if not exists cpdb.identity_bak (ean text, ingredients text, nutrition jsonb, why text, at timestamptz default now());
create table if not exists cpdb.data_block (ean text not null, field text not null check (field in ('ingredients','nutrition')), why text, at timestamptz default now(), primary key (ean, field));
create or replace function cpdb.apply_data_block() returns trigger language plpgsql as $$
begin
  if new.ingredients is not null and exists (select 1 from cpdb.data_block b where b.ean = new.ean and b.field = 'ingredients') then new.ingredients := null; end if;
  if new.nutrition is not null and exists (select 1 from cpdb.data_block b where b.ean = new.ean and b.field = 'nutrition') then new.nutrition := null; end if;
  return new;
end $$;
drop trigger if exists zz_data_block on cpdb.products;
create trigger zz_data_block before insert or update of ingredients, nutrition on cpdb.products for each row execute function cpdb.apply_data_block();
"""


def squash(t):
    return re.sub(r"[^a-z0-9]", "", plain(re.sub(r"<[^>]+>", " ", t or "")))


def grams(nut):
    for v in ((nut or {}).get("serving_size"), (nut or {}).get("serving_g")):
        m = re.search(r"\(?\s*(\d+(?:[.,]\d+)?)\s*(?:g|ml)\b", str(v or ""), re.I) or re.fullmatch(r"(\d+(?:\.\d+)?)", str(v or ""))
        if m:
            return float(m.group(1).replace(",", "."))
    return None


def factor(a, b):
    a, b = per(a), per(b)
    r = sorted(b[k] / a[k] for k in set(a) & set(b) if a[k] > (20 if k in ("energy_kcal", "sodium_mg") else 1.5) and b[k] > 0)
    return r[len(r) // 2] if len(r) >= 4 and "energy_kcal" in a and r[-1] / r[0] <= 1.12 and r[len(r) // 2] < 0.8 else None


def mixed(con):
    out = []
    rows = con.execute("""select ean, name, ingredients, nutrition from cpdb.products where (ingredients is not null or nutrition is not null)
        and ((length(ean)=13 and left(ean,1)='2') or (length(ean)=8 and left(ean,1) in ('0','2')))""").fetchall()
    for ean, name, ing, nut in rows:
        L = con.execute("select source, name, coalesce(specs->>'ingredients_text','') || ' ' || coalesce(description,''), specs ? 'nutriments' from cpdb.listings where ean=%s", (ean,)).fetchall()
        me = words(name)
        if not me or not any(words(x[1]) and not (me & words(x[1])) for x in L):
            continue                                     # every listing under this code is the same product
        if ing:
            probe = squash(ing)[:40]
            sup = [x for x in L if probe and probe in squash(x[2])]
            if not any(me & words(x[1]) for x in sup):
                out.append((ean, "ingredients", name, (sup[0][1] if sup else "supplier unknown"), ing[:60]))
        if nut:
            src = nut.get("source")
            sup = [x for x in L if (x[0] == src or (src == "openfoodfacts" and x[0] == "off")) and x[3]]
            if sup and not any(me & words(x[1]) for x in sup):
                out.append((ean, "nutrition", name, sup[0][1], json.dumps(nut)[:60]))
    return len(rows), out


def portions(con):
    P, groups = {}, collections.defaultdict(set)
    for ean, name, nut in con.execute("""select p.ean, p.name, p.nutrition from cpdb.products p join cpdb.product_flags f using (ean)
            where f.domain in ('food','supplement') and p.nutrition is not null and length(p.ean)=13 and left(p.ean,1) <> '2'"""):
        if not nut_missing(nut):
            P[ean] = (name, nut)
    with psycopg.connect(os.environ["DATABASE_URL"]) as c2, c2.cursor(name="l") as cur:
        cur.itersize = 20000
        cur.execute("select ean, name from cpdb.listings where ean is not null and name is not null")
        for ean, name in cur:
            k = key(name) if ean in P else None
            if k:
                groups[(ean[:7], k)].add(ean)
    bad = {}
    for es in groups.values():
        if 2 <= len(es) <= 12:
            for x in es:
                for y in es:
                    r = factor(P[x][1], P[y][1]) if x != y else None
                    if not r:
                        continue
                    for g in {grams(P[x][1]), grams(P[y][1])} - {None, 100.0}:
                        if g < 100 and abs(r - g / 100) <= 0.04 * r + 0.005:
                            bad[y] = (P[y][0], f"= {x} x {r:.3f}, portion {g:g} g")       # lower table is per portion
                        elif g > 100 and abs(r - 100 / g) <= 0.04 * r:
                            bad[x] = (P[x][0], f"= {y} / {r:.3f}, portion {g:g} g")       # higher table is per portion
    return bad


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    con.execute(SETUP)
    n, mix = mixed(con)
    bad = portions(con)
    print("GUARD", "APPLY" if APPLY else "DRY", json.dumps({"internal_codes_with_data": n, "fields_hidden": len(mix), "products": len({m[0] for m in mix}), "per_portion_tables": len(bad)}), flush=True)
    for m in mix[:60]:
        print("  HIDE", m, flush=True)
    for e, v in bad.items():
        print("  SUSPECT", e, v, flush=True)
    if not APPLY:
        return
    for ean, field, name, sup, _ in mix:
        with con.transaction():
            con.execute("insert into cpdb.identity_bak (ean, ingredients, nutrition, why) select ean, ingredients, nutrition, %s from cpdb.products where ean=%s", (f"{field}: supplied by '{sup}'"[:300], ean))
            con.execute("insert into cpdb.data_block (ean, field, why) values (%s,%s,%s) on conflict do nothing", (ean, field, f"supplied by '{sup}'"[:300]))
            con.execute(f"update cpdb.products set {field} = null, updated_at = now() where ean = %s", (ean,))
    for ean, (_, why) in bad.items():
        with con.transaction():
            con.execute("insert into cpdb.identity_bak (ean, nutrition, why) select ean, nutrition, %s from cpdb.products where ean=%s", (why, ean))
            con.execute("update cpdb.products set nutrition = nutrition || jsonb_build_object('quality','suspect','suspect_why',%s::text), updated_at = now() where ean=%s", ("per portion " + why, ean))
    print("APPLIED", flush=True)


if __name__ == "__main__":
    main()
