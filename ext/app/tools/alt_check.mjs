// Times and prints "better options" for real products with the code in this checkout.  DATABASE_URL=... node tools/alt_check.mjs <ean> ...
import postgres from "postgres";
import { alternativesHandler } from "../src/alternatives.js";
const sql = postgres(process.env.DATABASE_URL, { max: 1, prepare: false, fetch_types: false });
for (const e of process.argv.slice(2)) {
  const t = Date.now();
  try {
    const j = await (await alternativesHandler({ sql, user: null }, e, new URL("https://x/api/alternatives/" + e))).json();
    console.log("ALT", e, Date.now() - t, "ms", j.ptype, j.shown, j.reason || "", (j.alternatives || []).map((a) => `${a.score} ${a.name.slice(0, 40)} $${a.price?.min ?? "-"}`).join(" | "));
  } catch (x) { console.log("ALT", e, "ERROR", x.message); }
}
await sql.end();
