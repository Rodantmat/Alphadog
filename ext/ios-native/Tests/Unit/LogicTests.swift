import XCTest
@testable import AlphaDog

final class MockCamera: CameraBackend {
    var isRunning = false
    var torchIsOn = false
    func startRunning() { isRunning = true }
    func stopRunning() { isRunning = false }
    func setTorch(_ on: Bool) { torchIsOn = on }
}

final class LogicTests: XCTestCase {
    func fixture() throws -> Data {
        let url = try XCTUnwrap(Bundle(for: LogicTests.self).url(forResource: "arequipe", withExtension: "json"))
        return try Data(contentsOf: url)
    }

    func testGTIN() {
        XCTAssertTrue(GTIN.isValid("7702001082131"))
        XCTAssertFalse(GTIN.isValid("7702001082132"))
        XCTAssertTrue(GTIN.isValid("96385074"))
        XCTAssertFalse(GTIN.isValid("123"))
    }

    private func product(_ name: String) throws -> Product {
        let url = try XCTUnwrap(Bundle(for: LogicTests.self).url(forResource: name, withExtension: "json"))
        return try XCTUnwrap(Parse.product(J(data: try Data(contentsOf: url))))
    }

    // Fixtures are built by the server code (ext/app/src/product.js), so these mirror ext/app/test/why.test.js.
    func testResultStates() throws {
        let food = try product("why_food")
        XCTAssertEqual(food.kind, "food")
        XCTAssertEqual(food.scoreState, "scored")
        XCTAssertFalse(try XCTUnwrap(food.why).items.isEmpty)
        XCTAssertTrue(food.sealsComputed.contains("edulcorantes"))
        XCTAssertFalse(food.sealsMismatch)

        let care = try product("care_shampoo")
        XCTAssertEqual(care.kind, "care")
        XCTAssertFalse(care.isFood)
        XCTAssertTrue(care.confidence.missing.isEmpty)

        let bag = try product("not_rated")
        XCTAssertEqual(bag.scoreState, "not_applicable")
        XCTAssertFalse(bag.confidence.contribute)
        XCTAssertTrue(bag.confidence.missing.isEmpty)

        let unrated = try product("unrated_food")
        XCTAssertEqual(unrated.scoreState, "unrated")
        XCTAssertEqual(unrated.confidence, Confidence(level: "sin", missing: ["ingredients", "nutrition"], contribute: true))
    }

    func testKindFallbackAndWhoCap() throws {
        XCTAssertEqual(Parse.kind(model: "care", domain: "food"), "care")
        XCTAssertEqual(Parse.kind(model: nil, domain: "medicine"), "supp")
        XCTAssertEqual(Parse.kind(model: nil, domain: nil), "food")
        var p = try product("why_food")
        XCTAssertFalse(p.whoCapApplied)        // score far below the cap: it did not hold anything back
        p.score?.value = 74
        XCTAssertTrue(p.whoCapApplied)
    }

    func testDecodeProduct() throws {
        let p = try XCTUnwrap(Parse.product(J(data: try fixture())))
        XCTAssertEqual(p.ean, "7702001082131")
        XCTAssertEqual(p.score?.value, 24)
        XCTAssertEqual(p.score?.band, "malo")
        XCTAssertEqual(p.sealsComputed, ["azucares", "grasas_sat"])
        XCTAssertTrue(p.sealsMismatch)
        XCTAssertEqual(p.price?.nStores, 15)
        XCTAssertEqual(p.price?.cheapest?.perUnit, 24706)
        XCTAssertEqual(p.per100["sugars_g"], 52)
        XCTAssertEqual(p.images.count, 2)
    }

    func testGoodBad() throws {
        let p = try XCTUnwrap(Parse.product(J(data: try fixture())))
        let gb = Levels.goodBad(p, lang: "es-CO")
        XCTAssertTrue(gb.bad.count >= 2)
        XCTAssertEqual(Levels.level("sugars_g", 52, liquid: false), 4)
    }

