-- Growth report: latest snapshot vs baseline (id=1): absolute, delta, growth % and coverage % of all products. Run anytime.
with b as (select metrics m from cpdb.growth_snapshots where id=1),
l as (select metrics m, taken_at from cpdb.growth_snapshots order by id desc limit 1)
select k as metric, (b.m->>k)::numeric as baseline, (l.m->>k)::numeric as now,
  (l.m->>k)::numeric-(b.m->>k)::numeric as delta,
  round(100*((l.m->>k)::numeric-(b.m->>k)::numeric)/nullif((b.m->>k)::numeric,0),1) as growth_pct,
  case when k in ('with_nutrition','with_ingredients','with_both','with_photo','with_2plus_photos','with_thumb_r2','with_allergens','with_seals','multi_source','flags_computed')
   then round(100*(l.m->>k)::numeric/(l.m->>'products')::numeric,1) end as coverage_pct_now,
  case when k in ('with_nutrition','with_ingredients','with_both','with_photo','with_2plus_photos','with_thumb_r2','with_allergens','with_seals','multi_source','flags_computed')
   then round(100*(b.m->>k)::numeric/(b.m->>'products')::numeric,1) end as coverage_pct_baseline
from b, l, jsonb_object_keys(b.m) k order by 1;
