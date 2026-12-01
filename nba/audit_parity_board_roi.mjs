// PARITY OF LEG ROI / HIT RATE / ROI-AWARE SCORE ON PAST LIVE DAYS (owner 2026-11-30 20:47 PT: "What about hit rate, ROI and final score?").
// P3 stores nba_score.board_roi by POSTing /api/main-board/roi-snapshot to the main UI worker, which runs board.js roiSnapshot(). This audit
// imports that SAME module (unedited) and runs roiSnapshot() for each past date through a database client whose only change is that the
// write target nba_score.board_roi becomes the scratch twin nba_score._pf_board_roi. Then every leg is compared with the stored board_roi.
// Env: DATABASE_URL, PF_DATES (comma list). Run from the repo root: node nba/audit_parity_board_roi.mjs
import postgres from "postgres";
import { loadConfig, resolveSlate } from "./main_ui/common.js";
import { roiSnapshot } from "./main_ui/board.js";

const real = postgres(process.env.DATABASE_URL, { max: 5, fetch_types: false, prepare: false, connect_timeout: 30 });
const sql = {
  unsafe(text, params, opts) {
    const t = String(text).replace(/\bnba_score\.board_roi\b/g, "nba_score._pf_board_roi");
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
  for (const c of COLS) if (r["n_" + c]) { console.log(`PFR|${d}|${c}|legs_differ=${r["n_" + c]}|max_abs=${r["mx_" + c] ?? ""}`); bad += r["n_" + c]; }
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
