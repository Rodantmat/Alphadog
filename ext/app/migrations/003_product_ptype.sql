-- Product-type key per product (src/ptype.js), so "Better options" can find SIMILAR products with an index lookup instead of a regex scan over ~170k names.
-- Review, then run with psql -f; then fill it with: DATABASE_URL=... node tools/backfill_ptype.mjs   (re-run after editing src/ptype.js rules).
-- Only creates a new cpdb table. Until it exists/is filled the API falls back to a (slow, ~2-4 s) bounded name scan automatically.
create table if not exists cpdb.product_ptype (
  ean text primary key,
  ptype text not null,            -- e.g. arequipe, yogurt, gaseosa, shampoo, or cat:<leaf-slug>
  family text,                    -- loose group used to fill when the exact type has too few better products
  source text not null,           -- name | category | leaf
  v int not null default 1,       -- ptype.js rules version
  updated_at timestamptz not null default now()
);
create index if not exists product_ptype_type on cpdb.product_ptype(ptype);
