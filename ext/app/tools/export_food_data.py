"""Dump the constant tables of scoring/score_food_cal3.py to app/src/scoring/food_data.json (single source of truth stays the Python file)."""
import json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scoring"))
import score_food_cal3 as m
LISTS = ["GEN_ENERGY_KJ","GEN_SUGARS","GEN_SATFAT","GEN_SALT","GEN_PROTEIN","GEN_FIBRE","GEN_FVL","FAT_ENERGY_SAT_KJ","FAT_SAT_RATIO",
 "BEV_ENERGY_KJ","BEV_SUGARS","BEV_PROTEIN","BEV_FVL","DISCRETIONARY_TERMS","NO_SUGAR_PHRASES","ADDED_SUGAR","SUGAR_VARIETIES","SALT_ADDED",
 "FAT_ADDED","HYDROGENATED","INTERESTERIFIED","NNS_TERMS","POLYOLS","GENERIC_SWEETENER","FLAVOUR","COLOUR","ENHANCER","THICK_EMULS","MOD_STARCH",
 "PROTEIN_ISOLATE","ADDED_FIBRE","PROC_AID","PROCESSED_MEAT","RED_MEAT","POULTRY_FISH","CHEESE_CAT","NOT_CHEESE","FAT_CAT","NOT_FAT","BEVERAGE_CAT",
 "NOT_BEVERAGE","WATER_WORDS","WATER_NOT","JUICE","ALCOHOL","REFINED_GRAIN_CAT","WHOLE_GRAIN","FRUIT_VEG_LEG","FVL_EXCLUDE","ADD_NAMES"]
d = {k: getattr(m, k) for k in LISTS}
d["OUT_OF_SCOPE"] = list(m.OUT_OF_SCOPE.items())
d["ADD_DB"] = [[k, *v] for k, v in m.ADD_DB.items()]
d["PROC_WEIGHTS"] = m.PROC_WEIGHTS
d["CLASS_PENALTY"] = m.CLASS_PENALTY
d["REGULATOR_A3"]=sorted(m.REGULATOR_A3); d["NITRITES"]=sorted(m.NITRITES); d["OBSERVATIONAL"]=sorted(m.OBSERVATIONAL); d["REGULATORY_WARN"]=sorted(m.REGULATORY_WARN)
d["VERSION"] = m.VERSION; d["NS_VERSION"] = m.NS_VERSION; d["SEAL_VERSION"] = m.SEAL_VERSION
out = os.path.join(os.path.dirname(__file__), "..", "src", "scoring", "food_data.json")
json.dump(d, open(out, "w"), ensure_ascii=False)
print("wrote", out, len(json.dumps(d)))
