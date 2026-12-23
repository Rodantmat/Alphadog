"""Bulk Open Food Facts lookup by EAN (official free API, polite rate) for products with no complete nutrition table.
Usage: python ../ext/off_bulk.py <max_eans> [agent_name]
Reads DATABASE_URL. Writes ONLY to cpdb.agent_facts (status 'pending', reviewed before applying).
Gates (quality first, a wrong value is worse than none): same EAN, per-100 g/ml basis, complete table,
no OFF modifiers (~, <, >), numbers physically plausible, energy consistent with macros.
Never works around blocks: any non-200 other than 404 stops politely after a few tries."""
import os, sys, time, json
import requests, psycopg

N = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
AGENT = sys.argv[2] if len(sys.argv) > 2 else "OFFBULK"
UA = "AlphaDogSalud/1.0 (Colombian product database; contact via github.com/Rodantmat/Alphadog)"
FIELDS = "code,product_name,brands,quantity,nutriments,ingredients_text,ingredients_text_es,nutrition_data_per"
REQ = ["energy-kcal_100g", "fat_100g", "saturated-fat_100g", "carbohydrates_100g", "sugars_100g", "proteins_100g"]
KEEP = ["energy-kcal_100g", "energy_100g", "fat_100g", "saturated-fat_100g", "carbohydrates_100g", "sugars_100g",
        "fiber_100g", "proteins_100g", "salt_100g", "sodium_100g"]


def num(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def check(ean, p):
    """returns (per_100 dict, reason). per_100 None when rejected."""
    code = (p.get("code") or "").lstrip("0")
    if code != ean.lstrip("0"):
        return None, "code mismatch"
    if p.get("nutrition_data_per") not in (None, "100g"):
        return None, "basis " + str(p.get("nutrition_data_per"))
    n = p.get("nutriments") or {}
    if any(k.endswith("_modifier") for k in n):
        return None, "modifier present"
    out = {}
    for k in KEEP:
        v = num(n.get(k))
        if v is not None:
            out[k] = v
    for k in REQ:
        if k not in out:
            return None, "missing " + k
    if "salt_100g" not in out and "sodium_100g" not in out:
        return None, "missing salt/sodium"
    kcal, fat, sat, carb, sug, pro = (out[k] for k in REQ)
    if min(out.values()) < 0 or kcal > 950 or fat > 100 or carb > 100 or pro > 100:
        return None, "implausible range"
    if fat + carb + pro > 105 or sat > fat + 0.05 or sug > carb + 0.05:
        return None, "inconsistent macros"
    calc = 4 * pro + 4 * carb + 9 * fat + 2 * out.get("fiber_100g", 0)
    if kcal > 5 and calc > 5 and abs(kcal - calc) / max(kcal, calc) > 0.35:
        return None, "energy vs macros"
    if kcal < 5 and (fat + carb + pro) >= 0.5:
        return None, "near-zero energy with macros (prepared basis?)"
    return out, "ok"


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    cur = conn.cursor()
    cur.execute(
        """select ean, (ingredients is null) from cpdb.products p
           where length(ean) in (8,12,13) and ean ~ '^[0-9]+$'
             and coalesce(nutrition->'per_100'->>'energy-kcal_100g', nutrition->'per_100'->>'energy_kcal','')=''
             and not exists (select 1 from cpdb.agent_facts a where a.ean=p.ean)
           order by (ingredients is not null) desc, random() limit %s""", (N,))
    rows = cur.fetchall()
    print("candidates", len(rows), flush=True)
    s = requests.Session()
    s.headers["User-Agent"] = UA
    stats = {"saved": 0, "rejected": 0, "notfound": 0, "error": 0}
    reasons = {}
    bad = 0
    for i, (ean, no_ing) in enumerate(rows):
        try:
            r = s.get(f"https://world.openfoodfacts.org/api/v2/product/{ean}.json", params={"fields": FIELDS}, timeout=25)
        except requests.RequestException:
            stats["error"] += 1
            bad += 1
            if bad > 8:
                print("too many network errors, stopping politely")
                break
            time.sleep(5)
            continue
        if r.status_code == 404:
            stats["notfound"] += 1
        elif r.status_code != 200:
            stats["error"] += 1
            bad += 1
            print("status", r.status_code, "backing off")
            if bad > 5:
                print("repeated non-200, stopping (not working around)")
                break
            time.sleep(30)
        else:
            bad = 0
            try:
                j = r.json()
            except ValueError:
                j = {}
            p = j.get("product") if j.get("status") == 1 else None
            if not p:
                stats["notfound"] += 1
            else:
                per, why = check(ean, p)
                if per is None:
                    stats["rejected"] += 1
                    reasons[why] = reasons.get(why, 0) + 1
                else:
                    ing = None
                    if no_ing:
                        t = (p.get("ingredients_text_es") or p.get("ingredients_text") or "").strip()
                        ing = t if len(t) > 8 else None
                    ev = f"OFF API same EAN; name={p.get('product_name')!r}; brands={p.get('brands')!r}; qty={p.get('quantity')!r}"
                    cur.execute(
                        "insert into cpdb.agent_facts(ean, per_100, ingredients, source_url, evidence, agent, status) "
                        "values (%s,%s,%s,%s,%s,%s,'pending') on conflict (ean) do nothing",
                        (ean, json.dumps(per), ing, f"https://world.openfoodfacts.org/product/{ean}", ev, AGENT))
                    stats["saved"] += 1
        if i % 200 == 0:
            print(i, stats, flush=True)
        time.sleep(0.7)
    print("DONE", stats, "reject reasons", reasons, flush=True)


main()
