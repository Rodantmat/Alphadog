"""Patch cpdb/crawler/off.py at run time (that repo takes no pushes): read the current Open Food Facts image layout.
Since product schema 1002 (June 2025) selected pictures live in images.selected.<kind>.<lang>; older records keep
images.<kind>_<lang>. Both carry rev, and the file is <kind>_<lang>.<rev>.400.jpg.
Usage: python ext/patch_off_images.py cpdb/crawler/off.py"""
import ast, pathlib, re, sys

NEW = '''            for kind in ("front", "ingredients", "nutrition", "packaging"):
                sel = (im.get("selected") or {}).get(kind) or {}
                old = {k[len(kind) + 1:]: v for k, v in im.items() if k.startswith(kind + "_")}
                if kind in im:
                    old[""] = im[kind]
                found = None
                for pool in (sel, old):
                    for lang in ["es", "en", str(p.get("lang") or "")] + sorted(pool):
                        v = pool.get(lang)
                        if isinstance(v, dict) and v.get("rev"):
                            found = f"{kind}_{lang}" if lang else kind, v["rev"]
                            break
                    if found:
                        break
                if found:
                    u = f"https://{host}/images/products/{folder}/{found[0]}.{found[1]}.400.jpg"
                    if u not in imgs:
                        imgs.append(u)
'''

path = pathlib.Path(sys.argv[1])
s = path.read_text(encoding="utf-8")
if '.get("selected")' in s:
    print("off.py already reads images.selected; not patched"); sys.exit(0)
s, n = re.subn(r'^ {12}for kind in \("front", "ingredients", "nutrition", "packaging"\):\n(?:^ {16}.*\n)+', lambda m: NEW, s, flags=re.M)
assert n == 1, "image block not found in off.py"
# count records with a picture, so each run shows whether the layout is still understood
for a, b in (("n = kept = 0\n", "n = kept = pictured = 0\n"),
             ("        kept += 1\n", "        kept += 1\n        pictured += bool(imgs)\n"),
             ('"scanned": n, ', '"scanned": n, "with_images": pictured, ')):
    assert s.count(a) == 1, "stats anchor not found: " + a.strip()
    s = s.replace(a, b)
ast.parse(s)
path.write_text(s, encoding="utf-8")
print("off.py patched: current and old image layouts")
