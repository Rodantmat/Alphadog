import csv, io, re, requests, zipfile
from urllib.robotparser import RobotFileParser
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
S = requests.Session(); S.headers["User-Agent"] = UA
r = S.get("https://fdc.nal.usda.gov/robots.txt", timeout=60); print("ROB", r.status_code, r.text[:200].replace("\n", " | "))
rp = RobotFileParser(); rp.parse(r.text.splitlines() if r.status_code == 200 and "<html" not in r.text.lower() else [])
u = "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip"
print("ALLOWED", rp.can_fetch(UA, u)); assert rp.can_fetch(UA, u)
r = S.get(u, timeout=240); print("GET", r.status_code, len(r.content)); r.raise_for_status()
z = zipfile.ZipFile(io.BytesIO(r.content))
f = lambda n: csv.DictReader(io.TextIOWrapper(z.open(next(x for x in z.namelist() if x.endswith("/" + n) or x == n)), "utf-8"))
WANT = {"1008": "kcal", "1003": "prot", "1004": "fat", "1258": "sat", "1257": "trans", "1005": "carb", "1079": "fib", "2000": "sug", "1093": "na"}
foods = {x["fdc_id"]: x["description"] for x in f("food.csv")}
rx = re.compile(r"^(eggs?, (whole|quail)|apples, raw|pears, |mangos, raw|strawberries|blackberries|pineapple, raw|papayas, raw|soursop|groundcherries|blueberries|raspberries|mangosteen|avocados, raw|spinach, raw|celery, raw|lettuce, |peppers, sweet|cucumber|kale, raw|tomatoes, |dates, |plums, |grapes, |spearmint|peppermint|cassava|coriander|tangerines|mushrooms, |carrots, |onions, |broccoli, raw|bananas, raw|plantains|kiwi|peaches, |cherries|lemons|limes|oranges|beans, snap|cabbage|parsley|melons|watermelon|figs|passion|garlic|beets|squash|asparagus|arugula|basil|naranjilla|pitaya|potatoes, )", re.I)
keep = {k: d for k, d in foods.items() if rx.search(d) and re.search(r"raw|fresh|whole|frozen, un|dates|plums|raisins", d, re.I) and not re.search(r"cooked|canned|juice", d, re.I)}
v = {k: {} for k in keep}
for x in f("food_nutrient.csv"):
    if x["fdc_id"] in v and x["nutrient_id"] in WANT: v[x["fdc_id"]][WANT[x["nutrient_id"]]] = float(x["amount"])
for k, d in sorted(keep.items(), key=lambda t: t[1]): print("F", k, d[:80], v[k])
