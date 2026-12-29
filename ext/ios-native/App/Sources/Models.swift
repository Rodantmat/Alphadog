import Foundation

// MARK: - Profile (stored on the device only; sent to /fit as a guest profile)

struct Profile: Codable, Equatable {
    var allergies: [String: String] = [:]   // key -> "severe" | "intolerance" | "preference"
    var intolerances: [String] = []
    var diets: [String] = []
    var conditions: [String] = []
    var custom: [String] = []
    var done: Bool = false

    var isEmpty: Bool { allergies.isEmpty && intolerances.isEmpty && diets.isEmpty && conditions.isEmpty && custom.isEmpty }

    func filterCount(consent: Bool) -> Int {
        allergies.count + intolerances.count + diets.count + custom.count + (consent ? conditions.count : 0)
    }

    /// Server format: prefixed keys, Spanish severities; conditions only with health consent.
    func serverBody(consent: Bool) -> [String: Any] {
        let sev: [String: String] = ["severe": "grave", "intolerance": "intolerancia", "preference": "preferencia"]
        let al: [[String: String]] = allergies.keys.sorted().map { ["key": "al_" + $0, "severity": sev[allergies[$0] ?? "severe"] ?? "grave"] }
        let profile: [String: Any] = [
            "allergies": al,
            "intolerances": intolerances.map { "in_" + $0 },
            "diets": diets.map { "d_" + $0 },
            "conditions": consent ? conditions.map { "c_" + $0 } : [String](),
            "custom_avoid": custom.filter { $0.count >= 3 },
            "traces_matter": true
        ]
        return ["profile": profile, "health_consent": consent]
    }
}

// MARK: - Product view model (parsed leniently from GET /api/product/:ean)

struct ScoreInfo {
    var value: Int
    var band: String            // excelente | bueno | regular | malo
    var caps: [String]
    var confidence: Double?
    var confidenceLabel: String?
    var parts: [(String, Double)]
    var reasons: [String]
}

struct PriceStore {
    var store: String
    var price: Double
    var link: String?
    var days: Int?
    var status: String
    var perUnit: Double?
    var unitLabel: String?
}

struct PriceInfo {
    var outdated: Bool
    var cheapest: PriceStore?
    var min: Double
    var max: Double
    var avg: Double
    var nStores: Int
    var claimCheapest: Bool
    var savings: Double
    var stores: [PriceStore]
}

struct AdditiveInfo {
    var code: String
    var name: String
    var cls: String
    var note: String
}

struct InvimaAlert {
    var title: String
    var date: String
    var severity: String   // recall | fraud | noncompliance
    var url: String?
    var learnMoreOnly: Bool
}

struct WhyItem: Identifiable {
    let id = UUID()
    var tone: String       // bad | good | info
    var title: String
    var detail: String?
    var source: String?
    var sourceURL: URL?    // https only
}

/// "Why this score", as built by the server. It only explains; the app computes nothing from it.
struct WhyInfo {
    var status: String     // scored | unrated | info | not_applicable
    var kind: String
    var summary: String?
    var items: [WhyItem]
}

struct Confidence: Equatable {
    var level: String      // alta | media | baja | sin
    var missing: [String]  // i18n suffixes of missing.*
    var contribute: Bool
    var key: String { "badge." + level }
}

struct PersonalRow {
    var key: String
    var layer: String      // allergy | intolerance | diet | condition | custom
    var status: String
    var level: String      // danger | warning | notice | check
    var headline: String
    var reasons: [String]
}

struct PersonalResult {
    var rows: [PersonalRow] = []
    var unknown: [String] = []
    var selected: Int = 0
    var hardFail: Bool = false
}

struct GoodBadItem: Identifiable {
    let id = UUID()
    var text: String
    var value: String
}

