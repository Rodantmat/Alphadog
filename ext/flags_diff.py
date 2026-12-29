"""Dry run: which products change section with the current rules. Usage: python flags_diff.py"""
import collections, os, psycopg
import flags as f
con = psycopg.connect(os.environ["DATABASE_URL"])
c = collections.Counter(); ex = collections.defaultdict(list)
q = """SELECT p.ean, p.name, p.category, g.domain, p.nutrition IS NOT NULL FROM cpdb.products p JOIN cpdb.product_flags g USING (ean)
 WHERE g.domain='tobacco' OR p.name ~* '(dientes|dental|toothpaste|ducha|shower|body|parfum|toilette|cologne|conditioner|nail|lip|sunscreen|eye|cream|contorno|pesta|perfilador|roll|deodorant|cepillo|cleans|micellar|wash|\\medp\\M|\\medt\\M|siggi|chobani|yog|huevo|polen|miel|coco|sirope|syrup|jarabe|perlas|escarchador|tomate|oliva|arepa|tamarindo|laurel|comino|condimento|oregano|orégano|canela|cookies|brownie|tea|cheddar|mozzarella|parmesan|jabon|jabón)'"""
for ean, n, cat, d, nut in con.execute(q):
    new = f.PC_LEAD and f.domain_of({"name": n, "category": cat, "nutrition": {"x": 1} if nut else None})
    if new != d:
        c[(d, new)] += 1; ex[(d, new)].append((n or "")[:48])
import random; random.seed(3)
for k, v in c.most_common(28):
    print("DIFF", k, v, random.sample(ex[k], min(9, v)))
