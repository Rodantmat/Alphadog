// NBA PROP-LINE PHASE - DOUBLE_DOUBLE study v1 (read-only). Fixed-coefficient grid (no refit).
// pdd = P(at least two of pts>=10, reb>=10, ast>=10) from independent NB(mu_i, k_i); mu_i = EW per-minute rate x mean L10 minutes (as-of).
// z = logit(final_hp) + s*( a*logit(pdd) + d )   s=+1 Over(yes) / -1 Under
import postgres from "postgres";
const sql = postgres(process.env.DATABASE_URL, { max: 4, fetch_types: false, prepare: false, connect_timeout: 30 });
const PROP = process.env.ST_PROP || "double_double";
const FROM = process.env.ST_FROM || "2024-11-01", TO = process.env.ST_TO || "2026-12-03";
const HL = +(process.env.ST_HL || 40), K0 = 100;
const KP = +(process.env.ST_KP || 15), KR = +(process.env.ST_KR || 15), KA = +(process.env.ST_KA || 10);
const lg = x => Math.log(x / (1 - x)), sg = z => 1 / (1 + Math.exp(-z));
const clip = (p, a = 0.02, b = 0.98) => Math.min(b, Math.max(a, p));
const logs = await sql.unsafe(`SELECT nba_player_id::text pid, game_date::text d, "min"::float mn, COALESCE(pts,0)::float pts, COALESCE(reb,0)::float reb, COALESCE(ast,0)::float ast FROM nba_stats.player_game_log WHERE game_date >= '2023-10-01' AND "min" IS NOT NULL ORDER BY game_date, game_id`);
const byPlayer = new Map(); for (const r of logs) { if (!byPlayer.has(r.pid)) byPlayer.set(r.pid, []); byPlayer.get(r.pid).push(r); }
function upto(arr, d) { let lo = 0, hi = arr.length; while (lo < hi) { const m = (lo + hi) >> 1; if (arr[m].d < d) lo = m + 1; else hi = m; } return lo; }
const rows = await sql.unsafe(`SELECT h.game_date::text d, h.player_id pid, h.final_hp::float fhp, h.side, t.won::int y, pl.nba_player_id::text npid
  FROM nba_score.final_hp_v2 h JOIN nba_score.cal_truth t ON t.game_date=h.game_date AND t.player_id=h.player_id AND t.prop=h.prop AND t.line=h.line AND t.side=h.side
  LEFT JOIN nba_ref.players pl ON pl.player_id=h.player_id
  WHERE h.prop='${PROP}' AND h.game_date BETWEEN '${FROM}' AND '${TO}' AND h.final_hp IS NOT NULL ORDER BY h.game_date`);
console.log(`TOV|load|prop=${PROP}|rows=${rows.length}`);
const nbGE10 = (mu, k) => { mu = Math.max(mu, 0.05); const p = k / (k + mu); let c = 0, pr = Math.pow(p, k); for (let i = 0; i <= 9; i++) { c += pr; pr *= (i + k) / (i + 1) * (1 - p); } return Math.min(0.995, Math.max(0.001, 1 - c)); };
function rate(h, key, mn10) { const n = h.length; let sw = 0, sm = 0, tv = 0, tm = 0; for (let j = 0; j < n; j++) { const w = Math.pow(0.5, (n - 1 - j) / HL); sw += w * h[j][key]; sm += w * h[j].mn; tv += h[j][key]; tm += h[j].mn; } const lgR = tm > 0 ? tv / tm : 0.2; return ((sw + lgR * K0) / (sm + K0)) * mn10; }
const data = []; let miss = 0;
for (const r of rows) {
  const H = byPlayer.get(r.npid || r.pid); if (!H) { miss++; continue; }
  const i = upto(H, r.d); const h = H.slice(Math.max(0, i - 60), i).filter(x => x.mn > 0); if (h.length < 8) { miss++; continue; }
  const l10 = h.slice(-10); const mn10 = l10.reduce((s, x) => s + x.mn, 0) / l10.length;
  const p1 = nbGE10(rate(h, "pts", mn10), KP), p2 = nbGE10(rate(h, "reb", mn10), KR), p3 = nbGE10(rate(h, "ast", mn10), KA);
  const pdd = p1 * p2 + p1 * p3 + p2 * p3 - 2 * p1 * p2 * p3;
  data.push({ s: r.side === "Over" ? 1 : -1, z0: lg(clip(r.fhp)), y: r.y, fpd: lg(clip(pdd, 0.005, 0.995)), season: r.d < "2025-09-01" ? "2024-25" : r.d < "2026-09-01" ? "2025-26" : "2026-27" });
}
console.log(`TOV|load|usable=${data.length}|no_features=${miss}`);
const ll = (p, y) => { p = clip(p, 1e-4, 1 - 1e-4); return -(y * Math.log(p) + (1 - y) * Math.log(1 - p)); };
const AS = (process.env.ST_AS || "0,0.05,0.1,0.2,0.3,0.5").split(",").map(Number), DS = (process.env.ST_DS || "-0.3,-0.2,-0.1,0,0.1").split(",").map(Number);
const grid = [];
for (const a of AS) for (const dd of DS) {
  const per = {}; const dec = []; let tt = 0, n = 0;
  for (const x of data) { const z = x.z0 + x.s * (a * x.fpd + dd); const g = ll(sg(x.z0), x.y) - ll(sg(z), x.y); dec.push([sg(z), x.y]); (per[x.season] = per[x.season] || [0, 0]); per[x.season][0] += g; per[x.season][1]++; tt += g; n++; }
  dec.sort((p, q) => q[0] - p[0]); const top = dec.slice(0, Math.floor(dec.length * 0.1)); const hit = top.reduce((s, x) => s + x[1], 0) / top.length;
  grid.push({ a, dd, gain: 1e4 * tt / n, per: Object.entries(per).sort().map(([s, v]) => `${s}:${(1e4 * v[0] / v[1]).toFixed(1)}`).join(","), hit });
}
grid.sort((p, q) => q.gain - p.gain);
for (const g of grid.slice(0, 15)) console.log(`TOV|GRID|a=${g.a}|d=${g.dd}|gain_x1e4=${g.gain.toFixed(1)}|per_season=${g.per}|top10=${g.hit.toFixed(4)}`);
console.log("TOV|DONE");
await sql.end();
