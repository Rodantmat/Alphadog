// REPLAY OF THE LEG ROI SNAPSHOT ON THE ONE-FORMULA STORE (owner 2026-11-30 21:01 PT: "replicate to every single day ... the same set of formulas").
// P3 stores nba_score.board_roi by POSTing /api/main-board/roi-snapshot to the main UI worker (nba/main_ui/board.js roiSnapshot). This driver
// imports that SAME module, unedited, and runs it for past dates through a database client that only renames tables:
//   RR_STORE=v2  : reads nba_score.board_scored_v2 / final_hp_v2 and writes nba_score.board_roi_v2 (the one-formula store)
//   RR_STORE=prod: reads production and writes nba_score.board_roi_v2 too (never production)
// AS-OF INPUTS: the snapshot reads the LATEST row of price / kind / flag tables that keep growing after P3 (PrizePicks payout-map runs,
// app board snapshots, Underdog line flags, tier rows). For a slate that had a live run (2026-27) every such read is capped at the moment the
// live run read it: production board_roi's last write of the day when it exists (from 2026-11-11), else production board_scored's build time
// (P3 scored the board, then took the snapshot). Back seasons' tables were backfilled once and do not grow: no cap.
// Proven on 2026-11-24..29 (nba/audit_parity_board_roi.mjs, PF_ASOF=1): every common leg identical to 1e-9.
// Env: DATABASE_URL, RR_DATES (comma list or FROM:TO), RR_STORE (v2 | prod, default v2).
import postgres from "postgres";
import { loadConfig, resolveSlate } from "./main_ui/common.js";
import { roiSnapshot } from "./main_ui/board.js";

const STORE = process.env.RR_STORE || "v2";
const real = postgres(process.env.DATABASE_URL, { max: 5, fetch_types: false, prepare: false, connect_timeout: 30 });
const ASOF = { cut: null };
function rewrite(t) {
  if (ASOF.cut) {
    const iso = ASOF.cut.toISOString(), rf = "pp_payout_map_" + iso.replace(/[-:]/g, "").slice(0, 15) + "Z";
    t = t.replace(/\bnba_market\.pp_board_row\b/g, `(SELECT * FROM nba_market.pp_board_row WHERE run_file < '${rf}')`)
         .replace(/\bnba_market\.board_snapshots\b/g, `(SELECT * FROM nba_market.board_snapshots WHERE fetched_at <= '${iso}'::timestamptz)`)
         .replace(/\bnba_market\.ud_line_flags\b/g, `(SELECT * FROM nba_market.ud_line_flags WHERE fetched_at <= '${iso}'::timestamptz)`)
         .replace(/\bnba_market\.board_tiers_v2\b/g, `(SELECT * FROM nba_market.board_tiers_v2 WHERE built_at <= '${iso}'::timestamptz)`);
  }
  if (STORE === "v2") t = t.replace(/\bnba_score\.(board_scored|final_hp)\b(?!_)/g, "nba_score.$1_v2");
  return t.replace(/\bnba_score\.board_roi\b(?!_)/g, "nba_score.board_roi_v2");
}
const sql = {
  unsafe(text, params, opts) {
    const t = rewrite(String(text));
    if (/\b(INSERT|UPDATE|DELETE)\b[\s\S]*\bnba_score\.(board_roi|board_scored|final_hp)\b(?!_)/i.test(t)) throw new Error("refused: production write");
    return real.unsafe(t, params, opts);
  },
  end: o => real.end(o),
};

function dates() {
  const s = process.env.RR_DATES || "";
  if (s.includes(":")) {
    const [a, b] = s.split(":"); const out = [];
    for (let d = new Date(a + "T12:00:00Z"); d <= new Date(b + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + 1)) out.push(d.toISOString().slice(0, 10));
    return out;
  }
  return s.split(",").map(x => x.trim()).filter(Boolean);
}

await real.unsafe("CREATE TABLE IF NOT EXISTS nba_score.board_roi_v2 (LIKE nba_score.board_roi INCLUDING ALL)");
const cfg = await loadConfig(sql);
// RR_EXTRA_MARKETS="market_key:prop,..." adds market->prop pairs to this REPLAY's copy of cfg.ui.market_to_prop only (research; production config untouched).
for (const kv of (process.env.RR_EXTRA_MARKETS || "").split(",").map(x => x.trim()).filter(Boolean)) {
  const [mk, pr] = kv.split(":"); if (mk && pr) cfg.ui.market_to_prop[mk] = pr;
}
const src = STORE === "v2" ? "nba_score.board_scored_v2" : "nba_score.board_scored";
let tot = 0, days = 0;
for (const d of dates()) {
  const have = (await real.unsafe(`SELECT count(*)::int n FROM ${src} WHERE game_date = $1::date`, [d]))[0].n;
  if (!have) continue;
  const c = (await real.unsafe(`SELECT (SELECT max(built_at) FROM nba_score.board_roi WHERE game_date = $1::date) r,
                                       (SELECT max(built_at) FROM nba_score.board_scored WHERE game_date = $1::date) s`, [d]))[0];
  ASOF.cut = d >= "2026-10-01" ? (c.r || c.s || null) : null;
  await real.unsafe("DELETE FROM nba_score.board_roi_v2 WHERE game_date = $1::date", [d]);
  const slate = await resolveSlate(sql, cfg, new URL(`https://x/api?date=${d}`));
  const res = await roiSnapshot(sql, cfg, slate, "replay-" + STORE);
  console.log(`RR|${d}|store=${STORE}|cap=${ASOF.cut ? ASOF.cut.toISOString() : "none"}|legs_read=${res.legs_read}|rows_written=${res.rows_written}|positive=${res.positive}`);
  tot += res.rows_written; days++;
}
console.log(`RR|DONE|days=${days}|rows=${tot}`);
await real.end({ timeout: 5 });
