// Opciones de perfil (claves = FLAGS v2.1). Etiquetas [es-CO, en, pt, fr]. Emoji decorativo (aria-hidden).
const A = (s) => s.split('|');
const O = (e, es, en, pt, fr) => ({ e, l: [es, en, pt, fr] });
export const LAYERS = {
  allergies: {
    top: ['gluten', 'milk', 'eggs', 'peanuts', 'tree_nuts', 'soy', 'fish', 'crustaceans', 'molluscs', 'sesame', 'mustard', 'celery', 'sulphites', 'lupin'],
    more: ['corn', 'coconut', 'latex_fruits', 'fragrance_allergens', 'isothiazolinones', 'formaldehyde', 'parabens', 'ppd_hair_dye', 'lanolin', 'nickel', 'propylene_glycol', 'cocamidopropyl_betaine'],
    items: {
      gluten: O('🌾', 'Gluten', 'Gluten', 'Glúten', 'Gluten'),
      milk: O('🥛', 'Leche y derivados', 'Milk and dairy', 'Leite e derivados', 'Lait et produits laitiers'),
      eggs: O('🥚', 'Huevo', 'Eggs', 'Ovos', 'Œufs'),
      peanuts: O('🥜', 'Maní', 'Peanuts', 'Amendoim', 'Arachides'),
      tree_nuts: O('🌰', 'Frutos secos', 'Tree nuts', 'Frutos de casca rija', 'Fruits à coque'),
      soy: O('🫘', 'Soya', 'Soy', 'Soja', 'Soja'),
      fish: O('🐟', 'Pescado', 'Fish', 'Peixe', 'Poisson'),
      crustaceans: O('🦐', 'Crustáceos', 'Crustaceans', 'Crustáceos', 'Crustacés'),
      molluscs: O('🦪', 'Moluscos', 'Molluscs', 'Moluscos', 'Mollusques'),
      sesame: O('⚪', 'Ajonjolí', 'Sesame', 'Gergelim', 'Sésame'),
      mustard: O('🟡', 'Mostaza', 'Mustard', 'Mostarda', 'Moutarde'),
      celery: O('🥬', 'Apio', 'Celery', 'Aipo', 'Céleri'),
      sulphites: O('🍷', 'Sulfitos', 'Sulphites', 'Sulfitos', 'Sulfites'),
      lupin: O('🌼', 'Altramuz (lupino)', 'Lupin', 'Tremoço', 'Lupin'),
      corn: O('🌽', 'Maíz', 'Corn', 'Milho', 'Maïs'),
      coconut: O('🥥', 'Coco', 'Coconut', 'Coco', 'Noix de coco'),
      latex_fruits: O('🍌', 'Frutas con látex (banano, aguacate, kiwi)', 'Latex-fruit (banana, avocado, kiwi)', 'Frutas do látex (banana, abacate, kiwi)', 'Fruits du latex (banane, avocat, kiwi)'),
      fragrance_allergens: O('🧴', 'Fragancias alergénicas', 'Fragrance allergens', 'Alergénios de fragrância', 'Allergènes de parfum'),
      isothiazolinones: O('🧴', 'Isotiazolinonas', 'Isothiazolinones', 'Isotiazolinonas', 'Isothiazolinones'),
      formaldehyde: O('🧴', 'Formaldehído y liberadores', 'Formaldehyde and releasers', 'Formaldeído e liberadores', 'Formaldéhyde et libérateurs'),
      parabens: O('🧴', 'Parabenos', 'Parabens', 'Parabenos', 'Parabènes'),
      ppd_hair_dye: O('🧴', 'PPD (tinte de cabello)', 'PPD (hair dye)', 'PPD (tintura)', 'PPD (teinture)'),
      lanolin: O('🐑', 'Lanolina', 'Lanolin', 'Lanolina', 'Lanoline'),
      nickel: O('🧴', 'Níquel', 'Nickel', 'Níquel', 'Nickel'),
      propylene_glycol: O('🧴', 'Propilenglicol', 'Propylene glycol', 'Propilenoglicol', 'Propylène glycol'),
      cocamidopropyl_betaine: O('🧴', 'Cocamidopropil betaína', 'Cocamidopropyl betaine', 'Cocamidopropil betaína', 'Cocamidopropyl bétaïne'),
    },
  },
  intolerances: {
    top: ['lactose', 'gluten_sensitivity', 'fructose', 'polyols', 'histamine', 'sulphites', 'caffeine', 'msg_glutamate'],
    more: ['artificial_colours', 'tartrazine', 'benzoates', 'nitrites', 'fodmap', 'spicy_capsaicin', 'alcohol_food'],
    items: {
      lactose: O('🥛', 'Lactosa', 'Lactose', 'Lactose', 'Lactose'),
      gluten_sensitivity: O('🌾', 'Sensibilidad al gluten', 'Gluten sensitivity', 'Sensibilidade ao glúten', 'Sensibilité au gluten'),
      fructose: O('🍎', 'Fructosa', 'Fructose', 'Frutose', 'Fructose'),
      polyols: O('🍬', 'Polioles (sorbitol, xilitol)', 'Polyols (sorbitol, xylitol)', 'Polióis (sorbitol, xilitol)', 'Polyols (sorbitol, xylitol)'),
      histamine: O('🧀', 'Histamina', 'Histamine', 'Histamina', 'Histamine'),
      sulphites: O('🍷', 'Sulfitos', 'Sulphites', 'Sulfitos', 'Sulfites'),
      caffeine: O('☕', 'Cafeína', 'Caffeine', 'Cafeína', 'Caféine'),
      msg_glutamate: O('🧂', 'Glutamato (MSG)', 'Glutamate (MSG)', 'Glutamato (MSG)', 'Glutamate (MSG)'),
      artificial_colours: O('🎨', 'Colorantes artificiales', 'Artificial colours', 'Corantes artificiais', 'Colorants artificiels'),
      tartrazine: O('🟨', 'Tartrazina', 'Tartrazine', 'Tartrazina', 'Tartrazine'),
      benzoates: O('🧪', 'Benzoatos', 'Benzoates', 'Benzoatos', 'Benzoates'),
      nitrites: O('🥓', 'Nitritos y nitratos', 'Nitrites and nitrates', 'Nitritos e nitratos', 'Nitrites et nitrates'),
      fodmap: O('🧅', 'FODMAP', 'FODMAP', 'FODMAP', 'FODMAP'),
      spicy_capsaicin: O('🌶️', 'Picante (capsaicina)', 'Spicy (capsaicin)', 'Picante (capsaicina)', 'Piment (capsaïcine)'),
      alcohol_food: O('🍺', 'Alcohol en alimentos', 'Alcohol in food', 'Álcool em alimentos', 'Alcool dans les aliments'),
    },
  },
  diets: {
    top: ['vegan', 'vegetarian', 'gluten_free', 'dairy_free', 'low_sodium', 'low_sugar', 'keto', 'high_protein', 'pescatarian', 'no_ultra_processed', 'halal', 'kosher'],
    more: ['lacto_vegetarian', 'ovo_vegetarian', 'no_red_meat', 'no_pork', 'jain', 'low_carb', 'paleo', 'whole30', 'mediterranean', 'dash', 'sugar_free', 'no_sweeteners', 'low_fat', 'high_fiber', 'low_fodmap', 'alcohol_free', 'organic', 'non_gmo', 'palm_oil_free', 'no_seed_oils',
      'clean_beauty', 'vegan_cosmetics', 'cruelty_free', 'fragrance_free', 'paraben_free', 'sulfate_free', 'silicone_free', 'mineral_oil_free'],
    items: {
      vegan: O('🌱', 'Vegana', 'Vegan', 'Vegana', 'Végane'), vegetarian: O('🥕', 'Vegetariana', 'Vegetarian', 'Vegetariana', 'Végétarien'),
      lacto_vegetarian: O('🥛', 'Lacto-vegetariana', 'Lacto-vegetarian', 'Lacto-vegetariana', 'Lacto-végétarien'), ovo_vegetarian: O('🥚', 'Ovo-vegetariana', 'Ovo-vegetarian', 'Ovo-vegetariana', 'Ovo-végétarien'),
      pescatarian: O('🐟', 'Pescetariana', 'Pescatarian', 'Pescetariana', 'Pescétarien'), no_red_meat: O('🥩', 'Sin carne roja', 'No red meat', 'Sem carne vermelha', 'Sans viande rouge'),
      no_pork: O('🐖', 'Sin cerdo', 'No pork', 'Sem porco', 'Sans porc'), halal: O('☪️', 'Halal', 'Halal', 'Halal', 'Halal'), kosher: O('✡️', 'Kosher', 'Kosher', 'Kosher', 'Casher'), jain: O('🕉️', 'Jainista', 'Jain', 'Jainista', 'Jaïn'),
      gluten_free: O('🌾', 'Sin gluten', 'Gluten-free', 'Sem glúten', 'Sans gluten'), dairy_free: O('🥛', 'Sin lácteos', 'Dairy-free', 'Sem laticínios', 'Sans produits laitiers'),
      keto: O('🥑', 'Keto', 'Keto', 'Keto', 'Keto'), low_carb: O('🍞', 'Bajo en carbohidratos', 'Low carb', 'Baixo em carboidratos', 'Pauvre en glucides'),
      paleo: O('🍖', 'Paleo', 'Paleo', 'Paleo', 'Paléo'), whole30: O('🥗', 'Whole30', 'Whole30', 'Whole30', 'Whole30'), mediterranean: O('🫒', 'Mediterránea', 'Mediterranean', 'Mediterrânea', 'Méditerranéen'),
      dash: O('💓', 'DASH', 'DASH', 'DASH', 'DASH'), low_sodium: O('🧂', 'Bajo en sodio', 'Low sodium', 'Baixo em sódio', 'Pauvre en sodium'),
      low_sugar: O('🍬', 'Bajo en azúcar', 'Low sugar', 'Baixo em açúcar', 'Pauvre en sucre'), sugar_free: O('🚫', 'Sin azúcar', 'Sugar-free', 'Sem açúcar', 'Sans sucre'),
      no_sweeteners: O('🧪', 'Sin edulcorantes', 'No sweeteners', 'Sem adoçantes', 'Sans édulcorants'), low_fat: O('🧈', 'Bajo en grasa', 'Low fat', 'Baixo em gordura', 'Pauvre en graisses'),
      high_protein: O('💪', 'Alto en proteína', 'High protein', 'Rico em proteína', 'Riche en protéines'), high_fiber: O('🌿', 'Alto en fibra', 'High fibre', 'Rico em fibra', 'Riche en fibres'),
      low_fodmap: O('🧅', 'Bajo en FODMAP', 'Low FODMAP', 'Baixo FODMAP', 'Pauvre en FODMAP'), alcohol_free: O('🍹', 'Sin alcohol', 'Alcohol-free', 'Sem álcool', 'Sans alcool'),
      organic: O('🌻', 'Orgánico', 'Organic', 'Orgânico', 'Bio'), non_gmo: O('🧬', 'Sin transgénicos', 'Non-GMO', 'Sem transgênicos', 'Sans OGM'),
      palm_oil_free: O('🌴', 'Sin aceite de palma', 'Palm-oil free', 'Sem óleo de palma', "Sans huile de palme"), no_ultra_processed: O('🏭', 'Sin ultraprocesados', 'No ultra-processed', 'Sem ultraprocessados', 'Sans ultra-transformés'),
      no_seed_oils: O('🌻', 'Sin aceites de semillas', 'No seed oils', 'Sem óleos de sementes', 'Sans huiles de graines'),
      clean_beauty: O('✨', 'Belleza limpia', 'Clean beauty', 'Beleza limpa', 'Beauté clean'), vegan_cosmetics: O('🐰', 'Cosmética vegana', 'Vegan cosmetics', 'Cosmética vegana', 'Cosmétique végane'),
      cruelty_free: O('🐇', 'Libre de crueldad', 'Cruelty-free', 'Livre de crueldade', 'Sans cruauté'), fragrance_free: O('🌸', 'Sin fragancia', 'Fragrance-free', 'Sem fragrância', 'Sans parfum'),
      paraben_free: O('🧴', 'Sin parabenos', 'Paraben-free', 'Sem parabenos', 'Sans parabènes'), sulfate_free: O('🫧', 'Sin sulfatos', 'Sulfate-free', 'Sem sulfatos', 'Sans sulfates'),
      silicone_free: O('💧', 'Sin siliconas', 'Silicone-free', 'Sem silicones', 'Sans silicones'), mineral_oil_free: O('🛢️', 'Sin aceite mineral', 'Mineral-oil free', 'Sem óleo mineral', 'Sans huile minérale'),
    },
  },
  conditions: {
    top: ['diabetes', 'hypertension', 'high_cholesterol', 'heart_disease', 'kidney_disease', 'celiac', 'gout', 'pregnancy', 'breastfeeding', 'obesity', 'gerd', 'ibs'],
    more: ['pku', 'fatty_liver', 'infant', 'young_children', 'adhd', 'migraine', 'osteoporosis', 'anxiety_insomnia', 'asthma'],
    skin: ['atopic_dermatitis', 'contact_dermatitis', 'psoriasis', 'rosacea', 'acne', 'sensitive_skin', 'photosensitivity', 'seborrheic_dermatitis'],
    items: {
      diabetes: O('🩸', 'Diabetes', 'Diabetes', 'Diabetes', 'Diabète'), hypertension: O('💓', 'Hipertensión', 'Hypertension', 'Hipertensão', 'Hypertension'),
      high_cholesterol: O('🫀', 'Colesterol alto', 'High cholesterol', 'Colesterol alto', 'Cholestérol élevé'), heart_disease: O('❤️', 'Enfermedad del corazón', 'Heart disease', 'Doença cardíaca', 'Maladie cardiaque'),
      kidney_disease: O('🫘', 'Enfermedad renal', 'Kidney disease', 'Doença renal', 'Maladie rénale'), gout: O('🦶', 'Gota', 'Gout', 'Gota', 'Goutte'),
      celiac: O('🌾', 'Celiaquía', 'Coeliac disease', 'Doença celíaca', 'Maladie cœliaque'), pku: O('🧬', 'Fenilcetonuria (PKU)', 'Phenylketonuria (PKU)', 'Fenilcetonúria (PKU)', 'Phénylcétonurie (PCU)'),
      ibs: O('🫃', 'Colon irritable', 'Irritable bowel (IBS)', 'Intestino irritável', 'Côlon irritable'), gerd: O('🔥', 'Reflujo (ERGE)', 'Acid reflux (GERD)', 'Refluxo (DRGE)', 'Reflux (RGO)'),
      obesity: O('⚖️', 'Obesidad / control de peso', 'Obesity / weight control', 'Obesidade / controle de peso', 'Obésité / contrôle du poids'), fatty_liver: O('🫁', 'Hígado graso', 'Fatty liver', 'Fígado gorduroso', 'Foie gras (stéatose)'),
      pregnancy: O('🤰', 'Embarazo', 'Pregnancy', 'Gravidez', 'Grossesse'), breastfeeding: O('🍼', 'Lactancia', 'Breastfeeding', 'Amamentação', 'Allaitement'),
      infant: O('👶', 'Bebé menor de 1 año', 'Infant under 1', 'Bebê menor de 1 ano', 'Bébé de moins de 1 an'), young_children: O('🧒', 'Niños pequeños', 'Young children', 'Crianças pequenas', 'Jeunes enfants'),
      adhd: O('🧠', 'TDAH', 'ADHD', 'TDAH', 'TDAH'), migraine: O('🤕', 'Migraña', 'Migraine', 'Enxaqueca', 'Migraine'), osteoporosis: O('🦴', 'Osteoporosis', 'Osteoporosis', 'Osteoporose', 'Ostéoporose'),
      anxiety_insomnia: O('😴', 'Ansiedad o insomnio', 'Anxiety or insomnia', 'Ansiedade ou insônia', 'Anxiété ou insomnie'), asthma: O('🌬️', 'Asma', 'Asthma', 'Asma', 'Asthme'),
      atopic_dermatitis: O('🧴', 'Dermatitis atópica', 'Atopic dermatitis', 'Dermatite atópica', 'Dermatite atopique'), contact_dermatitis: O('🧴', 'Dermatitis de contacto', 'Contact dermatitis', 'Dermatite de contato', 'Dermatite de contact'),
      psoriasis: O('🧴', 'Psoriasis', 'Psoriasis', 'Psoríase', 'Psoriasis'), rosacea: O('🧴', 'Rosácea', 'Rosacea', 'Rosácea', 'Rosacée'), acne: O('🧴', 'Acné', 'Acne', 'Acne', 'Acné'),
      sensitive_skin: O('🧴', 'Piel sensible', 'Sensitive skin', 'Pele sensível', 'Peau sensible'), photosensitivity: O('☀️', 'Fotosensibilidad', 'Photosensitivity', 'Fotossensibilidade', 'Photosensibilité'),
      seborrheic_dermatitis: O('🧴', 'Dermatitis seborreica', 'Seborrheic dermatitis', 'Dermatite seborreica', 'Dermatite séborrhéique'),
    },
  },
};
export const LANG_IDX = { 'es-CO': 0, en: 1, pt: 2, fr: 3 };
const PREFIX = { allergies: 'al_', intolerances: 'in_', diets: 'd_', conditions: 'c_' };
export function optLabel(layer, key, lang) { const o = LAYERS[layer] && LAYERS[layer].items[key]; return o ? o.l[LANG_IDX[lang] ?? 0] : key; }
export function optEmoji(layer, key) { const o = LAYERS[layer] && LAYERS[layer].items[key]; return o ? o.e : ''; }
/** 'al_milk' -> {layer:'allergies', key:'milk'} */
export function parseFlagKey(fk) {
  for (const [layer, p] of Object.entries(PREFIX)) if (fk.startsWith(p)) return { layer, key: fk.slice(p.length) };
  return null;
}
export function flagLabel(fk, lang) { const p = parseFlagKey(fk); return p ? optLabel(p.layer, p.key, lang) : fk; }
