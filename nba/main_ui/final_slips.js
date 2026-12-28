// NBA MAIN UI - final slips (hookup 2026-12-22). Read-only, flag-gated (?src=final): nba_score.final_slips through the view
// nba_score.final_slips_screen. Default screen (2026-12-22): today's playable rows only (PRIMARY, and the wired books marked PLAY/), Underdog capped at 5 slips a day; shadow rows need ?src=final. Nothing is written; rollback = flag off + DROP VIEW nba_score.final_slips_screen.
import { q } from "./common.js";

// owner 2026-12-22: flat stake per slip on the new sets (the same amounts as the placement page's stake boxes), so every card is enterable
export const FLAT_USD = { prizepicks: 5, underdog: 2, sleeper: 5, fliff: 10, betr: 2 };
export const UD_DAY_SLIPS = 5;   // the earlier 1.5u a day at 0.3u a slip = 5 slips, i.e. $10 at $2 a slip
const APP_NAME = { prizepicks: "PrizePicks", underdog: "Underdog", sleeper: "Sleeper", fliff: "Fliff", betr: "Betr" };
// X2 SWITCH (2026-12-27): classification_config['x2_live'] {"on": true} - only the X2_ rows show (older rows stay recorded, hidden, and do not
// use the Underdog cap), Underdog up to 7, the stake is the row's own dollar stake. Off or absent: exactly as before (X2_ rows never show).
export const X2_UD_DAY_SLIPS = 7;
export async function x2On(sql) {
  try {
    const r = (await q(sql, "SELECT config_json, now() AS read_at FROM nba_config.classification_config WHERE config_key='x2_live'", [], 4000))[0];   // now(): never cached
    const c = r && (typeof r.config_json === "string" ? JSON.parse(r.config_json) : r.config_json);
    return !!(c && c.on === true);
  } catch (_e) { return false; }
}
// the stake rule in words, for the note on the screen: x2_live.ladder {levels, bets}, else +$1 per $25
export async function x2LadderText(sql) {
  try {
    const r = (await q(sql, "SELECT config_json, now() AS read_at FROM nba_config.classification_config WHERE config_key='x2_live'", [], 4000))[0];
    const t = r && ((typeof r.config_json === "string" ? JSON.parse(r.config_json) : r.config_json) || {}).ladder;
    if (t && Array.isArray(t.levels) && t.levels.length && Array.isArray(t.bets) && t.bets.length === t.levels.length + 1)
      return `$${t.bets[0]} to start, ` + t.levels.map((x, i) => `$${t.bets[i + 1]} from $${x}`).join(", ") + " accumulated; back down when it falls under a level";
  } catch (_e) { /* the default rule */ }
  return "+$1 per $25 won, -$1 per $25 lost, never under $1";
}
const x2Where = x2 => x2 ? "AND left(cand, 3) = 'X2_' AND payout_note NOT LIKE 'DROPPED/%'" : "AND left(cand, 3) <> 'X2_'";
export const isX2Cand = c => String(c || "").startsWith("X2_");
export async function finalSlipRows(sql, slate, primaryOnly, x2 = false) {
  const has = (await q(sql, "SELECT to_regclass('nba_score.final_slips_screen') IS NOT NULL ok"))[0];
  if (!has || !has.ok) return null;
  const live = slate.mode === "live";   // live slate: only rows built on the slate's PT date from a same-day board (no backfills); replay shows all
  if (primaryOnly && !live) return [];   // the default screen never adds final rows to a replay
  const rows = await q(sql, `SELECT app, strategy, cand, k, size, structure, legs_json, stake::float stake, role, status, hits, payout::float payout, fresh, payout_note
                 FROM nba_score.final_slips_screen WHERE game_date = $1::date ${x2Where(x2)} ${live ? "AND fresh" : ""} ${primaryOnly ? "AND (role = 'PRIMARY' OR payout_note LIKE 'PLAY/%')" : ""} ORDER BY app, strategy, k`, [slate.date]);
  const all = rows.map(playRow);
  return primaryOnly ? capPrimary(all, x2 ? X2_UD_DAY_SLIPS : UD_DAY_SLIPS) : all;
}

