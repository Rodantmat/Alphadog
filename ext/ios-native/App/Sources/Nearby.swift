import SwiftUI
import CoreLocation

// "Price where you are". The position is matched to store points on the phone and never leaves it.
struct StorePoint { let chain: String; let lat: Double; let lon: Double }
struct NearChain: Equatable { let chain: String; let meters: Int? }
struct NearPrice { let store: PriceStore; let meters: Int? }
struct SimilarStorePrice { let store: String; let price: Double }
struct SimilarItem { let ean: String; let name: String; let brand: String; let quantity: String; let stores: [SimilarStorePrice] }
struct SimilarAt { let ean: String; let name: String; let brand: String; let quantity: String; let store: String; let price: Double }
struct HereComparison { let here: PriceStore?; let cheapest: PriceStore?; let isCheapest: Bool; let diff: Double }

enum NearbyLogic {
    static let nearMeters = 150.0
    static let coarseMeters = 500.0
    static let areaMeters = 1500.0     // neighbourhood
    static let cityMeters = 10_000.0   // city area

    enum Level: String { case store, area, city, none }

    /// Chains of the same kind of store: a price there is the closest substitute when one has none.
    static let formats: [[String]] = [
        ["d1", "ara", "isimo"],
        ["exito", "carulla", "olimpica", "jumbo", "metro", "alkosto", "makro", "surtimax", "superinter", "mercacentro", "mercaldas", "megatiendas", "lavaquita"],
        ["larebaja", "cruzverde", "farmatodo", "pasteur", "cafam", "colsubsidio", "locatel", "unoa"],
    ]
    static var allChains: [String] { formats.flatMap { $0 } }

    private static func closest(_ points: [StorePoint], lat: Double, lon: Double, reach: Double) -> [NearChain] {
        var best: [String: Double] = [:]
        for p in points {
            let m = distance(lat, lon, p.lat, p.lon)
            if m <= reach && m < (best[p.chain] ?? .infinity) { best[p.chain] = m }
        }
        return best.map { ($0.key, $0.value) }.sorted { ($0.1, $0.0) < ($1.1, $1.0) }.map { NearChain(chain: $0.0, meters: Int($0.1.rounded())) }
    }

    /// Most precise level the position supports: the store itself, else the neighbourhood, else the city area.
    static func locate(_ points: [StorePoint], lat: Double, lon: Double, accuracy: Double) -> (Level, [NearChain]) {
        let acc = max(accuracy, 0)
        let store = chains(points, lat: lat, lon: lon, accuracy: acc)
        if !store.isEmpty { return (.store, store) }
        if acc <= areaMeters {
            let area = closest(points, lat: lat, lon: lon, reach: areaMeters)
            if !area.isEmpty { return (.area, area) }
        }
        var city = closest(points, lat: lat, lon: lon, reach: max(cityMeters, acc))
        // with an approximate position the metres would be invented, so they are left out
        if acc > coarseMeters { city = city.map { NearChain(chain: $0.chain, meters: nil) } }
        return city.isEmpty ? (.none, []) : (.city, city)
    }

    private static func live(_ stores: [PriceStore]) -> [PriceStore] { stores.filter { $0.status != "stale" }.sorted { $0.price < $1.price } }

    static func similarStore(_ stores: [PriceStore], chain: String) -> PriceStore? {
        let group = formats.first { $0.contains(chain) } ?? []
        return live(stores).first { $0.store != chain && group.contains($0.store) }
    }

    /// Prices of this product at the chains around, cheapest first.
    static func pricesAround(_ stores: [PriceStore], chains: [NearChain]) -> [NearPrice] {
        live(stores).compactMap { s in chains.first { $0.chain == s.store }.map { NearPrice(store: s, meters: $0.meters) } }
    }

    /// Other products of the same type sold at any of these chains, cheapest first.
    static func similarAt(_ items: [SimilarItem], chains: [String], limit: Int = 3) -> [SimilarAt] {
        let found: [SimilarAt] = items.compactMap { it in
            guard let s = it.stores.filter({ chains.contains($0.store) }).min(by: { $0.price < $1.price }) else { return nil }
            return SimilarAt(ean: it.ean, name: it.name, brand: it.brand, quantity: it.quantity, store: s.store, price: s.price)
        }
        return Array(found.sorted { $0.price < $1.price }.prefix(limit))
    }

