// X2 SLIPS ON JON'S AND JESSI'S PAGES (owner 2026-12-27). ON only when nba_config.classification_config 'x2_live' is {"on": true}; otherwise the two
// pages do exactly what they did before. ON: the pages show the owner's own X2_ rows of nba_score.final_slips, read on every load (so a leg the
// recheck changes on his row changes here too). Nothing here picks, swaps or grades a leg. Totals use the profit stored on the row (per 1 unit staked).
// HISTORY STAYS (owner 2026-12-22): old graded results count up to the switch-on date, the X2_ slips from that date on - never both for one day.
// Writes: the pages' first-seen records (nba_friend / nba_jessi seen, seen_log) and Jon's own Save (nba_friend.saved): a saved copy is the row's legs as
// they stood when he pressed Save, kept frozen; nba/friend_engine.py grades it.
import { q } from "./common.js";

export const X2_SETS = ["UVF4", "UV2", "F2", "F3", "PP3P", "PP4F"];   // S1 is the fallback: shown only if x2_live.sets lists it
const BEST = ["UVF4", "UV2", "PP4F", "PP3P", "F2", "F3", "S1"];       // best first: set order, then slip number
const CODE = { UVF4: "A", UV2: "B", PP4F: "C", PP3P: "D", F2: "E", F3: "F", S1: "G" };   // neutral slip names: no strategy text on these pages
export const JESSI_X2_APPS = ["prizepicks", "sleeper", "fliff"];
export const JON_X2_APPS = ["prizepicks", "underdog", "sleeper", "fliff"];
const TOP_N = 4, UD_CAP = 7, STEP = 25;
export const JESSI_MAX = 3;   // owner 2026-11-18 "$3 max per app", confirmed 2026-12-27 23:43: Jessi's bet follows his ladder but never goes above $3
const DROP_STATUS = ["dropped", "cancelled", "removed", "pulled"];
const PROP = { threes_made: "3-pointers made", points_q1: "1Q points", rebounds_q1: "1Q rebounds", assists_q1: "1Q assists", points_h1: "1H points",
  pra_h1: "1H pts+rebs+asts", pra: "pts+rebs+asts", pts_reb: "pts+rebs", pts_ast: "pts+asts", reb_ast: "rebs+asts", stocks: "steals+blocks" };

const J = v => (typeof v === "string" ? JSON.parse(v) : v);
const r2 = v => Math.round(v * 100) / 100;

// x2_live.ladder {levels, bets} (owner 2026-12-27 23:54: levels, doubling); null when absent or malformed = +$1 per $25. Same rule as ladder_table.
export function ladderTable(t) {
  const n = a => (Array.isArray(a) ? a.map(Number) : []), lv = n(t && t.levels), bt = n(t && t.bets);
  return lv.length && bt.length === lv.length + 1 && [...lv, ...bt].every(Number.isFinite) && lv[0] > 0 && lv.every((x, i) => !i || x > lv[i - 1]) && Math.min(...bt) >= 1 ? { levels: lv, bets: bt } : null;
}
export async function x2Config(sql) {
  try {
    const r = (await q(sql, "SELECT config_json FROM nba_config.classification_config WHERE config_key='x2_live'", [], 4000))[0];
    const c = r && J(r.config_json);
    if (!c || c.on !== true) return { on: false };
    const cap = Number(c.max_unit);
    return { on: true, since: c.since ? String(c.since).slice(0, 10) : null, accSince: c.acc_since ? String(c.acc_since).slice(0, 10) : "", sets: Array.isArray(c.sets) && c.sets.length ? c.sets.map(String) : X2_SETS, maxUnit: c.max_unit != null && cap >= 1 ? cap : null, table: ladderTable(c.ladder) };
  } catch (_e) { return { on: false }; }
}

