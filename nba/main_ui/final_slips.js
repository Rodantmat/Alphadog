// NBA MAIN UI - final slips (hookup 2026-12-22). Read-only, flag-gated (?src=final): nba_score.final_slips through the view
// nba_score.final_slips_screen. Default screen (2026-12-22): today's PRIMARY rows only, capped at 1.5u a day; shadow rows need ?src=final. Nothing is written; rollback = flag off + DROP VIEW nba_score.final_slips_screen.
import { q } from "./common.js";

const PRIMARY_DAY_CAP_U = 1.5;   // owner 2026-12-22: Underdog total stake capped at 1.5u a day
export async function finalSlipRows(sql, slate, primaryOnly) {
  const has = (await q(sql, "SELECT to_regclass('nba_score.final_slips_screen') IS NOT NULL ok"))[0];
  if (!has || !has.ok) return null;
  const live = slate.mode === "live";   // live slate: only rows built on the slate's PT date from a same-day board (no backfills); replay shows all
  if (primaryOnly && !live) return [];   // the default screen never adds final rows to a replay
  const rows = await q(sql, `SELECT app, strategy, cand, k, size, structure, legs_json, stake::float stake, role, status, hits, payout::float payout, fresh
                 FROM nba_score.final_slips_screen WHERE game_date = $1::date ${live ? "AND fresh" : ""} ${primaryOnly ? "AND role = 'PRIMARY'" : ""} ORDER BY app, strategy, k`, [slate.date]);
  return primaryOnly ? capPrimary(rows) : rows;
}

// rows in their stored order (UDBR before UDHR): a slip that would take the day's primary stake over the cap is left out
export function capPrimary(rows) {
  let used = 0;
  return rows.filter(r => { const s = Number(r.stake || 0); if (used + s > PRIMARY_DAY_CAP_U + 1e-9) return false; used += s; return true; });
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
    stake: r.stake, role: r.role, cand: r.cand, final: true, track: `FS ${r.role} ${r.cand}` });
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

// never a PLAY: shadow rows are tracked only; PRIMARY rows are shown with their stake in units (0.3u is under the $1 minimum entry at the $1 unit)
export function finalAdvice(s, unit) {
  const w = Number(s.stake || 0), st = (Math.round(w * 100) / 100).toFixed(2);
  if (s.role === "PRIMARY") {
    if (!unit || !unit.udPlay) return { label: `FINAL PRIMARY ${st}u (paper - Underdog play is off)`, play_usd: null };
    const usd = Math.round(unit.usd * w * 100) / 100;
    if (!(usd >= unit.min)) return { label: `FINAL PRIMARY ${st}u = $${usd.toFixed(2)} at your $${unit.usd} Underdog unit - under the $${unit.min} minimum entry, cannot be entered at this unit`, play_usd: null };
    return { label: `FINAL PRIMARY PLAY $${usd.toFixed(2)} (${st}u, Underdog)`, play_usd: usd };
  }
  return { label: `SHADOW ${st}u - tracked only, do not place`, play_usd: null };
}

// snapshot key + fingerprint of the final rows (the default fingerprint is untouched; the flag appends this to it)
export async function finalFingerprint(sql, slate, primaryOnly) {
  const r = (await q(sql, `SELECT 'final:' || count(*) || ':' || coalesce(max(built_at)::text, '') || ':' ||
      md5(coalesce(string_agg(app || strategy || k || status || coalesce(hits::text, '') || stake::text || fresh::text || md5(legs_json::text), ',' ORDER BY app, strategy, k), '')) AS f
      FROM nba_score.final_slips_screen WHERE game_date = $1::date ${primaryOnly ? "AND role = 'PRIMARY' AND fresh" : ""}`, [slate.date]))[0];
  if (!r || (primaryOnly && r.f.startsWith("final:0:"))) return null;   // no primary row: the default fingerprint stays as it was
  return r.f;
}