// the wired books (nba/final_books.py, payout_note "PLAY/BOOK books=P4+CAP6 ...") are playable: same treatment as PRIMARY, the book names kept on the card
export function playRow(r) {
  const note = String(r.payout_note || "");
  if (!note.startsWith("PLAY/")) return r;
  const m = note.match(/books=([A-Za-z0-9+]+)/);
  const book = m ? m[1] : "BOOK";
  return { ...r, role: "PRIMARY", status: r.status === "shadow" ? "live" : r.status, book, cand: `${r.cand} [${book}]` };
}

// Underdog day cap: the builder's primary rows count first (UDBR before UDHR), then the book rows; a slip past the cap is left out. Other apps are not counted.
export function capPrimary(rows, cap = UD_DAY_SLIPS) {
  let n = 0;
  const out = new Set();
  for (const r of [...rows.filter(x => !x.book), ...rows.filter(x => x.book)]) {
    if (r.app !== "underdog") { out.add(r); continue; }
    if (n >= cap) continue;
    n++; out.add(r);
  }
  return rows.filter(r => out.has(r));
}

// one placement, one card: a final slip with the same app and the same legs as another card is merged into it, every source named
export function mergeFinalDuplicates(slips) {
  const key = s => s.source_key + "#" + s.entry_mode + "#" + s.legs.map(l => [l.mlb_player_id || l.player_id, l.canonical_prop_key, String(l.selected_side).toLowerCase(), Number(l.line_value)].join("|")).sort().join(";");
  const name = s => s.final_slip ? `${s.final_slip.role} ${s.final_slip.cand}` : String(s.track_label || s.strategy || "engine slip");
  const out = [], at = new Map();
  for (const s of slips) {
    const k = key(s), i = at.get(k);
    if (i == null || !(s.final_slip || out[i].final_slip)) { if (i == null) at.set(k, out.length); out.push(s); continue; }
    const a = out[i];
    // keep the card that carries a PLAY amount, else the final PRIMARY one (an old shadow card must not hide it)
    const takeNew = a.play_usd == null && (s.play_usd != null || (s.final_slip && s.final_slip.role === "PRIMARY"));
    const keep = takeNew ? s : a, drop = takeNew ? a : s;
    out[i] = { ...keep, stake_label: `${keep.stake_label} - same slip as ${name(drop)}, place once` };
  }
  return out;
}

// the rows in each engine table's own shape (the screen's code path is unchanged); every row carries final: true
export function withFinalRows(eng, rows) {
  const mk = r => ({ strategy: r.strategy, k: r.k, legs_json: r.legs_json, size: r.size, structure: r.structure, status: r.status, hits: r.hits, payout: r.payout,
    stake: r.stake, role: r.role, cand: r.cand, book: r.book, final: true, track: `FS ${r.role} ${r.cand}` });
  const out = { ...eng, pp: [...eng.pp], ud: [...eng.ud], sl: [...(eng.sl || [])], fl: [...(eng.fl || [])], bt: [...(eng.bt || [])] };
  for (const r of rows) {
    if (r.app === "prizepicks") out.pp.push({ ...mk(r), app: "prizepicks", stake_weight: r.stake });
    else if (r.app === "underdog") out.ud.push({ ...mk(r), app: "underdog", portfolio: "F", composition: r.strategy });
    else if (r.app === "sleeper") out.sl.push({ ...mk(r), app: "sleeper" });
    else if (r.app === "fliff") out.fl.push({ ...mk(r), app: "fliff" });
    else if (r.app === "betr") out.bt.push({ ...mk(r), app: "betr" });
  }
  return out;
}