const legOff = l => !!(l && (l.off || l.dropped || l.gone || l.removed));
const ltOf = l => l.line_type || l.lt || null;
function legOk(app, l) {   // the owner screen's own field rules (view nba_score.final_slips_screen)
  if (!l || !l.player || l.pid == null || !l.prop || !l.side || l.line == null || !ltOf(l)) return false;
  if ((app === "sleeper" || app === "fliff") && !(Number(l.factor != null ? l.factor : l.mult) > 0)) return false;
  if (app === "prizepicks") return ltOf(l) === "regular";
  return !["goblin", "demon"].includes(ltOf(l));
}

export function parseRow(r) {
  const m = /^X2_([A-Za-z0-9]+)_(\d+)$/.exec(String(r.cand || ""));
  if (!m) return null;
  let all = [];
  try { all = J(r.legs) || []; } catch (_e) { all = []; }
  if (!Array.isArray(all)) all = [];
  let orig = null;
  try { orig = J(r.legs_orig) || null; } catch (_e) { orig = null; }
  const legs = all.filter(l => !legOff(l));
  const dropped = DROP_STATUS.includes(String(r.status || "").toLowerCase());
  return { d: r.d, app: r.app, cand: r.cand, set: m[1], n: Number(m[2]), structure: r.structure || "", status: r.status, hits: r.hits,
    profit: r.profit == null || !Number.isFinite(Number(r.profit)) ? null : Number(r.profit), stake: Number(r.stake) > 0 ? Number(r.stake) : null,
    legs, orig: Array.isArray(orig) ? orig : null, dropped, show: !dropped && legs.length >= 2 && legs.every(l => legOk(r.app, l)) };
}

// the page's share of the owner's rows: its apps, the configured sets, best first per day and app, Underdog at most 7 a day. Dropped rows keep their
// place (a later slip never moves up into a list that may already have been played); top = only the first N places per app and day.
export function pageRows(rows, apps, sets, top) {
  const order = s => { const i = BEST.indexOf(s); return i < 0 ? BEST.length : i; };
  const out = rows.map(parseRow).filter(s => s && apps.includes(s.app) && sets.includes(s.set))
    .sort((a, b) => String(a.d).localeCompare(String(b.d)) || apps.indexOf(a.app) - apps.indexOf(b.app) || order(a.set) - order(b.set) || a.set.localeCompare(b.set) || a.n - b.n);
  const count = new Map();
  for (const s of out) { const k = s.d + "|" + s.app; const i = count.get(k) || 0; s.rank = i + 1; count.set(k, i + 1); }
  const live = new Map();   // a dropped Underdog slip does not use the cap of 7 (as the publisher counts it)
  return out.filter(s => {
    if (top && s.rank > top) return false;
    if (s.app !== "underdog" || s.dropped) return true;
    const i = (live.get(s.d) || 0) + 1; live.set(s.d, i); return i <= UD_CAP;
  });
}

// the unit ladder of the publisher (nba/x2_publish_slips.py ladder_unit = the research ladder()): $1, +$1 each time another $25 is accumulated, -$1 each
// $25 given back, floor $1; day by day, over every published X2_ slip in dollars (stake on the row x profit). One unit for the owner and Jessi.
export function ladder(dayProfits, maxUnit, table) {
  if (table) {
    const top = maxUnit ? Math.max(1, Math.trunc(maxUnit)) : Infinity; let a = 0;
    for (const p of dayProfits) a = Math.round((a + p) * 1e6) / 1e6;
    const k = table.levels.filter(x => a >= x).length, last = k === table.levels.length;
    return { unit: Math.min(table.bets[k], top), capped: last || table.bets[k] >= top, acc: a, next_at: last ? null : table.levels[k], next_unit: last ? null : Math.min(table.bets[k + 1], top), down_below: k ? table.levels[k - 1] : null };
  }
  let unit = 1, anchor = 0, acc = 0; const cap = maxUnit ? Math.max(1, Math.trunc(maxUnit)) : null;
  for (const p of dayProfits) {
    acc = Math.round((acc + p) * 1e6) / 1e6;
    while (acc >= anchor + STEP) { anchor += STEP; if (cap === null || unit < cap) unit += 1; }
    while (unit > 1 && acc <= anchor - STEP) { unit -= 1; anchor -= STEP; }
  }
  return { unit: cap === null ? unit : Math.min(unit, cap), capped: cap !== null && unit >= cap, acc, next_at: anchor + STEP, down_below: unit > 1 ? anchor - STEP : null };
}
export const dollars = s => (s.stake || 1) * s.profit;
export function dayDollars(list) {   // dollars per day, oldest first
  const days = new Map();
  for (const s of list) days.set(s.d, (days.get(s.d) || 0) + dollars(s));
  return [...days.keys()].sort().map(d => days.get(d));
}
export const graded = s => s.status === "graded" && s.profit != null && !s.dropped;

