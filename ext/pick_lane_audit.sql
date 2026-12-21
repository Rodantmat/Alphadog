
WITH need AS (
  SELECT p.ean, p.n_sources,
         -- lane = equal-share queue bucket (2026-12-20): pc / clean / supp / food get equal turns, everything else 0.25
         CASE WHEN f.domain = 'personal_care' THEN 'pc'
              WHEN f.domain = 'cleaning'      THEN 'clean'
              WHEN f.domain = 'supplement'
                   OR coalesce(p.name,'') ~* '(vitamin|omega|col[aá]geno|collagen|magnesio|probi[oó]tic|multivit|softgel|gomitas|suplemento|biotina|melatonina|ashwagandha|c[uú]rcuma|spirulina|creatina|whey)' THEN 'supp'
              WHEN f.domain = 'food'          THEN 'food'
              ELSE 'rest' END lane,
         CASE WHEN coalesce(p.category,'') ~* 'aliment|bebida|lacteo|despensa|snack|galleta|dulce|confit|cereal|panader|carne|embutido|enlatado|salsa|condimento|cafe|arroz|pasta|harina|leche|yogur|queso|jugo|gaseosa|chocolate|helado|congelado|suplement|vitamin|formula infantil|compota|papilla|mascota'
              OR coalesce(p.name,'') ~* 'leche|yogur|queso|galleta|cereal|jugo|salsa|arroz|pasta|chocolate|cafe|atun|avena|harina|bebida|gaseosa|snack|papas|mani|arequipe|mermelada|vitamina|proteina'
              THEN 0 ELSE 1 END food_pri
  FROM cpdb.products p LEFT JOIN cpdb.product_flags f ON f.ean = p.ean
  WHERE (p.ingredients IS NULL OR p.nutrition IS NULL OR p.nutrition->>'quality' = 'suspect')
    AND (hashtext(p.ean) & 2147483647) % 1 = 0
        AND coalesce(p.name,'') !~* '(cepillo|pa[nñ]alera|colch[oó]n|cojin|morral|juguete|tetero|biber[oó]n|chupo|mordedor|term[oó]metro|tensi[oó]metro|gluc[oó]metro|nebulizador|coche|cuna|silla|ba[nñ]era|bac[ií]n|extractor|plancha|secador|afeitadora|cuchilla|prestobarba|pa[nñ]al|tamp[oó]n|l[aá]mpara|lonchera|tapabocas|guantes|jeringa|aguja|gasa|curita|esparadrapo|venda|algod[oó]n|toallas? higi|protectores diarios|preservativ|condon)'
    AND coalesce(p.category,'') !~* '(RX MEDICAMENTOS|medicamentos formulados|dormitorio|juguete|accesorios|electro|hogar y|ferreter|tecnolog)'

), need2 AS (
  -- non-food products have no nutrition table: only read them while ingredients are missing
  SELECT * FROM need n WHERE n.food_pri = 0 OR EXISTS (SELECT 1 FROM cpdb.products q WHERE q.ean = n.ean AND q.ingredients IS NULL)
), badhost AS (
  -- photo hosts that almost never carry a readable label (>=1500 reads in 3 days, under 0.3 percent ingredient hits) go last
  SELECT split_part(split_part(image_url,'://',2),'/',1) host FROM cpdb.label_reads
  WHERE read_at > now() - interval '3 days' GROUP BY 1
  HAVING count(*) >= 1500 AND count(*) FILTER (WHERE coalesce(result->>'ingredients','') <> '') < 0.003 * count(*)
), imgs AS (
  SELECT l.ean, u.url, u.ord, l.source,
         CASE WHEN split_part(split_part(u.url,'://',2),'/',1) IN (SELECT host FROM badhost) THEN 1 ELSE 0 END hostpri,
         CASE WHEN u.url ~* '(nutrition|ingredients|nutri|tabla|label|etiqueta|reverso|back|posterior)' THEN 0 ELSE 1 END pri,
         CASE WHEN l.source IN ('img_search','img_api','ean_cdn','web_found') OR l.source LIKE 'dl\_%' THEN 0 ELSE 1 END srcpri
  FROM cpdb.listings l JOIN need2 n USING (ean), unnest(l.images) WITH ORDINALITY u(url, ord)
  WHERE u.url !~* '-\d{2,3}x\d{2,3}\.(jpe?g|png|webp)'
    -- never logos, favicons, banners, menus, placeholders (they never carry a label)
    AND u.url !~* '(favicon|logo|banner|_menu|menu_|icon|placeholder|sin[-_]?imagen|no[-_]?image|loader|sprite)'
    AND (u.ord >= 2 OR l.source IN ('off','obf','opf','opff','dsld','web_found','img_search','img_api','ean_cdn') OR l.source LIKE 'dl\_%' OR l.source LIKE 'intl\_%' OR l.specs->>'matched_by' = 'brand_match')
), fresh AS (
  SELECT i.* FROM imgs i
  WHERE NOT EXISTS (SELECT 1 FROM cpdb.label_reads r WHERE r.ean = i.ean AND r.image_url = i.url)
), tried AS (
  -- products whose earlier photos showed no label text go to the back of the queue (front-of-pack only)
  SELECT r.ean, count(*) n_fail FROM cpdb.label_reads r JOIN need2 USING (ean)
  WHERE r.result->>'gate' = 'no_label_text' OR r.result ? 'error' GROUP BY r.ean
), ranked AS (
  SELECT DISTINCT ON (ean, url) ean, url, pri, srcpri, hostpri, ord, source FROM fresh ORDER BY ean, url, srcpri, pri, ord
), lanes AS (
  SELECT r.ean, n.lane,
         (array_agg(r.url ORDER BY r.hostpri, r.pri, r.srcpri, r.ord, r.source))[1:6] urls,
         row_number() OVER (PARTITION BY n.lane
             ORDER BY min(r.hostpri), min(r.pri), (coalesce(t.n_fail, 0) >= 3), n.food_pri, min(r.srcpri),
                      coalesce(t.n_fail, 0), n.n_sources DESC, r.ean) rn
  FROM ranked r JOIN need2 n USING (ean) LEFT JOIN tried t USING (ean)
  GROUP BY r.ean, n.lane, n.food_pri, n.n_sources, t.n_fail
), q AS (SELECT ean, lane, row_number() OVER (ORDER BY rn / (CASE lane WHEN 'rest' THEN 0.25 ELSE 1.0 END), CASE lane WHEN 'pc' THEN 0 WHEN 'clean' THEN 1 WHEN 'supp' THEN 2 WHEN 'food' THEN 3 ELSE 4 END) pos FROM lanes)
SELECT lane, count(*) total, count(*) FILTER (WHERE pos<=300) top300, count(*) FILTER (WHERE pos<=1200) top1200 FROM q GROUP BY lane ORDER BY 1