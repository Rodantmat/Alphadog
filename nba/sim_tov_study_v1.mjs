// NBA PROP-LINE PHASE - STUDY 1: TURNOVERS - test harness v1 (read-only).
// Walk-forward (monthly, as-of) test of candidate layers on top of the live final_hp for turnovers.
// Each candidate = logistic layer  won ~ sigmoid(a_side*s + b*logit(final_hp) + sum c_k * s * f_k)  fit on every row BEFORE the month, scored on the month.
// Features are over-direction (positive raises P(over)); s=+1 Over, -1 Under. Output: TOV|cand|...
import postgres from "postgres";
const sql = postgres(process.env.DATABASE_URL, { max: 4, fetch_types: false, prepare: false, connect_timeout: 30 });
const PROP = process.env.ST_PROP || "turnovers", COL = process.env.ST_COL || "tov";
const FROM = process.env.ST_FROM || "2025-01-01", TO = process.env.ST_TO || "2026-12-03";
const lg = x => Math.log(x / (1 - x)), sg = z => 1 / (1 + Math.exp(-z));
const clip = (p, a = 0.02, b = 0.98) => Math.min(b, Math.max(a, p));

// ---------- data ----------
const logs = await sql.unsafe(`SELECT nba_player_id::text pid, game_id::text gid, game_date::text d, team_id::text tid, matchup, "min"::float mn, ${COL}::float v, ast::float ast, fga::float fga, fta::float fta FROM nba_stats.player_game_log WHERE game_date >= '2023-10-01' AND "min" IS NOT NULL ORDER BY game_date, game_id`);
console.log(`TOV|load|logs=${logs.length}`);
const byPlayer = new Map(), gameTeams = new Map(), teamGame = new Map();
for (const r of logs) {
  r.d = r.d.slice(0, 10);
  if (!byPlayer.has(r.pid)) byPlayer.set(r.pid, []);
  byPlayer.get(r.pid).push(r);
  const k = r.gid + "|" + r.tid; let t = teamGame.get(k);
  if (!t) { t = { gid: r.gid, tid: r.tid, d: r.d, v: 0 }; teamGame.set(k, t); if (!gameTeams.has(r.gid)) gameTeams.set(r.gid, []); gameTeams.get(r.gid).push(r.tid); }
  t.v += r.v || 0;
}
const teamHist = new Map();
for (const t of teamGame.values()) {
  const ts = gameTeams.get(t.gid); const opp = ts.find(x => x !== t.tid); const o = opp ? teamGame.get(t.gid + "|" + opp) : null;
  if (!teamHist.has(t.tid)) teamHist.set(t.tid, []);
  teamHist.get(t.tid).push({ d: t.d, own: t.v, forced: o ? o.v : null });
}
for (const a of teamHist.values()) a.sort((x, y) => x.d < y.d ? -1 : 1);
function upto(arr, d) { let lo = 0, hi = arr.length; while (lo < hi) { const m = (lo + hi) >> 1; if (arr[m].d < d) lo = m + 1; else hi = m; } return lo; }
const allTG = [...teamGame.values()].sort((a, b) => a.d < b.d ? -1 : 1);
const cum = []; { let s = 0; for (let i = 0; i < allTG.length; i++) { s += allTG[i].v; cum.push(s / (i + 1)); } }
function lgAvg(d) { const i = upto(allTG, d); return i > 50 ? cum[i - 1] : 13.5; }

const CAL = new Map((await sql.unsafe(`SELECT game_id gid, home_team_id home, away_team_id away FROM nba_calendar.games`)).map(g => [g.gid, g]));
console.log(`TOV|load|calendar_games=${CAL.size}`);
const rows = await sql.unsafe(`SELECT h.game_date::text d, h.player_id pid, h.game_id gid, h.line::float line, h.side, h.final_hp::float fhp, h.baseline_hp::float bhp, t.won::int won
  FROM nba_score.final_hp_v2 h JOIN nba_score.cal_truth t ON t.game_date=h.game_date AND t.player_id=h.player_id AND t.prop=h.prop AND t.line=h.line AND t.side=h.side
  WHERE h.prop='${PROP}' AND h.game_date BETWEEN '${FROM}' AND '${TO}' AND h.final_hp IS NOT NULL AND h.baseline_hp IS NOT NULL ORDER BY h.game_date`);
