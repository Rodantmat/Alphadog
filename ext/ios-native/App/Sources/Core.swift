import Foundation
import SwiftUI
import UIKit

// MARK: - Lenient JSON access (the API shape may add or drop fields; never crash on it)

struct J {
    let v: Any?
    init(_ v: Any?) { self.v = v }
    init(data: Data) { self.v = try? JSONSerialization.jsonObject(with: data, options: []) }
    subscript(_ k: String) -> J { J((v as? [String: Any])?[k]) }
    subscript(_ i: Int) -> J {
        if let a = v as? [Any], i >= 0, i < a.count { return J(a[i]) }
        return J(nil)
    }
    var exists: Bool { if v == nil { return false }; return !(v is NSNull) }
    var string: String? {
        if let s = v as? String { return s }
        if let n = v as? NSNumber { return n.stringValue }
        return nil
    }
    var double: Double? {
        if let n = v as? NSNumber { return n.doubleValue }
        if let s = v as? String { return Double(s) }
        return nil
    }
    var int: Int? { if let d = double { return Int(d.rounded()) }; return nil }
    var bool: Bool? {
        if let b = v as? Bool { return b }
        if let n = v as? NSNumber { return n.boolValue }
        return nil
    }
    var array: [J] { ((v as? [Any]) ?? []).map { J($0) } }
    var dict: [String: J] {
        var out: [String: J] = [:]
        if let d = v as? [String: Any] { for (k, x) in d { out[k] = J(x) } }
        return out
    }
    var strings: [String] { array.compactMap { $0.string } }
}

// MARK: - GTIN

enum GTIN {
    /// Valid GTIN-8/12/13/14 check digit.
    static func isValid(_ s: String) -> Bool {
        let d = s.compactMap { $0.wholeNumberValue }
        guard d.count == s.count, [8, 12, 13, 14].contains(d.count) else { return false }
        var sum = 0
        let body = Array(d.dropLast().reversed())
        for (i, n) in body.enumerated() { sum += n * (i % 2 == 0 ? 3 : 1) }
        return (10 - (sum % 10)) % 10 == d.last
    }
}

// MARK: - Formatting

enum Fmt {
    static func cop(_ v: Double) -> String {
        let n = Int(v.rounded())
        let s = String(abs(n))
        var out = ""
        for (i, ch) in s.reversed().enumerated() {
            if i > 0 && i % 3 == 0 { out.append(".") }
            out.append(ch)
        }
        return "$ " + String(out.reversed()) + ""
    }
    static func num(_ v: Double, lang: String) -> String {
        let digits = v < 10 ? 1 : 0
        let f = NumberFormatter()
        f.minimumFractionDigits = 0
        f.maximumFractionDigits = digits
        f.locale = Locale(identifier: lang == "en" ? "en_US" : (lang == "pt" ? "pt_BR" : (lang == "fr" ? "fr_FR" : "es_CO")))
        return f.string(from: NSNumber(value: v)) ?? String(v)
    }
}

/// "Dl_alpina_com" -> "Alpina", "cruzverde" -> "Cruz Verde".
func prettyStore(_ raw: String) -> String {
    let known: [String: String] = [
        "d1": "D1", "ara": "Ara", "olimpica": "Olímpica", "exito": "Éxito", "jumbo": "Jumbo", "carulla": "Carulla",
        "alkosto": "Alkosto", "ktronix": "Ktronix", "makro": "Makro", "pricesmart": "PriceSmart", "farmatodo": "Farmatodo",
        "cruzverde": "Cruz Verde", "locatel": "Locatel", "la14": "La 14", "surtimax": "Surtimax", "metro": "Metro",
        "larebaja": "La Rebaja", "lavaquita": "La Vaquita", "tudrogueriavirtual": "Tu Droguería Virtual",
        "megatiendas": "Megatiendas", "mercacentro": "Mercacentro", "mercaldas": "Mercaldas", "mercasur": "Mercasur",
        "colsubsidio": "Colsubsidio", "colsubsidiomercado": "Colsubsidio", "alpina": "Alpina", "rappi": "Rappi",
        "merqueo": "Merqueo", "isimo": "Ísimo", "homecenter": "Homecenter", "mercadolibre": "Mercado Libre"
    ]
    var s = raw.lowercased().trimmingCharacters(in: .whitespaces)
    if let o = AppConfig.storeNames[s] { return o }
    for p in ["dl_", "dl-", "www."] where s.hasPrefix(p) { s = String(s.dropFirst(p.count)) }
    for suf in ["_com_co", ".com.co", "_com", ".com", "_co", ".co", "_mercado", "_tienda"] where s.hasSuffix(suf) {
        s = String(s.dropLast(suf.count))
    }
    let key = s.filter { $0.isLetter || $0.isNumber }
    if let k = known[key] { return k }
    let words = s.replacingOccurrences(of: "_", with: " ").replacingOccurrences(of: "-", with: " ")
        .split(separator: " ").map { w -> String in
            let str = String(w)
            return str.prefix(1).uppercased() + str.dropFirst()
        }
    let out = words.joined(separator: " ")
    return out.isEmpty ? raw : out
}

