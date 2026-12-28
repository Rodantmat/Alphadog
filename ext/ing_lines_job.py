"""Ingredient lists from the printed rows we already hold (label_reads.v6.lines, then the first reader's flat text).
2026-12-28: of 1,700 photos searched for ingredients by the block finder only 3 lists were kept; clean lists such as
'INGREDIENTES: Leche entera, cloruro de sodio, acidulante (ácido acético), cuajo.' sat unread in the stored rows.
A list is taken from its heading to its natural end; every gate below only rejects. One wrong letter in a long word is repaired when exactly
one known ingredient word fits. Usage: python ing_lines_job.py validate|dry|apply    Env: DATABASE_URL"""
import collections, json, os, re, sys, unicodedata
import psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from single_ingredient import single, named, plain  # noqa: E402
from match_guards import barcode_mismatch  # noqa: E402

HEAD = re.compile(r"\b[il1]?n?[gq]r[ei]d[il1]?[eao]n?t[eao]?s?\b\s*[:;.\-]?|\bcomposici[o0]n\s*:", re.I)
STOP = re.compile(r"informaci[o0]n\s*(?:nutri|alerg|de al)|tabla nutri|datos de nutri|al[eé]rgen|\bcontiene\b(?! menos)|puede\s*con?ten|trazas|producto listo|listo para|cons[eé]rv[eae]|consum[aei]|mant[eé]n|almacen|"
                  r"registro|reg\.?\s*san|\brsa\b|\bnsa\b|invima|fabricad|elaborad[oa] (?:por|en)|importad|distribuid|empacad|envasad|industria|hecho en|peso neto|cont(?:enido)?\.? neto|lote|vence|fecha de|"
                  r"modo de|preparaci[oó]n:|instruccion|tama[nñ]o de|porciones|calor[ií]as|una vez abierto|despu[eé]s de abiert|ingredients?\s*:|www\.|servicio al|l[ií]nea|tel[eé]f|\bnit\b|para:\s|"
                  r"refriger|agítese|agitese|no contiene|sin gluten|libre de|100% colomb|s[ií]guenos|exceso en|min\s?salud", re.I)
JUNK = re.compile(r"tazas?\b|cucharad|hornear|receta|consulte|disfruta|nuestr|kcal|valor diario|%\s?vd|grasa total|carbohidrat|temperatura|dosis|posolog", re.I)


def fold(t):
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()


def raw_list(txt):
    """Text from the heading to the stop phrase, following whole rows. Rows with a second column are only used when the heading's own
    part is the last one, or the row before was full width."""
    best = None
    for m in HEAD.finditer(txt):
        if fold(m.group()).startswith("ingredients") and "ngredientes" in txt.lower():
            continue
        rows = txt[m.end():].split("\n")
        first = rows[0].split(" | ")
        parts, ok = [first[0]], True
        if len(first) > 1 and len(first[0].strip()) > 3:      # text of another column follows on the same row: the list must end here
            ok = bool(re.search(r"[.)]\s*$", first[0]))
            rows = rows[:1]
        end = False
        s = STOP.search(parts[0])
        if s:
            parts[0] = parts[0][:s.start()]; end = True
        for r in rows[1:14]:
            if end:
                break
            if " | " in r:
                ok = ok and bool(re.search(r"[.]\s*$", parts[-1])); break
            s = STOP.search(r)
            if s:
                parts.append(r[:s.start()]); end = True; break
            if re.search(r"\.\s*$", parts[-1]) and not re.match(r"\s*[a-zñáéíóú(]", r):
                end = True; break
            parts.append(r)
        t = ""
        for p in parts:
            p = p.strip()
            t = t[:-1] + p if t.endswith("-") else (t + " " + p).strip()
        t = re.sub(r"\s+", " ", t).strip(" :;,-|")
        end = end or t.endswith(".")
        if ok and end and (best is None or t.count(",") > best.count(",")):
            best = t
    return best.strip(" .;:,") if best else None


def fix_words(t, vocab, by_len):
    out, bad, n = [], 0, 0
    for w in re.split(r"([^\W\d_]+)", t):
        f = fold(w)
        if len(f) < 4 or not f.isalpha():
            out.append(w); continue
        n += 1
        if f in vocab:
            out.append(w); continue
        hit = []
        if len(f) >= 7:
            for L in (len(f) - 1, len(f), len(f) + 1):
                for v in by_len.get((L, f[0]), ()):
                    if near(f, v):
                        hit.append(v)
                        if len(hit) > 1:
                            break
        if len(hit) == 1:
            out.append(hit[0].upper() if w.isupper() else hit[0].capitalize() if w[0].isupper() else hit[0])
        else:
            bad += 1; out.append(w)
    return "".join(out), bad, n


def near(a, b):
    """Edit distance exactly 1."""
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i:]