async function x2Rows(sql, from, to) {
  return q(sql, "SELECT game_date::text d, app, cand, structure, legs, legs_orig, status, hits, profit::float profit, stake::float stake FROM nba_score.final_slips WHERE cand LIKE 'X2\\_%' AND game_date >= $1::date AND game_date <= $2::date ORDER BY game_date, app, cand", [from, to], 8000);
}

// the switch-on date: x2_live.since (the publisher's key), else the first day with an X2_ row, else today
export async function x2Since(sql, cfg, today) {
  if (cfg.since) return cfg.since;
  const r = await q(sql, "SELECT min(game_date)::text d FROM nba_score.final_slips WHERE cand LIKE 'X2\\_%'", [], 6000);
  return (r[0] && r[0].d) || today;
}

async function games(sql, from, to) {
  const out = new Map();
  try {
    const r = await q(sql, `SELECT game_date::text d, home_team_id h, away_team_id a, home_team_tricode ht, away_team_tricode at, to_char(game_datetime_utc AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS"Z"') tip
      FROM nba_calendar.games WHERE game_date >= $1::date AND game_date <= $2::date`, [from, to], 6000);
    for (const g of r) {
      const matchup = g.at + " @ " + g.ht;
      out.set(g.d + "|" + g.h, { team: g.ht, matchup, tip: g.tip }); out.set(g.d + "|" + g.a, { team: g.at, matchup, tip: g.tip });
    }
  } catch (_e) { /* slips still show, without matchup and tip time */ }
  return out;
}

const sideOf = v => (/^(under|less|u)$/i.test(String(v || "")) ? "less" : "more");
const legKey = l => [l.pid, l.prop, l.side, l.line].join("|");
function viewLeg(s, l, gm, now) {
  const g = gm.get(s.d + "|" + l.team) || {};
  const t = g.tip ? Date.parse(g.tip) : NaN;
  return { player: l.player, prop: PROP[l.prop] || l.prop, side: sideOf(l.side), line: Number(l.line), matchup: g.matchup || null, tip: g.tip || null, team: g.team || null,
    lid: null, sub: !!(s.orig && !s.orig.some(o => legKey(o) === legKey(l))), off: false, started: Number.isFinite(t) && t <= now };
}
const modeOf = s => (String(s.structure).startsWith("F") ? "flex" : "power");
const kindName = s => (modeOf(s) === "flex" ? "Flex" : s.app === "fliff" ? "Max" : s.app === "underdog" ? "Standard" : "Power");
const slipName = (s, labels) => labels[s.app] + " " + (CODE[s.set] || s.set + "-") + s.n;
function viewSlip(s, labels, gm, now) {
  return { x2: true, app: s.app, name: slipName(s, labels), structure: s.legs.length + "-pick " + kindName(s), url: null,
    legs: s.legs.map(l => viewLeg(s, l, gm, now)), gcap: 1, rule: "drop", drop: false, next: [],
    result: s.status === "graded" && s.profit != null ? { hits: s.hits, of: s.legs.length, paid: r2(s.profit + 1) } : null };
}

