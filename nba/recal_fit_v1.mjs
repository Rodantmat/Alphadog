// NBA PROP-LINE PHASE - RC1 recalibration layer (config C: side x line-bin x hp-bin, one ridge Newton step per cell, walk-forward).
// ONE formula for back data and live: delta for month M is fit ONLY on rows of months < M (base = pre-RC1 final_hp, outcome = box score).
//   final_hp_new = sigmoid( logit(base) + delta[prop, month(game_date), side, lbin(line), hbin(base)] )   (identity for the first 3 months / unseen cells)
// Base is always nba_score.final_hp_v2_prepl1 (pre-layer backup), so apply is idempotent and re-runnable.
// Env: RC_PROPS (comma), RC_MODE = fit | apply | both, RC_LAMS (prop:lam,...), RC_NB (16), RC_DRY=1 to skip writes.
import postgres from "postgres";
const sql = postgres(process.env.DATABASE_URL, { max: 2, fetch_types: false, prepare: false, connect_timeout: 30, idle_timeout: 20 });
const PROPS = (process.env.RC_PROPS || "points,pra,pts_ast,pts_reb").split(",");
const MODE = process.env.RC_MODE || "both";
const NB = +(process.env.RC_NB || 16);
const LAM = Object.fromEntries((process.env.RC_LAMS || "points:100,pra:400,pts_ast:400,pts_reb:400").split(",").map(s => { const [k, v] = s.split(":"); return [k, +v]; }));
const DRY = process.env.RC_DRY === "1";
const TEXPR = { points: "g.pts", pra: "g.pts+g.reb+g.ast", pts_reb: "g.pts+g.reb", pts_ast: "g.pts+g.ast", rebounds: "g.reb", assists: "g.ast", threes_made: "g.fg3m", fga: "g.fga", fgm: "g.fgm", fg3a: "g.fg3a", fta: "g.fta", ftm: "g.ftm", oreb: "g.oreb", dreb: "g.dreb", personal_fouls: "g.pf" };
const lg = x => { x = Math.min(0.98, Math.max(0.02, x)); return Math.log(x / (1 - x)); }, sg = z => 1 / (1 + Math.exp(-z));
const HE = [0.45, 0.5, 0.55, 0.6, 0.7];
const hpbin = p => { let i = 0; while (i < HE.length && p >= HE[i]) i++; return i; };
await sql.unsafe(`CREATE TABLE IF NOT EXISTS nba_score.recal_c_v1 (prop text, month date, side text, lbin int, hbin int, delta float8, n int, PRIMARY KEY (prop, month, side, lbin, hbin))`);
await sql.unsafe(`CREATE TABLE IF NOT EXISTS nba_score.recal_c_edges_v1 (prop text PRIMARY KEY, edges float8[])`);
for (const PROP of PROPS) {
  const lam = LAM[PROP]; if (!lam) { console.log(`RC|${PROP}|no lam, skip`); continue; }
  const rows = await sql.unsafe(`SELECT h.game_date::text d, h.player_id::text pid, h.line::float line, h.side, h.final_hp::float fhp,
      (CASE WHEN h.side='Over' THEN (${TEXPR[PROP]}) > h.line ELSE (${TEXPR[PROP]}) < h.line END)::int won
    FROM nba_score.final_hp_v2_prepl1 h JOIN nba_stats.player_game_log g ON g.nba_player_id::text=h.player_id::text AND g.game_date=h.game_date AND g."min" IS NOT NULL
    WHERE h.prop='${PROP}' AND h.final_hp IS NOT NULL AND (${TEXPR[PROP]}) <> h.line ORDER BY h.game_date`);
  const n = rows.length; console.log(`RC|${PROP}|rows=${n}`);
  if (n < 5000) { console.log(`RC|${PROP}|skip thin`); continue; }
  let edges;
  const ex = await sql.unsafe(`SELECT edges FROM nba_score.recal_c_edges_v1 WHERE prop='${PROP}'`);
  if (ex.length) edges = ex[0].edges.map(Number);
  else { const ls = rows.map(r => r.line).sort((a, b) => a - b); edges = []; for (let q = 1; q < NB; q++) edges.push(ls[Math.floor(n * q / NB)]);
    if (!DRY) await sql.unsafe(`INSERT INTO nba_score.recal_c_edges_v1 VALUES ('${PROP}', '{${edges.join(",")}}')`); }
  const lbin = l => { let i = 0; while (i < edges.length && l >= edges[i]) i++; return i; };
  const mons = [...new Set(rows.map(r => r.d.slice(0, 7)))].sort();
  const cell = r => ((r.side === "Over" ? 0 : 1) * (NB + 1) + lbin(r.line)) * 6 + hpbin(r.fhp);
  const NCELL = 2 * (NB + 1) * 6;
  const byMon = new Map(); rows.forEach(r => { const m = r.d.slice(0, 7); if (!byMon.has(m)) byMon.set(m, []); byMon.get(m).push(r); });
  const G = new Float64Array(NCELL), H = new Float64Array(NCELL), N = new Int32Array(NCELL);   // cumulative over months already seen
  const deltaByMonth = new Map();
  for (let mi = 0; mi < mons.length + 1; mi++) {   // mons.length = the next (live) month after the last one
    const m = mi < mons.length ? mons[mi] : null;
    if (mi >= 3) { const dl = new Float64Array(NCELL); for (let c = 0; c < NCELL; c++) dl[c] = N[c] ? G[c] / (H[c] + lam) : 0; if (m) deltaByMonth.set(m, dl);
      if (!DRY && (MODE === "fit" || MODE === "both")) {
        const ym = m || (() => { const [y, mo] = mons[mons.length - 1].split("-").map(Number); return mo === 12 ? `${y + 1}-01` : `${y}-${String(mo + 1).padStart(2, "0")}`; })();
        const vals = []; for (let c = 0; c < NCELL; c++) if (N[c]) { const hb = c % 6, lb = Math.floor(c / 6) % (NB + 1), sd = Math.floor(c / 6 / (NB + 1)); vals.push(`('${PROP}','${ym}-01','${sd ? "Under" : "Over"}',${lb},${hb},${dl[c]},${N[c]})`); }
        if (vals.length) await sql.unsafe(`INSERT INTO nba_score.recal_c_v1 VALUES ${vals.join(",")} ON CONFLICT (prop, month, side, lbin, hbin) DO UPDATE SET delta=EXCLUDED.delta, n=EXCLUDED.n`);
      } }
    if (m) for (const r of byMon.get(m)) { const c = cell(r), p = Math.min(0.98, Math.max(0.02, r.fhp)); G[c] += r.won - p; H[c] += p * (1 - p); N[c]++; }
  }
  console.log(`RC|${PROP}|fit done months=${mons.length} lam=${lam}`);
  if (MODE === "apply" || MODE === "both") {
    let changed = 0, ll0 = 0, ll1 = 0, cnt = 0; const upd = [];
    for (const r of rows) { const dl = deltaByMonth.get(r.d.slice(0, 7)); if (!dl) continue; const c = cell(r); const z = lg(r.fhp) + dl[c]; const p1 = sg(z);
      const y = r.won, p0 = Math.min(1 - 1e-4, Math.max(1e-4, r.fhp)), q = Math.min(1 - 1e-4, Math.max(1e-4, p1));
      ll0 += -(y * Math.log(p0) + (1 - y) * Math.log(1 - p0)); ll1 += -(y * Math.log(q) + (1 - y) * Math.log(1 - q)); cnt++;
      if (dl[c] !== 0) { upd.push(r, p1); changed++; } }
    console.log(`RC|${PROP}|apply rows=${cnt} changed=${changed} logloss_gain_x1e4=${(1e4 * (ll0 - ll1) / cnt).toFixed(2)}`);
    if (!DRY) {
      // rows in prepl1 without box-score outcome (no min / push) keep base value: reset the whole prop to base first, then write changed rows
      await sql.unsafe(`UPDATE nba_score.final_hp_v2 f SET final_hp = p.final_hp FROM nba_score.final_hp_v2_prepl1 p WHERE f.prop='${PROP}' AND p.prop='${PROP}' AND f.game_date=p.game_date AND f.player_id=p.player_id AND f.line=p.line AND f.side=p.side AND f.final_hp IS DISTINCT FROM p.final_hp`).catch(e => console.log("reset skipped", e.message));
      const B = 4000;
      for (let i = 0; i < upd.length; i += 2 * B) {
        const chunk = upd.slice(i, i + 2 * B); const vs = [];
        for (let j = 0; j < chunk.length; j += 2) { const r = chunk[j]; if (!/^\d+$/.test(r.pid)) continue; vs.push(`('${r.d}',${r.pid},${r.line},'${r.side}',${chunk[j + 1]})`); }
        if (!vs.length) continue;
        await sql.unsafe(`UPDATE nba_score.final_hp_v2 f SET final_hp = v.hp FROM (VALUES ${vs.join(",")}) AS v(d,pid,line,side,hp) WHERE f.prop='${PROP}' AND f.game_date=v.d::date AND f.player_id::text=v.pid::text AND f.line=v.line::float8 AND f.side=v.side`);
      }
      console.log(`RC|${PROP}|written ${changed}`);
    }
  }
}
console.log("RC|DONE"); await sql.end();
