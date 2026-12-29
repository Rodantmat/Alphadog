import Foundation

enum ProductResult {
    case ok(Product)
    case cached(Product)
    case unknown(String)
    case offline
    case failed
}

enum API {
    static let base = "https://alphadog-salud.rodolfoaamattos.workers.dev"

    static let session: URLSession = {
        let c = URLSessionConfiguration.default
        c.timeoutIntervalForRequest = 12
        c.timeoutIntervalForResource = 25
        c.requestCachePolicy = .reloadIgnoringLocalCacheData
        c.waitsForConnectivity = false
        return URLSession(configuration: c)
    }()

    private static func request(_ path: String, method: String = "GET", body: [String: Any]? = nil) async -> (Int, Data?, Bool) {
        guard let url = URL(string: base + path) else { return (0, nil, false) }
        var req = URLRequest(url: url)
        req.httpMethod = method
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        if let body = body {
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = try? JSONSerialization.data(withJSONObject: body, options: [])
        }
        do {
            let (data, resp) = try await session.data(for: req)
            let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
            return (code, data, false)
        } catch {
            // A slow server is not "no connection": only say offline when the phone really has none.
            let none: Set<URLError.Code> = [.notConnectedToInternet, .networkConnectionLost, .dataNotAllowed, .internationalRoamingOff, .cannotFindHost, .cannotConnectToHost, .dnsLookupFailed]
            return (0, nil, (error as? URLError).map { none.contains($0.code) } ?? true)
        }
    }

    static func fetchProduct(_ ean: String) async -> ProductResult {
        #if DEBUG
        // Simulator tests only: a saved server response, so each result state can be shown without depending on live data.
        if let s = ProcessInfo.processInfo.environment["UITEST_PRODUCT"], let p = Parse.product(J(data: Data(s.utf8))) { return .ok(p) }
        #endif
        let (code, data, offline) = await request("/api/product/\(ean)")
        if offline {
            if let c = Cache.load(ean), let p = Parse.product(J(data: c)) { return .cached(p) }
            return .offline
        }
        if code == 200, let d = data {
            let root = J(data: d)
            if root["found"].bool == false { return .unknown(ean) }
            if var p = Parse.product(root) {
                Cache.save(ean, d)
                p.personal = nil
                return .ok(p)
            }
        }
        if code == 404 { return .unknown(ean) }
        if let c = Cache.load(ean), let p = Parse.product(J(data: c)) { return .cached(p) }
        return .failed
    }

    /// Personal layer for guests: the profile travels in the body, the server stores nothing.
    static func fetchFit(_ ean: String, profile: Profile, consent: Bool) async -> PersonalResult? {
        #if DEBUG
        // Fixture tests must not wait on the live server (an earlier test may have saved a profile): fall back to on-device matching.
        if ProcessInfo.processInfo.environment["UITEST_PRODUCT"] != nil { return nil }
        #endif
        let (code, data, _) = await request("/api/product/\(ean)/fit", method: "POST", body: profile.serverBody(consent: consent))
        guard code == 200, let d = data else { return nil }
        return Parse.personal(J(data: d)["personal"])
    }

    static func search(_ q: String) async -> (items: [SearchItem], offline: Bool) {
        let enc = q.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? q
        let (code, data, offline) = await request("/api/search?q=" + enc)
        if offline || code == 0 { return ([], true) }
        guard code == 200, let d = data else { return ([], false) }
        return (ParseLists.search(J(data: d)), false)
    }

    static func alternatives(_ ean: String, mode: String) async -> (AltResult?, Bool) {
        let (code, data, offline) = await request("/api/alternatives/\(ean)?mode=\(mode == "score" ? "score" : "easy")")
        if offline { return (nil, true) }
        guard code == 200, let d = data else { return (nil, false) }
        return (ParseLists.alternatives(J(data: d)), false)
    }

    static func scanMiss(_ ean: String, note: String) async -> Bool {
        var body: [String: Any] = ["ean": ean]
        if !note.isEmpty { body["note"] = note }
        let (code, _, _) = await request("/api/scan-miss", method: "POST", body: body)
        return code >= 200 && code < 300
    }

    static func report(_ ean: String, text: String) async -> Bool {
        let (code, _, _) = await request("/api/report", method: "POST", body: ["ean": ean, "text": text])
        return code >= 200 && code < 300
    }
}

/// Last results kept on disk so a product you already saw opens without internet.
enum Cache {
    private static var dir: URL {
        let base = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0].appendingPathComponent("products", isDirectory: true)
        try? FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
        return base
    }
    static func save(_ ean: String, _ data: Data) {
        try? data.write(to: dir.appendingPathComponent(ean + ".json"), options: .atomic)
        prune()
    }
    static func load(_ ean: String) -> Data? { try? Data(contentsOf: dir.appendingPathComponent(ean + ".json")) }
    static func clear() { try? FileManager.default.removeItem(at: dir) }
    private static func prune() {
        let fm = FileManager.default
        guard let files = try? fm.contentsOfDirectory(at: dir, includingPropertiesForKeys: [.contentModificationDateKey], options: []) else { return }
        if files.count <= 120 { return }
        let sorted = files.sorted {
            let a = (try? $0.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate) ?? Date.distantPast
            let b = (try? $1.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate) ?? Date.distantPast
            return a < b
        }
        for f in sorted.prefix(files.count - 100) { try? fm.removeItem(at: f) }
    }
}
