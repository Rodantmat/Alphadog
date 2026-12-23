import Foundation
import SwiftUI

struct HistoryItem: Codable, Identifiable, Equatable {
    var id: String { ean }
    var ean: String
    var name: String
    var brand: String
    var band: String
    var score: Int?
    var img: String?
    var ts: Double
}

struct SheetItem: Identifiable {
    let id = UUID()
    let ean: String
    let fromScan: Bool
}

enum AppTab: Int { case home, scan, search, history, profile }

@MainActor
final class AppStore: ObservableObject {
    @Published var profile = Profile() { didSet { save(profile, "profile") } }
    @Published var consent = false { didSet { UserDefaults.standard.set(consent, forKey: "consent") } }
    @Published var history: [HistoryItem] = [] { didSet { save(history, "history") } }
    @Published var favorites: [HistoryItem] = [] { didSet { save(favorites, "favorites") } }
    @Published var lists = ProductList.initial { didSet { save(lists, "lists") } }
    @Published var langPref = "auto" { didSet { UserDefaults.standard.set(langPref, forKey: "lang"); applyLang() } }
    @Published var theme = "auto" { didSet { UserDefaults.standard.set(theme, forKey: "theme") } }
    @Published var langTick = 0
    @Published var tab: AppTab = .home
    @Published var sheet: SheetItem?
    @Published var showOnboarding = false
    @Published var showIntro = false
    @Published var toast: String?
    @Published var config = RemoteConfig()

    init() {
        let d = UserDefaults.standard
        profile = load("profile") ?? Profile()
        history = load("history") ?? []
        favorites = load("favorites") ?? []
        lists = load("lists") ?? ProductList.initial
        consent = d.bool(forKey: "consent")
        langPref = d.string(forKey: "lang") ?? "auto"
        theme = d.string(forKey: "theme") ?? "auto"
        if let c = AppConfig.cached() { config = c }
        applyRemote()
        applyLang()
        showIntro = !d.bool(forKey: "introSeen")
        // Launch arguments used only by the simulator tests.
        if let l = AppConfig.launchValue("-uiLang") { langPref = l }
        if AppConfig.hasLaunchFlag("-skipIntro") { showIntro = false }
        if AppConfig.launchValue("-startTab") == "scan" { tab = .scan }
    }

    var colorScheme: ColorScheme? { theme == "light" ? .light : (theme == "dark" ? .dark : nil) }
    var lang: String { L10n.shared.current }

    private func applyLang() {
        L10n.shared.current = L10n.detect(langPref)
        langTick += 1
    }

    private func save<T: Encodable>(_ v: T, _ key: String) {
        if let data = try? JSONEncoder().encode(v) { UserDefaults.standard.set(data, forKey: key) }
    }
    private func load<T: Decodable>(_ key: String) -> T? {
        guard let data = UserDefaults.standard.data(forKey: key) else { return nil }
        return try? JSONDecoder().decode(T.self, from: data)
    }

    private func applyRemote() {
        L10n.shared.overrides = config.strings
        AppConfig.storeNames = config.storeNames
    }

    func refreshConfig() async {
        if let c = await AppConfig.fetch() {
            config = c
            applyRemote()
            langTick += 1
        }
    }

    /// Banner shown when the app is older than the server's minimum, or the server sets a message.
    var bannerText: String? {
        let l = L10n.shared.current
        if AppConfig.hasLaunchFlag("-simulateUpdate") { return tr("app.update_banner") }
        if let b = config.banner[l] ?? config.banner["es-CO"], !b.isEmpty { return b }
        if AppConfig.older(AppConfig.version, than: config.minVersion) || AppConfig.older(AppConfig.version, than: config.latestVersion) { return tr("app.update_banner") }
        return nil
    }