// auto-save: what the page first showed. Never updated; seen_log keeps every later version.
async function remember(sql, schema, today, list) {
  if (schema !== "nba_friend" && schema !== "nba_jessi") return;
  for (const { s, v } of list) {
    if (s.status !== "pending") continue;
    try {
      await q(sql, `INSERT INTO ${schema}.seen (game_date, app, slip_name, legs, skipped) VALUES ($1::date,$2,$3,$4::jsonb,$5) ON CONFLICT DO NOTHING`, [today, s.app, v.name, JSON.stringify(s.legs), v.legs.some(l => l.started)], 6000);
      await q(sql, `INSERT INTO ${schema}.seen_log (game_date, app, slip_name, sig, kind, legs) VALUES ($1::date,$2,$3,$4,'shown',$5::jsonb) ON CONFLICT DO NOTHING`, [today, s.app, v.name, s.legs.map(legKey).join(";"), JSON.stringify(v.legs.map(l => ({ player: l.player, prop: l.prop, side: l.side, line: l.line, sub: l.sub, off: l.off })))], 6000);
    } catch (_e) { /* never blocks the page */ }
  }
}

// Jessi: PP / Sleeper / Fliff, best 4 per app. Her bet is the unit the publisher stored on the slip (the same as the owner's); "accumulated" is what
// her own slips made at those stakes.
export async function x2Jessi(sql, cfg, today, labels, order, save) {
  const since = await x2Since(sql, cfg, today);
  const rows = await x2Rows(sql, since, today);
  const all = rows.map(parseRow).filter(Boolean);
  const mine = pageRows(rows, JESSI_X2_APPS, cfg.sets, TOP_N);
  const lad = ladder(dayDollars(all.filter(s => s.d < today && s.d >= (cfg.accSince || "") && graded(s))), cfg.maxUnit, cfg.table);
  const unit = all.reduce((u, s) => (s.d === today && s.stake > u ? s.stake : u), 0) || lad.unit;   // today's rows fix today's unit
  const done = mine.filter(s => s.d < today && s.d >= (cfg.accSince || "") && graded(s));   // accSince: x2_live.acc_since, the total counts from here
  const hers = u => Math.min(u, JESSI_MAX), won = s => hers(s.stake || 1) * s.profit;   // her own bet on the slip
  const units = {};
  for (const a of order) units[a] = { unit: hers(unit), capped: lad.capped || unit >= JESSI_MAX, acc: r2(done.filter(s => s.app === a).reduce((t, s) => t + won(s), 0)), units_won: r2(lad.acc), next_at: lad.next_at, next_unit: hers(lad.next_unit || unit + 1), down_below: lad.down_below };
  const gm = await games(sql, today, today), now = Date.now();
  const list = mine.filter(s => s.d === today && s.show).map(s => ({ s, v: Object.assign(viewSlip(s, labels, gm, now), { bet: hers(s.stake || unit) }) }));
  if (save) await remember(sql, "nba_jessi", today, list);
  return { slips: list.map(x => x.v), units, since };
}

// ---- Jon
const isX2Copy = legs => { const l = (J(legs) || [])[0]; return !!(l && l.g && l.g.x2); };
const sig = legs => (Array.isArray(legs) ? legs : []).map(l => [l && l.player, l && l.prop, l && l.side, Number(l && l.line)].join("|")).join(";");