    func testMatcher() throws {
        let p = try XCTUnwrap(Parse.product(J(data: try fixture())))
        var prof = Profile(); prof.allergies["milk"] = "severe"; prof.diets = ["vegan"]
        let r = Matcher.match(p, profile: prof, consent: false)
        XCTAssertTrue(r.hardFail)
        XCTAssertEqual(r.rows.count, 2)
    }

    func testStoreNames() {
        XCTAssertEqual(prettyStore("Dl_alpina_com"), "Alpina")
        XCTAssertEqual(prettyStore("dl_mercasur_com_co"), "Mercasur")
        XCTAssertEqual(prettyStore("colsubsidio_mercado"), "Colsubsidio")
        XCTAssertEqual(prettyStore("tudrogueriavirtual"), "Tu Droguería Virtual")
        XCTAssertEqual(prettyStore("cruzverde"), "Cruz Verde")
    }

    func testRemoteConfig() {
        let j = J(data: Data("{\"version\":1,\"updated_at\":\"2026-12-20T10:00:00Z\",\"strings\":{\"es-CO\":{\"home.title\":\"X\"}},\"store_names\":{\"foo\":\"Foo\"},\"flags\":{\"showAlternatives\":false},\"min_app_version\":\"1.2.0\",\"demo_eans\":[\"1\",\"2\"]}".utf8))
        let c = RemoteConfig.parse(j)
        XCTAssertEqual(c.strings["es-CO"]?["home.title"], "X")
        XCTAssertFalse(c.showAlternatives)
        XCTAssertEqual(c.demoEans.count, 2)
        XCTAssertTrue(AppConfig.older("1.0.0", than: c.minVersion))
        XCTAssertFalse(AppConfig.older("1.2.0", than: "1.2"))
    }

    // Torch rules: off + session stopped on decode / disappear / background / deactivate.
    func testTorchOffOnDecode() {
        let cam = MockCamera(); let logic = ScanLogic(backend: cam)
        var got: String?
        logic.onCode = { got = $0 }
        logic.start(); logic.setTorch(true)
        XCTAssertTrue(cam.isRunning); XCTAssertTrue(cam.torchIsOn)
        logic.decoded("7702001082131")
        XCTAssertEqual(got, "7702001082131")
        XCTAssertFalse(cam.torchIsOn); XCTAssertFalse(cam.isRunning)
        got = nil
        logic.decoded("1")             // no second delivery
        XCTAssertNil(got)
    }
    func testTorchOffOnDisappear() {
        let cam = MockCamera(); let logic = ScanLogic(backend: cam)
        logic.start(); logic.setTorch(true); logic.viewDisappeared()
        XCTAssertFalse(cam.torchIsOn); XCTAssertFalse(cam.isRunning)
    }
    func testTorchOffOnBackground() {
        let cam = MockCamera(); let logic = ScanLogic(backend: cam)
        logic.start(); logic.setTorch(true); logic.appBackgrounded()
        XCTAssertFalse(cam.torchIsOn); XCTAssertFalse(cam.isRunning)
    }
    func testTorchCannotTurnOnWhenStopped() {
        let cam = MockCamera(); let logic = ScanLogic(backend: cam)
        logic.setTorch(true)
        XCTAssertFalse(cam.torchIsOn)
        logic.start(); logic.setTorch(true); logic.deactivate()
        XCTAssertFalse(cam.torchIsOn)
    }

    func testUpdateVersionCompare() {
        XCTAssertTrue(AppConfig.older("1.0.0", than: "1.0.1"))
        XCTAssertTrue(AppConfig.older("1.9", than: "1.10.0"))
        XCTAssertFalse(AppConfig.older("1.2.0", than: "1.2.0"))
        XCTAssertFalse(AppConfig.older("2.0.0", than: "1.9.9"))
    }

    func testNameNeverEndsInX() {
        XCTAssertEqual("Rosquillas Integral Naturela Arroz X 36g".niceName(brand: "Naturela"), "Rosquillas Integral Naturela Arroz")
        XCTAssertEqual("ACEITE GIRASOL PREMIER X 900 ML".niceName(), "Aceite Girasol Premier")
        XCTAssertEqual("Azúcar Morena 1000 Grs".niceName(), "Azúcar Morena")
    }
}
