// Pet food score (dogs and cats): label-safety + composition score from the ingredient list and, when printed, the guaranteed analysis.
// Method (neutral, no paid placement): nutrient floors are the AAFCO dog/cat food nutrient profiles (dry-matter basis, same order of magnitude as FEDIAF);
// toxic-ingredient list from veterinary toxicology sources (Cornell, Pet Poison Helpline, Front. Vet. Sci. 2016); preservative / colour concerns are marked as
// "cautions", not proofs. WSAVA warns that an ingredient list alone cannot prove quality, so ingredient "quality" carries a small weight and the score never
// claims the food is nutritionally complete: it says what the label shows. No ingredients -> no score ("Sin datos"), never a guess.
import { pyRound } from "./pyutil.js";

export const VERSION = "score_pet-v1-2026-12-22";
const BANDS = [[75, "Excelente"], [50, "Bueno"], [25, "Regular"], [0, "Malo"]];
const bandOf = (s) => { for (const [lo, b] of BANDS) if (s >= lo) return b; return "Malo"; };
const DISCLAIMER = "Información de referencia sobre la etiqueta; no reemplaza la opinión de tu veterinario, sobre todo si tu mascota tiene una enfermedad o una dieta especial.";

export const norm = (s) => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
  .replace(/&lt;|&gt;|<[^>]{0,60}>/g, " ").replace(/\s+/g, " ").trim();

const CAT_RX = /\b(gatos?|gatit[oa]s?|felin[oa]s?|cats?|kittens?)\b/;
const DOG_RX = /\b(perros?|perrit[oa]s?|canin[oa]s?|cachorros?|dogs?|puppy|puppies)\b/;
const PUP_RX = /\b(cachorros?|puppy|puppies|kittens?|gatit[oa]s?|junior|crecimiento|growth|starter)\b/;
const SENIOR_RX = /\b(senior|mayor(?:es)?|maduros?|mature|7\+|adulto mayor|sênior)\b/;
const WET_RX = /\b(humed[oa]s?|lata|latas|pouch|pouche|pate|stew|gravy|salsa|sobres?|wet|churu|puree|pure|caldo)\b/;
const TREAT_RX = /\b(snacks?|premios?|galletas?|huesos?|treats?|dental|stick|sticks|masticables?|churu|golosinas?|bocaditos?|rawhide|palitos?)\b/;
const SUPP_RX = /\b(suplementos?|vitaminas?|omega|condroit\w*|glucosamina|probioticos?|antipulgas?|desparasit\w*|medicad[oa]|shampoo|arena|juguetes?)\b/;

/** What the product is, from the name (the category is retailer free text). */
export function petContext(p) {
  const name = norm(p.name), cat = norm(p.category), hay = `${name} ${cat}`;
  const cat_ = CAT_RX.test(name) || (!DOG_RX.test(name) && CAT_RX.test(cat));
  const dog_ = DOG_RX.test(name) || (!CAT_RX.test(name) && DOG_RX.test(cat));
  const species = cat_ && !dog_ ? "gato" : dog_ && !cat_ ? "perro" : "mascota";
  const stage = PUP_RX.test(name) ? "cachorro" : SENIOR_RX.test(name) ? "senior" : "adulto";
  const wet = WET_RX.test(name) && !/seco|croqueta|kibble/.test(name);
  const treat = TREAT_RX.test(name) && !/\balimento (?:completo|balanceado)\b/.test(name);
  const supp = SUPP_RX.test(name);
  return { species, stage, form: supp ? "otro" : treat ? "snack" : wet ? "humedo" : "seco", hay };
}

