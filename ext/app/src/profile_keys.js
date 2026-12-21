// Allowed profile keys (mirror of cpdb.profile_options as of 2026-12-20; flags v2.1 keys use these prefixes).
const k = (p, s) => s.split(",").map((x) => p + x);
export const DIETS = new Set(k("d_", "alcohol_free,clean_beauty,cruelty_free,dairy_free,dash,fragrance_free,gluten_free,halal,high_fiber,high_protein,jain,keto,kosher,lacto_vegetarian,low_carb,low_fat,low_fodmap,low_sodium,low_sugar,mediterranean,mineral_oil_free,non_gmo,no_pork,no_red_meat,no_seed_oils,no_sweeteners,no_ultra_processed,organic,ovo_vegetarian,paleo,palm_oil_free,paraben_free,pescatarian,silicone_free,sugar_free,sulfate_free,vegan,vegan_cosmetics,vegetarian,whole30"));
export const ALLERGIES = new Set(k("al_", "celery,cocamidopropyl_betaine,coconut,corn,crustaceans,eggs,fish,formaldehyde,fragrance_allergens,gluten,isothiazolinones,lanolin,latex_fruits,lupin,milk,molluscs,mustard,nickel,parabens,peanuts,ppd_hair_dye,propylene_glycol,sesame,soy,sulphites,tree_nuts"));
export const INTOLERANCES = new Set(k("in_", "alcohol_food,artificial_colours,benzoates,caffeine,fodmap,fructose,gluten_sensitivity,histamine,lactose,msg_glutamate,nitrites,polyols,spicy_capsaicin,sulphites,tartrazine"));
export const CONDITIONS = new Set(k("c_", "acne,adhd,anxiety_insomnia,asthma,atopic_dermatitis,breastfeeding,celiac,contact_dermatitis,diabetes,fatty_liver,gerd,gout,heart_disease,high_cholesterol,hypertension,ibs,infant,kidney_disease,migraine,obesity,osteoporosis,photosensitivity,pku,pregnancy,psoriasis,rosacea,seborrheic_dermatitis,sensitive_skin,young_children"));
export const SEVERITIES = ["grave", "intolerancia", "preferencia"];

export const AL_LABEL_ES = {
  al_gluten: "gluten", al_crustaceans: "crustáceos", al_eggs: "huevo", al_fish: "pescado", al_peanuts: "maní", al_soy: "soya", al_milk: "leche",
  al_tree_nuts: "frutos secos", al_celery: "apio", al_mustard: "mostaza", al_sesame: "ajonjolí", al_sulphites: "sulfitos", al_lupin: "altramuz",
  al_molluscs: "moluscos", al_corn: "maíz", al_coconut: "coco", al_latex_fruits: "frutas del látex",
};