    /// Opens SideStore (or AltStore) straight on the new build: one tap, no computer.
    func openUpdate() {
        var urls = [config.updateURL]
        if config.updateURL.hasPrefix("sidestore://") { urls.append(config.updateURL.replacingOccurrences(of: "sidestore://", with: "altstore://")) }
        for s in urls { if let u = URL(string: s) { UIApplication.shared.open(u, options: [:]) { ok in if !ok { Task { @MainActor in self.toast = tr("app.update_need_store") } } }; return } }
    }

    func finishIntro() { UserDefaults.standard.set(true, forKey: "introSeen"); showIntro = false }

    func open(_ ean: String, fromScan: Bool = false) { sheet = SheetItem(ean: ean, fromScan: fromScan) }

    func record(_ p: Product) {
        let item = HistoryItem(ean: p.ean, name: p.name, brand: p.brand, band: p.score?.band ?? "nodata", score: p.score?.value,
                               img: p.images.first, ts: Date().timeIntervalSince1970)
        history.removeAll { $0.ean == p.ean }
        history.insert(item, at: 0)
        if history.count > 150 { history = Array(history.prefix(150)) }
        if let i = favorites.firstIndex(where: { $0.ean == p.ean }) { favorites[i] = item }
    }

    func isFav(_ ean: String) -> Bool { favorites.contains { $0.ean == ean } }

    func toggleFav(_ p: Product) {
        if let i = favorites.firstIndex(where: { $0.ean == p.ean }) {
            favorites.remove(at: i)
            showToast(tr("act.removed_toast"))
        } else {
            favorites.insert(HistoryItem(ean: p.ean, name: p.name, brand: p.brand, band: p.score?.band ?? "nodata", score: p.score?.value,
                                         img: p.images.first, ts: Date().timeIntervalSince1970), at: 0)
            showToast(tr("act.saved_toast"))
        }
    }

    func showToast(_ s: String) {
        toast = s
        Task {
            try? await Task.sleep(nanoseconds: 2_200_000_000)
            if self.toast == s { self.toast = nil }
        }
    }

    func setConsent(_ on: Bool) {
        consent = on
        if !on { profile.conditions = [] }
    }

    /// "Delete my data": profile, consent, history, favourites, cached results. Nothing else is stored anywhere.
    func deleteAll() {
        profile = Profile()
        consent = false
        history = []
        favorites = []
        lists = ProductList.initial
        Cache.clear()
        showToast(tr("set.deleted"))
    }
}

/// Profile option labels (generated from the PWA options.js).
final class Options {
    static let shared = Options()
    struct Layer {
        var top: [String]
        var more: [String]
        var skin: [String]
        var items: [String: (emoji: String, labels: [String])]
    }
    var layers: [String: Layer] = [:]

    init() {
        guard let url = Bundle.main.url(forResource: "options", withExtension: "json"),
              let data = try? Data(contentsOf: url) else { return }
        let root = J(data: data)["layers"]
        for (name, l) in root.dict {
            var items: [String: (emoji: String, labels: [String])] = [:]
            for (k, v) in l["items"].dict { items[k] = (v["e"].string ?? "", v["l"].strings) }
            layers[name] = Layer(top: l["top"].strings, more: l["more"].strings, skin: l["skin"].strings, items: items)
        }
    }

    private func idx() -> Int { ["es-CO": 0, "en": 1, "pt": 2, "fr": 3][L10n.shared.current] ?? 0 }

    func label(_ layer: String, _ key: String) -> String {
        guard let it = layers[layer]?.items[key] else { return key }
        let i = idx()
        return i < it.labels.count ? it.labels[i] : (it.labels.first ?? key)
    }
    func emoji(_ layer: String, _ key: String) -> String { layers[layer]?.items[key]?.emoji ?? "" }

    /// 'al_milk' -> label
    func flagLabel(_ fk: String) -> String {
        let map: [(String, String)] = [("al_", "allergies"), ("in_", "intolerances"), ("d_", "diets"), ("c_", "conditions")]
        for (p, layer) in map where fk.hasPrefix(p) { return label(layer, String(fk.dropFirst(p.count))) }
        return fk
    }
}