// ingredient rules --------------------------------------------------------
const rx = (s) => new RegExp("(?<![a-z0-9])(?:" + s + ")(?![a-z0-9])");
const TOXIC = [
  ["xilitol", rx("xilitol|xylitol"), "El xilitol es muy tóxico para los perros (baja el azúcar en sangre y daña el hígado)."],
  ["chocolate", rx("chocolate|cacao|teobromina|theobromine"), "El chocolate y el cacao son tóxicos para perros y gatos."],
  ["uvas", rx("uvas?|pasas?|uvas pasas|raisins?|grapes?|sultanas?"), "Las uvas y las pasas pueden causar falla renal en perros y gatos."],
  ["cebolla", rx("cebolla|cebollas|cebollin|puerro|chalota|onion|leek"), "La cebolla y sus parientes dañan los glóbulos rojos de perros y gatos."],
  ["macadamia", rx("macadamia|macadamias"), "Las nueces de macadamia son tóxicas para los perros."],
  ["alcohol", rx("alcohol etilico|alcohol|etanol|ethanol"), "El alcohol es tóxico para perros y gatos."],
  ["cafeina", rx("cafeina|caffeine|guarana"), "La cafeína es tóxica para perros y gatos."],
];
const CAUTION = [
  ["ajo", rx("ajo|ajos|garlic"), 10, "Contiene ajo: en cantidad puede dañar los glóbulos rojos; consulta si es de uso diario."],
  ["propilenglicol", rx("propilenglicol|propylene glycol|propilen glicol"), 0, ""],
  ["bha_bht", rx("bha|bht|butilhidroxianisol|butilhidroxitolueno|butylated hydroxy\\w+"), 10, "Conservante sintético (BHA/BHT): hay dudas sobre su uso diario; prefiere conservantes naturales (tocoferoles, romero)."],
  ["etoxiquina", rx("etoxiquina|ethoxyquin"), 12, "Etoxiquina: conservante sintético con uso restringido en alimentos para mascotas en algunos países."],
  ["colorante", rx("tartrazina|amarillo (?:5|6|n\\w*\\s?[56])|rojo (?:40|allura)|azul (?:1|2)|colorantes? artificiales?|artificial colou?rs?|e1[0-9]{2}|ci [0-9]{5}|allura red|brilliant blue|sunset yellow"), 5, "Colorantes artificiales: no aportan nada a tu mascota; solo hacen que la comida se vea más apetitosa para ti."],
  ["dioxido_titanio", rx("dioxido de titanio|titanium dioxide|e171"), 4, "Dióxido de titanio: colorante blanco sin función nutricional."],
  ["azucar", rx("azucar|sacarosa|jarabe de glucosa|jarabe de maiz|glucosa|fructosa|dextrosa|melaza|miel|sugar|syrup|caramelo"), 8, "Contiene azúcar añadido: las mascotas no lo necesitan y favorece la obesidad y los problemas dentales."],
  ["sal", rx("sal|cloruro de sodio|salt"), 1, "Contiene sal añadida (normal en pequeña cantidad)."],
  ["sabor_artificial", rx("saborizantes? artificiales?|aromatizantes? artificiales?|artificial flavou?rs?"), 3, "Saborizantes artificiales."],
];
const NATURAL_PRESERV = rx("tocoferoles?|tocopherols?|romero|rosemary|acido ascorbico|vitamina e|acido citrico");
const ANIMAL_FIRST = rx("pollo|carne|res|vacuno|cordero|pavo|pescado|salmon|atun|trucha|cerdo|pato|conejo|ternera|venado|huevo|higado|harina de (?:carne|pollo|pescado|ave|aves|salmon|cordero|pavo)|chicken|beef|lamb|turkey|fish|salmon|tuna|egg|scallop|duck|meat");
const CEREAL_FIRST = rx("maiz|trigo|arroz|sorgo|cebada|avena|harina de (?:maiz|trigo|arroz|soya|soja)|gluten de maiz|soya|soja|corn|wheat|rice|soy|gluten");
const BYPRODUCT = rx("subproductos?|menudencias?|visceras?|by-?products?|mecanicamente separad[ao]");
const COMPLETE_RX = /alimento (?:completo|balanceado)|completo y balanceado|nutricionalmente (?:completo|balanceado)|aafco|fediaf|dieta completa|complete and balanced/;

