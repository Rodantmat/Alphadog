// OLD SLIP STRATEGIES SWITCH (owner 2026-12-22: "turn OFF all old slip strategies; only the newly wired sets stay"). Screens only: the engines keep
// recording and grading; history, Saved Slips, best pairings and the board are untouched. OFF unless nba_config.classification_config has the row
// config_key='screen_old_slips' with config_json {"on": true}; that row brings the old slips back on every screen without a deploy.
import { q } from "./common.js";

export async function oldSlipsOn(sql) {
  try {
    const r = (await q(sql, "SELECT config_json FROM nba_config.classification_config WHERE config_key='screen_old_slips'", [], 4000))[0];
    const c = r && (typeof r.config_json === "string" ? JSON.parse(r.config_json) : r.config_json);
    return !!(c && c.on === true);
  } catch (_e) { return false; }
}
