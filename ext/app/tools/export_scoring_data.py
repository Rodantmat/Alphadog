"""Dump the constant tables / compiled regexes of scoring/score_care.py and score_supp.py (and copy the KBs) into src/scoring/*.json.
Single source of truth stays the Python files.  Regexes are exported as {"$re": pattern, "i": bool} or {"$terms": [...]} (for _rx term lists)."""
import json, os, re, sys, types, shutil
here = os.path.dirname(os.path.abspath(__file__)); sc = os.path.join(here, "..", "..", "scoring"); out = os.path.join(here, "..", "src", "scoring")
sys.path.insert(0, sc)
RXLOG = []

def load(name, patch_rx=False):
    src = open(os.path.join(sc, name + ".py"), encoding="utf-8").read()
    if patch_rx:
        src = src.replace("def _band(score):", "_RX_ORIG = _rx\ndef _rx(terms):\n    r = _RX_ORIG(terms); _RXLOG.append((list(terms), r)); return r\n\n\ndef _band(score):", 1)
    m = types.ModuleType(name); m.__dict__["__file__"] = os.path.join(sc, name + ".py"); m.__dict__["_RXLOG"] = RXLOG
    exec(compile(src, name + ".py", "exec"), m.__dict__)
    return m

def conv(v):
    if isinstance(v, re.Pattern):
        for terms, r in RXLOG:
            if r is v: return {"$terms": terms}
        return {"$re": v.pattern, "i": bool(v.flags & re.I)}
    if isinstance(v, dict): return {str(k): conv(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)): return [conv(x) for x in v]
    if isinstance(v, (set, frozenset)): return sorted(conv(x) for x in v)
    return v

def dump(m, names, fn):
    d = {n: conv(getattr(m, n)) for n in names}
    json.dump(d, open(os.path.join(out, fn), "w"), ensure_ascii=False, separators=(",", ":"))
    print("wrote", fn, os.path.getsize(os.path.join(out, fn)))

care = load("score_care")
dump(care, ["VERSION", "BANDS", "K_SCALE", "DIMINISH", "ALLERGEN_CAP", "FRAG_FLOOR", "WRONG_USE_BASE", "WRONG_USE_SOFT", "R_PET", "R_SUPP", "R_CLEAN", "R_TOOTH", "R_MOUTH", "R_NAIL", "R_DYE", "R_SUN", "R_DEO", "R_PERF", "R_SHAM", "R_COND",
    "R_STYLE", "R_INTIM", "R_MAKEUP", "R_SOAP", "R_CREAM", "R_BABY", "R_DEPIG", "R_SPRAY", "R_LIP", "R_POWDER", "R_NAPPY", "R_FACE", "R_BODY", "R_RINSE_CONDITION", "R_FACE_WASH", "CLEAN_FORMS",
    "MARKER", "TAIL", "BENIGN", "INCI_PAT", "LIMITS", "NSO_RX", "CLASS_PRIORITY"], "care_data.json")
supp = load("score_supp", patch_rx=True)
names = [n for n in vars(supp) if n.isupper() or n in ("_NUM", "_STOP")]
names = [n for n in names if not n.startswith("__") and not callable(getattr(supp, n)) and n not in ("_RXLOG", "_RX_ORIG", "_ALIAS_ITEMS", "_ALIAS_RX", "TOXIC_PLANTS")]
dump(supp, names, "supp_data.json")
shutil.copy(os.path.join(sc, "care_kb.json"), os.path.join(out, "care_kb.json"))
shutil.copy(os.path.join(sc, "clean_kb.json"), os.path.join(out, "clean_kb.json"))
print([n for n in names])