// guaranteed analysis ("Proteína 26% mín.", "Pt 6% Gr 7% fibra 12% humedad 13% ceniza") --------------------------
const NUMRX = "(\\d{1,2}(?:[.,]\\d{1,2})?)";
const GA_FIELDS = [
  ["protein", ["proteina(?: cruda| bruta)?", "prot\\.?", "pt", "crude protein", "protein"]],
  ["fat", ["grasa(?: cruda| bruta)?", "extracto etereo", "gr", "fat", "crude fat"]],
  ["fiber", ["fibra(?: cruda| bruta)?", "fibra", "fiber", "crude fiber"]],
  ["moisture", ["humedad", "moisture"]],
  ["ash", ["ceniza(?:s)?", "ash"]],
  ["calcium", ["calcio", "calcium"]],
  ["phosphorus", ["fosforo", "phosphorus"]],
];
export function parseAnalysis(text) {
  const t = norm(text);
  const out = {};
  for (const [key, labels] of GA_FIELDS) {
    for (const lab of labels) {
      const r = new RegExp("(?<![a-z])" + lab + "\\s*(?:\\(?(?:min|max|minima|maxima|min\\.|max\\.)\\)?\\.?)?\\s*[:.]?\\s*(?:min\\.?|max\\.?|minimo|maximo)?\\s*" + NUMRX + "\\s*%?");
      const m = r.exec(t);
      if (m) { const v = Number(m[1].replace(",", ".")); if (Number.isFinite(v) && v >= 0 && v <= 100) { out[key] = v; break; } }
    }
  }
  return out;
}
// AAFCO dog/cat food nutrient profiles, minimums on a dry-matter basis (%): [protein, fat]
const FLOOR = { perro: { adulto: [18, 5.5], senior: [18, 5.5], cachorro: [22.5, 8.5] }, gato: { adulto: [26, 9], senior: [26, 9], cachorro: [30, 9] } };
const ingredientText = (p) => String(p.ingredients ?? p.ingredients_text ?? "");
const firstIngredients = (t, n = 3) => t.split(/[,;]/).map((s) => s.trim()).filter(Boolean).slice(0, n);

