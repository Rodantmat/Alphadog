import XCTest
@testable import AlphaDog

/// Real cpdb products passed through the server builder (fixtures/real_*.json; same files as ext/app/test/real_products.test.js).
final class RealProductTests: XCTestCase {
    private func data(_ name: String) throws -> Data {
        let url = try XCTUnwrap(Bundle(for: RealProductTests.self).url(forResource: "real_" + name, withExtension: "json"))
        return try Data(contentsOf: url)
    }
    private func product(_ name: String) throws -> Product { try XCTUnwrap(Parse.product(J(data: try data(name)))) }

    func testKindAndState() throws {
        let cases = [("petfood", "pet", "scored"), ("noing", "food", "scored"), ("nodata", "food", "unrated"), ("shampoo", "care", "unrated"),
                     ("medicine", "supp", "info"), ("drink", "food", "scored"), ("oreo", "food", "unrated"), ("cleaning", "clean", "scored"), ("supplement", "supp", "scored")]
        for (name, kind, state) in cases {
            let p = try product(name)
            XCTAssertEqual(p.kind, kind, name)
            XCTAssertEqual(p.scoreState, state, name)
            XCTAssertFalse(p.name.isEmpty, name)
        }
    }

    func testMissingData() throws {
        XCTAssertEqual(try product("noing").confidence.missing, ["ingredients"])
        XCTAssertEqual(try product("nodata").confidence.missing, ["ingredients", "nutrition"])
        XCTAssertTrue(try product("medicine").confidence.missing.isEmpty)
    }

    func testLiquidWithoutQuantity() throws {
        XCTAssertTrue(try product("drink").liquid)
        XCTAssertFalse(try product("noing").liquid)
        XCTAssertFalse(Parse.isLiquid(quantity: "500 g", name: "Salsa 500 ml"))
    }

    func testPetFoodIgnoresHumanProfile() throws {
        let p = try product("petfood")
        var prof = Profile(); prof.allergies["corn"] = "severe"
        XCTAssertTrue(Matcher.match(p, profile: prof, consent: false).hardFail)      // the raw flags do say corn
        let per = Matcher.personal(server: nil, p, profile: prof, consent: false)
        XCTAssertTrue(per.rows.isEmpty)
        XCTAssertFalse(per.hardFail)
    }

    func testNotDetectedIsNotAClash() throws {
        let per = try XCTUnwrap(Parse.personal(J(data: try data("fit_drink"))["personal"]))
        XCTAssertEqual(per.selected, 1)
        XCTAssertTrue(per.rows.isEmpty)
        XCTAssertTrue(per.unknown.isEmpty)
        XCTAssertEqual(Matcher.compatTitleKey(per), "more.why_yes")
        var prof = Profile(); prof.allergies["milk"] = "severe"
        XCTAssertEqual(Matcher.notFound(try product("drink"), profile: prof), ["al_milk"])
    }

    func testPKUHardStopOnDevice() throws {
        var p = try product("drink")
        p.flags["c_pku"] = ("avoid", [])
        var prof = Profile(); prof.conditions = ["pku"]
        XCTAssertTrue(Matcher.match(p, profile: prof, consent: true).hardFail)
    }

    func testCompatRows() throws {
        let p = try product("supplement")
        var prof = Profile(); prof.allergies["milk"] = "severe"; prof.diets = ["vegan"]; prof.conditions = ["hypertension"]; prof.custom = ["cocoa"]
        let rows = Matcher.compat(p, profile: prof, consent: true)
        XCTAssertEqual(rows.map(\.key), ["al_milk", "d_vegan", "c_hypertension", "custom:cocoa"])
        XCTAssertEqual(rows.map(\.kind), ["bad", "bad", "bad", "warn"])
        XCTAssertEqual(Matcher.compat(p, profile: prof, consent: false).count, 3)      // no consent: conditions are not evaluated
        XCTAssertTrue(Matcher.compat(p, profile: Profile(), consent: false).isEmpty)
    }

    func testCompatTitle() throws {
        XCTAssertEqual(Matcher.compatTitleKey(PersonalResult()), "more.why_unk")       // no filters: do not claim it fits
        var per = PersonalResult(); per.selected = 1; per.unknown = ["al_milk"]
        XCTAssertEqual(Matcher.compatTitleKey(per), "more.why_unk")
        per.hardFail = true
        XCTAssertEqual(Matcher.compatTitleKey(per), "more.why_not")
    }

    func testLists() {
        var lists = ProductList.initial
        let e = ListEntry(ean: "1", name: "A", brand: "", img: nil)
        lists = ProductList.toggling(lists, id: "compras", e)
        XCTAssertEqual(lists[0].items, [e])
        lists = ProductList.toggling(lists, id: "compras", e)
        XCTAssertTrue(lists[0].items.isEmpty)
        XCTAssertEqual(ProductList.adding(lists, name: "   ").count, 1)
        XCTAssertEqual(ProductList.adding(lists, name: " Lonchera ", id: "x").last, ProductList(id: "x", name: "Lonchera", items: []))
    }
}
