"""Stored ingredient lists that run into other label text ('... sal. INSTRUCCIONES DE') or stop mid-phrase ('camarón y').
1) cut at the first heading that never belongs to a list; keep the result only when it passes listing_ingredients_job.check_field.
2) a list that still stops on a joining word is incomplete (it can miss an allergen): hidden and logged, so the readers look again.
Everything is logged in cpdb.ingredients_fill_log with the old text. Usage: python ing_clean_stored.py [--apply]   Env: DATABASE_URL"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import listing_ingredients_job as j  # noqa: E402

STOP = re.compile(r"""[\s.;,|*\[(]*(?:\binstrucciones\s+de\b|\btama[nñ]o\s+(?:de|por)\s+(?:la\s+)?porci|\bserving\s+size|\bservings?\s+per|\bcaracter[ií]sticas\s*:|\bbeneficios\b|\bfechas?\s+de\s+venc|\bver\s+(?:el\s+)?(?:envase|fecha|venc|en\s+mitades)|\b(?:producto\s+)?listo\s+(?:para|su)\b
  |\bcons[eé]rvese\b|\bconservar\s+en\b|\bmantener\s+(?:en|refrig)|\balmacenar\b|\bdespu[eé]s\s+de\s+abi?erto|\buna\s+vez\s+abierto|\bempacado\s+(?:por|y\b)|\bn[uú]mero\s+de\b|\bhecho\s+en\b|\bmade\s+in\b|\bmodo\s+de\s+(?:uso|empleo|prep)|\bpreparaci[oó]n\s*:|\binformaci[oó]n\s+nutricional
  |\blas\s+grasas\s+reportadas|\bcontraindicaciones\b|\badvertencias?\b|\bpreguntas\s+frecuentes|\btabla\s+nutricional|\benvasado\s+en\b|\bl[ií]nea\s+de\s+(?:servicio|atenci)|\bregistro\s+sanitario|\bagite?se\s+antes|&lt;|</|\bRSAD?[-\s]|\bNSAD?[-\s]|\brefrigerar\b|\bsugerencias?\s+de\b|\bdescripci[oó]n\b|\bdirections\b|\bint?rucciones\b|\best[aá]\s+formulad|\bproceso\s+de\s+elaboraci|\bpa[ií]s\s+de\s+(?:fabric|orig)|\bcertificado\s+kosher|\bcontenido\s+neto)""", re.I | re.X)
TABLE = re.compile(r"grasa total|grasa saturada|grasa trans|carbohidratos|fibra dietar|az[uú]cares totales|calor[ií]as|colesterol|vitamina a\b|prote[ií]na|porci[oó]n", re.I)
HANG = re.compile(r"[ ,(](?:de|del|y|o|con|sin|la|el|los|las|en|para|por)[ .,;:\-]*$", re.I)
HEAD = re.compile(r"^\W*(?:(?:informaci\S{1,2}n )?nutricional\b|tama[nñ]o de (?:la )?porci|por porci|porciones por|calor[ií]as\b|valor energ)", re.I)   # starts as the table, 2026-12-29
WHERE_SQL = r"p.ingredients ~* '^\W*((informaci.{1,2}n )?nutricional|tama.o de (la )?porci|por porci|porciones por|calor.as|valor energ)' OR p.ingredients ~* '[ ,(](de|del|y|o|con|sin|la|el|los|las|en|para|por)[ .,;:-]*$' OR p.ingredients ~* '(instrucciones de|tama[nñ]o (de|por) (la )?porci|serving size|caracter[ií]sticas *:|fechas? de venc|listo para|cons[eé]rvese|conservar en|una vez abierto|n[uú]mero de porciones|informaci[oó]n nutricional|preguntas frecuentes|tabla nutricional|l[ií]nea de (servicio|atenci)|registro sanitario|contraindicaciones|modo de (uso|empleo|prep))'"


def cut(t):
    t = re.sub(r"^\W*(?:s:|/?\s*ingredients?\s*:)\s*", "", t, flags=re.I)
    m = STOP.search(t, 3)
    return (t[:m.start()] if m else t).strip(" .,;:-|*¢©@[(")


def verdict(t, name, dom):
    """-> ('ok'|'trim'|'hide'|'leave', new text)"""
    if dom in ("food", "pet", "other") and HEAD.search(t):
        return "hide", None
    new = cut(t)
    hang = bool(HANG.search(new)) or new.count("(") > new.count(")") + 1
    if new != t.strip(" .,;:-|*") and not hang and len(new) >= 3:
        got, why = j.check_field(new, name, dom)
        if got:
            return "trim", got
    if HANG.search(t):
        return "hide", None
    if dom in ("food", "pet") and len(set(x.lower() for x in TABLE.findall(t))) >= 4:
        return "hide", None                                # the nutrition table was stored as the ingredient list
    return "leave", None


def main():
    import psycopg
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    j.VOCAB.update(w for (w,) in con.execute(r"""SELECT w FROM (SELECT DISTINCT ean, w FROM cpdb.products, regexp_split_to_table(lower(cpdb.unaccent_safe(ingredients)), '[^a-z]+') w
        WHERE ingredients IS NOT NULL AND length(w) >= 3) x GROUP BY w HAVING count(*) >= 3""").fetchall())
    rows = con.execute(f"SELECT p.ean, p.name, p.ingredients, coalesce(f.domain,'other') FROM cpdb.products p LEFT JOIN cpdb.product_flags f USING (ean) WHERE p.ingredients IS NOT NULL AND ({WHERE_SQL})").fetchall()
    n = {}
    for ean, name, ing, dom in rows:
        v, new = verdict(ing, name or "", dom)
        n[v] = n.get(v, 0) + 1
        if v in ("trim", "hide", "leave") and n[v] <= 14:
            print("CLEAN", v, ean, (name or "")[:30], "||", (new or ing)[-150:].replace("\n", " "), flush=True)
        if "--apply" in sys.argv and v in ("trim", "hide"):
            with con.transaction():
                # the database refuses a text that was read and hidden before; then the broken original must not stay on screen either (2027-01-01)
                got = con.execute("UPDATE cpdb.products SET ingredients=%s, updated_at=now() WHERE ean=%s AND ingredients=%s RETURNING ingredients", (new, ean, ing)).fetchone()
                how = "trim" if v == "trim" else "hidden:cut_off"
                if got and new is not None and got[0] == ing and new != ing:
                    con.execute("UPDATE cpdb.products SET ingredients=NULL, updated_at=now() WHERE ean=%s AND ingredients=%s", (ean, ing))
                    new, how = None, "hidden:read:broken text, its clean part was refused"
                if got:
                    con.execute("INSERT INTO cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key, applied_at) VALUES (%s,%s,%s,'clean',%s,now())",
                                (ean, ing, new, how))
    print("CLEAN total", len(rows), n, "applied" if "--apply" in sys.argv else "dry", flush=True)


if __name__ == "__main__":
    main()