export function scorePet(product) {
  const p = product || {};
  const ctx = petContext(p);
  const raw = ingredientText(p);
  const ing = norm(raw);
  const reasons = [], caps = [], alerts = [];
  const out = (score, band, extra = {}) => ({ score, band, kind: "mascota", subcategory: `${ctx.species}_${ctx.form}`, species: ctx.species, form: ctx.form, stage: ctx.stage, alerts, caps, reasons, confidence: 0, version: VERSION, disclaimer: DISCLAIMER, ...extra });

  if (ctx.form === "otro") return out(null, "Sin datos", { reasons: ["Sin puntaje: parece un suplemento, un artículo de cuidado o un accesorio para mascotas, no un alimento."] });
  if (ing.length < 8) return out(null, "Sin datos", { reasons: ["Sin datos: no tenemos la lista de ingredientes de este producto. Sin ingredientes no mostramos puntaje (sin datos no significa malo)."] });

  let score = 70;
  const sp = ctx.species === "mascota" ? "perros y gatos" : ctx.species === "gato" ? "gatos" : "perros";
  reasons.push(`Puntaje de la etiqueta para ${sp} (${ctx.form === "snack" ? "snack o premio" : ctx.form === "humedo" ? "comida húmeda" : "comida seca"}). No mide si el alimento es completo para tu mascota ni reemplaza a tu veterinario.`);

  // 1) toxic ingredients: hard cap
  const toxic = TOXIC.filter(([, r]) => r.test(ing));
  // "extracto/polifenoles de uva" is not whole fruit: caution only
  const realToxic = toxic.filter(([k]) => !(k === "uvas" && /(?:extracto|polifenoles?|semilla|aceite)\s+de\s+uva|grape (?:seed|extract)|polifenoles? de uva/.test(ing)));
  for (const [k, , msg] of realToxic) { alerts.push({ code: `toxico_${k}`, level: "rojo", text: msg }); caps.push(`toxico_${k}<=24`); score = Math.min(score, 24); reasons.push(msg); }
  if (toxic.length && !realToxic.length) { score -= 6; reasons.push("Contiene extracto de uva: la fruta entera es tóxica, el extracto en pequeña cantidad no suele serlo; confírmalo con tu veterinario."); }
  if (/(?<![a-z])(?:extracto de )?(?:te verde|green tea)(?![a-z])/.test(ing) && !realToxic.some(([k]) => k === "cafeina")) { /* tea extract is common in treats; not penalised */ }

  // 2) propylene glycol: banned in cat food (FDA), a caution in dog food
  if (TOXIC && CAUTION[1][1].test(ing)) {
    if (ctx.species === "gato" || ctx.species === "mascota") { alerts.push({ code: "propilenglicol_gato", level: "rojo", text: "Propilenglicol: no se permite en alimento para gatos (daña sus glóbulos rojos)." }); caps.push("propilenglicol<=39"); score = Math.min(score - 15, 39); reasons.push("Contiene propilenglicol, que no es apto para gatos."); }
    else { score -= 8; reasons.push("Contiene propilenglicol: en perros se tolera en poca cantidad, pero es mejor evitarlo."); }
  }

  // 3) cautions
  for (const [k, r, pen, msg] of CAUTION) {
    if (k === "propilenglicol" || !pen) continue;
    if (k === "colorante" && /extracto de hierbas|color caramelo|color natural|monascus|colorante natural/.test(ing) && !r.test(ing)) continue;
    if (r.test(ing)) {
      if (k === "azucar" && /(?:miel de abejas|miel)\b/.test(ing) && !/azucar|sacarosa|jarabe|glucosa|fructosa|dextrosa|melaza|sugar|syrup/.test(ing)) { score -= 3; reasons.push("Contiene miel: es azúcar natural, pero igual no aporta lo que tu mascota necesita."); continue; }
      score -= pen; reasons.push(msg); alerts.push({ code: k, level: pen >= 8 ? "naranja" : "amarillo", text: msg });
    }
  }
  const synthPres = /bha|bht|butilhidroxi|etoxiquina|ethoxyquin/.test(ing);
  if (!synthPres && NATURAL_PRESERV.test(ing)) { score += 4; reasons.push("Se conserva con antioxidantes naturales (tocoferoles / romero)."); }

  // 4) composition signals (small weight: the ingredient list alone cannot prove quality)
  const first = firstIngredients(ing);
  const f0 = first[0] || "";
  if (ctx.form !== "snack" || true) {
    if (ANIMAL_FIRST.test(f0) && !BYPRODUCT.test(f0)) { score += 8; reasons.push("El primer ingrediente es de origen animal."); }
    else if (BYPRODUCT.test(f0)) { score -= 2; reasons.push("El primer ingrediente es de subproductos o vísceras: aportan proteína, pero la calidad varía."); }
    else if (CEREAL_FIRST.test(f0)) { const pen = ctx.species === "gato" ? 8 : 4; score -= pen; reasons.push(ctx.species === "gato" ? "El primer ingrediente es un cereal: los gatos son carnívoros estrictos y necesitan proteína animal." : "El primer ingrediente es un cereal: aporta energía, pero poca proteína animal."); }
  }
  if (ctx.species === "gato" && /soya|soja|gluten de maiz|harina de soya/.test(first.join(" ")) && !ANIMAL_FIRST.test(f0)) { score -= 4; reasons.push("La proteína viene sobre todo de vegetales: en gatos es menos adecuada."); }

  // 5) guaranteed analysis vs nutrient floors (dry matter), only for foods meant as the main diet
  const ga = parseAnalysis(raw);
  const haveGA = ga.protein !== undefined || ga.fat !== undefined;
  let dmDone = false;
  if (haveGA && ctx.form !== "snack" && ctx.species !== "mascota") {
    const moist = ga.moisture !== undefined ? ga.moisture : ctx.form === "humedo" ? 78 : 10;
    const dm = Math.max(5, 100 - moist);
    const [pMin, fMin] = FLOOR[ctx.species][ctx.stage];
    if (ga.protein !== undefined) {
      const pdm = pyRound(ga.protein * 100 / dm, 1);
      if (pdm < pMin) { score -= 15; caps.push("proteina_baja<=69"); score = Math.min(score, 69); reasons.push(`Proteína ${pdm}% en base seca, por debajo del mínimo de referencia (${pMin}%) para ${ctx.species === "gato" ? "gatos" : "perros"} ${ctx.stage === "cachorro" ? "en crecimiento" : "adultos"}.`); }
      else { score += 6; reasons.push(`Proteína ${pdm}% en base seca: cumple el mínimo de referencia (${pMin}%).`); }
      dmDone = true;
    }
    if (ga.fat !== undefined) {
      const fdm = pyRound(ga.fat * 100 / dm, 1);
      if (fdm < fMin) { score -= 8; reasons.push(`Grasa ${fdm}% en base seca, por debajo del mínimo de referencia (${fMin}%).`); }
      else reasons.push(`Grasa ${fdm}% en base seca: cumple el mínimo de referencia (${fMin}%).`);
      dmDone = true;
    }
    if (ga.calcium !== undefined && ga.phosphorus !== undefined && ga.phosphorus > 0) {
      const ratio = pyRound(ga.calcium / ga.phosphorus, 2);
      if (ratio < 1 || ratio > 2) { score -= 4; reasons.push(`Relación calcio:fósforo ${ratio}:1, fuera del rango de referencia (1:1 a 2:1).`); }
      else reasons.push(`Relación calcio:fósforo ${ratio}:1, dentro del rango de referencia (1:1 a 2:1).`);
    }
    if (ga.fiber !== undefined && ga.fiber * 100 / dm > 10) { score -= 3; reasons.push(`Fibra alta (${pyRound(ga.fiber * 100 / dm, 1)}% en base seca).`); }
  } else if (haveGA && ctx.form === "snack") reasons.push("Es un snack: se evalúan solo sus ingredientes, no como alimento principal.");

  // 6) labelling
  const hayAll = norm(`${p.name || ""} ${p.category || ""} ${raw}`);
  if (/registro ica|reg\.? ica|ica n[o°]/.test(hayAll)) reasons.push("La etiqueta muestra registro ICA (obligatorio en Colombia para alimentos de animales).");
  const completeClaim = COMPLETE_RX.test(hayAll);
  if (ctx.form !== "snack") {
    if (completeClaim) { score += 5; reasons.push("La etiqueta declara que es un alimento completo y balanceado."); }
    else reasons.push("No vimos en nuestros datos si el empaque dice que es un alimento completo y balanceado: revísalo en la etiqueta.");
  } else reasons.push("Es un snack o premio: no debe reemplazar la comida principal; mantenlo por debajo del 10 % de las calorías del día.");

  if (!alerts.length) { score += 6; }
  // without a printed analysis or a complete-and-balanced claim the label cannot support the top band
  if (!dmDone && !completeClaim) { caps.push("sin_respaldo<=74"); reasons.push("Solo tenemos la lista de ingredientes (sin análisis garantizado ni declaración de alimento completo): por eso no pasa de «Bueno»."); }
  score = Math.max(0, Math.min(100, score));
  for (const cp of caps) { const m = /<=(\d+)$/.exec(cp); if (m) score = Math.min(score, Number(m[1])); }
  score = pyRound(score);
  let conf = 0.55;
  if (haveGA && dmDone) conf += 0.2;
  if (ing.length < 40) conf -= 0.15;
  if (ctx.species === "mascota") conf -= 0.1;
  if (!completeClaim && ctx.form !== "snack") conf -= 0.05;
  conf = pyRound(Math.max(0.2, Math.min(0.9, conf)), 2);
  if (!reasons.some((r) => /^(Contiene|Conservante|Colorantes|Etoxiquina|Dióxido|Proteína \d|Grasa)/.test(r)) && score >= 75) reasons.push("Sin ingredientes de riesgo en la lista que tenemos.");
  return out(score, bandOf(score), { reasons, confidence: conf, analysis: haveGA ? ga : null, first_ingredients: first, complete_claim: completeClaim });
}