struct Product {
    var ean: String
    var name: String
    var brand: String
    var quantity: String
    var category: String
    var images: [String]
    var score: ScoreInfo?
    var flags: [String: (String, [String])]
    var sealsComputed: [String]
    var sealsMismatch: Bool
    var noSealsNote: Bool
    var price: PriceInfo?
    var stores: [String]
    var per100: [String: Double]
    var perServing: [String: Double]
    var servingG: Double?
    var basis: String
    var liquid: Bool
    var ingredientsText: String
    var ingredientList: [String]
    var additives: [AdditiveInfo]
    var alerts: [InvimaAlert]
    var dataSource: String?
    var attributionOFF: Bool
    var personal: PersonalResult?
    var disclaimer: String? = nil
    var kind: String = "food"                  // food | care | clean | supp | pet | none
    var why: WhyInfo? = nil
    var updatedAt: String? = nil
    var canContribute: Bool = false

    var hasNutrition: Bool { !per100.isEmpty }
    var hasIngredients: Bool { !ingredientsText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
    var isEstimated: Bool { (score?.confidence ?? 1) < 0.5 }
    /// Food-only sections (seals, good/bad, nutrition table, food additives) are hidden for everything else.
    var isFood: Bool { kind == "food" }

    /// scored | unrated | info | not_applicable (same rules as the web score.js).
    var scoreState: String {
        if score != nil { return "scored" }
        if let s = why?.status, s != "scored" { return s }
        return kind == "none" ? "not_applicable" : "unrated"
    }

    var confidence: Confidence {
        let state = scoreState
        let askable = state == "scored" || state == "unrated"
        let full = hasIngredients && (hasNutrition || !isFood)
        var level = "sin"
        if state == "scored" {
            if let c = score?.confidence { level = c >= 0.8 ? "alta" : (c >= 0.5 ? "media" : "baja") }
            else { level = full ? "alta" : "media" }
        }
        var missing: [String] = []
        if !hasIngredients { missing.append("ingredients") }
        if isFood && !hasNutrition { missing.append("nutrition") }
        if state == "unrated" && missing.isEmpty { missing.append(isFood ? "nutrition_values" : "ingredients_clear") }
        return Confidence(level: level, missing: askable ? missing : [], contribute: askable && (!missing.isEmpty || canContribute))
    }

    /// The WHO cap notice only when that cap really held the score back.
    var whoCapApplied: Bool {
        guard let s = score else { return false }
        return s.caps.contains("who_gate<=74") && s.value >= 69
    }
}

enum Parse {
    static func band(_ s: String?) -> String {
        let k = (s ?? "").folding(options: .diacriticInsensitive, locale: nil).lowercased().replacingOccurrences(of: " ", with: "")
        return ["excelente", "bueno", "regular", "malo"].contains(k) ? k : "nodata"
    }

    static func numMap(_ j: J) -> [String: Double] {
        var out: [String: Double] = [:]
        for (k, v) in j.dict { if let d = v.double { out[k] = d } }
        return out
    }

    static func priceStore(_ j: J) -> PriceStore? {
        guard let p = j["price"].double else { return nil }
        let up = j["unit_price"]
        let unit = up["unit"].string ?? ""
        return PriceStore(store: j["store"].string ?? "", price: p, link: j["link"].string, days: j["days"].int,
                          status: j["status"].string ?? "fresh", perUnit: up["value"].double,
                          unitLabel: unit.hasSuffix("L") ? "L" : (unit.isEmpty ? nil : "kg"))
    }

    static func personal(_ j: J) -> PersonalResult? {
        guard j.exists else { return nil }
        var res = PersonalResult()
        for r in j["rows"].array {
            res.selected += 1
            let level = r["level"].string ?? "check"
            let key = r["key"].string ?? ""
            if level == "unknown" { res.unknown.append(key); continue }
            // "Not found in the ingredients" is not a clash (the server sends it as level "check").
            if level == "ok" || r["status"].string == "not_detected" { continue }
            res.rows.append(PersonalRow(key: key, layer: r["layer"].string ?? "", status: r["status"].string ?? "",
                                        level: level, headline: r["headline"].string ?? "", reasons: r["reasons"].strings))
        }
        let order = ["danger": 0, "warning": 1, "notice": 2, "check": 3]
        res.rows.sort { (order[$0.level] ?? 9) < (order[$1.level] ?? 9) }
        res.hardFail = j["hard_fail"].bool ?? false
        return res
    }

