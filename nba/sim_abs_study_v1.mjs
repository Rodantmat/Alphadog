// NBA PROP-LINE PHASE - TEAMMATE-ABSENCE study v1 (read-only). Fixed-coefficient grid (no refit), scored per season.
// z = logit(final_hp) + s*( c*fXN + m*fMN )   s=+1 Over / -1 Under
// fXN = sum over teammates listed Out (as-of 23:00Z game-day injury snapshot) of [mean stat X over last 15 apps x share of team's last 10 games he played] / team avg X
// fMN = same with minutes / 240.  Variants: W1 (Out only), W2 (Out + .75 Doubtful + .25 Questionable); S = scaled by player's own share of team X.
import postgres from "postgres";
const sql = postgres(process.env.DATABASE_URL, { max: 4, fetch_types: false, prepare: false, connect_timeout: 30 });
const PROP = process.env.ST_PROP || "points", COL = process.env.ST_COL || "pts";
const FROM = process.env.ST_FROM || "2025-01-01", TO = process.env.ST_TO || "2026-12-03";
const lg = x => Math.log(x / (1 - x)), sg = z => 1 / (1 + Math.exp(-z));
const clip = (p, a = 0.02, b = 0.98) => Math.min(b, Math.max(a, p));
const norm = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[.'’\-]/g, " ").replace(/\b(jr|sr|ii|iii|iv|v)\b/g, " ").replace(/[^a-z ]/g, " ").replace(/\s+/g, " ").trim();
const flip = s => { const i = s.indexOf(","); return i < 0 ? s : s.slice(i + 1).trim() + " " + s.slice(0, i).trim(); };
const logs = await sql.unsafe(`SELECT nba_player_id::text pid, game_id::text gid, game_date::text d, team_id::text tid, "min"::float mn, COALESCE(${COL},0)::float v FROM nba_stats.player_game_log WHERE game_date >= '2023-10-01' AND "min" IS NOT NULL ORDER BY game_date, game_id`);
console.log(`TOV|load|logs=${logs.length}|prop=${PROP}`);
const byPlayer = new Map(), teamGames = new Map(), teamTot = new Map(), appear = new Map();
for (const r of logs) {
  if (!byPlayer.has(r.pid)) byPlayer.set(r.pid, []); byPlayer.get(r.pid).push(r);
  const k = r.tid + "|" + r.gid; teamTot.set(k, (teamTot.get(k) || 0) + r.v);
  if (r.mn > 0) { if (!appear.has(r.pid)) appear.set(r.pid, new Set()); appear.get(r.pid).add(r.gid); }
  if (!teamGames.has(r.tid)) teamGames.set(r.tid, new Map()); teamGames.get(r.tid).set(r.gid, r.d);
}
const tgList = new Map(); for (const [t, m] of teamGames) tgList.set(t, [...m.entries()].map(([gid, d]) => ({ gid, d })).sort((a, b) => a.d < b.d ? -1 : 1));
function upto(arr, d) { let lo = 0, hi = arr.length; while (lo < hi) { const m = (lo + hi) >> 1; if (arr[m].d < d) lo = m + 1; else hi = m; } return lo; }
const nm = await sql.unsafe(`SELECT nba_player_id::text pid, full_name display_name, '' norm_name FROM nba_ref.players WHERE nba_player_id IS NOT NULL UNION SELECT nba_player_id::text, alias_value, '' FROM nba_ref.player_aliases WHERE nba_player_id IS NOT NULL AND alias_value IS NOT NULL`);
const nameIdx = new Map(); for (const r of nm) { for (const k of [norm(r.display_name || ""), norm(r.norm_name || "")]) if (k) nameIdx.set(k, r.pid); }
console.log(`TOV|load|names=${nameIdx.size}`);
const inj = await sql.unsafe(`SELECT game_date::text d, team, snapshot_ts::text ts, player_name, status FROM nba_daily.injury_report_snapshots WHERE game_date >= '2024-10-01' AND status IN ('Out','Doubtful','Questionable','Probable','Available') ORDER BY game_date, team, snapshot_ts`);
const absByDate = new Map(); let tot = 0, hit = 0;
{
  const grp = new Map();
  for (const r of inj) { const cut = r.d + " 23:00:00+00"; if (r.ts > cut) continue; const k = r.d + "|" + r.team; let g = grp.get(k); if (!g || r.ts > g.ts) { g = { ts: r.ts, d: r.d, rows: [] }; grp.set(k, g); } if (r.ts === g.ts) g.rows.push(r); }
  for (const g of grp.values()) for (const r of g.rows) {
    const w1 = r.status === "Out" ? 1 : 0, w2 = r.status === "Out" ? 1 : r.status === "Doubtful" ? 0.75 : r.status === "Questionable" ? 0.25 : 0;
    if (!w2) continue; tot++;
    const pid = nameIdx.get(norm(flip(r.player_name))); if (!pid) continue; hit++;
    if (!absByDate.has(g.d)) absByDate.set(g.d, []); absByDate.get(g.d).push({ pid, w1, w2 });
  }
}
console.log(`TOV|load|abs_rows=${tot}|matched=${hit}|rate=${(hit / Math.max(1, tot)).toFixed(3)}`);
const rows = await sql.unsafe(`SELECT h.game_date::text d, h.player_id pid, h.game_id gid, h.line::float line, h.side, h.final_hp::float fhp, t.won::int won, pl.nba_player_id::text npid
  FROM nba_score.final_hp_v2 h JOIN nba_score.cal_truth t ON t.game_date=h.game_date AND t.player_id=h.player_id AND t.prop=h.prop AND t.line=h.line AND t.side=h.side
  LEFT JOIN nba_ref.players pl ON pl.player_id=h.player_id
  WHERE h.prop='${PROP}' AND h.game_date BETWEEN '${FROM}' AND '${TO}' AND h.final_hp IS NOT NULL ORDER BY h.game_date`);
console.log(`TOV|load|eval_rows=${rows.length}`);
function meanLast(pid, d, key, n = 15) { const H = byPlayer.get(pid); if (!H) return null; const i = upto(H, d); const h = H.slice(Math.max(0, i - n), i).filter(x => x.mn > 0); if (h.length < 8) return null; return h.reduce((s, x) => s + x[key], 0) / h.length; }
const cache = new Map();
function feats(r) {
  const pid = r.npid || r.pid; const H = byPlayer.get(pid); if (!H) return null;
  const i = upto(H, r.d); if (i < 8) return null; const tid = H[i - 1].tid;
  const ck = r.d + "|" + pid; if (cache.has(ck)) return cache.get(ck);
  const tg = tgList.get(tid); const k = upto(tg, r.d); const last10 = tg.slice(Math.max(0, k - 10), k); const last15 = tg.slice(Math.max(0, k - 15), k);
  if (last10.length < 6) { cache.set(ck, null); return null; }
  const teamX = last15.reduce((s, g) => s + (teamTot.get(tid + "|" + g.gid) || 0), 0) / last15.length;
  const own = meanLast(pid, r.d, "v"); if (own == null || !(teamX > 0)) { cache.set(ck, null); return null; }
  const share = own / teamX;
  const out = { fXN1: 0, fXN2: 0, fMN1: 0, fMN2: 0, fXA1: 0, fXA2: 0, share };
  for (const a of absByDate.get(r.d) || []) {
    if (a.pid === pid) continue; const Q = byPlayer.get(a.pid); if (!Q) continue; const qi = upto(Q, r.d); if (qi < 8 || Q[qi - 1].tid !== tid) continue;
    const qx = meanLast(a.pid, r.d, "v"), qm = meanLast(a.pid, r.d, "mn"); if (qx == null) continue;
    const ap = appear.get(a.pid); const pres = last10.filter(g => ap && ap.has(g.gid)).length / last10.length;
    out.fXN1 += a.w1 * qx * pres / teamX; out.fXN2 += a.w2 * qx * pres / teamX; out.fMN1 += a.w1 * qm * pres / 240; out.fMN2 += a.w2 * qm * pres / 240;
    out.fXA1 += a.w1 * qx / teamX; out.fXA2 += a.w2 * qx / teamX;
  }
  cache.set(ck, out); return out;
}
const data = []; let miss = 0;
for (const r of rows) { const f = feats(r); if (!f) { miss++; continue; } const s = r.side === "Over" ? 1 : -1; data.push({ ...r, s, f, z0: lg(clip(r.fhp)), y: r.won, season: r.d < "2025-09-01" ? "2024-25" : r.d < "2026-09-01" ? "2025-26" : "2026-27" }); }
console.log(`TOV|load|usable=${data.length}|no_features=${miss}|with_absent=${data.filter(d => d.f.fXN2 > 0).length}`);
const ll = (p, y) => { p = clip(p, 1e-4, 1 - 1e-4); return -(y * Math.log(p) + (1 - y) * Math.log(1 - p)); };
const CS = (process.env.ST_CS || "-2,-1,0,1,2,3,4,6").split(",").map(Number), MS = (process.env.ST_MS || "-2,0,2,4,6").split(",").map(Number);
const KEYS = (process.env.ST_KEYS || "1,2").split(","), MODES = (process.env.ST_MODES || "N,NS,A").split(",");
const grid = [];
for (const v of KEYS) for (const mode of MODES) for (const c of CS) for (const m of MS) {
  const per = {}; const dec = []; let tt = 0, n = 0;
  for (const d of data) {
    let fx = mode === "A" ? d.f["fXA" + v] : d.f["fXN" + v]; if (mode === "NS") fx *= Math.min(3, d.f.share * 5);
    const z = d.z0 + d.s * (c * fx + m * d.f["fMN" + v]);
    const g = ll(sg(d.z0), d.y) - ll(sg(z), d.y); const p = sg(z); dec.push([p, d.y]);
    (per[d.season] = per[d.season] || [0, 0]); per[d.season][0] += g; per[d.season][1]++; tt += g; n++;
  }
  dec.sort((x, y) => y[0] - x[0]); const top = dec.slice(0, Math.floor(dec.length * 0.1)); const hit10 = top.reduce((s, x) => s + x[1], 0) / top.length;
  grid.push({ v, mode, c, m, gain: 1e4 * tt / n, per: Object.entries(per).sort().map(([s, x]) => `${s}:${(1e4 * x[0] / x[1]).toFixed(1)}`).join(","), hit: hit10, minseason: Math.min(...Object.values(per).map(x => x[0] / x[1])) * 1e4 });
}
grid.sort((x, y) => y.gain - x.gain);
for (const g of grid.slice(0, 30)) console.log(`TOV|GRID|v=${g.v}|mode=${g.mode}|c=${g.c}|m=${g.m}|gain_x1e4=${g.gain.toFixed(1)}|per_season=${g.per}|top10=${g.hit.toFixed(4)}`);
for (const g of grid.filter(x => x.minseason > 0).slice(0, 15)) console.log(`TOV|ROBUST|v=${g.v}|mode=${g.mode}|c=${g.c}|m=${g.m}|gain_x1e4=${g.gain.toFixed(1)}|per_season=${g.per}|top10=${g.hit.toFixed(4)}`);
console.log("TOV|DONE");
await sql.end();