// Jon: PP / Sleeper / Fliff / Underdog, first 4 per app Tier 1, rest Tier 2, no stake. prior = { saved (today, pending), history } as the page built them.
export async function x2Friend(sql, cfg, today, labels, save, prior) {
  const since = await x2Since(sql, cfg, today);
  const dd = new Date(today + "T12:00:00Z"); dd.setUTCDate(dd.getUTCDate() - 7);
  const week = dd.toISOString().slice(0, 10);
  const mine = pageRows(await x2Rows(sql, since, today), JON_X2_APPS, cfg.sets, 0);
  // a day + app on which he saved counts HIS saved slips only (rule of 11-11), so the automatic X2_ rows of that day + app are left out
  const savedDays = new Set((await q(sql, "SELECT DISTINCT game_date::text d, app FROM nba_friend.saved WHERE game_date >= $1::date", [since], 8000)).map(r => r.d + "|" + r.app));
  // SEASON ROI: old auto slips before the switch-on date + every graded saved slip + the X2_ rows from the switch-on date
  const old = await q(sql, `SELECT app, count(*)::int n, sum(profit)::float p FROM (
      SELECT s.app, s.profit FROM nba_friend.slips s WHERE s.status='graded' AND s.game_date >= (SELECT season_start FROM nba_friend.season) AND s.game_date < $1::date
        AND NOT EXISTS (SELECT 1 FROM nba_friend.saved v WHERE v.game_date = s.game_date AND v.app = s.app)
      UNION ALL SELECT v.app, v.profit FROM nba_friend.saved v WHERE v.status='graded' AND v.profit IS NOT NULL) x GROUP BY app`, [since], 8000);
  const sum = {};
  const add = (app, n, p) => { const a = (sum[app] = sum[app] || { n: 0, p: 0 }); a.n += n; a.p += p; };
  for (const r of old) if (r.app !== "betr") add(r.app, Number(r.n), Number(r.p));
  for (const s of mine) if (s.d <= today && graded(s) && !savedDays.has(s.d + "|" + s.app)) add(s.app, 1, s.profit);
  const apps = {}; let n = 0, p = 0;
  for (const a of Object.keys(sum)) { apps[a] = { n: sum[a].n, roi: sum[a].n ? sum[a].p / sum[a].n : null }; n += sum[a].n; p += sum[a].p; }

  const gm = await games(sql, week, today), now = Date.now();
  const list = mine.filter(s => s.d === today && s.show).map(s => ({ s, v: Object.assign(viewSlip(s, labels, gm, now), { tier: s.rank <= TOP_N ? 1 : 2, rank: s.rank - 1 }) }));
  if (save) await remember(sql, "nba_friend", today, list);
  // today's saved copies: shown frozen, also when the owner's row was since changed or dropped
  const saved = (prior.saved || []).filter(x => isX2Copy(x.legs));
  const slips = list.map(x => x.v);
  for (const c of saved) {
    let v = slips.find(x => x.app === c.app && x.name === c.name);
    if (!v) {
      const s = mine.find(x => x.d === today && x.app === c.app && slipName(x, labels) === c.name);
      v = { x2: true, app: c.app, name: c.name, url: null, legs: c.legs, gcap: 1, rule: "drop", drop: false, next: [], tier: s && s.rank > TOP_N ? 2 : 1, rank: s ? s.rank - 1 : 998 };
      slips.push(v);
    }
    v.structure = c.structure; v.result = null;
  }
  slips.sort((x, y) => JON_X2_APPS.indexOf(x.app) - JON_X2_APPS.indexOf(y.app) || x.rank - y.rank);

  // HISTORY: what was there before (old auto slips only up to the switch-on date; every saved slip), plus the X2_ rows
  const days = new Map();
  const put = (d, app, slip) => { if (!days.has(d)) days.set(d, new Map()); const m = days.get(d); if (!m.has(app)) m.set(app, []); m.get(app).push(slip); };
  for (const day of prior.history || []) for (const a of day.apps) for (const s of a.slips) if (s.mine || day.d < since) put(day.d, a.app, s);
  for (const s of mine) {
    if (!(s.d >= week && s.d < today && s.show) || savedDays.has(s.d + "|" + s.app)) continue;
    const done = s.status === "graded" && s.profit != null;
    put(s.d, s.app, { x2: true, name: slipName(s, labels), mode: modeOf(s), size: s.legs.length, graded: done, hits: s.hits, paid: done ? r2(s.profit + 1) : null,
      legs: s.legs.map(l => { const v = viewLeg(s, l, gm, now); return { player: v.player, prop: v.prop, side: v.side, line: v.line, matchup: v.matchup }; }) });
  }
  const history = [...days.keys()].sort().reverse().map(d => ({ d, apps: JON_X2_APPS.filter(a => days.get(d).has(a)).map(a => ({ app: a, slips: days.get(d).get(a) })) }));
  return { slips, saved, roi: { apps, total: n ? { n, roi: p / n } : null }, history };
}