    static func kind(model: String?, domain: String?) -> String {
        if let m = model, !m.isEmpty { return m }
        let byDomain = ["personal_care": "care", "cleaning": "clean", "supplement": "supp", "medicine": "supp", "pet": "pet", "tobacco": "none"]
        return byDomain[domain ?? ""] ?? "food"
    }

    static func why(_ j: J) -> WhyInfo? {
        guard j.exists else { return nil }
        let items: [WhyItem] = j["items"].array.compactMap { i in
            guard let title = i["title"].string else { return nil }
            var url: URL? = nil
            if let u = i["source"]["url"].string, u.hasPrefix("https://") { url = URL(string: u) }
            return WhyItem(tone: i["tone"].string ?? "info", title: title, detail: i["detail"].string,
                           source: i["source"]["label"].string, sourceURL: url)
        }
        return WhyInfo(status: j["status"].string ?? "scored", kind: j["kind"].string ?? "", summary: j["summary"].string, items: items)
    }

    /// Volume units in the quantity; most products carry no quantity, so then the size written in the name ("1.5LT").
    static func isLiquid(quantity: String, name: String) -> Bool {
        func has(_ s: String, _ p: String) -> Bool { s.lowercased().range(of: p, options: .regularExpression) != nil }
        if !quantity.isEmpty { return has(quantity, "\\b(ml|l|lt|litros?)\\b") && !has(quantity, "\\b(kg|g|gr)\\b") }
        return has(name, "\\d\\s?(ml|l|lt|litros?|cc)\\b") && !has(name, "\\d\\s?(kg|g|gr|grs|gramos)\\b")
    }

