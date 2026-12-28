"""Daily leak audit: data we already hold that is NOT reaching the app, and work the collectors skip.
Every class is counted, stored in cpdb.leak_audit (at, key, n) and printed next to the previous run, so a new leak or a
growing one shows the same day. A class should trend to zero or have a written reason in docs/LEAKS.md.
Also fails loudly when a script decides "needs nutrition" with its own rule instead of cpdb.nut_missing().
Usage: python leak_audit.py     Env: DATABASE_URL"""
import glob, json, os, re, sys
import psycopg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nut_rules  # noqa: E402

FOOD = "f.domain in ('food','supplement','pet')"
SHARED = "r.image_url not in (select image_url from cpdb.label_reads group by image_url having count(distinct ean) > 6)"
CHECKS = {
    "L25_barcodes_loaded_but_not_in_catalog": """select count(distinct l.ean) from cpdb.listings l where cpdb.gtin_ok(l.ean) and l.crawled_at < now() - interval '2 hours'
        and not exists (select 1 from cpdb.products p where p.ean = l.ean)""",
    # what the app can show
    "food_products": f"select count(*) from cpdb.products p join cpdb.product_flags f using (ean) where f.domain = 'food'",
    "food_scoreable_table": f"select count(*) from cpdb.products p join cpdb.product_flags f using (ean) where f.domain = 'food' and not cpdb.nut_missing(p.nutrition)",
    "products_with_ingredients": "select count(*) from cpdb.products where ingredients is not null",
    # leaks: held but not shown
    "L1_table_held_but_unusable": f"select count(*) from cpdb.products p join cpdb.product_flags f using (ean) where {FOOD} and p.nutrition is not null and cpdb.nut_missing(p.nutrition)",
    "L1a_of_which_suspect_hidden": f"select count(*) from cpdb.products p join cpdb.product_flags f using (ean) where {FOOD} and p.nutrition->>'quality' = 'suspect'",
    "L2_read_has_table_product_has_none": f"""select count(distinct p.ean) from cpdb.products p join cpdb.product_flags f using (ean) join cpdb.label_reads r using (ean)
        where {FOOD} and cpdb.nut_missing(p.nutrition) and (r.result ? 'nutrition_per_100' or r.result->'v6' ? 'nutrition')
          and (r.result->>'barcode_mismatch') is distinct from 'true'""",
    "L3_label_table_seen_nothing_stored": f"""select count(distinct p.ean) from cpdb.products p join cpdb.product_flags f using (ean) join cpdb.label_reads r using (ean)
        where {FOOD} and cpdb.nut_missing(p.nutrition) and r.result->>'gate' is null
          and r.result->>'ocr_text' ~* 'informaci.n nutricional|nutrition facts|tabla nutricional'""",
    "L4_read_has_ingredients_product_has_none": """select count(distinct p.ean) from cpdb.products p join cpdb.label_reads r using (ean)
        where p.ingredients is null and (coalesce(r.result->>'ingredients','') <> '' or r.result->'v6' ? 'ingredients')
          and (r.result->>'barcode_mismatch') is distinct from 'true'""",
    "L5_store_text_has_ingredients_product_has_none": """select count(distinct p.ean) from cpdb.products p join cpdb.listings l using (ean)
        where p.ingredients is null and (coalesce(l.specs->>'ingredients_text','') <> '' or l.description ~* 'ingredientes\\s*:')""",
    # leaks: work skipped
    "L6_reads_failed_waiting_retry": "select count(*) from cpdb.label_reads where result ? 'error' and coalesce((result->>'tries')::int, 1) < 3",
    "L7_food_no_table_never_read": f"""select count(*) from cpdb.products p join cpdb.product_flags f using (ean)
        where {FOOD} and cpdb.nut_missing(p.nutrition) and not exists (select 1 from cpdb.label_reads r where r.ean = p.ean)""",
    "L8_food_no_table_only_front_pictures": f"""select count(*) from cpdb.products p join cpdb.product_flags f using (ean)
        where {FOOD} and cpdb.nut_missing(p.nutrition) and not exists (select 1 from cpdb.listings l where l.ean = p.ean and array_length(l.images, 1) >= 2)""",
    "L9_second_reader_queue": """select count(distinct r.ean) from cpdb.label_reads r join cpdb.products p using (ean) left join cpdb.product_flags f using (ean)
        where r.model = 'ocr-v1' and r.result->>'gate' is null and not (r.result ? 'error') and not (r.result ? 'v6')
          and ((p.ingredients is null and (r.result->>'ingredients_low_quality' = 'true' or r.result->>'ocr_text' ~* 'ngredi|composici'))
            or (cpdb.nut_missing(p.nutrition) and (f.domain in ('food','pet','supplement') or r.result->>'nutrition_rejected' = 'true')))""",
    "L10_scans_by_users_still_without_data": """select count(*) from cpdb.scan_misses m left join cpdb.products p using (ean)
        left join cpdb.product_flags f using (ean) where p.ean is null or p.ingredients is null or (f.domain = 'food' and cpdb.nut_missing(p.nutrition))""",
    "Y1_food_ingredient_reads": """select count(*) from cpdb.label_reads r join cpdb.product_flags f using (ean)
        where f.domain = 'food' and r.result->'v6' ? 'rv' and r.result->'v6'->'tried' ? 'ing'""",
    "Y2_of_which_kept": """select count(*) from cpdb.label_reads r join cpdb.product_flags f using (ean)
        where f.domain = 'food' and r.result->'v6' ? 'rv' and r.result->'v6' ? 'ingredients'""",
    "L11_pictures_not_in_our_storage": "select count(*) from cpdb.photo_copy where why not in ('stored','saved')",
}
# scripts allowed to look at the raw column (they implement or audit the rule, or only report)
OWN_RULE_OK = {"nut_rules.py", "leak_audit.py", "ocr_rescore.py", "ocr_bench.py", "off_ean_probe.py", "off_colombia_sync.py"}