def judge(t, name, dom, vocab, by_len):
    if not t:
        return None, "no_list"
    one = single(t, name) or (named(t, name) if dom == "food" else None)
    if one:
        return one, "single"
    if JUNK.search(t) or len(t) > 1800:
        return None, "junk"
    if abs(t.count("(") + t.count("[") - t.count(")") - t.count("]")) > 1:
        return None, "brackets"
    t2, bad, n = fix_words(t, vocab, by_len)
    if n < 3 or t.count(",") + t.count(";") < 2:
        return None, "short"
    if bad / n > (0.10 if n >= 8 else 0.0):
        return None, "unknown_words"
    if re.search(r"[^\W\d_]{24,}", t2):
        return None, "glued"
    if re.search(r"(?:\b(?:de|y|con|la|el|en)|[(,])\s*$", t2):
        return None, "cut"
    if re.match(r"\s*[,.)]|\s*[a-z]?\s*(?:y|o|de)\b", t2):
        return None, "starts_inside"
    return t2, "ok"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "dry"
    con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    con.execute("""CREATE OR REPLACE FUNCTION cpdb.unaccent_safe(t text) RETURNS text LANGUAGE sql IMMUTABLE AS
        $$ SELECT translate(t, 'áéíóúüñÁÉÍÓÚÜÑàèìòùâêîôûç', 'aeiouunAEIOUUNaeiouaeiouc') $$""")
    vocab = {r[0] for r in con.execute(r"""select w from (select distinct p.ean, w from cpdb.products p, regexp_split_to_table(lower(cpdb.unaccent_safe(p.ingredients)), '[^a-z]+') w
        where p.ingredients is not null and length(w) >= 4 and not exists (select 1 from cpdb.label_reads r where r.ean = p.ean and r.model = 'ocr-v1')) x group by w having count(*) >= 5""").fetchall()}
    by_len = collections.defaultdict(list)
    for v in vocab:
        by_len[(len(v), v[0])].append(v)
    print("vocabulary", len(vocab), flush=True)
    con.execute("create temp table shared_img as select image_url from cpdb.label_reads group by image_url having count(distinct ean) > 6")
    cond = "p.ingredients is null" if mode != "validate" else "p.ingredients is not null and (r.result->>'ingredients') is distinct from p.ingredients and (r.result->'v6'->>'ingredients') is distinct from p.ingredients"
    rows = con.execute(rf"""select p.ean, p.name, f.domain, p.ingredients, r.image_url, r.result->'v6'->>'lines', r.result->>'ocr_text'
        from cpdb.label_reads r join cpdb.products p using (ean) join cpdb.product_flags f using (ean)
        where {cond} and f.domain in ('food','pet','supplement','personal_care','cleaning') and r.result->>'gate' is null and (r.result->>'barcode_mismatch') is distinct from 'true'
          and (r.result->'v6'->>'lines' ~* 'ngredi|composici' or r.result->>'ocr_text' ~* 'ngredi|composici') and r.image_url not in (select image_url from shared_img)""").fetchall()
    why, got = collections.Counter(), collections.defaultdict(list)
    seen = {}
    for ean, name, dom, cur, url, lines, flat in rows:
        seen[ean] = (name, dom, cur)
        for kind, tx in (("rows", lines), ("flat", flat)):
            if not tx or barcode_mismatch(ean, tx):
                continue
            t, w = judge(raw_list(tx), name, dom, vocab, by_len)
            why[kind + ":" + w] += 1
            if t:
                got[ean].append((kind, t)); break
    res, disagree = {}, 0
    for ean, ts in got.items():
        words = lambda t: set(re.findall(r"[a-z]{4,}", fold(t)))
        best = max(ts, key=lambda x: (x[0] == "rows", sum(len(words(x[1]) & words(y[1])) / max(1, len(words(x[1]) | words(y[1]))) for y in ts), len(x[1])))
        if any(len(words(best[1]) & words(y[1])) < 0.4 * min(len(words(best[1])), len(words(y[1]))) for y in ts):
            disagree += 1; continue                      # two photos, two different lists: another product's label is among them
        res[ean] = best
    print("INGLINES", mode, json.dumps({"photos": len(rows), "products": len(seen), "lists": len(res), "photos_disagree": disagree}), json.dumps(why.most_common(20)), flush=True)
    if mode == "validate":
        js, low = [], []
        for ean, (k, t) in res.items():
            a, b = (set(re.findall(r"[a-z]{4,}", fold(x))) for x in (t, seen[ean][2]))
            if a and b:
                c = len(a & b) / len(a)               # how much of what we would write is in the known list
                js.append(c)
                if c < 0.6 and len(low) < 25:
                    low.append((ean, seen[ean][0][:40], round(c, 2), t[:170], "KNOWN", seen[ean][2][:170]))
        print("VALID n", len(js), "median", sorted(js)[len(js) // 2] if js else None, "share>=0.8", round(sum(x >= .8 for x in js) / max(1, len(js)), 3), "share<0.5", round(sum(x < .5 for x in js) / max(1, len(js)), 3), flush=True)
        for x in low:
            print("  LOW", x, flush=True)
        return
    dm = collections.Counter(seen[e][1] for e in res); print("BY DOMAIN", dict(dm), flush=True)
    for e, (k, t) in list(res.items())[:: max(1, len(res) // 45)]:
        print("  LIST", e, seen[e][1], seen[e][0][:38], "|", k, "|", t[:260], flush=True)
    if mode != "apply":
        return
    con.execute("create table if not exists cpdb.ingredients_fill_log (ean text, old_ingredients text, new_ingredients text, source text, source_key text, applied_at timestamptz default now())")
    n = 0
    for e, (k, t) in res.items():
        with con.transaction():
            if con.execute("update cpdb.products set ingredients = %s, updated_at = now() where ean = %s and ingredients is null", (t, e)).rowcount:
                con.execute("insert into cpdb.ingredients_fill_log (ean, old_ingredients, new_ingredients, source, source_key, applied_at) values (%s, null, %s, 'label_rows', %s, now())", (e, t, k)); n += 1
    print("APPLIED", n, flush=True)


if __name__ == "__main__":
    main()