    static func product(_ root: J) -> Product? {
        let p = root["product"]
        guard let ean = p["ean"].string ?? root["ean"].string else { return nil }
        let nut = root["nutrition"]
        let per100 = numMap(nut["per_100"])
        let qty = p["quantity"].string ?? ""
        let q = qty.lowercased()
        let sc = root["score"]
        var score: ScoreInfo? = nil
        if let v = sc["value"].double {
            var parts: [(String, Double)] = []
            for k in ["nutrition", "additives", "processing"] { if let d = sc["parts"][k].double { parts.append((k, d)) } }
            score = ScoreInfo(value: Int(v.rounded()), band: band(sc["band"].string), caps: sc["caps"].strings,
                              confidence: sc["confidence"].double, confidenceLabel: sc["confidence_label"].string,
                              parts: parts, reasons: sc["reasons"].strings)
        }
        var imgs = p["image"]["fallbacks"].strings
        if let t = p["image"]["thumb"].string { imgs.append(t) }

        var flags: [String: (String, [String])] = [:]
        for (k, v) in root["flags"]["raw"].dict { flags[k] = (v[0].string ?? "unknown", v[1].strings) }

        let sealsJ = root["seals"]
        let sealMap: [String: String] = ["grasas_saturadas": "grasas_sat", "grasas_sat": "grasas_sat"]
        let seals = sealsJ["computed"].strings.map { sealMap[$0] ?? $0 }

        var price: PriceInfo? = nil
        let pj = root["price"]
        if pj["available"].bool == true {
            let stores = pj["stores"].array.compactMap { priceStore($0) }
            price = PriceInfo(outdated: pj["outdated"].bool ?? false, cheapest: priceStore(pj["cheapest"]),
                              min: pj["min"].double ?? 0, max: pj["max"].double ?? 0, avg: pj["avg"].double ?? 0,
                              nStores: pj["n_stores"].int ?? stores.count, claimCheapest: pj["claim_cheapest_allowed"].bool ?? false,
                              savings: pj["savings_vs_avg"].double ?? 0, stores: stores)
        }
        let ing = root["ingredients"]
        let adds = ing["additives"].array.map {
            AdditiveInfo(code: $0["code"].string ?? "", name: $0["name"].string ?? "", cls: $0["cls"].string ?? "", note: $0["note"].string ?? "")
        }
        let alerts = root["alerts"].array.map {
            InvimaAlert(title: $0["title"].string ?? "", date: $0["date"].string ?? "", severity: $0["severity"].string ?? "noncompliance",
                        url: $0["pdf"].string ?? $0["url"].string, learnMoreOnly: $0["learn_more_only"].bool ?? false)
        }
        let src = p["data_source"].string
        let whyInfo = why(root["why"])
        let whyKind = (whyInfo?.kind).flatMap { $0.isEmpty ? nil : $0 }
        return Product(
            ean: ean, name: (p["name"].string ?? "").niceName(brand: p["brand"].string ?? ""), brand: p["brand"].string ?? "", quantity: qty, category: p["category"].string ?? "",
            images: imgs, score: score, flags: flags, sealsComputed: seals, sealsMismatch: sealsJ["mismatch"].bool ?? false,
            noSealsNote: sealsJ["no_seals_note"].exists, price: price, stores: root["stores"].strings,
            per100: per100, perServing: numMap(nut["per_serving"]), servingG: nut["serving_g"].double, basis: nut["basis"].string ?? "",
            liquid: isLiquid(quantity: qty, name: p["name"].string ?? ""), ingredientsText: ing["text"].string ?? "", ingredientList: ing["list"].strings, additives: adds,
            alerts: alerts, dataSource: src, attributionOFF: root["attribution"].exists, personal: personal(root["personal"]),
            disclaimer: root["disclaimer"].string,
            kind: kind(model: whyKind ?? sc["model"].string, domain: p["domain"].string), why: whyInfo,
            updatedAt: root["data_quality"]["updated_at"].string ?? p["updated_at"].string, canContribute: root["data_quality"]["can_contribute"].bool ?? false)
    }
}

// MARK: - Presentation logic (ported from the PWA score.js)

enum Levels {
    static let th: [String: [Double]] = [
        "sugars_g": [5, 12.5, 22.5], "saturated_fat_g": [1.5, 5, 10], "fat_g": [3, 10, 20], "sodium_mg": [120, 300, 600], "trans_fat_g": [0.1, 0.5, 2]
    ]
    /// 1 low, 2 moderate, 3 high, 4 very high.
    static func level(_ key: String, _ v: Double?, liquid: Bool) -> Int? {
        guard let t = th[key], let x = v else { return nil }
        let k: Double = liquid ? (key == "sodium_mg" ? 0.4 : 0.5) : 1
        if x < t[0] * k { return 1 }
        if x < t[1] * k { return 2 }
        if x < t[2] * k { return 3 }
        return 4
    }
    static func benefit(_ key: String, _ v: Double?) -> Int? {
        guard let x = v else { return nil }
        let t: [Double]
        if key == "fiber_g" { t = [3, 6] } else if key == "protein_g" { t = [10, 20] } else { return nil }
        return x >= t[1] ? 3 : (x >= t[0] ? 2 : 1)
    }

