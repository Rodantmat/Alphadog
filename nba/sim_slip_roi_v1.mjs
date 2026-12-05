// SLIP SIMULATION (owner 2026-12-04 23:08 PT): does the leg ROI we publish give positive ROI when the legs are put in 2-6 pick slips?
// For every graded day and app: rank the day's legs (board_roi_v2: the one-formula store, layer F estimates) by one rule, take the top n legs of DIFFERENT players
// and DIFFERENT games, price the slip with the certified grader (main_ui/pricing.js nbaPayout - the twin of the slip engines) at the REAL outcomes (cal_truth.won),
// and add up. Pools: reg = regular lines only, all = every line type with its own factor. Rankings: roi (est x mult - 1), score (score_roi), est (hit rate), margin (est - breakeven).
// Also prints the model's own EV for the same slips (nbaEv at the estimated hit rates) and the flat per-leg hit rate each structure needs (nbaBreakeven).
// Output: SIM|app|mode|n|pool|rank|period|slips|hit_all|roi_real|se|ev_model|avg_leg_roi|avg_leg_est
import postgres from "postgres";
import { loadConfig } from "./main_ui/common.js";
import { nbaPayout, nbaEv, nbaBreakeven, nbaModes } from "./main_ui/pricing.js";
const sql = postgres(process.env.DATABASE_URL, { max: 4, fetch_types: false, prepare: false, connect_timeout: 30 });
const cfg = await loadConfig(sql);
const pricing = { pp: cfg.pp, ud: cfg.ui.ud_payout, sleeper: cfg.sleeper || {}, betr: (cfg.pp || {}).betr_payout_v1 || null };
const FROM = process.env.SM_FROM || "2025-01-13", TO = process.env.SM_TO || "2026-12-02";
const APPS = (process.env.SM_APPS || "prizepicks,underdog,sleeper,fliff").split(",");
const SIZES = [2, 3, 4, 5, 6];
// the flat hit rate each structure needs, standard legs (factor 1)
for (const app of ["prizepicks", "underdog"]) for (const n of SIZES) for (const mode of nbaModes(app, n)) {
  const legs = Array.from({ length: n }, (_, i) => ({ leg_factor: 1, game_pk: "g" + i }));
  console.log(`SIM|BE|${app}|${mode}|${n}|flat_hit_to_break_even=${nbaBreakeven(pricing, app, mode, legs)}`);
}
const RANK = { roi: l => l.roi, score: l => l.score, est: l => l.est, margin: l => l.est - l.be };
const acc = new Map();
const add = (k, pay, ev, legRoi, legEst, hitAll) => {
  let a = acc.get(k); if (!a) { a = { n: 0, s: 0, s2: 0, ev: 0, lr: 0, le: 0, h: 0 }; acc.set(k, a); }
  a.n++; a.s += pay; a.s2 += pay * pay; a.ev += ev; a.lr += legRoi; a.le += legEst; a.h += hitAll;
};
const period = d => d < "2025-09-01" ? "2024-25" : d < "2026-09-01" ? "2025-26" : "2026-27";
const days = (await sql.unsafe(`SELECT DISTINCT game_date::text d FROM nba_score.board_roi_v2 WHERE game_date BETWEEN $1 AND $2 ORDER BY 1`, [FROM, TO])).map(r => r.d);
let nd = 0;
for (const d of days) {
  const rows = await sql.unsafe(`SELECT r.app, r.player_id, r.prop, r.line::float line, r.side, r.line_type lt, r.hit_rate_est::float est, r.roi::float roi, r.mult::float mult, r.breakeven::float be, r.score_roi::float score, s.game_id, t.won::int won
      FROM nba_score.board_roi_v2 r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
      LEFT JOIN (SELECT DISTINCT ON (game_date, player_id) game_date, player_id, game_id FROM nba_score.final_hp_v2 ORDER BY game_date, player_id, game_id) s ON s.game_date=r.game_date AND s.player_id=r.player_id
      WHERE r.game_date = $1::date AND r.app = ANY(string_to_array($2,',')) AND r.roi IS NOT NULL AND s.game_id IS NOT NULL`, [d, APPS.join(",")]);
  if (nd === 0) console.log(`SIM|probe|first_day=${d}|rows=${rows.length}`);
  if (!rows.length) continue;
  nd++;
  for (const app of APPS) {
    const L = rows.filter(r => r.app === app).map(r => ({ ...r, factor: (app === "sleeper" || app === "fliff") ? 1 / r.be : 0.56 / r.be }));
    if (L.length < 6) continue;
    for (const pool of ["reg", "all"]) {
      const P = pool === "reg" ? L.filter(l => l.lt === "regular") : L;
      if (P.length < 6) continue;
      for (const rk of Object.keys(RANK)) {
        const f = RANK[rk]; const S = P.slice().sort((a, b) => f(b) - f(a) || a.player_id.localeCompare(b.player_id) || a.prop.localeCompare(b.prop) || a.side.localeCompare(b.side));
        const pick = []; const pl = new Set(), gm = new Set();
        for (const l of S) { if (pl.has(l.player_id) || gm.has(l.game_id)) continue; pick.push(l); pl.add(l.player_id); gm.add(l.game_id); if (pick.length === 6) break; }
        for (const n of SIZES) {
          if (pick.length < n) continue;
          const legs = pick.slice(0, n).map(l => ({ leg_factor: l.factor, game_pk: l.game_id, side: l.side }));
          const hit = pick.slice(0, n).map(l => l.won === 1);
          for (const mode of nbaModes(app, n)) {
            const pay = nbaPayout(pricing, app, mode, legs, hit); if (pay == null) continue;
            const ev = nbaEv(pricing, app, mode, legs, pick.slice(0, n).map(l => Math.min(0.99, Math.max(0.01, l.est))));
            const lr = pick.slice(0, n).reduce((a, l) => a + l.roi, 0) / n, le = pick.slice(0, n).reduce((a, l) => a + l.est, 0) / n;
            for (const per of [period(d), "ALL"]) add(`${app}|${mode}|${n}|${pool}|${rk}|${per}`, pay, ev ? ev.ev : 0, lr, le, hit.every(Boolean) ? 1 : 0);
          }
        }
      }
    }
  }
  if (nd % 50 === 0) console.log(`SIM|progress|${nd}|${d}`);
}
for (const [k, a] of [...acc.entries()].sort()) {
  const m = a.s / a.n, sd = Math.sqrt(Math.max(0, a.s2 / a.n - m * m));
  console.log(`SIM|${k}|slips=${a.n}|hit_all=${(100 * a.h / a.n).toFixed(1)}%|roi_real=${(100 * (m - 1)).toFixed(1)}%|se=${(100 * sd / Math.sqrt(a.n)).toFixed(1)}|ev_model=${(100 * a.ev / a.n).toFixed(1)}%|avg_leg_roi=${(100 * a.lr / a.n).toFixed(1)}%|avg_leg_est=${(100 * a.le / a.n).toFixed(1)}%`);
}
console.log("SIM|DONE");
await sql.end({ timeout: 5 });
