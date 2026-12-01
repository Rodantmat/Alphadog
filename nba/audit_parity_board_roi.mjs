// PARITY OF LEG ROI / HIT RATE / ROI-AWARE SCORE ON PAST LIVE DAYS (owner 2026-11-30 20:47 PT: "What about hit rate, ROI and final score?").
// P3 stores nba_score.board_roi by POSTing /api/main-board/roi-snapshot to the main UI worker, which runs board.js roiSnapshot(). This audit
// imports that SAME module (unedited) and runs roiSnapshot() for each past date through a database client whose only change is that the
// write target nba_score.board_roi becomes the scratch twin nba_score._pf_board_roi. Then every leg is compared with the stored board_roi.
// Env: DATABASE_URL, PF_DATES (comma list). Run from the repo root: node nba/audit_parity_board_roi.mjs
import postgres from "postgres";
import { loadConfig, resolveSlate } from "./main_ui/common.js";
import { roiSnapshot } from "./main_ui/board.js";

const real = postgres(process.env.DATABASE_URL, { max: 5, fetch_types: false, prepare: false, connect_timeout: 30 });
// AS-OF INPUTS (PF_ASOF=1): the snapshot's price / kind / flag lookups take the LATEST row of tables that keep growing after P3 (PrizePicks payout-map
// runs, board snapshots, Underdog line flags, tier rows). With PF_ASOF=1 every such read is capped at the moment the stored snapshot was written
// (max built_at of that day's board_roi rows), i.e. the replay sees only what existed when the live run read it.
const ASOF = { cut: null };
function asof(t) {
  if (!ASOF.cut) return t;
  const iso = ASOF.cut.toISOString(), rf = "pp_payout_map_" + iso.replace(/[-:]/g, "").slice(0, 15) + "Z";
  return t.replace(/\bnba_market\.pp_board_row\b/g, `(SELECT * FROM nba_market.pp_board_row WHERE run_file < '${rf}')`)
          .replace(/\bnba_market\.board_snapshots\b/g, `(SELECT * FROM nba_market.board_snapshots WHERE fetched_at <= '${iso}'::timestamptz)`)
          .replace(/\bnba_market\.ud_line_flags\b/g, `(SELECT * FROM nba_market.ud_line_flags WHERE fetched_at <= '${iso}'::timestamptz)`)
          .replace(/\bnba_market\.board_tiers_v2\b/g, `(SELECT * FROM nba_market.board_tiers_v2 WHERE built_at <= '${iso}'::timestamptz)`);
}
const sql = {
  unsafe(text, params, opts) {
    const t = asof(String(text)).replace(/\bnba_score\.board_roi\b/g, "nba_score._pf_board_roi");
    if (/\b(INSERT|UPDATE|DELETE)\b[\s\S]*\bnba_score\.board_roi\b/i.test(t)) throw new Error("refused: production write");
    return real.unsafe(t, params, opts);
  },
  end: o => real.end(o),
};