// SAVE while x2_live is on. Only today's X2_ slips (old hidden slips are refused). The copy stored is the row's own legs as they stand, and only if they
// are the legs on his screen and no game of the slip has started. A copy already saved is never rewritten; unticking it removes it, as before.
export async function x2Save(sql, cfg, today, labels, items) {
  const mine = pageRows(await x2Rows(sql, today, today), JON_X2_APPS, cfg.sets, 0);
  const byName = new Map(mine.map(s => [s.app + "|" + slipName(s, labels), s]));
  const have = new Map((await q(sql, "SELECT app, slip_name, legs FROM nba_friend.saved WHERE game_date = $1::date", [today], 6000)).map(r => [r.app + "|" + r.slip_name, r]));
  const gm = await games(sql, today, today), now = Date.now();
  let saved = 0, removed = 0, skipped = 0;
  for (const it of items) {
    const app = String((it && it.app) || ""), name = String((it && it.name) || "").slice(0, 80), k = app + "|" + name;
    const s = byName.get(k), prev = have.get(k), copy = !!(prev && isX2Copy(prev.legs));
    if (!s && !copy) { skipped++; continue; }
    if (it.save === false) { await q(sql, "DELETE FROM nba_friend.saved WHERE game_date=$1::date AND app=$2 AND slip_name=$3 AND status='saved_pending'", [today, app, name], 6000); removed++; continue; }
    if (copy) { saved++; continue; }
    if (!s.show) { skipped++; continue; }
    const v = viewSlip(s, labels, gm, now);
    if (v.legs.some(l => l.started) || sig(it.legs) !== sig(v.legs)) { skipped++; continue; }
    const legs = v.legs.map((l, i) => ({ player: l.player, prop: l.prop, side: l.side, line: l.line, matchup: l.matchup, tip: l.tip, team: l.team, lid: null, f: 1, sub: l.sub,
      g: Object.assign({}, s.legs[i], { player_id: s.legs[i].pid, x2: { cand: s.cand, structure: s.structure } }) }));
    await q(sql, "INSERT INTO nba_friend.saved (game_date, app, slip_name, mode, structure, size, legs, mult, tiers) VALUES ($1::date,$2,$3,$4,$5,$6,$7::text::jsonb,$8,$9::text::jsonb) ON CONFLICT (game_date, app, slip_name) DO NOTHING",
      [today, app, name, modeOf(s), v.structure, legs.length, JSON.stringify(legs), null, null], 8000);
    saved++;
  }
  return { ok: true, saved, removed, skipped };
}

// Jon's track-record page: the old record up to the switch-on date, the X2_ slips (one dollar a slip) from then on
export async function x2Report(sql, cfg, today, prior) {
  const since = await x2Since(sql, cfg, today);
  const mine = pageRows(await x2Rows(sql, since, today), JON_X2_APPS, cfg.sets, 0).filter(graded);
  const by = new Map();
  for (const s of mine) {
    const k = s.d + "|" + s.app; const r = by.get(k) || { app: s.app, d: s.d, n: 0, p: 0, w: 0 };
    r.n++; r.p += s.profit; if (s.profit > 0) r.w++; by.set(k, r);
  }
  const NEW = { prizepicks: "4-pick Flex + 3-pick Power", underdog: "2-pick + 4-pick Flex", sleeper: "2-pick", fliff: "2-pick Max" };
  const struct = {};
  for (const a of prior.order) struct[a] = prior.struct[a] + (NEW[a] ? " (from " + since + ": " + NEW[a] + ")" : "");
  return Object.assign({}, prior, { rows: prior.rows.filter(r => r.d < since).concat([...by.values()]).sort((a, b) => String(a.d).localeCompare(String(b.d))), struct,
    notes: prior.notes + " From " + since + " the slips are the ones published under the current strategies, graded on real results, one dollar a slip." });
}