    static func goodBad(_ p: Product, lang: String) -> (good: [GoodBadItem], bad: [GoodBadItem]) {
        var good: [GoodBadItem] = [], bad: [(Int, GoodBadItem)] = []
        func val(_ k: String, _ v: Double) -> String { Fmt.num(v, lang: lang) + (k == "sodium_mg" ? " mg" : " g") }
        for k in ["sodium_mg", "sugars_g", "saturated_fat_g", "trans_fat_g", "fat_g"] {
            guard let v = p.per100[k], let l = level(k, v, liquid: p.liquid) else { continue }
            if k == "trans_fat_g" {
                if l >= 3 { bad.append((l, GoodBadItem(text: tr("gb.bad.\(k).\(l)"), value: val(k, v)))) }
                else if v == 0 { good.append(GoodBadItem(text: tr("gb.good.trans_fat_g.1"), value: val(k, v))) }
                continue
            }
            if l >= 3 { bad.append((l, GoodBadItem(text: tr("gb.bad.\(k).\(l)"), value: val(k, v)))) }
            else if l == 1 && k != "fat_g" { good.append(GoodBadItem(text: tr("gb.good.\(k).1"), value: val(k, v))) }
        }
        for k in ["fiber_g", "protein_g"] {
            if let b = benefit(k, p.per100[k]), b >= 2, let v = p.per100[k] {
                good.append(GoodBadItem(text: tr("gb.good.\(k).\(b)"), value: val(k, v)))
            }
        }
        let badSorted = bad.sorted { $0.0 > $1.0 }.map { $0.1 }
        return (Array(good.prefix(3)), Array(badSorted.prefix(3)))
    }
}

// MARK: - Local profile matching (offline fallback when /fit can't be reached)

enum Matcher {
    static let hardDiets: Set<String> = ["d_vegan", "d_vegetarian", "d_halal", "d_kosher", "d_gluten_free", "d_dairy_free", "d_lacto_vegetarian", "d_ovo_vegetarian", "d_pescatarian"]

    static func match(_ p: Product, profile: Profile, consent: Bool) -> PersonalResult {
        var res = PersonalResult()
        func get(_ k: String) -> (String, [String]) { p.flags[k] ?? ("unknown", []) }
        for (key, sev) in profile.allergies.sorted(by: { $0.key < $1.key }) {
            res.selected += 1
            let k = "al_" + key, (s, r) = get(k)
            let severe = sev != "intolerance" && sev != "preference"
            if s == "contains" {
                res.rows.append(PersonalRow(key: k, layer: "allergy", status: s, level: "danger", headline: "", reasons: r)); res.hardFail = true
            } else if s == "traces" {
                res.rows.append(PersonalRow(key: k, layer: "allergy", status: s, level: severe ? "danger" : "warning", headline: "", reasons: r))
                if severe { res.hardFail = true }
            } else if s == "unknown" { res.unknown.append(k) }
        }
        for key in profile.intolerances {
            res.selected += 1
            let k = "in_" + key, (s, r) = get(k)
            if s == "contains" || s == "traces" { res.rows.append(PersonalRow(key: k, layer: "intolerance", status: s, level: "warning", headline: "", reasons: r)) }
            else if s == "unknown" { res.unknown.append(k) }
        }
        for key in profile.diets {
            res.selected += 1
            let k = "d_" + key, (s, r) = get(k)
            if s == "no" {
                res.rows.append(PersonalRow(key: k, layer: "diet", status: s, level: "check", headline: "", reasons: r))
                if hardDiets.contains(k) { res.hardFail = true }
            } else if s == "caution" { res.rows.append(PersonalRow(key: k, layer: "diet", status: s, level: "check", headline: "", reasons: r)) }
            else if s == "unknown" { res.unknown.append(k) }
        }
        if consent {
            for key in profile.conditions {
                res.selected += 1
                let k = "c_" + key, (s, r) = get(k)
                if s == "avoid" {
                    res.rows.append(PersonalRow(key: k, layer: "condition", status: s, level: "danger", headline: "", reasons: r))
                    if key == "celiac" || key == "pku" { res.hardFail = true }
                } else if s == "caution" { res.rows.append(PersonalRow(key: k, layer: "condition", status: s, level: "warning", headline: "", reasons: r)) }
                else if s == "unknown" { res.unknown.append(k) }
            }
        }
        let ing = p.ingredientsText.folding(options: .diacriticInsensitive, locale: nil).lowercased()
        for c in profile.custom {
            res.selected += 1
            let k = c.folding(options: .diacriticInsensitive, locale: nil).lowercased().trimmingCharacters(in: .whitespaces)
            if k.count >= 3 && ing.contains(k) {
                res.rows.append(PersonalRow(key: "custom:" + c, layer: "custom", status: "contains", level: "warning", headline: "", reasons: [c]))
            }
        }
        let order = ["danger": 0, "warning": 1, "notice": 2, "check": 3]
        res.rows.sort { (order[$0.level] ?? 9) < (order[$1.level] ?? 9) }
        return res
    }
}

// MARK: - Personal layer and "why it does / doesn't fit you"

extension Matcher {
    /// A person's allergies and diets say nothing about pet food (the server answers `personal: null` for it,
    /// which must not fall back to on-device matching).
    static func personal(server: PersonalResult?, _ p: Product, profile: Profile, consent: Bool) -> PersonalResult {
        if p.kind == "pet" || profile.filterCount(consent: consent) == 0 { return PersonalResult() }
        return server ?? match(p, profile: profile, consent: consent)
    }

