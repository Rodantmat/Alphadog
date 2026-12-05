// NBA PROP-LINE PHASE - PLAYER PROFILE RESIDUAL study v1 (read-only). Fixed-coefficient grid (no refit), scored per season.
// Idea: a player's persistent bias of final_hp vs outcomes (stat-direction residual e = s*(y-p), s=+1 Over / -1 Under; per player-game mean over his legs)
//   F = sum(e over his last N prior graded player-games) / (n + k);   z = logit(final_hp) + s*c*F
// Strictly as-of: only games with game_date < d are in F. One formula for back data and live.
import postgres from "postgres";
const sql = postgres(process.env.DATABASE_URL, { max: 4, fetch_types: false, prepare: false, connect_timeout: 30 });
const PROP = process.env.ST_PROP || "points";
const FROM = process.env.ST_FROM || "2024-11-01", TO = process.env.ST_TO || "2026-12-03";
const lg = x => Math.log(x / (1 - x)), sg = z => 1 / (1 + Math.exp(-z));
const clip = (p, a = 0.02, b = 0.98) => Math.min(b, Math.max(a, p));
const rows = await sql.unsafe(`SELECT h.game_date::text d, h.player_id pid, h.final_hp::float fhp, h.side, t.won::int y
  FROM nba_score.final_hp_v2 h JOIN nba_score.cal_truth t ON t.game_date=h.game_date AND t.player_id=h.player_id AND t.prop=h.prop AND t.line=h.line AND t.side=h.side
  WHERE h.prop='${PROP}' AND h.game_date BETWEEN '${FROM}' AND '${TO}' AND h.final_hp IS NOT NULL ORDER BY h.game_date`);
console.log(`TOV|load|prop=${PROP}|rows=${rows.length}`);
const NS = (process.env.ST_NS || "20,40").split(",").map(Number), KS = (process.env.ST_KS || "5,10,20").split(",").map(Number), CS = (process.env.ST_CS || "0,1,2,4,6,8").split(",").map(Number);
// per date: group rows; features computed from history before the date; then history updated
const byDate = new Map(); for (const r of rows) { if (!byDate.has(r.d)) byDate.set(r.d, []); byDate.get(r.d).push(r); }
const hist = new Map(); // pid -> array of per-game mean residuals (chronological)
const data = [];
for (const d of [...byDate.keys()].sort()) {
  const rs = byDate.get(d);
  for (const r of rs) {
    const H = hist.get(r.pid) || [];
    const s = r.side === "Over" ? 1 : -1;
    const f = {};
    for (const N of NS) { const w = H.slice(-N); const sum = w.reduce((a, x) => a + x, 0); for (const k of KS) f[N + "_" + k] = sum / (w.length + k); }
    data.push({ s, z0: lg(clip(r.fhp)), y: r.y, f, nprev: H.length, season: d < "2025-09-01" ? "2024-25" : d < "2026-09-01" ? "2025-26" : "2026-27" });
  }
  const per = new Map();
  for (const r of rs) { const s = r.side === "Over" ? 1 : -1; const e = s * (r.y - r.fhp); const o = per.get(r.pid) || { sum: 0, n: 0 }; o.sum += e; o.n++; per.set(r.pid, o); }
  for (const [pid, o] of per) { if (!hist.has(pid)) hist.set(pid, []); hist.get(pid).push(o.sum / o.n); }
}
console.log(`TOV|load|usable=${data.length}|with_history=${data.filter(x => x.nprev >= 5).length}`);
const ll = (p, y) => { p = clip(p, 1e-4, 1 - 1e-4); return -(y * Math.log(p) + (1 - y) * Math.log(1 - p)); };
const grid = [];
for (const N of NS) for (const k of KS) for (const c of CS) {
  const per = {}; const dec = []; let tt = 0, n = 0;
  for (const x of data) {
    const z = x.z0 + x.s * c * x.f[N + "_" + k]; const g = ll(sg(x.z0), x.y) - ll(sg(z), x.y); dec.push([sg(z), x.y]);
    (per[x.season] = per[x.season] || [0, 0]); per[x.season][0] += g; per[x.season][1]++; tt += g; n++;
  }
  dec.sort((a, b) => b[0] - a[0]); const top = dec.slice(0, Math.floor(dec.length * 0.1)); const hit = top.reduce((a, x) => a + x[1], 0) / top.length;
  grid.push({ N, k, c, gain: 1e4 * tt / n, per: Object.entries(per).sort().map(([s, v]) => `${s}:${(1e4 * v[0] / v[1]).toFixed(1)}`).join(","), hit, minseason: Math.min(...Object.values(per).map(v => v[0] / v[1])) * 1e4 });
}
grid.sort((a, b) => b.gain - a.gain);
for (const g of grid.slice(0, 20)) console.log(`TOV|GRID|N=${g.N}|k=${g.k}|c=${g.c}|gain_x1e4=${g.gain.toFixed(1)}|per_season=${g.per}|top10=${g.hit.toFixed(4)}`);
for (const g of grid.filter(x => x.minseason > 0).slice(0, 10)) console.log(`TOV|ROBUST|N=${g.N}|k=${g.k}|c=${g.c}|gain_x1e4=${g.gain.toFixed(1)}|per_season=${g.per}|top10=${g.hit.toFixed(4)}`);
console.log("TOV|DONE");
await sql.end();