// PAGE CHANGES, applied only while x2_live is on: these slips are read-only (no untick, no swap, no save) - they are the owner's slips as they stand.
function must(html, from, to) {
  if (!html.includes(from)) throw new Error("x2 page anchor missing: " + from);
  return html.replace(from, () => to);
}
const CARD = `function x2Card(s,si){var ui=typeof SAVEUI!=='undefined'&&SAVEUI;var h='<div class="slip" id="slip'+si+'"><div class="hd"><h3>'+esc(s.name)+'<span class="tag">'+esc(s.structure)+'</span></h3>'+(s.saved?'<span class="saved">Saved ✓</span>':(ui?'<label class="sv"><input type="checkbox" class="sk" data-si="'+si+'"'+(s.save?' checked':'')+'> Save</label>':''))+'</div>'+(s.bet!=null?'<div class="bet">Bet: '+money(s.bet)+'</div>':'');
  s.legs.forEach(function(l){h+='<div class="leg"><b>'+esc(l.player)+'</b> · '+esc(propName(l.prop))+' '+(l.side==='less'?'Under':'Over')+' '+esc(l.line)+'<div class="sub">'+esc(l.matchup||'')+(l.tip?' · '+esc(tipFmt(l.tip)):'')+(l.sub?' · SUB':'')+(!s.result&&(l.started||started(l))?' · started':'')+'</div></div>'});
  if(s.result)h+='<div class="sub">'+(s.result.hits==null?'Graded':s.result.hits+' of '+s.result.of+' hit')+' · paid '+Number(s.result.paid).toFixed(2)+'x</div>';
  if(s.saved&&ui)h+='<button class="edit" data-si="'+si+'">Edit</button>';
  return h+'</div>'}
`;
function x2Common(html) {
  html = must(html, "function sweep(s){", "function sweep(s){if(s.x2)return false;");
  html = must(html, "function slipHtml(s,si){", "function slipHtml(s,si){if(s.x2)return x2Card(s,si);");
  return must(html, "function render(d){", CARD + "function render(d){");
}
export function x2JessiPage(html) {
  html = must(x2Common(html), "(money(u.unit+1)+' at '+u.next_at+' units won (now '+u.units_won+')')",
    "(u.capped?'max unit':money(u.next_unit||u.unit+1)+' at '+money(u.next_at)+' won on all slips (now '+money(u.units_won)+')')");
  html = must(html, "<th>Accumulated</th></tr>", "<th>Accumulated</th><th>Before the change</th></tr>");
  return must(html, "money(u.acc)+'</td></tr>'", "money(u.acc)+'</td><td>'+money(u.past)+'</td></tr>'");
}
export function x2FriendPage(html) {
  html = x2Common(html);
  html = must(html, "s.saved=true;s.wasSaved=true;s.changed=true;return}", "s.saved=true;s.wasSaved=true;s.changed=true;if(s.x2)s.save=true;return}");
  html = must(html, "if(!r||!r.ok)throw new Error(r&&r.error||'failed');",
    "if(!r||!r.ok)throw new Error(r&&r.error||'failed');if((r.skipped||r.removed)&&refs.some(function(s){return s.x2})){msg.textContent='Saved '+r.saved+(r.removed?' · removed '+r.removed:'')+(r.skipped?' · '+r.skipped+' not saved (the slip changed or a game started)':'')+'. Reloading…';setTimeout(function(){location.reload()},2000);return}");
  return must(html, "function histSlip(s,app){",
    `function histSlip(s,app){if(s.x2){var t='<div class="slip"><h3>'+s.size+'-pick '+esc(modeName(app,s.mode))+'<span class="tag">'+(s.graded?(s.hits==null?'graded':s.hits+' of '+s.size+' hit')+' · paid '+Number(s.paid).toFixed(2)+'x':'pending')+'</span></h3>';s.legs.forEach(function(l){t+='<div class="leg"><b>'+esc(l.player)+'</b> · '+esc(propName(l.prop))+' '+(l.side==='less'?'Under':'Over')+' '+esc(l.line)+'<div class="sub">'+esc(l.matchup||'')+'</div></div>'});return t+'</div>'}`);
}
