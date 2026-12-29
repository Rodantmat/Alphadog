"""Complete stored nutrition tables from what the label itself says, without reading any picture again:
'No es fuente significativa de ...' (Res. 810/2021: such an amount is declared as zero) and parts of a whole that is 0.
Only values the table lacks are filled; a value that was read is never changed. Old value kept in cpdb.nut_bak_complete.
Usage: python nutrition_complete_job.py [--apply]     Env: DATABASE_URL"""
import json, os, sys
import psycopg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nut_rules as ob  # noqa: E402

APPLY = "--apply" in sys.argv


def main():
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    con.execute(ob.NUT_MISSING_SQL)
    con.execute("create table if not exists cpdb.nut_bak_complete (ean text, nutrition jsonb, at timestamptz default now())")
    rows = con.execute("""
        with shared as materialized (select image_url from cpdb.label_reads group by image_url having count(distinct ean) > 6)
        select p.ean, p.nutrition,
               (select string_agg(coalesce(r.result->>'ocr_text', '') || ' ' || coalesce(r.result->'v6'->>'label_text', ''), ' . ')
                from cpdb.label_reads r where r.ean = p.ean and r.result->>'gate' is null
                  and (r.result->>'barcode_mismatch') is distinct from 'true' and r.image_url not in (select image_url from shared))
        from cpdb.products p
        where p.nutrition ? 'per_100' and coalesce(p.nutrition->>'quality','') <> 'suspect' and cpdb.nut_missing(p.nutrition)
          and (p.nutrition->'per_100' ? 'fat_g' or p.nutrition->'per_100' ? 'carbohydrates_g'
               or p.nutrition->'per_100' ? 'fat_100g' or p.nutrition->'per_100' ? 'salt_100g')""").fetchall()
    stats = {"incomplete": len(rows), "touched": 0, "now_complete": 0}
    how = {}
    for ean, nut, text in rows:
        new = json.loads(json.dumps(nut))
        done = ob.complete_from_label(new["per_100"], text or "", new.get("per_serving")) + ob.complete_off(new["per_100"])
        if not done:
            continue
        stats["touched"] += 1
        for d in done:
            how[d.split(":")[0]] = how.get(d.split(":")[0], 0) + 1
        new["completed"] = sorted(set((new.get("completed") or []) + done))
        if not ob.nut_missing(new):
            stats["now_complete"] += 1
        if APPLY:
            con.execute("insert into cpdb.nut_bak_complete (ean, nutrition) values (%s, %s)", (ean, json.dumps(nut)))
            con.execute("update cpdb.products set nutrition = %s::jsonb, updated_at = now() where ean = %s and nutrition = %s::jsonb",
                        (json.dumps(new), ean, json.dumps(nut)))
    print("APPLIED" if APPLY else "DRY", json.dumps(stats), json.dumps(how), flush=True)


if __name__ == "__main__":
    main()
