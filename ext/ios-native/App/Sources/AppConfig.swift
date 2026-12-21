import Foundation

/// Server-driven configuration: DATA ONLY (copy overrides, store names, flags, demo EANs, min version, banner).
/// Fetched from GET /api/app-config at launch; the last good copy is cached and used offline.
struct RemoteConfig {
    var updatedAt: String = ""
    var strings: [String: [String: String]] = [:]
    var storeNames: [String: String] = [:]
    var showAlternatives = true
    var authEnabled = false
    var minVersion = "0.0.0"
    var banner: [String: String] = [:]
    var latestVersion = "0.0.0"
    var updateURL = "sidestore://install?url=https://github.com/Rodantmat/Alphadog/releases/download/ios-latest/AlphaDog-native-unsigned.ipa"
    var demoEans: [String] = ["7702001082131"]

    static func parse(_ j: J) -> RemoteConfig {
        var c = RemoteConfig()
        c.updatedAt = j["updated_at"].string ?? ""
        for (lang, d) in j["strings"].dict {
            var m: [String: String] = [:]
            for (k, v) in d.dict { if let s = v.string { m[k] = s } }
            c.strings[lang] = m
        }
        for (k, v) in j["store_names"].dict { if let s = v.string { c.storeNames[k.lowercased()] = s } }
        c.showAlternatives = j["flags"]["showAlternatives"].bool ?? true
        c.authEnabled = j["flags"]["authEnabled"].bool ?? false
        c.minVersion = j["min_app_version"].string ?? "0.0.0"
        c.latestVersion = j["latest_app_version"].string ?? "0.0.0"
        if let u = j["update_url"].string, !u.isEmpty { c.updateURL = u }
        for (k, v) in j["banner"].dict { if let s = v.string { c.banner[k] = s } }
        let eans = j["demo_eans"].strings
        if !eans.isEmpty { c.demoEans = eans }
        return c
    }
}

enum AppConfig {
    static var storeNames: [String: String] = [:]
    static let cacheKey = "remoteConfigJSON"

    static var version: String { Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "0" }
    static var build: String { Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "0" }

    static func launchValue(_ flag: String) -> String? {
        let args = ProcessInfo.processInfo.arguments
        if let i = args.firstIndex(of: flag), i + 1 < args.count { return args[i + 1] }
        return nil
    }
    static func hasLaunchFlag(_ flag: String) -> Bool { ProcessInfo.processInfo.arguments.contains(flag) }

    static func cached() -> RemoteConfig? {
        guard let d = UserDefaults.standard.data(forKey: cacheKey) else { return nil }
        let j = J(data: d)
        return j.exists ? RemoteConfig.parse(j) : nil
    }

    static func fetch() async -> RemoteConfig? {
        guard let url = URL(string: API.base + "/api/app-config") else { return nil }
        do {
            let (data, resp) = try await API.session.data(from: url)
            guard (resp as? HTTPURLResponse)?.statusCode == 200 else { return nil }
            let j = J(data: data)
            guard j.exists, j["version"].exists || j["strings"].exists || j["demo_eans"].exists else { return nil }
            UserDefaults.standard.set(data, forKey: cacheKey)
            return RemoteConfig.parse(j)
        } catch { return nil }
    }

    /// Dotted-number comparison: true when a < b.
    static func older(_ a: String, than b: String) -> Bool {
        let x = a.split(separator: ".").map { Int($0) ?? 0 }, y = b.split(separator: ".").map { Int($0) ?? 0 }
        for i in 0..<max(x.count, y.count) {
            let p = i < x.count ? x[i] : 0, q = i < y.count ? y[i] : 0
            if p != q { return p < q }
        }
        return false
    }
}
