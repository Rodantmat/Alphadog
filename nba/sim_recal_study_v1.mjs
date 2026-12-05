// NBA PROP-LINE PHASE - granular walk-forward recalibration study v1 (read-only).
// For each test month, offsets are fit ONLY on earlier months (ridge Newton step per cell, levels fit sequentially), then applied.
// z = logit(final_hp) + sum_levels delta[cell].  Levels: A side x hp-bin ; B side x line-bin ; C side x line-bin x hp-bin ; D player x side.
import postgres from "postgres";
const sql = postgres(process.env.DATABASE_URL, { max: 2, fetch_types: false, prepare: false, connect_timeout: 30 });
const PROPS = (process.env.ST_PROPS || "points").split(",");
const FROM = process.env.ST_FROM || "2024-11-01", TO = process.env.ST_TO || "2026-12-05";
const NB = +(process.env.ST_NB || 16);
const LAMS = (process.env.ST_LAMS || "25,100,400").split(",").map(Number), LDS = (process.env.ST_LDS || "20,60,200").split(",").map(Number);
const CFGS = (process.env.ST_CFGS || "A,B,AB,C,D,AD,BD,ABD,CD").split(",");
const lg = x => Math.log(x / (1 - x)), sg = z => 1 / (1 + Math.exp(-z));
const clip = (p, a = 0.02, b = 0.98) => Math.min(b, Math.max(a, p));
const ll = (p, y) => { p = Math.min(1 - 1e-4, Math.max(1e-4, p)); return -(y * Math.log(p) + (1 - y) * Math.log(1 - p)); };
const HE = [0.45, 0.5, 0.55, 0.6, 0.7];
const hpbin = p => { let i = 0; while (i < HE.length && p >= HE[i]) i++; return i; };
for (const PROP of PROPS) {
  const EXPR = { points: "pts", pra: "pts+reb+ast", pts_reb: "pts+reb", pts_ast: "pts+ast", fgm: "fgm", dreb: "dreb", reb_ast: "reb+ast", fantasy_score: "(pts+1.2*reb+1.5*ast+3*stl+3*blk-tov)" };
  const BASE = process.env.ST_BASE || "nba_score.final_hp_v2";
  const rows = process.env.ST_TRUTH === "log" ? await sql.unsafe(`SELECT h.game_date::text d, h.player_id::text pid, h.line::float line, h.side, h.final_hp::float fhp,
      (CASE WHEN h.side='Over' THEN (${EXPR[PROP]}) > h.line ELSE (${EXPR[PROP]}) < h.line END)::int won
    FROM ${BASE} h JOIN nba_stats.player_game_log g ON g.nba_player_id::text=h.player_id::text AND g.game_date=h.game_date AND g."min" IS NOT NULL
    WHERE h.prop='${PROP}' AND h.game_date BETWEEN '${FROM}' AND '${TO}' AND h.final_hp IS NOT NULL AND (${EXPR[PROP]}) <> h.line ORDER BY h.game_date`)
    : await sql.unsafe(`SELECT h.game_date::text d, h.player_id::text pid, h.line::float line, h.side, h.final_hp::float fhp, t.won::int won
    FROM ${BASE} h JOIN nba_score.cal_truth t ON t.game_date=h.game_date AND t.player_id=h.player_id AND t.prop=h.prop AND t.line=h.line AND t.side=h.side
    WHERE h.prop='${PROP}' AND h.game_date BETWEEN '${FROM}' AND '${TO}' AND h.final_hp IS NOT NULL ORDER BY h.game_date`);
  const n = rows.length; console.log(`REC|${PROP}|rows=${n}`);
  if (n < 2000) { console.log(`REC|${PROP}|skip thin`); continue; }
  const lines = rows.map(r => r.line).sort((a, b) => a - b); const edges = []; for (let q = 1; q < NB; q++) edges.push(lines[Math.floor(n * q / NB)]);
  const lbin = l => { let i = 0; while (i < edges.length && l >= edges[i]) i++; return i; };
  const pidx = new Map(); const z0 = new Float64Array(n), y = new Uint8Array(n), mon = new Int32Array(n), seas = new Uint8Array(n);
  const cA = new Int32Array(n), cB = new Int32Array(n), cC = new Int32Array(n), cD = new Int32Array(n); const months = [];
  rows.forEach((r, i) => { const s = r.side === "Over" ? 0 : 1; const hb = hpbin(r.fhp), lb = lbin(r.line); if (!pidx.has(r.pid)) pidx.set(r.pid, pidx.size);
    z0[i] = lg(clip(r.fhp)); y[i] = r.won; const m = r.d.slice(0, 7); let mi = months.indexOf(m); if (mi < 0) { months.push(m); mi = months.length - 1; } mon[i] = mi;
    seas[i] = r.d < "2025-09-01" ? 0 : r.d < "2026-09-01" ? 1 : 2; cA[i] = s * 6 + hb; cB[i] = s * NB + lb; cC[i] = (s * NB + lb) * 6 + hb; cD[i] = pidx.get(r.pid) * 2 + s; });
  const NC = { A: 12, B: 2 * NB, C: 2 * NB * 6, D: pidx.size * 2 }; const CID = { A: cA, B: cB, C: cC, D: cD };
  const first = 3; // need history
  const res = [];
  const base = [0, 0, 0], cnt = [0, 0, 0];
  for (let i = 0; i < n; i++) if (mon[i] >= first) { base[seas[i]] += ll(sg(z0[i]), y[i]); cnt[seas[i]]++; }
  for (const cfg of CFGS) for (const lam of LAMS) for (const ld of (cfg.includes("D") ? LDS : [0])) {
    const gs = [0, 0, 0];
    for (let m = first; m < months.length; m++) {
      let lo = 0; while (lo < n && mon[lo] < m) lo++; let hi = lo; while (hi < n && mon[hi] === m) hi++;
      const zt = new Float64Array(hi); for (let i = 0; i < hi; i++) zt[i] = z0[i];
      for (const L of cfg) {
        const ids = CID[L], G = new Float64Array(NC[L]), H = new Float64Array(NC[L]); const la = L === "D" ? ld : lam;
        for (let i = 0; i < lo; i++) { const p = sg(zt[i]); G[ids[i]] += y[i] - p; H[ids[i]] += p * (1 - p); }
        for (let i = 0; i < hi; i++) zt[i] += G[ids[i]] / (H[ids[i]] + la);
      }
      for (let i = lo; i < hi; i++) gs[seas[i]] += ll(sg(z0[i]), y[i]) - ll(sg(zt[i]), y[i]);
    }
    const per = gs.map((g, s) => cnt[s] ? 1e4 * g / cnt[s] : NaN); const tot = 1e4 * gs.reduce((a, b) => a + b, 0) / cnt.reduce((a, b) => a + b, 0);
    res.push({ cfg, lam, ld, tot, per });
  }
  res.sort((a, b) => b.tot - a.tot);
  for (const r of res.slice(0, 12)) console.log(`REC|${PROP}|cfg=${r.cfg}|lam=${r.lam}|ld=${r.ld}|gain_x1e4=${r.tot.toFixed(1)}|per=${r.per.map(v => v.toFixed(1)).join("/")}`);
  const rob = res.filter(r => r.per.every(v => isNaN(v) || v > 0)).slice(0, 5);
  for (const r of rob) console.log(`REC|${PROP}|ROBUST|cfg=${r.cfg}|lam=${r.lam}|ld=${r.ld}|gain_x1e4=${r.tot.toFixed(1)}|per=${r.per.map(v => v.toFixed(1)).join("/")}`);
}
console.log("REC|DONE"); await sql.end();
