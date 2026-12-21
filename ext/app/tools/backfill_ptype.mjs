// Fills cpdb.product_ptype from src/ptype.js (idempotent upsert, keyset-paged, light on the DB).
//   DATABASE_URL=postgres://... node tools/backfill_ptype.mjs [--dry]
import postgres from "postgres";
import { ptypeOf } from "../src/ptype.js";

const dry = process.argv.includes("--dry");
const sql = postgres(process.env.DATABASE_URL, { max: 1, prepare: false, fetch_types: false });
const PAGE = 5000;
let last = "", seen = 0, typed = 0;
for (;;) {
  const rows = await sql`select ean, name, category from cpdb.products where ean > ${last} order by ean limit ${PAGE}`;
  if (!rows.length) break;
  last = rows[rows.length - 1].ean; seen += rows.length;
  const out = rows.map((r) => ({ r, t: ptypeOf(r) })).filter((x) => x.t);
  typed += out.length;
  if (!dry && out.length) {
    const j = JSON.stringify(out.map(({ r, t }) => [r.ean, t.key, t.family, t.source]));
    await sql`insert into cpdb.product_ptype (ean, ptype, family, source)
      select e->>0, e->>1, e->>2, e->>3 from jsonb_array_elements(${j}::text::jsonb) e
      on conflict (ean) do update set ptype = excluded.ptype, family = excluded.family, source = excluded.source, updated_at = now()`;
  }
  process.stderr.write(`\r${seen} products, ${typed} typed`);
}
console.error(`\ndone${dry ? " (dry run)" : ""}: ${typed}/${seen} typed`);
await sql.end();
