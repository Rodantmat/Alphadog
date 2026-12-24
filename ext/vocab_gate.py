"""Strict vocabulary gate for ingredient lists: every item of a list must be a KNOWN ingredient / INCI name.
Vocabulary = ext/vocab/ingredient_names.txt.gz (built by ext/build_ingredient_vocab.py). Nothing is corrected or repaired:
a list with one unknown item (typo, lost separator, marketing words, cut-off name) is rejected as a whole."""
import gzip, os, re, unicodedata

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vocab", "ingredient_names.txt.gz")


def key(s):
    s = unicodedata.normalize("NFD", s.replace("\\,", ",").lower())
    s = "".join(c for c in s if not unicodedata.combining(c)).replace("\u2019", "'").replace("\u2010", "-").replace("\u2013", "-")
    s = re.sub(r"[<>≤≥]?\s*\d+(?:[.,]\d+)?\s*%|[*†‡°®™]", " ", s)
    return re.sub(r"\s+", " ", s).strip(" .,;:-_'\"")


def compact(s):
    return re.sub(r"[^a-z0-9]", "", s)


_V = None


def vocab():
    global _V
    if _V is None:
        with gzip.open(PATH, "rt", encoding="utf-8") as f:
            names = {l.strip() for l in f if l.strip()}
        _V = (names, {compact(n) for n in names}, {w for n in names for w in re.findall(r"[a-z0-9]+", n)},
              {tuple(n.split()[:2]) for n in names if len(n.split()) > 1})
    return _V


FORMS = {"extract", "oil", "butter", "water", "powder", "juice", "wax"}
EXTRA = {"mel extract"}
DYE = re.compile(r"(?:fd ?& ?c|d ?& ?c|ext\.? d ?& ?c) (?:red|yellow|blue|green|orange|violet|brown)(?: no)?\.? ?\d{1,2}(?: (?:al|ca|ba|aluminum|aluminium|calcium) lake)?")
CODE = re.compile(r"(?:c\.?i\.? ?)?\d{5}(?::\d)?|(?:e|ins|sin) ?-?\d{3,4}[a-z]?(?:\(?[iv]+\)?)?")
QUALIFIER = re.compile(r"^(?:may contain|puede contener|pode conter|peut contenir|\+ ?/ ?-|\[?\+/-\]?)\s*:?\s*")
NUM = re.compile(r"[\d.,/ %+-]*(?:mg|g|mcg|ug|ui|iu|ml|ppm|kg)?(?:/kg|/g|/100 ?g|/l)?")


def _name(x):
    names, comp, words, starts = vocab()
    if x in names or x in EXTRA or CODE.fullmatch(x) or DYE.fullmatch(x):
        return True
    if x.endswith(" hcl") and x[:-3] + "hydrochloride" in names:
        return True
    # spacing / hyphen variants only when every written word is itself a known word ("gly cerin" stays unknown)
    w = re.findall(r"[a-z0-9]+", x)
    if not w or not all(t in words for t in w):
        return False
    # botanical INCI: known "genus species" + known plant parts / forms
    return compact(x) in comp or (len(w) > 2 and w[-1] in FORMS and (w[0], w[1]) in starts)


def known(item, depth=0, inner=False):
    x = key(QUALIFIER.sub("", item.strip().lower()))
    if not x:
        return True
    if _name(x):
        return True
    if inner and NUM.fullmatch(x):
        return True
    if depth > 3:
        return False
    parts = re.findall(r"[\(\[\{]([^()\[\]{}]*)[\)\]\}]", x)
    if parts:                                            # base name and every bracketed part must be known
        base = x
        while re.search(r"[\(\[\{][^()\[\]{}]*[\)\]\}]", base):
            base = re.sub(r"[\(\[\{]([^()\[\]{}]*)[\)\]\}]", " ", base)
        inners, y = [], x
        while re.search(r"[\(\[\{][^()\[\]{}]*[\)\]\}]", y):
            inners += re.findall(r"[\(\[\{]([^()\[\]{}]*)[\)\]\}]", y)
            y = re.sub(r"[\(\[\{][^()\[\]{}]*[\)\]\}]", " ", y)
        return (bool(key(base)) and known(base, depth + 1, inner) and
                all(known(q, depth + 1, True) for p in inners for q in re.split(r"[,;]", p)))
    if re.search(r"[\(\)\[\]\{\}]", x):
        return False
    for sep in (r" ?\(and\) ?", r",(?!\d)|;", r" ?: ?", r" ?/ ?", r"\. ", r" (?:and|y|e|&) "):
        p = [q for q in re.split(sep, x) if key(q)]
        if len(p) > 1 and all(known(q, depth + 1, inner) for q in p):
            return True
    return False


def split_list(s):
    """Top-level items (commas, semicolons, bullets; commas inside brackets or between digits do not count)."""
    out, cur, depth = [], "", 0
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"(?i)\s*\(\s*and\s*\)\s*", ", ", s)
    s = re.sub(r"[\[\(]\s*(?:\+\s*/\s*-|±)\s*[\]\)]", " ", s)
    s = re.sub(r"(?i)[.,;]?\s*\b(?:may contain|puede contener)\b\s*:?\s*", ", ", s)
    s = re.sub(r"\b1, ?2-(?=[A-Za-z])", "1,2-", s)
    seps = ",;•·●|"
    if len(re.findall(r"[,;•·●|]", s)) < 3 and len(re.findall(r" [-–] ", s)) >= 3:
        s = re.sub(r" [-–] ", " • ", s)
    for i, c in enumerate(s):
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth < 0:
                return [s]                                # unbalanced brackets: garbled, fails as one item
        if depth == 0 and c in seps and not (c == "," and i and s[i - 1].isdigit() and s[i + 1:i + 2].isdigit()):
            out.append(cur); cur = ""
        else:
            cur += c
    out.append(cur)
    return [s] if depth else [x.strip() for x in out if key(x)]


def unknown_items(ingredients):
    items = split_list(re.sub(r"(?i)^\s*(?:ingredientes|ingredients|inci|composici[oó]n)\s*:\s*", "", ingredients))
    return [i for i in items if not known(i)] if items else [ingredients]


def passes(ingredients):
    return not unknown_items(ingredients)


def unknown_words(ingredients):
    """Weaker gate (label / manufacturer text in Spanish pet & food lists): every WORD must be a known ingredient word."""
    words = vocab()[2]
    return [w for w in re.findall(r"[a-z]{3,}", key(ingredients)) if w not in words]