    static func parseSimilar(_ data: Data) -> [SimilarItem] {
        guard let obj = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any], let rows = obj["items"] as? [[String: Any]] else { return [] }
        return rows.compactMap { r in
            guard let ean = r["ean"] as? String, let name = r["name"] as? String, let st = r["stores"] as? [[String: Any]] else { return nil }
            let stores = st.compactMap { x -> SimilarStorePrice? in
                guard let c = x["store"] as? String, let p = (x["price"] as? NSNumber)?.doubleValue else { return nil }
                return SimilarStorePrice(store: c, price: p)
            }
            return SimilarItem(ean: ean, name: name, brand: r["brand"] as? String ?? "", quantity: r["quantity"] as? String ?? "", stores: stores)
        }
    }

    static func distance(_ aLat: Double, _ aLon: Double, _ bLat: Double, _ bLon: Double) -> Double {
        let r = Double.pi / 180
        let x = (bLon - aLon) * r * cos((aLat + bLat) / 2 * r), y = (bLat - aLat) * r
        return (x * x + y * y).squareRoot() * 6_371_000
    }

    /// Closest branch of each chain within reach, nearest first.
    static func chains(_ points: [StorePoint], lat: Double, lon: Double, accuracy: Double) -> [NearChain] {
        if accuracy > coarseMeters { return [] }
        let reach = nearMeters + min(max(accuracy, 0), nearMeters)
        var best: [String: Double] = [:]
        for p in points {
            let m = distance(lat, lon, p.lat, p.lon)
            if m <= reach && m < (best[p.chain] ?? .infinity) { best[p.chain] = m }
        }
        return best.map { NearChain(chain: $0.key, meters: Int($0.value.rounded())) }.sorted { ($0.meters, $0.chain) < ($1.meters, $1.chain) }
    }

    /// Prices older than 14 days ("stale") are never used.
    static func compare(_ stores: [PriceStore], chain: String) -> HereComparison {
        let live = stores.filter { $0.status != "stale" }.sorted { $0.price < $1.price }
        let here = live.first { $0.store == chain }
        let cheapest = live.first
        let isCheapest = here != nil && here!.price <= (cheapest?.price ?? 0)
        return HereComparison(here: here, cheapest: cheapest, isCheapest: isCheapest, diff: (here?.price ?? 0) - (cheapest?.price ?? 0))
    }

    static func parse(_ data: Data) -> [StorePoint] {
        guard let obj = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any], let rows = obj["points"] as? [[Any]] else { return [] }
        return rows.compactMap { r in
            guard r.count == 3, let c = r[0] as? String, let la = (r[1] as? NSNumber)?.doubleValue, let lo = (r[2] as? NSNumber)?.doubleValue else { return nil }
            return StorePoint(chain: c, lat: la, lon: lo)
        }
    }
}

enum NearState: Equatable { case idle, locating, found([NearChain]), around(NearbyLogic.Level, [NearChain]), none, denied, failed }