rows.forEach(r => { r.d = r.d.slice(0, 10); });
console.log(`TOV|load|eval_rows=${rows.length}`);

// ---------- features ----------
const pois_over = (mu, line) => { const k = Math.floor(line); let c = 0, p = Math.exp(-mu); for (let i = 0; i <= k; i++) { c += p; p *= mu / (i + 1); } return 1 - c; };
const HL = 20, K0 = 100;
const LGR = (() => { let a = 0, b = 0; for (const r of logs) if (r.mn > 0) { a += r.v || 0; b += r.mn; } return a / b; })();
console.log(`TOV|load|league_rate_per_min=${LGR.toFixed(4)}|prop=${PROP}`);
function feats(r) {
  const H = byPlayer.get(r.pid); if (!H) return null;
  const i = upto(H, r.d); const h = H.slice(Math.max(0, i - 60), i).filter(x => x.mn > 0); if (h.length < 8) return null;
  // SAME RULE LIVE AND BACK: team = the team of the player's latest game before the date; opponent from the calendar (works for tonight's games, which have no box score yet)
  const cg = CAL.get(r.gid); const lastTid = h[h.length - 1].tid;
  const me = cg && (cg.home === lastTid || cg.away === lastTid) ? { tid: lastTid, matchup: cg.home === lastTid ? "vs." : "@", oppTid: cg.home === lastTid ? cg.away : cg.home } : null;
  const n = h.length; let sw = 0, sm = 0;
  for (let j = 0; j < n; j++) { const w = Math.pow(0.5, (n - 1 - j) / HL); sw += w * h[j].v; sm += w * h[j].mn; }
  const lgR = 0.0385; const rate = (sw + lgR * K0) / (sm + K0);
  const last = (k, f) => { const a = h.slice(-k); return a.reduce((s, x) => s + f(x), 0) / a.length; };
  const mn10 = last(10, x => x.mn), mn3 = last(3, x => x.mn), mn30 = last(30, x => x.mn);
  const v5 = last(5, x => x.v), v10 = last(10, x => x.v), v30 = last(30, x => x.v);
  const muEW = rate * mn10, mu10 = v10, mu30 = v30;
  const ast36 = last(30, x => x.ast) / Math.max(mn30, 5) * 36, use36 = last(30, x => x.fga + 0.44 * x.fta + x.v) / Math.max(mn30, 5) * 36;
  let fopp = 0, fown = 0, fhome = 0, fb2b = 0;
  if (me) {
    const opp = me.oppTid;
    const L = lgAvg(r.d);
    if (opp && teamHist.has(opp)) { const a = teamHist.get(opp); const k = upto(a, r.d); const w = a.slice(Math.max(0, k - 15), k).map(x => x.forced).filter(x => x != null); if (w.length >= 5) fopp = Math.log((w.reduce((s, x) => s + x, 0) / w.length) / L); }
    if (teamHist.has(me.tid)) { const a = teamHist.get(me.tid); const k = upto(a, r.d); const w = a.slice(Math.max(0, k - 15), k); if (w.length >= 5) fown = Math.log((w.reduce((s, x) => s + x.own, 0) / w.length) / L);
      if (k > 0) { const lastd = new Date(a[k - 1].d), cd = new Date(r.d); fb2b = ((cd - lastd) / 864e5) <= 1.01 ? 1 : 0; } }
    fhome = /vs\./.test(me.matchup || "") ? 1 : 0;
  }
  const pP = clip(pois_over(Math.max(muEW, 0.05), r.line), 0.01, 0.99);
  const pP10 = clip(pois_over(Math.max(mu10, 0.05), r.line), 0.01, 0.99);
  const pP30 = clip(pois_over(Math.max(mu30, 0.05), r.line), 0.01, 0.99);
  const rateAt = (hl, k0, lgr = 0.0385) => { let a = 0, b = 0; for (let j = 0; j < n; j++) { const w = Math.pow(0.5, (n - 1 - j) / hl); a += w * h[j].v; b += w * h[j].mn; } return (a + lgr * k0) / (b + k0); };
  const pv = (mu) => lg(clip(pois_over(Math.max(mu, 0.05), r.line), 0.01, 0.99));
  const mn5 = last(5, x => x.mn), mn20 = last(20, x => x.mn);
  // negative-binomial style overdispersion: mix Poisson over a Gamma(k) rate (k=8 ~ 12% extra variance)
  const nbOver = (mu, k) => { const kk = Math.floor(r.line); const p = k / (k + mu); let c = 0, pr = Math.pow(p, k); for (let i = 0; i <= kk; i++) { c += pr; pr *= (i + k) / (i + 1) * (1 - p); } return 1 - c; };
  const pvn = (mu, k) => lg(clip(nbOver(Math.max(mu, 0.05), k), 0.01, 0.99));
  const KD = +(process.env.ST_K || 40);
  return {
    fK40: pvn(rateAt(40, 100, LGR) * mn10, KD), fK80: pvn(rateAt(80, 100, LGR) * mn10, KD), fK20: pvn(rateAt(20, 100, LGR) * mn10, KD),
    fPh10: pv(rateAt(10, 100) * mn10), fPh40: pv(rateAt(40, 100) * mn10), fPh80: pv(rateAt(80, 100) * mn10),
    fPk50: pv(rateAt(20, 50) * mn10), fPk200: pv(rateAt(20, 200) * mn10),
    fPm5: pv(rate * mn5), fPm20: pv(rate * mn20), fPm30: pv(rate * mn30),
    fNB8: pvn(muEW, 8), fNB20: pvn(muEW, 20), fNB40: pvn(muEW, 40),
    fP: lg(pP), fP10: lg(pP10), fP30: lg(pP30),
    fform: (v5 - v30) / Math.sqrt(mu30 + 0.3), fform10: (v10 - v30) / Math.sqrt(mu30 + 0.3),
    fopp, fown, fmin: (mn3 - mn10) / 8, fmin30: (mn10 - mn30) / 8,
    fgap: (muEW - r.line) / Math.sqrt(muEW + 0.3), fhome, fb2b,
    fast: (ast36 - 4) / 4, fuse: (use36 - 18) / 8,
  };
}
const data = [];
let miss = 0;
for (const r of rows) { const f = feats(r); if (!f) { miss++; continue; } const s = r.side === "Over" ? 1 : -1; data.push({ ...r, s, f, z0: lg(clip(r.fhp)), zb: lg(clip(r.bhp)), y: r.won, m: r.d.slice(0, 7), season: r.d < "2025-09-01" ? "2024-25" : r.d < "2026-09-01" ? "2025-26" : "2026-27" }); }
console.log(`TOV|load|usable=${data.length}|no_features=${miss}`);