    /// Allergens of the profile that the ingredient list does not show.
    static func notFound(_ p: Product, profile: Profile) -> [String] {
        profile.allergies.keys.sorted().map { "al_" + $0 }.filter { ["not_detected", "free"].contains(p.flags[$0]?.0 ?? "") }
    }

    /// One line per selected filter (same rules as the web compatDrawer), plus the user's own terms that appear.
    static func compat(_ p: Product, profile: Profile, consent: Bool) -> [CompatRow] {
        var keys = profile.allergies.keys.sorted().map { "al_" + $0 }
        keys += profile.intolerances.map { "in_" + $0 } + profile.diets.map { "d_" + $0 }
        if consent { keys += profile.conditions.map { "c_" + $0 } }
        var rows = keys.map { k -> CompatRow in
            let (s, r) = p.flags[k] ?? ("unknown", [])
            let kind = ["contains", "avoid", "no"].contains(s) ? "bad" : (["traces", "caution"].contains(s) ? "warn" : (s == "unknown" ? "unk" : "ok"))
            return CompatRow(key: k, kind: kind, reasons: r)
        }
        let mine = Profile(custom: profile.custom)
        rows += match(p, profile: mine, consent: false).rows.map { CompatRow(key: $0.key, kind: "warn", reasons: []) }
        return rows
    }

    /// Title of the button: it only claims "it is for you" when every selected filter was checked and none clashes.
    static func compatTitleKey(_ per: PersonalResult) -> String {
        if per.hardFail || !per.rows.isEmpty { return "more.why_not" }
        return per.selected == 0 || !per.unknown.isEmpty ? "more.why_unk" : "more.why_yes"
    }
}

struct CompatRow: Identifiable {
    var id: String { key }
    var key: String
    var kind: String       // ok | warn | bad | unk
    var reasons: [String]
}

// MARK: - Named lists (stored on the device only)

struct ListEntry: Codable, Identifiable, Equatable {
    var id: String { ean }
    var ean: String
    var name: String
    var brand: String
    var img: String?
}

struct ProductList: Codable, Identifiable, Equatable {
    var id: String
    var name: String
    var items: [ListEntry]

    static let initial = [ProductList(id: "compras", name: "Mi lista de compras", items: [])]

    static func toggling(_ lists: [ProductList], id: String, _ e: ListEntry) -> [ProductList] {
        var out = lists
        guard let i = out.firstIndex(where: { $0.id == id }) else { return out }
        if out[i].items.contains(where: { $0.ean == e.ean }) { out[i].items.removeAll { $0.ean == e.ean } } else { out[i].items.insert(e, at: 0) }
        return out
    }