// MARK: - Localization (JSON dictionaries bundled from the PWA, same keys and copy)

final class L10n {
    static let shared = L10n()
    static let codes = ["es-CO", "en", "pt", "fr"]
    static let names = ["es-CO": "Español (Colombia)", "en": "English", "pt": "Português", "fr": "Français"]
    private var dicts: [String: [String: String]] = [:]
    var current: String = "es-CO"
    var overrides: [String: [String: String]] = [:]

    init() {
        for c in L10n.codes {
            if let url = Bundle.main.url(forResource: "i18n_" + c, withExtension: "json"),
               let data = try? Data(contentsOf: url),
               let obj = try? JSONSerialization.jsonObject(with: data) as? [String: String] {
                dicts[c] = obj
            }
        }
    }

    static func detect(_ pref: String) -> String {
        if codes.contains(pref) { return pref }
        for l in Locale.preferredLanguages {
            let x = l.lowercased()
            if x.hasPrefix("es") { return "es-CO" }
            if x.hasPrefix("pt") { return "pt" }
            if x.hasPrefix("en") { return "en" }
            if x.hasPrefix("fr") { return "fr" }
        }
        return "es-CO"
    }

    func t(_ key: String, _ vars: [String: String] = [:], n: Int? = nil) -> String {
        var k = key
        if let n = n {
            let isOne = (n == 1) || (current == "fr" && n == 0) || (current == "pt" && n == 0)
            let pk = key + (isOne ? ".one" : ".other")
            if dicts[current]?[pk] != nil || dicts["es-CO"]?[pk] != nil { k = pk }
        }
        var s = overrides[current]?[k] ?? dicts[current]?[k] ?? dicts["es-CO"]?[k] ?? key
        var all = vars
        if let n = n { all["n"] = String(n) }
        for (name, val) in all { s = s.replacingOccurrences(of: "{" + name + "}", with: val) }
        return s
    }
}

func tr(_ key: String, _ vars: [String: String] = [:], n: Int? = nil) -> String {
    L10n.shared.t(key, vars, n: n)
}

// MARK: - Theme (Esmeralda #107A57, cream background; tokens copied from the PWA css)

extension Color {
    init(hex: UInt32) {
        self.init(.sRGB, red: Double((hex >> 16) & 0xFF) / 255, green: Double((hex >> 8) & 0xFF) / 255, blue: Double(hex & 0xFF) / 255, opacity: 1)
    }
    init(light: UInt32, dark: UInt32) {
        self.init(UIColor { trait in
            let h = trait.userInterfaceStyle == .dark ? dark : light
            return UIColor(red: CGFloat((h >> 16) & 0xFF) / 255, green: CGFloat((h >> 8) & 0xFF) / 255, blue: CGFloat(h & 0xFF) / 255, alpha: 1)
        })
    }
}

enum Theme {
    static let emerald = Color(hex: 0x107A57)
    static let emeraldDark = Color(hex: 0x09523A)
    static let onEmerald = Color(hex: 0xF7F3E8)
    static let bg = Color(light: 0xF7F3E8, dark: 0x121715)
    static let surface = Color(light: 0xFFFFFF, dark: 0x1B2320)
    static let surface2 = Color(light: 0xEFEADB, dark: 0x242E2A)
    static let line = Color(light: 0xCFC8B4, dark: 0x3A4741)
    static let ink = Color(light: 0x1C2420, dark: 0xEAF0EC)
    static let muted = Color(light: 0x46524B, dark: 0xB3C0B8)
    static let accentText = Color(light: 0x0B6446, dark: 0x58D1A2)
    static let danger = Color(light: 0xA3131E, dark: 0xFF9A94)
    static let dangerBg = Color(light: 0xFBE6E4, dark: 0x3C1C1C)
    static let warn = Color(light: 0x8A4B00, dark: 0xFFC773)
    static let warnBg = Color(light: 0xFFF1D6, dark: 0x392A10)
    static let ok = Color(light: 0x0B6446, dark: 0x58D1A2)
    static let okBg = Color(light: 0xDFF2E8, dark: 0x12312A)
    static let infoBg = Color(light: 0xE8EEF0, dark: 0x1F2A2E)
    static let greyBg = Color(light: 0xE6E3DA, dark: 0x2A322E)