// ---------- logistic ridge ----------
function fit(X, y, lam) {
  const d = X[0].length; let w = new Array(d).fill(0); w[1] = 1;
  for (let it = 0; it < 25; it++) {
    const g = new Array(d).fill(0), Hs = Array.from({ length: d }, () => new Array(d).fill(0));
    for (let i = 0; i < X.length; i++) {
      let z = 0; for (let j = 0; j < d; j++) z += w[j] * X[i][j]; const p = sg(z), e = p - y[i], q = Math.max(p * (1 - p), 1e-6);
      for (let j = 0; j < d; j++) { g[j] += e * X[i][j]; for (let k = 0; k <= j; k++) Hs[j][k] += q * X[i][j] * X[i][k]; }
    }
    for (let j = 0; j < d; j++) { for (let k = 0; k < j; k++) Hs[k][j] = Hs[j][k]; if (j >= 2) { g[j] += lam * w[j]; Hs[j][j] += lam; } else if (j === 1) { g[j] += 1 * (w[j] - 1); Hs[j][j] += 1; } Hs[j][j] += 1e-6; }
    const A = Hs.map((row, i) => [...row, g[i]]);
    for (let c = 0; c < d; c++) { let pv = c; for (let r2 = c + 1; r2 < d; r2++) if (Math.abs(A[r2][c]) > Math.abs(A[pv][c])) pv = r2; [A[c], A[pv]] = [A[pv], A[c]]; const dv = A[c][c]; for (let k = c; k <= d; k++) A[c][k] /= dv; for (let r2 = 0; r2 < d; r2++) if (r2 !== c) { const fct = A[r2][c]; for (let k = c; k <= d; k++) A[r2][k] -= fct * A[c][k]; } }
    let mx = 0; for (let j = 0; j < d; j++) { w[j] -= A[j][d]; mx = Math.max(mx, Math.abs(A[j][d])); }
    if (mx < 1e-6) break;
  }
  return w;
}
const ll = (p, y) => -(y * Math.log(clip(p, 1e-4, 1 - 1e-4)) + (1 - y) * Math.log(1 - clip(p, 1e-4, 1 - 1e-4)));
const months = [...new Set(data.map(d => d.m))].sort();
const V = process.env.ST_SET || "v2";
const CANDS = V === "skip" ? {} : V === "v2" ? {
  ctrl: [], P: ["fP"], P_opp: ["fP", "fopp"],
  Ph10: ["fPh10", "fopp"], Ph40: ["fPh40", "fopp"], Ph80: ["fPh80", "fopp"], Pk50: ["fPk50", "fopp"], Pk200: ["fPk200", "fopp"],
  Pm5: ["fPm5", "fopp"], Pm20: ["fPm20", "fopp"], Pm30: ["fPm30", "fopp"],
  NB8: ["fNB8", "fopp"], NB20: ["fNB20", "fopp"], NB40: ["fNB40", "fopp"],
  P_opp_o_u: ["fP:o", "fP:u", "fopp:o", "fopp:u"],
  P_opp_gap: ["fP", "fopp", "fgap"], P_opp_ph: ["fP", "fPh10", "fPh80", "fopp"], P_opp_pm: ["fP", "fPm5", "fPm30", "fopp"],
  noz_P_opp: ["fP", "fopp"], noz_Ph40_opp_own: ["fPh40", "fopp", "fown"], noz_NB20_opp: ["fNB20", "fopp"],
  P_opp_own_form_min: ["fP", "fopp", "fown", "fform", "fmin"],
} : {
  base: [],
  P: ["fP"], P10: ["fP10"], P30: ["fP30"], form5: ["fform"], form10: ["fform10"], opp: ["fopp"], own: ["fown"], min3: ["fmin"], min30: ["fmin30"],
  gap: ["fgap"], home: ["fhome"], b2b: ["fb2b"], ast: ["fast"], use: ["fuse"],
  P_opp: ["fP", "fopp"], P_form: ["fP", "fform"], P_opp_own: ["fP", "fopp", "fown"], P_min: ["fP", "fmin"],
  opp_own: ["fopp", "fown"], opp_own_min: ["fopp", "fown", "fmin"], form_opp_min: ["fform", "fopp", "fmin"],
  P_opp_own_min: ["fP", "fopp", "fown", "fmin"], P_opp_own_min_form: ["fP", "fopp", "fown", "fmin", "fform"],
  role: ["fast", "fuse"], P_role: ["fP", "fast", "fuse"],
  all: ["fP", "fP10", "fform", "fopp", "fown", "fmin", "fgap", "fhome", "fb2b", "fast", "fuse"],
};
const LAM = +(process.env.ST_LAM || 30);
for (const [name, ks] of Object.entries(CANDS)) {
  const acc = { n: 0, llb: 0, llc: 0, per: {}, dec: [] };
  for (const m of months) {
    const tr = data.filter(d => d.m < m), te = data.filter(d => d.m === m);
    if (tr.length < 3000 || !te.length) continue;
    const noz = name.startsWith("noz_");
    const val = (d, k) => { if (k.endsWith(":o")) return d.s === 1 ? d.f[k.slice(0, -2)] : 0; if (k.endsWith(":u")) return d.s === -1 ? -d.f[k.slice(0, -2)] : 0; return d.s * d.f[k]; };
    const mk = d => [d.s, noz ? 0 : d.z0, ...ks.map(k => val(d, k))];
    const w = fit(tr.map(mk), tr.map(d => d.y), LAM);
    for (const d of te) {
      const x = mk(d); let z = 0; for (let j = 0; j < x.length; j++) z += w[j] * x[j]; const p = sg(z), pb = clip(d.fhp);
      acc.n++; acc.llb += ll(pb, d.y); acc.llc += ll(p, d.y);
      const a = acc.per[d.season] || (acc.per[d.season] = { n: 0, b: 0, c: 0 }); a.n++; a.b += ll(pb, d.y); a.c += ll(p, d.y);
      acc.dec.push({ p, pb, y: d.y });
    }
  }
  const pick = key => { const a = [...acc.dec].sort((x, y) => y[key] - x[key]).slice(0, Math.floor(acc.dec.length / 10)); return a.reduce((s, x) => s + x.y, 0) / a.length; };
  const per = Object.entries(acc.per).map(([k, v]) => `${k}:${(1e4 * (v.b - v.c) / v.n).toFixed(1)}`).join(",");
  console.log(`TOV|${name}|n=${acc.n}|ll_base=${(acc.llb / acc.n).toFixed(5)}|ll_cand=${(acc.llc / acc.n).toFixed(5)}|gain_x1e4=${(1e4 * (acc.llb - acc.llc) / acc.n).toFixed(1)}|per_season_gain_x1e4=${per}|top10_hit_cand=${pick("p").toFixed(4)}|top10_hit_base=${pick("pb").toFixed(4)}`);
}
// ---------- v3: FIXED-coefficient grid (no refit; one formula) z = z0 + s*(a*fPx + b*fopp + c*fown) ; scored per season out-of-sample ----------
if (process.env.ST_GRID !== "0") {
  const keys = process.env.ST_KEYS ? process.env.ST_KEYS.split(",") : ["fP", "fPh40", "fPh80", "fNB20"];
  const gridRows = [];
  for (const pk of keys) for (const a of (process.env.ST_AS ? process.env.ST_AS.split(",").map(Number) : [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7])) for (const b of (process.env.ST_BS ? process.env.ST_BS.split(",").map(Number) : [0, 0.5, 1, 2, 3])) for (const c of (process.env.ST_CS ? process.env.ST_CS.split(",").map(Number) : [0, 1])) {
    const per = {}; const dec = [];
    for (const d of data) {
      if (d.m < "2025-01") continue;
      const z = d.z0 + d.s * (a * d.f[pk] + b * d.f.fopp + c * d.f.fown); const p = sg(z), pb = clip(d.fhp);
      const x = per[d.season] || (per[d.season] = { n: 0, b: 0, c: 0 }); x.n++; x.b += ll(pb, d.y); x.c += ll(p, d.y); dec.push({ p, y: d.y });
    }
    const top = [...dec].sort((x, y) => y.p - x.p).slice(0, Math.floor(dec.length / 10)); const hit = top.reduce((s, x) => s + x.y, 0) / top.length;
    const g = Object.entries(per).map(([k, v]) => `${k}:${(1e4 * (v.b - v.c) / v.n).toFixed(1)}`).join(",");
    const tot = Object.values(per).reduce((s, v) => s + (v.b - v.c), 0) / Object.values(per).reduce((s, v) => s + v.n, 0);
    gridRows.push({ line: `TOV|GRID|${pk}|a=${a}|b=${b}|c=${c}|gain_x1e4=${(1e4 * tot).toFixed(1)}|per_season=${g}|top10=${hit.toFixed(4)}`, tot });
  }
  gridRows.sort((x, y) => y.tot - x.tot).slice(0, 25).forEach(r => console.log(r.line));
}
// ---------- v5: reliability + top-k of ONE chosen fixed layer (ST_FINAL="key,a,b") ----------
if (process.env.ST_FINAL) {
  const [fk, fa, fb] = process.env.ST_FINAL.split(","); const A = +fa, B = +fb;
  const rowsF = data.filter(d => d.m >= "2025-01").map(d => ({ p: sg(d.z0 + d.s * (A * d.f[fk] + B * d.f.fopp)), pb: clip(d.fhp), y: d.y, season: d.season, s: d.s }));
  for (const [nm, key] of [["new", "p"], ["live", "pb"]]) {
    const bins = Array.from({ length: 10 }, () => ({ n: 0, p: 0, y: 0 }));
    for (const r of rowsF) { const i = Math.min(9, Math.floor(r[key] * 10)); bins[i].n++; bins[i].p += r[key]; bins[i].y += r.y; }
    console.log(`TOV|REL|${nm}|` + bins.map((b, i) => b.n ? `${i}:n${b.n}:p${(b.p / b.n).toFixed(3)}:y${(b.y / b.n).toFixed(3)}` : `${i}:-`).join("|"));
    for (const q of [0.02, 0.05, 0.10, 0.20]) { const t = [...rowsF].sort((x, y) => y[key] - x[key]).slice(0, Math.floor(rowsF.length * q)); console.log(`TOV|TOPK|${nm}|top${q * 100}%|n=${t.length}|hit=${(t.reduce((s, x) => s + x.y, 0) / t.length).toFixed(4)}|avg_p=${(t.reduce((s, x) => s + x[key], 0) / t.length).toFixed(4)}`); }
    for (const sd of [1, -1]) { const sub = rowsF.filter(r => r.s === sd); const t = [...sub].sort((x, y) => y[key] - x[key]).slice(0, Math.floor(sub.length * 0.1)); console.log(`TOV|TOPK|${nm}|${sd === 1 ? "over" : "under"}|top10%|n=${t.length}|hit=${(t.reduce((s, x) => s + x.y, 0) / t.length).toFixed(4)}`); }
  }
}
// ---------- v4: granularity of the fixed layer: best (a,b) per segment, scored per season (a segment is only worth a layer if it beats the global one in every season) ----------
if (process.env.ST_GRID2 === "1") {
  const seg = { all: d => true, over: d => d.s === 1, under: d => d.s === -1, line_le1p5: d => d.line <= 1.5, line_2p5: d => d.line === 2.5, line_3p5: d => d.line === 3.5, line_ge4p5: d => d.line >= 4.5,
    fav_pm: d => d.fhp > 0.55, dog_pm: d => d.fhp < 0.45, mid: d => d.fhp >= 0.45 && d.fhp <= 0.55 };
  for (const [sn, f] of Object.entries(seg)) {
    const sub = data.filter(d => d.m >= "2025-01" && f(d)); if (sub.length < 400) continue;
    let best = null;
    for (const a of [0, 0.05, 0.1, 0.15, 0.2, 0.3]) for (const b of [0, 0.25, 0.5, 0.75, 1, 1.5]) {
      const per = {}; for (const d of sub) { const p = sg(d.z0 + d.s * (a * d.f.fPh40 + b * d.f.fopp)); const x = per[d.season] || (per[d.season] = { n: 0, g: 0 }); x.n++; x.g += ll(clip(d.fhp), d.y) - ll(p, d.y); }
      const tot = Object.values(per).reduce((s, v) => s + v.g, 0) / sub.length; if (!best || tot > best.tot) best = { a, b, tot, per };
    }
    console.log(`TOV|SEG|${sn}|n=${sub.length}|best_a=${best.a}|best_b=${best.b}|gain_x1e4=${(1e4 * best.tot).toFixed(1)}|per_season=${Object.entries(best.per).map(([k, v]) => k + ":" + (1e4 * v.g / v.n).toFixed(1)).join(",")}`);
  }
}
console.log("TOV|DONE");
await sql.end({ timeout: 5 });
