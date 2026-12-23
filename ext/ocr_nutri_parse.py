"""Parse per-100 g/ml nutrition tables out of our own OCR text (cpdb.label_reads, model ocr-v1). No Gemini.
Usage: python ../ext/ocr_nutri_parse.py <max_eans> [agent]
Writes ONLY cpdb.agent_facts rows (status 'pending', agent OCRNUT) for review. Quality first:
- only the prose/table block that is explicitly headed "Informacion nutricional ... 100 g|ml" is read
- ALL of energy, total fat, saturated fat, carbohydrates, sugars, protein, sodium must be present
- units must read g / mg (common OCR g->9 or g->q is accepted, nothing else)
- energy must agree with the macros (+-25 %), sat<=fat, sugars<=carbs, plausible ranges
- if one EAN has several OCR texts that parse, they must agree (+-3 % or 0.3 abs)
A wrong value is worse than none: anything ambiguous is dropped."""
import os, re, sys, json, unicodedata
import psycopg

N = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
AGENT = sys.argv[2] if len(sys.argv) > 2 else "OCRNUT"
NUM = r"(\d{1,3}(?:\.\d{1,2})?)"
UNIT_G = r"\s*(?:g|9|q|gr)\b"


def norm(t):
    t = unicodedata.normalize("NFKD", t or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"(?<=\d),(?=\d)", ".", t)
    t = re.sub(r"\bo\b(?=\s*(?:g|9|mg|kcal)\b)", "0", t)
    return re.sub(r"\s+", " ", t)


HDR = re.compile(r"informacion nutri\w*\s*(?:\(\s*|por\s*)?(?:por\s*)?100\s*(g|ml)\b\s*\)?")
STOP = re.compile(r"informacion nutri\w*\s*\(?\s*(?:por\s*)?(?:porcion|racion)|tamano de (?:la )?porcion|no es fuente")


def grab(seg, label, unit):
    m = re.search(label + r"[\s:|*]*" + NUM + unit, seg)
    return float(m.group(1)) if m else None


def parse(text):
    t = norm(text)
    h = HDR.search(t)
    if not h:
        return None
    seg = t[h.end():h.end() + 650]
    s = STOP.search(seg)
    if s:
        seg = seg[:s.start()]
    kc = re.search(r"(?:calorias|energia)\s*(?:\(kcal\))?[\s:|*]*" + NUM + r"\s*(?:kcal)?\b", seg)
    fat = grab(seg, r"grasa total", UNIT_G)
    sat = grab(seg, r"grasa saturada", UNIT_G)
    carb = grab(seg, r"carbohidratos totales", UNIT_G)
    sug = grab(seg, r"azucares totales", UNIT_G)
    pro = grab(seg, r"proteina", UNIT_G)
    na = re.search(r"sodio[\s:|*]*" + NUM + r"\s*mg\b", seg)
    if not kc or None in (fat, sat, carb, sug, pro) or not na:
        return None
    kcal, na_mg = float(kc.group(1)), float(na.group(1))
    if kcal > 950 or fat > 100 or carb > 100 or pro > 100 or sat > fat + 0.05 or sug > carb + 0.05 or fat + carb + pro > 105:
        return None
    calc = 9 * fat + 4 * carb + 4 * pro
    if kcal >= 5 or calc >= 5:
        if abs(kcal - calc) / max(kcal, calc) > 0.25:
            return None
    na_g = na_mg / 1000.0
    return {"energy-kcal_100g": kcal, "fat_100g": fat, "saturated-fat_100g": sat, "carbohydrates_100g": carb,
            "sugars_100g": sug, "proteins_100g": pro, "sodium_100g": na_g, "salt_100g": round(na_g * 2.5, 3),
            "basis": h.group(1)}


def agree(a, b):
    for k in a:
        if k == "basis":
            if a[k] != b[k]:
                return False
            continue
        if abs(a[k] - b[k]) > max(0.3, 0.03 * max(a[k], b[k])):
            return False
    return True


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    cur = conn.cursor()
    cur.execute("set statement_timeout=0")
    cur.execute("""select l.ean, l.result->>'ocr_text'
        from cpdb.label_reads l join cpdb.products p on p.ean=l.ean
        where l.model='ocr-v1' and coalesce(p.nutrition->'per_100'->>'energy-kcal_100g', p.nutrition->'per_100'->>'energy_kcal','')=''
          and not exists (select 1 from cpdb.agent_facts a where a.ean=l.ean)
          and l.result->>'ocr_text' ilike '%%informaci%%nutri%%100%%'
        order by l.ean limit %s""", (N * 4,))
    by = {}
    for ean, text in cur.fetchall():
        by.setdefault(ean, []).append(text)
    print("eans with candidate text", len(by), flush=True)
    saved = rej = conflict = 0
    for ean, texts in list(by.items())[:N]:
        parsed = [p for p in (parse(t) for t in texts) if p]
        if not parsed:
            rej += 1
            continue
        if any(not agree(parsed[0], q) for q in parsed[1:]):
            conflict += 1
            continue
        cur.execute("insert into cpdb.agent_facts(ean, per_100, source_url, evidence, agent, status) values (%s,%s,%s,%s,%s,'pending') on conflict (ean) do nothing",
                    (ean, json.dumps(parsed[0]), None, f"own OCR (ocr-v1) per-{parsed[0]['basis']} block; {len(parsed)}/{len(texts)} reads parsed", AGENT))
        saved += 1
    print("DONE saved", saved, "no/failed parse", rej, "conflicting reads", conflict, flush=True)


if __name__ == "__main__":
    main()
