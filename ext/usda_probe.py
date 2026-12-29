import csv, io, re, requests, zipfile
UA = "AlphaDogSaludBot/1.0 (+https://github.com/Rodantmat/colombia-product-db; product-data research)"
r = requests.get("https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip", headers={"User-Agent": UA}, timeout=240); r.raise_for_status()
z = zipfile.ZipFile(io.BytesIO(r.content))
f = lambda n: csv.DictReader(io.TextIOWrapper(z.open(next(x for x in z.namelist() if x.endswith("/" + n) or x == n)), "utf-8"))
W = {"1008": "kcal", "1003": "prot", "1004": "fat", "1258": "sat", "1257": "trans", "1005": "carb", "1079": "fib", "2000": "sug", "1093": "na"}
rx = re.compile(r"^(Coffee, (brewed|instant)|Tea, (black|green|herb|instant)|Beverages, (coffee|tea)|Oil, |Vegetable oil|Sugars?, |Honey|Salt, table|Rice, (white|brown)|Spices, |Vanilla|Nuts, |Peanuts, |Seeds, |Beans, (kidney|black|pinto|navy|white|cranberry|small|great|pink)|Lentils|Chickpeas|Peas, (split|green, split)|Broadbeans|Mung|Wheat flour, white|Corn flour|Cornmeal|Rice flour|Cornstarch|Tapioca|Quinoa|Amaranth|Barley|Oat bran|Cereals, oats|Oats|Chicken, broilers or fryers, (breast|thigh|drumstick|leg|wing)|Fish, (tilapia|salmon|trout|tuna|catfish|cod|sardine)|Pork, fresh, (loin|ground)|Beef, ground|Vinegar|Cocoa, dry|Raisins|Plums, dried|Dates|Butter, (salted|without)|Milk, dry|Leavening|Yeast|Lard|Ghee|Butter oil)", re.I)
foods = {x["fdc_id"]: x["description"] for x in f("food.csv") if rx.search(x["description"]) and not re.search(r"cooked(?!\))|canned|cannelloni|microwav|school|babyfood|roasted, with|industrial|honey roasted|braised|broiled|fried|KRAFT|GENERAL|QUAKER", x["description"].replace("uncooked", "raw").replace("oil roasted","oil-x"))}
v = {k: {} for k in foods}
for x in f("food_nutrient.csv"):
    if x["fdc_id"] in v and x["nutrient_id"] in W: v[x["fdc_id"]][W[x["nutrient_id"]]] = float(x["amount"])
for k, d in sorted(foods.items(), key=lambda t: t[1]): print("F", k, d[:95], "|", " ".join(f"{a}={v[k].get(a,'-')}" for a in W.values()))