const dates = (process.env.PF_DATES || "").split(",").map(s => s.trim()).filter(Boolean);
await real.unsafe("CREATE TABLE IF NOT EXISTS nba_score._pf_board_roi (LIKE nba_score.board_roi INCLUDING ALL)");
const cfg = await loadConfig(sql);
const COLS = ["line_type", "hit_prob", "hit_rate_est", "roi", "roi_floor", "mult", "breakeven", "score_certified", "score_roi", "sample_n"];
for (const d of dates) {
  await real.unsafe("DELETE FROM nba_score._pf_board_roi WHERE game_date = $1::date", [d]);
  ASOF.cut = process.env.PF_ASOF === "1" ? (await real.unsafe("SELECT max(built_at) t FROM nba_score.board_roi WHERE game_date = $1::date", [d]))[0].t : null;
  console.log(`PFR|${d}|inputs capped at ${ASOF.cut ? ASOF.cut.toISOString() : "none (latest rows)"}`);
  const slate = await resolveSlate(sql, cfg, new URL(`https://x/api?date=${d}`));
  const res = await roiSnapshot(sql, cfg, slate, "parity-audit");
  console.log(`PFR|${d}|snapshot|legs_read=${res.legs_read}|rows_written=${res.rows_written}`);
  const r = (await real.unsafe(`SELECT
      count(*) FILTER (WHERE s.player_id IS NOT NULL AND p.player_id IS NOT NULL)::int both_,
      count(*) FILTER (WHERE p.player_id IS NULL)::int only_stored,
      count(*) FILTER (WHERE s.player_id IS NULL)::int only_replay,
      ${COLS.map(c => `count(*) FILTER (WHERE s.player_id IS NOT NULL AND p.player_id IS NOT NULL AND s.${c} IS DISTINCT FROM p.${c})::int n_${c}`).join(", ")},
      ${COLS.filter(c => c !== "line_type").map(c => `max(abs(s.${c} - p.${c}))::float8 mx_${c}`).join(", ")}
    FROM (SELECT * FROM nba_score.board_roi WHERE game_date = $1::date) s
    FULL JOIN (SELECT * FROM nba_score._pf_board_roi WHERE game_date = $1::date) p
      ON p.app = s.app AND p.player_id = s.player_id AND p.prop = s.prop AND p.line = s.line AND p.side = s.side`, [d]))[0];
  console.log(`PFR|${d}|legs_both=${r.both_}|only_stored=${r.only_stored}|only_replay=${r.only_replay}`);
  let bad = r.only_stored + r.only_replay;
  // floating-point summation order of the calibration aggregate moves the last bit (~1e-15); anything above 1e-9 counts as a difference
  const tol = (await real.unsafe(`SELECT count(*)::int n FROM nba_score.board_roi s JOIN nba_score._pf_board_roi p ON p.game_date = s.game_date AND p.app = s.app
      AND p.player_id = s.player_id AND p.prop = s.prop AND p.line = s.line AND p.side = s.side WHERE s.game_date = $1::date AND (abs(s.hit_rate_est - p.hit_rate_est) > 1e-9
      OR abs(s.roi - p.roi) > 1e-9 OR abs(s.roi_floor - p.roi_floor) > 1e-9 OR abs(s.score_roi - p.score_roi) > 1e-9 OR s.hit_prob IS DISTINCT FROM p.hit_prob
      OR s.mult IS DISTINCT FROM p.mult OR s.breakeven IS DISTINCT FROM p.breakeven OR s.score_certified IS DISTINCT FROM p.score_certified
      OR s.sample_n IS DISTINCT FROM p.sample_n OR s.line_type IS DISTINCT FROM p.line_type)`, [d]))[0].n;
  for (const c of COLS) if (r["n_" + c]) console.log(`PFR|${d}|${c}|legs_differ=${r["n_" + c]}|max_abs=${r["mx_" + c] ?? ""}`);
  console.log(`PFR|${d}|legs_differing_beyond_1e-9=${tol}`);
  bad += tol;
  if (bad) {
    const ex = await real.unsafe(`SELECT s.app, s.player_id, s.prop, s.line, s.side, s.hit_prob, p.hit_prob ph, s.hit_rate_est, p.hit_rate_est pe, s.roi, p.roi pr, s.score_roi, p.score_roi ps
      FROM nba_score.board_roi s FULL JOIN nba_score._pf_board_roi p ON p.game_date = s.game_date AND p.app = s.app AND p.player_id = s.player_id AND p.prop = s.prop AND p.line = s.line AND p.side = s.side
      WHERE coalesce(s.game_date, p.game_date) = $1::date AND (s.player_id IS NULL OR p.player_id IS NULL OR s.roi IS DISTINCT FROM p.roi OR s.hit_rate_est IS DISTINCT FROM p.hit_rate_est OR s.score_roi IS DISTINCT FROM p.score_roi)
      LIMIT 6`, [d]);
    for (const e of ex) console.log(`PFR_EXAMPLE|${d}|${JSON.stringify(e)}`);
  }
  console.log(`PFR_VERDICT|${d}|${bad === 0 ? "IDENTICAL" : "DIFFERENT"}`);
}
await real.end({ timeout: 5 });