    static func bandColor(_ band: String) -> Color {
        switch band {
        case "excelente": return Color(hex: 0xA6F3BA)
        case "bueno": return Color(light: 0xBAA535, dark: 0xD4BE52)
        case "regular": return Color(light: 0xAC5107, dark: 0xDD7B2B)
        case "malo", "noapto": return Color(light: 0x72111B, dark: 0xC13B42)
        default: return Color(light: 0x5C6660, dark: 0xB3C0B8)
        }
    }
    static func onBand(_ band: String) -> Color {
        switch band {
        case "excelente", "bueno": return Color(hex: 0x10231A)
        case "regular": return Color(light: 0xFFFFFF, dark: 0x1C1208)
        case "malo", "noapto": return .white
        default: return Color(light: 0xFFFFFF, dark: 0x121715)
        }
    }
    /// Ring stroke has to stand out on the surface for the lightest bands.
    static func ringColor(_ band: String) -> Color {
        switch band {
        case "excelente": return Color(light: 0x1E9A72, dark: 0xA6F3BA)
        case "bueno": return Color(light: 0x8E7B14, dark: 0xD4BE52)
        default: return bandColor(band)
        }
    }
    static func bandIcon(_ band: String) -> String {
        switch band {
        case "excelente": return "checkmark.circle.fill"
        case "bueno": return "circle.fill"
        case "regular": return "exclamationmark.triangle.fill"
        case "malo", "noapto": return "octagon.fill"
        default: return "questionmark.circle.fill"
        }
    }
}

struct Card<Content: View>: View {
    let content: Content
    init(@ViewBuilder _ content: () -> Content) { self.content = content() }
    var body: some View {
        VStack(alignment: .leading, spacing: 10) { content }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(16)
            .background(Theme.surface)
            .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).stroke(Theme.line.opacity(0.6), lineWidth: 0.5))
    }
}

struct CardTitle: View {
    let icon: String
    let text: String
    init(_ icon: String, _ text: String) { self.icon = icon; self.text = text }
    var body: some View {
        HStack(spacing: 8) {
            Image(systemName: icon).foregroundColor(Theme.emerald)
            Text(text).font(.headline).foregroundColor(Theme.ink).fixedSize(horizontal: false, vertical: true)
        }
        .accessibilityAddTraits(.isHeader)
    }
}

struct PrimaryButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.headline)
            .foregroundColor(Theme.onEmerald)
            .padding(.vertical, 14).padding(.horizontal, 18)
            .frame(maxWidth: .infinity)
            .background(Theme.emerald.opacity(configuration.isPressed ? 0.8 : 1))
            .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
    }
}

struct QuietButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.subheadline.weight(.semibold))
            .foregroundColor(Theme.accentText)
            .padding(.vertical, 10).padding(.horizontal, 12)
            .frame(minHeight: 44)
            .background(Theme.surface2.opacity(configuration.isPressed ? 0.6 : 1))
            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
    }
}

struct Chip: View {
    let text: String
    let on: Bool
    var body: some View {
        Text(text)
            .font(.subheadline)
            .foregroundColor(on ? Theme.onEmerald : Theme.ink)
            .padding(.vertical, 8).padding(.horizontal, 12)
            .background(on ? Theme.emerald : Theme.surface2)
            .clipShape(Capsule())
    }
}

/// Wrapping layout for chips (iOS 16 Layout protocol).
struct FlowLayout: Layout {
    var spacing: CGFloat = 8
    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let maxW = proposal.width ?? 320
        var x: CGFloat = 0, y: CGFloat = 0, rowH: CGFloat = 0, w: CGFloat = 0
        for s in subviews {
            let sz = s.sizeThatFits(.unspecified)
            if x > 0 && x + sz.width > maxW { y += rowH + spacing; x = 0; rowH = 0 }
            x += sz.width + spacing; rowH = max(rowH, sz.height); w = max(w, x)
        }
        return CGSize(width: min(maxW, max(w - spacing, 0)), height: y + rowH)
    }
    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var x = bounds.minX, y = bounds.minY, rowH: CGFloat = 0
        for s in subviews {
            let sz = s.sizeThatFits(.unspecified)
            if x > bounds.minX && x + sz.width > bounds.maxX { y += rowH + spacing; x = bounds.minX; rowH = 0 }
            s.place(at: CGPoint(x: x, y: y), proposal: ProposedViewSize(sz))
            x += sz.width + spacing; rowH = max(rowH, sz.height)
        }
    }
}

/// Product picture with fallback chain (img1, img2, img3, thumb); http is tried as https first.
struct RemoteImage: View {
    let urls: [URL]
    @State private var idx = 0
    var body: some View {
        Group {
            if idx < urls.count {
                AsyncImage(url: urls[idx]) { phase in
                    switch phase {
                    case .success(let img): img.resizable().scaledToFit()
                    case .failure: Color.clear.onAppear { idx += 1 }
                    default: ProgressView()
                    }
                }
                .id(idx)
            } else {
                Image(systemName: "photo").font(.title2).foregroundColor(Theme.muted)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color.white)
    }
}

func imageURLs(_ raw: [String]) -> [URL] {
    var out: [URL] = []
    for r in raw {
        var s = r
        if s.hasPrefix("/") { s = API.base + s }
        if s.hasPrefix("http://") {
            if let u = URL(string: "https://" + s.dropFirst(7)) { out.append(u) }
        }
        if let u = URL(string: s) { out.append(u) }
    }
    return out
}

struct Thumb: View {
    let raw: [String]
    var size: CGFloat = 72
    var body: some View {
        RemoteImage(urls: imageURLs(raw))
            .frame(width: size, height: size)
            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).stroke(Theme.line.opacity(0.6), lineWidth: 0.5))
            .accessibilityHidden(true)
    }
}