// shadow rows are tracked only; PRIMARY and book rows are a PLAY at the flat stake of their app
export function finalAdvice(s, unit) {
  const w = Number(s.stake || 0), st = (Math.round(w * 100) / 100).toFixed(2);
  if (s.role !== "PRIMARY") return { label: `SHADOW ${st}u - tracked only, do not place`, play_usd: null };
  const x2 = isX2Cand(s.cand);
  const app = APP_NAME[s.app] || "Underdog", kind = s.book ? `FINAL BOOK ${s.book}` : "FINAL PRIMARY";
  const usd = x2 ? Number(s.stake || 0) : FLAT_USD[s.app] || FLAT_USD.underdog;
  if (x2 && !(usd > 0)) return { label: `${kind} - no stake stored, do not place`, play_usd: null };
  if (app === "Underdog" && (!unit || !unit.udPlay)) return { label: `${kind} $${usd.toFixed(2)} (paper - Underdog play is off)`, play_usd: null };
  return { label: `${kind} PLAY $${usd.toFixed(2)} (${x2 ? "X2 ladder" : "flat"}, ${app})`, play_usd: usd };
}

// snapshot key + fingerprint of the final rows (the default fingerprint is untouched; the flag appends this to it)
export async function finalFingerprint(sql, slate, primaryOnly, x2 = false) {
  const r = (await q(sql, `SELECT 'final:' || count(*) || ':' || coalesce(max(built_at)::text, '') || ':' ||
      md5(coalesce(string_agg(app || strategy || k || status || coalesce(hits::text, '') || stake::text || fresh::text || md5(legs_json::text), ',' ORDER BY app, strategy, k), '')) AS f
      FROM nba_score.final_slips_screen WHERE game_date = $1::date ${x2Where(x2)} ${primaryOnly ? "AND (role = 'PRIMARY' OR payout_note LIKE 'PLAY/%') AND fresh" : ""}`, [slate.date]))[0];
  if (!r || (primaryOnly && r.f.startsWith("final:0:"))) return null;   // no primary row: the default fingerprint stays as it was
  return x2 ? r.f + ":x2" : r.f;
}

// X2 LEGS AND BANKS (X2_FALLBACK10_R1): the stored row carries what the view does not - each leg's game / team and the slip's own bank
export const X2_TOL = { prizepicks: 0.5, sleeper: 1 };   // a worse line this far is still kept; Underdog and Fliff: any worse line is swapped
export async function x2Stored(sql, date) {
  const has = new Set((await q(sql, "SELECT column_name AS c FROM information_schema.columns WHERE table_schema='nba_score' AND table_name='final_slips' AND column_name IN ('bank','legs_orig')")).map(r => r.c));
  const rows = await q(sql, `SELECT app, cand, structure, legs, ${has.has("bank") ? "bank" : "NULL AS bank"}, ${has.has("legs_orig") ? "legs_orig" : "NULL AS legs_orig"} FROM nba_score.final_slips WHERE game_date = $1::date AND left(cand, 3) = 'X2_'`, [date]);
  const js = v => (typeof v === "string" ? JSON.parse(v) : v) || [];
  const setOf = r => (/^X2_([A-Z0-9]+)_\d+$/.exec(r.cand) || [])[1] || null;
  const used = new Map(), sides = [];   // dropped rows count too: their legs were used
  for (const r of rows) for (const l of js(r.legs)) {
    const k = r.app + "|" + setOf(r);
    if (!used.has(k)) used.set(k, []);
    used.get(k).push(String(l.pid));
    sides.push([String(l.pid), l.side === "Over" ? "more" : "less"]);
  }
  return new Map(rows.map(r => [r.app + "|" + r.cand, { legs: js(r.legs), bank: js(r.bank), set: setOf(r), structure: r.structure,
    orig: r.legs_orig ? js(r.legs_orig).map(l => String(l.pid)) : null, used: used.get(r.app + "|" + setOf(r)) || [], sides }]));
}
