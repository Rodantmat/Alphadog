// NBA PROP-LINE PHASE - REBOUNDS-family study v1 (read-only). Fixed-coefficient grid (no refit), scored per season.
// z = logit(final_hp) + s*( a*logit P_NB(mu_variant) + b*fopp + e*fpool ),  s=+1 Over / -1 Under.
// mu variants: fP = EW rate x L10 minutes ; fR1_pw = fP mu x (expected both-team misses / player's recent-game misses)^pw
import postgres from "postgres";
const sql = postgres(process.env.DATABASE_URL, { max: 4, fetch_types: false, prepare: false, connect_timeout: 30 });
const PROP = process.env.ST_PROP || "rebounds", COL = process.env.ST_COL || "reb";
const FROM = process.env.ST_FROM || "2025-01-01", TO = process.env.ST_TO || "2026-12-03";
const K = +(process.env.ST_K || 15), HL = +(process.env.ST_HL || 40), K0 = 100;
const lg = x => Math.log(x / (1 - x)), sg = z => 1 / (1 + Math.exp(-z));
const clip = (p, a = 0.02, b = 0.98) => Math.min(b, Math.max(a, p));
const logs = await sql.unsafe(`SELECT nba_player_id::text pid, game_id::text gid, game_date::text d, team_id::text tid, "min"::float mn, ${COL === "PPFANTASY" ? "(pts+1.2*reb+1.5*ast+3*stl+3*blk-tov)" : COL === "NBAFANTASY" ? "nba_fantasy_pts" : COL}::float v, (fga-fgm)::float miss, fga::float fga, fgm::float fgm, fg3a::float fg3a, fg3m::float fg3m, fta::float fta, ftm::float ftm FROM nba_stats.player_game_log WHERE game_date >= '2023-10-01' AND "min" IS NOT NULL ORDER BY game_date, game_id`);
console.log(`TOV|load|logs=${logs.length}|prop=${PROP}`);
const byPlayer = new Map(), gameTeams = new Map(), teamGame = new Map();
for (const r of logs) {
  if (!byPlayer.has(r.pid)) byPlayer.set(r.pid, []); byPlayer.get(r.pid).push(r);
  const k = r.gid + "|" + r.tid; let t = teamGame.get(k);
  if (!t) { t = { gid: r.gid, tid: r.tid, d: r.d, v: 0, miss: 0, fga: 0, fgm: 0, fg3a: 0 }; teamGame.set(k, t); if (!gameTeams.has(r.gid)) gameTeams.set(r.gid, []); gameTeams.get(r.gid).push(r.tid); }
  t.v += r.v || 0; t.miss += r.miss || 0; t.fga += r.fga || 0; t.fgm += r.fgm || 0; t.fg3a += r.fg3a || 0;
}
const gamePool = new Map();
for (const [gid, ts] of gameTeams) gamePool.set(gid, ts.reduce((s, t) => s + teamGame.get(gid + "|" + t).miss, 0));
const teamHist = new Map();
for (const t of teamGame.values()) {
  const ts = gameTeams.get(t.gid); const opp = ts.find(x => x !== t.tid); const o = opp ? teamGame.get(t.gid + "|" + opp) : null;
  if (!teamHist.has(t.tid)) teamHist.set(t.tid, []);
  teamHist.get(t.tid).push({ d: t.d, own: t.v, forced: o ? o.v : null, miss: t.miss, fga: t.fga, fg3a: t.fg3a, fgm: t.fgm, ffgm: o ? o.fgm : null });
}
for (const a of teamHist.values()) a.sort((x, y) => x.d < y.d ? -1 : 1);
function upto(arr, d) { let lo = 0, hi = arr.length; while (lo < hi) { const m = (lo + hi) >> 1; if (arr[m].d < d) lo = m + 1; else hi = m; } return lo; }
const allTG = [...teamGame.values()].sort((a, b) => a.d < b.d ? -1 : 1);
const cumV = [], cumM = [], cum3 = []; { let s = 0, m = 0, f = 0, a3 = 0; for (let i = 0; i < allTG.length; i++) { s += allTG[i].v; m += allTG[i].miss; f += allTG[i].fga; a3 += allTG[i].fg3a; cumV.push(s / (i + 1)); cumM.push(m / (i + 1)); cum3.push(a3 / Math.max(f, 1)); } }
const POOLF = process.env.ST_POOL === "fgm";
const cumG = []; { let g = 0; for (let i = 0; i < allTG.length; i++) { g += allTG[i].fgm; cumG.push(g / (i + 1)); } }
const lgFgm = d => { const i = upto(allTG, d); return i > 50 ? cumG[i - 1] : 40; };
const lg3 = d => { const i = upto(allTG, d); return i > 50 ? cum3[i - 1] : 0.38; };
const lgAvg = d => { const i = upto(allTG, d); return i > 50 ? cumV[i - 1] : 44; };
const lgMiss = d => { const i = upto(allTG, d); return i > 50 ? cumM[i - 1] : 50; };
const TEXPR = { fga: "g.fga", fg3a: "g.fg3a", oreb: "g.oreb", fta: "g.fta", ftm: "g.ftm", personal_fouls: "g.pf", rebounds: "g.reb", assists: "g.ast", threes_made: "g.fg3m", dreb: "g.dreb", fgm: "g.fgm", points: "g.pts", pra: "g.pts+g.reb+g.ast", pts_reb: "g.pts+g.reb", pts_ast: "g.pts+g.ast", fantasy_score: "(g.pts+1.2*g.reb+1.5*g.ast+3*g.stl+3*g.blk-g.tov)" };
const rows = process.env.ST_TRUTH === "log" ? await sql.unsafe(`SELECT h.game_date::text d, h.player_id pid, h.game_id gid, h.line::float line, h.side, h.final_hp::float fhp,
    (CASE WHEN h.side='Over' THEN (${TEXPR[PROP]}) > h.line ELSE (${TEXPR[PROP]}) < h.line END)::int won
  FROM ${process.env.ST_BASE || "nba_score.final_hp_v2"} h JOIN nba_stats.player_game_log g ON g.nba_player_id::text=h.player_id::text AND g.game_date=h.game_date AND g."min" IS NOT NULL
  WHERE h.prop='${PROP}' AND h.game_date BETWEEN '${FROM}' AND '${TO}' AND h.final_hp IS NOT NULL AND (${TEXPR[PROP]}) <> h.line ORDER BY h.game_date`)
  : await sql.unsafe(`SELECT h.game_date::text d, h.player_id pid, h.game_id gid, h.line::float line, h.side, h.final_hp::float fhp, t.won::int won
  FROM nba_score.final_hp_v2 h JOIN nba_score.cal_truth t ON t.game_date=h.game_date AND t.player_id=h.player_id AND t.prop=h.prop AND t.line=h.line AND t.side=h.side
  WHERE h.prop='${PROP}' AND h.game_date BETWEEN '${FROM}' AND '${TO}' AND h.final_hp IS NOT NULL ORDER BY h.game_date`);
