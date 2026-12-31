import sys,os,json; sys.path.insert(0,'../ext')
from db_retry import Conn
c=Conn(); R=c.execute("SELECT p.ean,p.name,p.category,p.brand,g.domain,coalesce(s.n_stores,0),p.ingredients IS NOT NULL,p.nutrition IS NOT NULL FROM cpdb.products p JOIN cpdb.product_flags g USING(ean) LEFT JOIN cpdb.price_summary s USING(ean) WHERE p.name IS NOT NULL").fetchall()
import gzip; os.makedirs('../out/pack',exist_ok=True); json.dump([list(r) for r in R],gzip.open('../out/pack/names.jgz','wt'),ensure_ascii=False); print('NAMES',len(R))
