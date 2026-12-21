-- "Esto está mal" reports from the result screen (POST /api/report). Review, then run with psql -f. Only creates a new cpdb table.
create table if not exists cpdb.product_reports (
  id bigserial primary key,
  ean text not null,
  user_id uuid references cpdb.users(id) on delete set null,   -- null for guests; set null so account deletion keeps no personal link
  text text not null,
  status text not null default 'new',                          -- new | reviewed | fixed | rejected
  created_at timestamptz not null default now()
);
create index if not exists product_reports_ean on cpdb.product_reports(ean, created_at desc);
