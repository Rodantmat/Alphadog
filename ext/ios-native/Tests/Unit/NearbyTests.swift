import XCTest
@testable import AlphaDog

final class NearbyTests: XCTestCase {
    let points = [StorePoint(chain: "olimpica", lat: 4.65, lon: -74.06), StorePoint(chain: "d1", lat: 4.6505, lon: -74.06),
                  StorePoint(chain: "exito", lat: 4.66, lon: -74.06)]

    func testNearestChainsWithinReach() {
        XCTAssertEqual(NearbyLogic.chains(points, lat: 4.6501, lon: -74.06, accuracy: 20).map { $0.chain }, ["olimpica", "d1"])
        XCTAssertTrue(NearbyLogic.chains(points, lat: 4.68, lon: -74.06, accuracy: 20).isEmpty)
        XCTAssertTrue(NearbyLogic.chains(points, lat: 4.65, lon: -74.06, accuracy: 3000).isEmpty)
    }

    func testCompareIgnoresStalePrices() {
        func s(_ store: String, _ price: Double, _ status: String) -> PriceStore {
            PriceStore(store: store, price: price, link: nil, days: 1, status: status, perUnit: nil, unitLabel: nil)
        }
        let stores = [s("d1", 900, "stale"), s("ara", 1000, "fresh"), s("olimpica", 1200, "recent")]
        let c = NearbyLogic.compare(stores, chain: "olimpica")
        XCTAssertEqual(c.diff, 200)
        XCTAssertFalse(c.isCheapest)
        XCTAssertEqual(c.cheapest?.store, "ara")
        XCTAssertTrue(NearbyLogic.compare(stores, chain: "ara").isCheapest)
        XCTAssertNil(NearbyLogic.compare(stores, chain: "d1").here)
    }

    func testParsePoints() {
        let d = Data(#"{"points":[["d1",4.6,-74.1],["bad"]]}"#.utf8)
        XCTAssertEqual(NearbyLogic.parse(d).map { $0.chain }, ["d1"])
    }

    func testFallsBackFromStoreToNeighbourhoodToCity() {
        let pts = [StorePoint(chain: "olimpica", lat: 4.65, lon: -74.06), StorePoint(chain: "d1", lat: 4.66, lon: -74.06)]
        XCTAssertEqual(NearbyLogic.locate(pts, lat: 4.6501, lon: -74.06, accuracy: 10).0, .store)
        XCTAssertEqual(NearbyLogic.locate(pts, lat: 4.654, lon: -74.06, accuracy: 10).0, .area)
        let approx = NearbyLogic.locate(pts, lat: 4.6501, lon: -74.06, accuracy: 3000)
        XCTAssertEqual(approx.0, .city)
        XCTAssertNil(approx.1.first?.meters)
        XCTAssertEqual(NearbyLogic.locate(pts, lat: 6.25, lon: -75.56, accuracy: 10).0, .none)
    }

    func testSimilarProductsAtAStore() {
        let data = Data(#"{"items":[{"ean":"1","name":"A","stores":[{"store":"ara","price":900}]},{"ean":"2","name":"B","stores":[{"store":"d1","price":800}]}]}"#.utf8)
        let found = NearbyLogic.similarAt(NearbyLogic.parseSimilar(data), chains: ["ara"])
        XCTAssertEqual(found.map { $0.ean }, ["1"])
    }
}