console.log(`TOV|load|eval_rows=${rows.length}`);
const nbOver = (mu, k, line) => { const kk = Math.floor(line); mu = Math.max(mu, 0.05); const p = k / (k + mu); let c = 0, pr = Math.pow(p, k); for (let i = 0; i <= kk; i++) { c += pr; pr *= (i + k) / (i + 1) * (1 - p); } return Math.min(0.99, Math.max(0.01, 1 - c)); };
const PW = [0, 0.5, 1];
function feats(r) {
  const H = byPlayer.get(r.pid); if (!H) return null;
  const i = upto(H, r.d); const h = H.slice(Math.max(0, i - 60), i).filter(x => x.mn > 0); if (h.length < 8) return null;
  const me = H.find(x => x.gid === r.gid); if (!me) return null;
  const n = h.length; let sw = 0, sm = 0;
  for (let j = 0; j < n; j++) { const w = Math.pow(0.5, (n - 1 - j) / HL); sw += w * h[j].v; sm += w * h[j].mn; }
  let tv = 0, tm = 0; for (const x of h) { tv += x.v; tm += x.mn; }
  const lgR = tm > 0 ? tv / tm : 0.2;
  const rate = (sw + lgR * K0) / (sm + K0);
  const last10 = h.slice(-10); const mn10raw = last10.reduce((s, x) => s + x.mn, 0) / last10.length;
  const mn10 = mn10raw * (+(process.env.ST_SHARE || 1)) * (mn10raw >= +(process.env.ST_SHTH || 26) ? 1 : +(process.env.ST_SHB || 1));
  const mu = rate * mn10;
  let mu3 = mu;
  { // T1 two-stage (threes): EW attempts per minute x L10 minutes x accuracy padded with PAD attempts at the league rate
    const hh = H.slice(Math.max(0, i - 150), i).filter(x => x.mn > 0); let att = 0, mk = 0; for (const x of hh) { att += x.fg3a || 0; mk += x.v || 0; }
    const PAD = +(process.env.ST_PAD || 240), LGA = +(process.env.ST_LGACC || 0.36);
    const acc = (mk + PAD * LGA) / (att + PAD);
    let sa = 0, sm2 = 0; for (let j = 0; j < n; j++) { const w = Math.pow(0.5, (n - 1 - j) / HL); sa += w * (h[j].fg3a || 0); sm2 += w * h[j].mn; }
    let ta = 0, tm2 = 0; for (const x of h) { ta += x.fg3a || 0; tm2 += x.mn; }
    const lgA = tm2 > 0 ? ta / tm2 : 0.1; const rate3 = (sa + lgA * K0) / (sm2 + K0);
    mu3 = rate3 * mn10 * acc;
  }
  let muP = mu;
  if (process.env.ST_POINTS === "1") { // P1 component model: 2*FGA*FG%pad + 3PA*3P%pad + FTA*FT%pad, each rate EW per minute, x L10 minutes
    const PADFG = +(process.env.ST_PADFG || 200), PADFT = +(process.env.ST_PADFT || 150), PAD3 = +(process.env.ST_PAD3 || 240);
    const hh = H.slice(Math.max(0, i - 150), i).filter(x => x.mn > 0); const S = f => hh.reduce((s, x) => s + (x[f] || 0), 0);
    const accFG = (S("fgm") + PADFG * 0.46) / (S("fga") + PADFG), acc3 = (S("fg3m") + PAD3 * 0.36) / (S("fg3a") + PAD3), accFT = (S("ftm") + PADFT * 0.78) / (S("fta") + PADFT);
    const ew = f => { let s = 0, m = 0; for (let j = 0; j < n; j++) { const w = Math.pow(0.5, (n - 1 - j) / HL); s += w * (h[j][f] || 0); m += w * h[j].mn; } let t = 0, tm = 0; for (const x of h) { t += x[f] || 0; tm += x.mn; } const lgr = tm > 0 ? t / tm : 0; return (s + lgr * K0) / (m + K0); };
    muP = mn10 * (2 * ew("fga") * accFG + ew("fg3a") * acc3 + ew("fta") * accFT);
  }
  const L = lgAvg(r.d);
  const ts = gameTeams.get(r.gid) || []; const opp = ts.find(x => x !== me.tid);
  let fopp = 0, fpool = 0, ownM = null, oppM = null, f3 = 0, fb2b = 0;
  if (teamHist.has(me.tid)) { const a = teamHist.get(me.tid); const k = upto(a, r.d); if (k > 0) fb2b = ((new Date(r.d) - new Date(a[k - 1].d)) / 864e5) <= 1.01 ? 1 : 0; }
  if (opp && teamHist.has(opp)) { const a = teamHist.get(opp); const k = upto(a, r.d); const w = a.slice(Math.max(0, k - 15), k);
    if (w.length >= 5) { const sf = w.reduce((s, x) => s + x.fga, 0), s3 = w.reduce((s, x) => s + x.fg3a, 0); if (sf > 0) f3 = (s3 / sf - lg3(r.d)) * 10; } const wf = w.map(x => x.forced).filter(x => x != null); if (wf.length >= 5) fopp = Math.log(wf.reduce((s, x) => s + x, 0) / wf.length / L); if (w.length >= 5) oppM = w.reduce((s, x) => s + (POOLF ? (x.ffgm || 0) : x.miss), 0) / w.length; }
  if (teamHist.has(me.tid)) { const a = teamHist.get(me.tid); const k = upto(a, r.d); const w = a.slice(Math.max(0, k - 15), k); if (w.length >= 5) ownM = w.reduce((s, x) => s + (POOLF ? x.fgm : x.miss), 0) / w.length; }
  let poolRatio = 1;
  if (ownM != null && oppM != null) {
    const poolExp = POOLF ? (ownM + oppM) / 2 : ownM + oppM;
    let ps = 0, pc = 0; for (const x of last10) { const g = POOLF ? (teamGame.get(x.gid + "|" + x.tid) || {}).fgm : gamePool.get(x.gid); if (g) { ps += g; pc++; } }
    if (pc >= 5) poolRatio = poolExp / (ps / pc);
    fpool = Math.log(poolExp / (POOLF ? lgFgm(r.d) : 2 * lgMiss(r.d)));
  }
  const out = { fopp, fpool, f3, fb2b };
  for (const pw of PW) out["fR1_" + pw] = lg(nbOver(mu * Math.pow(poolRatio, pw), K, r.line));
  out.fP = lg(nbOver(mu, K, r.line));
  out.fT1 = lg(nbOver(mu3, K, r.line));
  out.fPts1 = lg(nbOver(muP, K, r.line));
  return out;
}
const data = []; let miss = 0;
for (const r of rows) { const f = feats(r); if (!f) { miss++; continue; } const s = r.side === "Over" ? 1 : -1; data.push({ ...r, s, f, z0: lg(clip(r.fhp)), y: r.won, season: r.d < "2025-09-01" ? "2024-25" : r.d < "2026-09-01" ? "2025-26" : "2026-27" }); }
console.log(`TOV|load|usable=${data.length}|no_features=${miss}`);
const ll = (p, y) => { p = clip(p, 1e-4, 1 - 1e-4); return -(y * Math.log(p) + (1 - y) * Math.log(1 - p)); };
const AS = (process.env.ST_AS || "0,0.05,0.1,0.15,0.2,0.3").split(",").map(Number), BS = (process.env.ST_BS || "0,0.5,1").split(",").map(Number), ES = (process.env.ST_ES || "0,0.25,0.5,1").split(",").map(Number);
const KEYS = (process.env.ST_KEYS || "fP,fR1_0.5,fR1_1").split(",");
const HS = (process.env.ST_HS || "0").split(",").map(Number), GS = (process.env.ST_GS || "0").split(",").map(Number);
const SLS = (process.env.ST_SLS || "1").split(",").map(Number);
const grid = [];
for (const key of KEYS) for (const a of AS) for (const b of BS) for (const e of ES) for (const h3 of HS) for (const gb of GS) for (const sl of SLS) {
  const per = {}; const dec = []; let tot = 0, n = 0;
  for (const d of data) {
    const msk = process.env.ST_SIDE === "under" ? (d.s < 0 ? 1 : 0) : process.env.ST_SIDE === "over" ? (d.s > 0 ? 1 : 0) : 1;
    const z = d.z0 * sl + msk * d.s * (a * d.f[key] + b * d.f.fopp + e * d.f.fpool + h3 * d.f.f3 + gb * d.f.fb2b);
    const g = ll(sg(d.z0), d.y) - ll(sg(z), d.y);
    const p = sg(z); dec.push([p, d.y]); (per[d.season] = per[d.season] || [0, 0]); per[d.season][0] += g; per[d.season][1]++; tot += g; n++;
  }
  dec.sort((x, y) => y[0] - x[0]); const top = dec.slice(0, Math.floor(dec.length * 0.1)); const hit = top.reduce((s, x) => s + x[1], 0) / top.length;
  grid.push({ key, a, b, e, h3, gb, sl, gain: 1e4 * tot / n, per: Object.entries(per).sort().map(([s, v]) => `${s}:${(1e4 * v[0] / v[1]).toFixed(1)}`).join(","), hit, minseason: Math.min(...Object.values(per).map(v => v[0] / v[1])) * 1e4 });
}
grid.sort((x, y) => y.gain - x.gain);
for (const g of grid.slice(0, 40)) console.log(`TOV|GRID|${g.key}|a=${g.a}|b=${g.b}|e=${g.e}|h3=${g.h3}|gb=${g.gb}|sl=${g.sl}|gain_x1e4=${g.gain.toFixed(1)}|per_season=${g.per}|top10=${g.hit.toFixed(4)}`);
const robust = grid.filter(g => g.minseason > 0).slice(0, 15);
for (const g of robust) console.log(`TOV|ROBUST|${g.key}|a=${g.a}|b=${g.b}|e=${g.e}|gain_x1e4=${g.gain.toFixed(1)}|per_season=${g.per}|top10=${g.hit.toFixed(4)}`);
console.log("TOV|DONE");
await sql.end();
