// Personal layer: applies the user's profile to the stored per-product flags (cpdb.product_flags.flags = {key:[status,[reasons]]}).
// Status vocab (flags v2.1): allergens contains|traces|free|not_detected|unknown; intolerances + reduced; diets yes|likely|caution|no|unknown;
// conditions avoid|caution|ok|unknown. Output levels: danger | warning | notice | check | ok | unknown.
import { AL_LABEL_ES } from "./profile_keys.js";

export const DOCTOR_LINE = "Consulta a tu médico o nutricionista.";
export const PACKAGE_LINE = "Revisa siempre el empaque.";
const HARD_CONDITIONS = new Set(["c_celiac", "c_pku"]);   // an "avoid" here is a medical hard stop, not a nudge
const LEVEL_ORDER = { danger: 0, warning: 1, notice: 2, check: 3, unknown: 4, ok: 5 };

const labelOf = (key) => AL_LABEL_ES[key] || key.replace(/^(al|in|d|c)_/, "").replace(/_/g, " ");
const pair = (flags, key) => { const v = flags?.[key]; return Array.isArray(v) ? [v[0] || "unknown", Array.isArray(v[1]) ? v[1] : []] : ["unknown", []]; };

function allergyRow(key, severity, tracesMatter, status, reasons) {
  const label = labelOf(key);
  const strict = severity === "grave" || severity === undefined;
  let level, headline;
  if (status === "contains") { level = "danger"; headline = `¡Ojo! Tiene ${label}`; }
  else if (status === "traces") {
    if (strict && tracesMatter) { level = "danger"; headline = `¡Ojo! Puede tener trazas de ${label}`; }
    else { level = "notice"; headline = `Puede tener trazas de ${label}`; }
  } else if (status === "reduced") { level = "notice"; headline = `Contenido reducido de ${label}`; }
  else if (status === "free") { level = "ok"; headline = `Declarado sin ${label} en el empaque`; }
  else if (status === "not_detected") { level = "check"; headline = `No encontramos ${label} en los ingredientes. ${PACKAGE_LINE}`; }
  else { level = "unknown"; headline = `No sabemos: falta la lista de ingredientes (${label})`; }
  return { key, layer: "allergy", severity: severity || "grave", status, level, headline, reasons };
}

/**
 * profile: {allergies:[{key,severity}], intolerances:[key], diets:[key], conditions:[key], traces_matter, custom_avoid:[text]}
 * opts.healthConsent: conditions are ignored (not even evaluated) without explicit consent.
 * opts.ingredients: raw ingredient text, used only for the user's free-text "avoid" terms.
 */
export function applyProfile(flags, profile = {}, opts = {}) {
  const rows = [];
  const tracesMatter = profile.traces_matter !== false;
  for (const a of profile.allergies || []) {
    const [st, rs] = pair(flags, a.key);
    rows.push(allergyRow(a.key, a.severity, tracesMatter, st, rs));
  }
  for (const key of profile.intolerances || []) {
    const [st, rs] = pair(flags, key);
    const label = labelOf(key);
    const map = { contains: ["warning", `Contiene ${label}`], traces: ["notice", `Puede tener trazas (${label})`], reduced: ["notice", `Contenido reducido (${label})`],
      free: ["ok", `Declarado sin ${label}`], not_detected: ["ok", `No encontramos ${label}`], unknown: ["unknown", `No sabemos (${label})`] };
    const [level, headline] = map[st] || map.unknown;
    rows.push({ key, layer: "intolerance", status: st, level, headline, reasons: rs });
  }
  for (const key of profile.diets || []) {
    const [st, rs] = pair(flags, key);
    const label = labelOf(key);
    const map = { yes: ["ok", `Encaja con tu dieta (${label})`], likely: ["ok", `Probablemente encaja (${label})`], caution: ["check", `Revisa: dudoso para ${label}`],
      no: ["warning", `No encaja con tu dieta (${label})`], unknown: ["unknown", `No sabemos (${label})`] };
    const [level, headline] = map[st] || map.unknown;
    rows.push({ key, layer: "diet", status: st, level, headline, reasons: rs });
  }
  if (opts.healthConsent) {
    for (const key of profile.conditions || []) {
      const [st, rs] = pair(flags, key);
      const label = labelOf(key);
      const map = { avoid: ["warning", `Mejor evitarlo con ${label}`], caution: ["warning", `Precaución con ${label}`], ok: ["ok", `Sin alertas para ${label}`], unknown: ["unknown", `No sabemos (${label})`] };
      const [level, headline] = map[st] || map.unknown;
      rows.push({ key, layer: "condition", status: st, level, headline, reasons: rs, note: DOCTOR_LINE, hard: st === "avoid" && HARD_CONDITIONS.has(key) });
    }
  }
  const custom = (profile.custom_avoid || []).map((s) => String(s).toLowerCase().trim()).filter((s) => s.length >= 3);
  if (custom.length && opts.ingredients) {
    const text = String(opts.ingredients).toLowerCase();
    for (const term of custom) if (text.includes(term)) rows.push({ key: `custom:${term}`, layer: "custom", status: "contains", level: "warning", headline: `Tiene ${term}, que quieres evitar`, reasons: [term] });
  }
  rows.sort((a, b) => LEVEL_ORDER[a.level] - LEVEL_ORDER[b.level]);
  const hard_fail = rows.some((r) => r.level === "danger" || r.hard);
  const counts = {};
  for (const r of rows) counts[r.level] = (counts[r.level] || 0) + 1;
  const problems = rows.filter((r) => ["danger", "warning", "notice", "check"].includes(r.level));
  const anyUnknown = rows.some((r) => r.level === "unknown");
  const summary = !rows.length ? null
    : hard_fail ? "No apto para ti"
      : problems.some((r) => r.level !== "check") ? "Con alertas para tu perfil"
        : anyUnknown ? "Faltan datos para tu perfil" : `Encaja con tu perfil. ${PACKAGE_LINE}`;
  return { hard_fail, summary, counts, rows, has_profile: rows.length > 0, conditions_evaluated: Boolean(opts.healthConsent) };
}

/** Does a candidate product (by its flags) pass the user's hard filters? Used by alternatives. */
export function passesHardFilters(flags, profile = {}) {
  const tracesMatter = profile.traces_matter !== false;
  for (const a of profile.allergies || []) {
    const [st] = pair(flags, a.key);
    const strict = a.severity === "grave" || a.severity === undefined;
    if (st === "contains") return false;
    if (st === "traces" && strict && tracesMatter) return false;
    if (st === "unknown" && strict) return false;           // no ingredient list: never offer as a safe swap
  }
  for (const key of profile.diets || []) if (pair(flags, key)[0] === "no") return false;
  for (const key of profile.conditions || []) { if (HARD_CONDITIONS.has(key) && pair(flags, key)[0] === "avoid") return false; }
  return true;
}
