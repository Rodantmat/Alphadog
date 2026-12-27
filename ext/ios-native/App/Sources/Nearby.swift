import SwiftUI
import CoreLocation

// "Price where you are". The position is matched to store points on the phone and never leaves it.
struct StorePoint { let chain: String; let lat: Double; let lon: Double }
struct NearChain: Equatable { let chain: String; let meters: Int }
struct HereComparison { let here: PriceStore?; let cheapest: PriceStore?; let isCheapest: Bool; let diff: Double }

enum NearbyLogic {
    static let nearMeters = 150.0
    static let coarseMeters = 500.0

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

enum NearState: Equatable { case idle, locating, found([NearChain]), none, coarse, denied, failed }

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
        if l.horizontalAccuracy > NearbyLogic.coarseMeters { state = .coarse; return }
        if Self.points.isEmpty, let url = URL(string: API.base + "/api/store-points"), let (data, _) = try? await API.session.data(from: url) {
            Self.points = NearbyLogic.parse(data)
        }
        if Self.points.isEmpty { state = .failed; return }
        let near = NearbyLogic.chains(Self.points, lat: l.coordinate.latitude, lon: l.coordinate.longitude, accuracy: l.horizontalAccuracy)
        state = near.isEmpty ? .none : .found(near)
    }
}

struct NearbyCard: View {
    let price: PriceInfo
    @AppStorage("nearbyOn") private var enabled = false
    @StateObject private var finder = NearbyFinder()
    @State private var selected = 0

    var body: some View {
        Card {
            CardTitle("location.fill", tr("near.title"))
            switch finder.state {
            case .idle:
                Button { enabled = true; finder.start() } label: { Label(tr("near.cta"), systemImage: "location") }
                    .font(.subheadline.weight(.semibold)).foregroundColor(Theme.accentText).accessibilityIdentifier("near.cta")
                Text(tr("near.privacy")).font(.footnote).foregroundColor(Theme.muted)
            case .locating:
                HStack(spacing: 8) { ProgressView(); Text(tr("near.locating")).font(.footnote).foregroundColor(Theme.muted) }
            case .found(let chains):
                found(chains)
            case .none: problem("near.none")
            case .coarse: problem("near.coarse")
            case .denied: problem("near.denied")
            case .failed: problem("near.failed")
            }
        }
        .onAppear { if enabled && finder.state == .idle { finder.start() } }
    }

    @ViewBuilder
    private func problem(_ key: String) -> some View {
        Text(tr(key)).font(.footnote).foregroundColor(Theme.muted).fixedSize(horizontal: false, vertical: true)
        Button(tr("near.retry")) { finder.start() }.font(.subheadline.weight(.semibold)).foregroundColor(Theme.accentText)
    }

    @ViewBuilder
    private func found(_ chains: [NearChain]) -> some View {
        let i = min(selected, chains.count - 1)
        let near = chains[i]
        let c = NearbyLogic.compare(price.stores, chain: near.chain)
        let name = prettyStore(near.chain)
        Text(tr("near.here", ["s": name, "m": String(near.meters)])).font(.subheadline)
        if let here = c.here {
            Text(Fmt.cop(here.price)).font(.title2.weight(.heavy)).foregroundColor(Theme.ink)
            if c.isCheapest {
                Text(tr("near.cheapest")).font(.subheadline.weight(.bold)).foregroundColor(Theme.ok)
            } else if let best = c.cheapest {
                Text(tr("near.more", ["x": Fmt.cop(c.diff), "s": prettyStore(best.store), "p": Fmt.cop(best.price)])).font(.subheadline).fixedSize(horizontal: false, vertical: true)
            }
            Text(tr("near.online", ["d": here.days.map { $0 == 0 ? tr("price.today") : tr("price.ago", n: $0) } ?? ""])).font(.footnote).foregroundColor(Theme.muted)
        } else {
            Text(tr("near.noprice", ["s": name])).font(.subheadline).fixedSize(horizontal: false, vertical: true)
            if let best = c.cheapest { Text(tr("near.best", ["p": Fmt.cop(best.price), "s": prettyStore(best.store)])).font(.subheadline).fixedSize(horizontal: false, vertical: true) }
        }
        if chains.count > 1 {
            Text(tr("near.other")).font(.footnote).foregroundColor(Theme.muted)
            FlowLayout(spacing: 8) {
                ForEach(Array(chains.enumerated()), id: \.element.chain) { k, other in
                    if k != i { Button(prettyStore(other.chain)) { selected = k }.font(.footnote.weight(.semibold)).foregroundColor(Theme.accentText) }
                }
            }
        }
        Text(tr("near.osm")).font(.caption2).foregroundColor(Theme.muted)
    }
}