    static func adding(_ lists: [ProductList], name: String, id: String = UUID().uuidString) -> [ProductList] {
        let n = String(name.trimmingCharacters(in: .whitespacesAndNewlines).prefix(40))
        return n.isEmpty ? lists : lists + [ProductList(id: id, name: n, items: [])]
    }
}

// MARK: - Search / alternatives items

struct SearchItem: Identifiable {
    var id: String { ean }
    var ean: String
    var name: String
    var brand: String
    var quantity: String
    var images: [String]
}

struct AltItem: Identifiable {
    var id: String { ean }
    var ean: String
    var name: String
    var brand: String
    var images: [String]
    var score: Int?
    var band: String
    var reason: String
    var label: String?
    var price: Double?
    var cheaperBy: Double
}

struct AltResult {
    var shown: Bool
    var reason: String
    var items: [AltItem]
}

enum ParseLists {
    static func images(_ j: J) -> [String] {
        var imgs = j["fallbacks"].strings
        if let t = j["thumb"].string { imgs.append(t) }
        return imgs
    }
    static func search(_ root: J) -> [SearchItem] {
        root["results"].array.compactMap { r in
            guard let ean = r["ean"].string else { return nil }
            return SearchItem(ean: ean, name: (r["name"].string ?? "").niceName(brand: r["brand"].string ?? ""), brand: r["brand"].string ?? "", quantity: r["quantity"].string ?? "", images: images(r["image"]))
        }
    }
    static func alternatives(_ root: J) -> AltResult {
        let items: [AltItem] = root["alternatives"].array.compactMap { a in
            guard let ean = a["ean"].string else { return nil }
            let score = a["score"].int
            return AltItem(ean: ean, name: (a["name"].string ?? "").niceName(brand: a["brand"].string ?? ""), brand: a["brand"].string ?? "", images: images(a["image"]), score: score,
                           band: Parse.band(a["band"].string), reason: a["reason"].string ?? "", label: a["label"].string,
                           price: a["price"]["min"].double, cheaperBy: a["price"]["cheaper_by"].double ?? 0)
        }
        return AltResult(shown: root["shown"].bool ?? false, reason: root["reason"].string ?? "", items: items)
    }
}

// One display style for every product name: no sizes or ounces (the quantity is shown on its own), no shouting caps,
// Spanish small words in lower case, and the brand's own spelling kept for acronyms like PAN.
extension String {
    func niceName(brand: String = "") -> String {
        var s = self.replacingOccurrences(of: "\u{00A0}", with: " ")
        func rx(_ p: String, _ t: String = " ") {
            s = s.replacingOccurrences(of: p, with: t, options: [.regularExpression, .caseInsensitive])
        }
        rx(#"\([^)]*\b(oz|onzas?|ounces?|lbs?)\b[^)]*\)"#)      // (29,98 oz) style
        rx(#"\s*\([^)]*$"#, "")                                    // a cut-off "(29,98 o…"
        rx(#"[…]+$"#, "")
        rx(#"\b\d+(?:[.,]\d+)?\s?(?:kg|gramos|grs|gr|g|ml|cc|lt|l|oz|lb|un|und|unds|unidades)\b\.?"#)  // 450G, 850 g, 1,5 L
        rx(#"\s[-–—]\s*$"#, "")
        rx(#"\s[-–—]\s"#, " ")
        rx(#"\s+"#)
        rx(#"\s+[x*]\s*$"#, "")                                  // "Arroz X 36g" must not end in "x"
        s = s.trimmingCharacters(in: CharacterSet(charactersIn: " -–—,.;*"))
        let small: Set<String> = ["de", "del", "la", "el", "los", "las", "en", "con", "para", "y", "e", "o", "a", "al", "sin", "por", "un", "una", "x"]
        let b = brand.replacingOccurrences(of: ".", with: "")
        let brandWords = Set(b.lowercased().split(separator: " ").map(String.init))
        let keepBrand = !b.isEmpty && b == b.uppercased() && b.count <= 4
        var out: [String] = []
        for (i, w) in s.split(separator: " ").enumerated() {
            let word = String(w)
            let plain = word.replacingOccurrences(of: ".", with: "").lowercased()
            if keepBrand && brandWords.contains(plain) { out.append(b); continue }
            let low = word.lowercased()
            if i > 0 && small.contains(low) { out.append(low); continue }
            out.append(low.prefix(1).uppercased() + low.dropFirst())
        }
        let r = out.joined(separator: " ")
        return r.isEmpty ? self : r
    }
}