@MainActor
final class NearbyFinder: NSObject, ObservableObject, CLLocationManagerDelegate {
    @Published var state: NearState = .idle
    private let manager = CLLocationManager()
    private static var points: [StorePoint] = []
    private var waiting = false

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyNearestTenMeters
    }

    func start() {
        state = .locating
        waiting = true
        switch manager.authorizationStatus {
        case .notDetermined: manager.requestWhenInUseAuthorization()
        case .denied, .restricted: waiting = false; state = .denied
        default: manager.requestLocation()
        }
    }

    nonisolated func locationManagerDidChangeAuthorization(_ m: CLLocationManager) {
        Task { @MainActor in
            guard waiting else { return }
            switch m.authorizationStatus {
            case .authorizedWhenInUse, .authorizedAlways: m.requestLocation()
            case .denied, .restricted: waiting = false; state = .denied
            default: break
            }
        }
    }

    nonisolated func locationManager(_ m: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard let l = locations.last else { return }
        Task { @MainActor in await resolve(l) }
    }

    nonisolated func locationManager(_ m: CLLocationManager, didFailWithError error: Error) {
        Task { @MainActor in if waiting { waiting = false; state = .failed } }
    }

    private func resolve(_ l: CLLocation) async {
        guard waiting else { return }
        waiting = false
        if Self.points.isEmpty, let url = URL(string: API.base + "/api/store-points"), let (data, _) = try? await API.session.data(from: url) {
            Self.points = NearbyLogic.parse(data)
        }
        if Self.points.isEmpty { state = .failed; return }
        let (level, near) = NearbyLogic.locate(Self.points, lat: l.coordinate.latitude, lon: l.coordinate.longitude, accuracy: l.horizontalAccuracy)
        switch level {
        case .store: state = .found(near)
        case .area, .city: state = .around(level, near)
        case .none: state = .none
        }
    }
}

struct NearbyCard: View {
    let ean: String
    let price: PriceInfo?
    let restricted: Bool   // similar products are not checked against the person's restrictions, so none are suggested then
    @AppStorage("nearbyOn") private var enabled = false
    @StateObject private var finder = NearbyFinder()
    @State private var selected = 0
    @State private var chosen: String?
    @State private var similar: [SimilarItem] = []

    private var stores: [PriceStore] { price?.stores ?? [] }

    var body: some View {
        Card {
            CardTitle("location.fill", tr("near.title"))
            if let c = chosen {
                atStore(NearChain(chain: c, meters: nil))
                retry
            } else {
                switch finder.state {
                case .idle:
                    Button { enabled = true; finder.start() } label: { Label(tr("near.cta"), systemImage: "location") }
                        .font(.subheadline.weight(.semibold)).foregroundColor(Theme.accentText).accessibilityIdentifier("near.cta")
                    Text(tr("near.privacy")).font(.footnote).foregroundColor(Theme.muted)
                case .locating:
                    HStack(spacing: 8) { ProgressView(); Text(tr("near.locating")).font(.footnote).foregroundColor(Theme.muted) }
                case .found(let chains):
                    found(chains)
                case .around(let level, let chains):
                    around(level, chains)
                case .none: problem("near.none")
                case .denied: problem("near.denied")
                case .failed: problem("near.failed")
                }
            }
        }
        .onAppear { if enabled && finder.state == .idle { finder.start() } }
        .task(id: "\(ean)|\(enabled)|\(chosen ?? "")") { await loadSimilar() }
    }

    private func loadSimilar() async {
        guard enabled || chosen != nil, similar.isEmpty, !restricted,
              let url = URL(string: API.base + "/api/similar/" + ean), let (data, _) = try? await API.session.data(from: url) else { return }
        similar = NearbyLogic.parseSimilar(data)
    }

    private func muted(_ text: String) -> some View { Text(text).font(.footnote).foregroundColor(Theme.muted).fixedSize(horizontal: false, vertical: true) }
    private func line(_ text: String) -> some View { Text(text).font(.subheadline).fixedSize(horizontal: false, vertical: true) }

    private var retry: some View {
        Button(tr("near.retry")) { chosen = nil; finder.start() }.font(.subheadline.weight(.semibold)).foregroundColor(Theme.accentText)
    }

    private func chips(_ chains: [String]) -> some View {
        FlowLayout(spacing: 8) {
            ForEach(chains, id: \.self) { c in
                Button(prettyStore(c)) { chosen = c }.font(.footnote.weight(.semibold)).foregroundColor(Theme.accentText)
            }
        }
    }

    @ViewBuilder
    private func problem(_ key: String) -> some View {
        muted(tr(key))
        muted(tr("near.pick"))
        chips(NearbyLogic.allChains)
        retry
    }

