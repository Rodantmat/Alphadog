// NBA MAIN UI - final slips (hookup 2026-12-22). Read-only, flag-gated (?src=final): nba_score.final_slips through the view
// nba_score.final_slips_screen. Nothing here is called without the flag; nothing is written; rollback = flag off + DROP VIEW nba_score.final_slips_screen.
import { q } from "./common.js";

export async function finalSlipRows(sql, slate) {
  const has = (await q(sql, "SELECT to_regclass('nba_score.final_slips_screen') IS NOT NULL ok"))[0];
  if (!has || !has.ok) return null;
  const live = slate.mode === "live";   // live slate: only rows built on the slate's PT date from a same-day board (no backfills); replay shows all
  return q(sql, `SELECT app, strategy, cand, k, size, structure, legs_json, stake::float stake, role, status, hits, payout::float payout, fresh
                 FROM nba_score.final_slips_screen WHERE game_date = $1::date ${live ? "AND fresh" : ""} ORDER BY app, strategy, k`, [slate.date]);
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
export function finalAdvice(s) {
  const st = (Math.round(Number(s.stake || 0) * 100) / 100).toFixed(2);
  if (s.role === "PRIMARY") return { label: `FINAL PRIMARY ${st}u (final slips set - tracked, not in the play total)`, play_usd: null };
  return { label: `SHADOW ${st}u - tracked only, do not place`, play_usd: null };
}

// snapshot key + fingerprint of the final rows (the default fingerprint is untouched; the flag appends this to it)
export async function finalFingerprint(sql, slate) {
  const r = (await q(sql, `SELECT 'final:' || count(*) || ':' || coalesce(max(built_at)::text, '') || ':' ||
      md5(coalesce(string_agg(app || strategy || k || status || coalesce(hits::text, '') || stake::text || fresh::text || md5(legs_json::text), ',' ORDER BY app, strategy, k), '')) AS f
      FROM nba_score.final_slips_screen WHERE game_date = $1::date`, [slate.date]))[0];
  return r ? r.f : null;
}
