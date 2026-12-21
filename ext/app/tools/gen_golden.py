"""Regenerate test/golden_food.json: Python score_food_cal outputs for a seeded sample of work/calib_sample.jsonl."""
import sys, json, random, os
here = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(here, "..", "..", "scoring"))
import score_food_cal3 as m
rows = [json.loads(l) for l in open(os.path.join(here, "..", "..", "work", "calib_sample.jsonl"))]
random.seed(7)
sel = random.sample(rows, 600)
json.dump([{"p": r, "e": m.score_food(r)} for r in sel], open(os.path.join(here, "..", "test", "golden_food.json"), "w"), ensure_ascii=False)