    @ViewBuilder
    private func similarList(_ chains: [String]) -> some View {
        let found = restricted ? [] : NearbyLogic.similarAt(similar, chains: chains)
        if !found.isEmpty {
            muted(tr("near.similar"))
            ForEach(found, id: \.ean) { a in
                NavigationLink(value: a.ean) {
                    HStack(alignment: .top, spacing: 8) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(a.name).font(.subheadline.weight(.bold)).foregroundColor(Theme.ink).multilineTextAlignment(.leading)
                            muted([a.brand, a.quantity, prettyStore(a.store)].filter { !$0.isEmpty }.joined(separator: " · "))
                        }
                        Spacer(minLength: 0)
                        Text(Fmt.cop(a.price)).font(.subheadline.weight(.bold)).foregroundColor(Theme.ink)
                    }
                }.buttonStyle(.plain)
            }
        }
    }

    @ViewBuilder
    private func atStore(_ near: NearChain) -> some View {
        let c = NearbyLogic.compare(stores, chain: near.chain)
        let name = prettyStore(near.chain)
        if let m = near.meters { line(tr("near.here", ["s": name, "m": String(m)])) } else { line(tr("near.chosen", ["s": name])) }
        if let here = c.here {
            Text(Fmt.cop(here.price)).font(.title2.weight(.heavy)).foregroundColor(Theme.ink)
            if c.isCheapest {
                Text(tr("near.cheapest")).font(.subheadline.weight(.bold)).foregroundColor(Theme.ok)
            } else if let best = c.cheapest {
                line(tr("near.more", ["x": Fmt.cop(c.diff), "s": prettyStore(best.store), "p": Fmt.cop(best.price)]))
            }
            muted(tr("near.online", ["d": here.days.map { $0 == 0 ? tr("price.today") : tr("price.ago", n: $0) } ?? ""]))
        } else {
            line(tr("near.noprice", ["s": name]))
            let alike = NearbyLogic.similarStore(stores, chain: near.chain)
            if let a = alike { line(tr("near.alike", ["p": Fmt.cop(a.price), "s": prettyStore(a.store)])) }
            if let best = c.cheapest, best.store != alike?.store { line(tr("near.best", ["p": Fmt.cop(best.price), "s": prettyStore(best.store)])) }
            similarList([near.chain])
        }
    }

    @ViewBuilder
    private func found(_ chains: [NearChain]) -> some View {
        let i = min(selected, chains.count - 1)
        atStore(chains[i])
        if chains.count > 1 {
            muted(tr("near.other"))
            FlowLayout(spacing: 8) {
                ForEach(Array(chains.enumerated()), id: \.element.chain) { k, other in
                    if k != i { Button(prettyStore(other.chain)) { selected = k }.font(.footnote.weight(.semibold)).foregroundColor(Theme.accentText) }
                }
            }
        }
        muted(tr("near.osm"))
    }

    @ViewBuilder
    private func around(_ level: NearbyLogic.Level, _ chains: [NearChain]) -> some View {
        let list = NearbyLogic.pricesAround(stores, chains: chains)
        let best = NearbyLogic.compare(stores, chain: "").cheapest
        muted(tr("near.level." + level.rawValue))
        if list.isEmpty {
            line(tr("near.noprice_area"))
            if let b = best { line(tr("near.best", ["p": Fmt.cop(b.price), "s": prettyStore(b.store)])) }
            similarList(chains.map { $0.chain })
        } else {
            ForEach(Array(list.prefix(5)), id: \.store.store) { n in
                HStack(alignment: .top) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(prettyStore(n.store.store)).font(.subheadline.weight(.bold)).foregroundColor(Theme.ink)
                        if let m = n.meters { muted(m < 1000 ? "\(m) m" : String(format: "%.1f km", Double(m) / 1000)) }
                    }
                    Spacer(minLength: 0)
                    Text(Fmt.cop(n.store.price)).font(.subheadline.weight(.bold)).foregroundColor(Theme.ink)
                }
            }
            if let b = best, b.price < list[0].store.price { line(tr("near.best", ["p": Fmt.cop(b.price), "s": prettyStore(b.store)])) }
        }
        muted(tr("near.instore"))
        chips(Array(chains.prefix(8)).map { $0.chain })
        retry
        muted(tr("near.osm"))
    }
}