def code_leaks():
    bad = []
    here = os.path.dirname(os.path.abspath(__file__))
    for path in sorted(glob.glob(os.path.join(here, "*.py"))):
        name = os.path.basename(path)
        if name in OWN_RULE_OK:
            continue
        for i, line in enumerate(open(path, encoding="utf-8"), 1):
            if re.search(r"nutrition\s+is\s+null|nutrition\s*=\s*'\{\}'", line, re.I) and "nut_missing" not in line and not line.lstrip().startswith("#"):
                bad.append(f"{name}:{i}")
    return bad


def NUT_FN(con):
    """2026-12-28: a run started from an older copy of the code put the faulty nut_missing() back; counts fell from 10,226 to 630."""
    return con.execute("select cpdb.nut_missing('{\"per_100\":{\"energy_kcal\":1,\"sugars_g\":1,\"saturated_fat_g\":1,\"sodium_mg\":1,\"protein_g\":1}}'::jsonb)").fetchone()[0]


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    fn = NUT_FN(con)
    con.execute(nut_rules.NUT_MISSING_SQL)
    con.execute("create table if not exists cpdb.leak_audit (at timestamptz not null default now(), key text not null, n bigint)")
    prev = dict(con.execute("select distinct on (key) key, n from cpdb.leak_audit order by key, at desc").fetchall())
    out = {"C2_shared_function_was_wrong": 0 if fn is False else 1}
    for key, sql in CHECKS.items():
        try:
            out[key] = con.execute(sql).fetchone()[0]
        except Exception as e:            # one broken check must not hide the others
            out[key] = None
            print("CHECK FAILED", key, str(e)[:160], flush=True)
    bad = code_leaks()
    out["C1_scripts_with_their_own_missing_rule"] = len(bad)
    for key, n in out.items():
        con.execute("insert into cpdb.leak_audit (key, n) values (%s, %s)", (key, n))
        was = prev.get(key)
        print(f"LEAK {key:48s} {'' if n is None else format(n, ','):>10s}   was {'-' if was is None else format(was, ',')}", flush=True)
    if bad:
        print("OWN RULE:", ", ".join(bad), flush=True)
    print("LEAK_JSON", json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
