import { json } from "./lib/http.js";
import CONFIG from "./app_config.json" with { type: "json" };

/** Server-driven config for the native app. DATA ONLY (no code): copy overrides, store names, flags, min version, banner, demo EANs. */
export function appConfigHandler() {
  return json(CONFIG, 200, { "cache-control": "public, max-age=300, s-maxage=300" });
}
