import XCTest

final class FlowUITests: XCTestCase {
    var app: XCUIApplication!

    override func setUp() {
        continueAfterFailure = false
        app = XCUIApplication()
        addUIInterruptionMonitor(withDescription: "system alerts") { alert in
            for b in ["Not Now", "Don’t Allow", "Don't Allow", "OK", "Allow"] where alert.buttons[b].exists { alert.buttons[b].tap(); return true }
            return false
        }
    }

    private func shot(_ name: String) {
        let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        a.name = name
        a.lifetime = .keepAlways
        add(a)
    }

    /// The simulator asks "Enable Dictation?" the first time a keyboard shows; it blocks the tab bar until dismissed.
    private func dismissSystemPrompts() {
        let sb = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        for b in ["Not Now", "Don’t Allow", "Don't Allow"] where sb.buttons[b].waitForExistence(timeout: 2) { sb.buttons[b].tap(); break }
        for b in ["Not Now", "Don’t Allow", "Don't Allow"] where app.alerts.buttons[b].exists { app.alerts.buttons[b].tap(); break }
    }

    private func hideKeyboard() {
        guard app.keyboards.count > 0 else { return }
        for b in ["Buscar","Search","search","Return","return","Done"] where app.keyboards.buttons[b].exists { app.keyboards.buttons[b].tap(); return }
        app.typeText("\n")
    }
    private func tab(_ i: Int) { hideKeyboard(); dismissSystemPrompts(); app.tabBars.buttons.element(boundBy: i).tap() }

    private func waitResult() {
        XCTAssertTrue(app.descendants(matching: .any).matching(identifier: "verdict.word").firstMatch.waitForExistence(timeout: 60), "result did not load from the live API")
    }

    func testMainFlow() {
        app.launchArguments += ["-uiLang", "es-CO"]
        app.launch()
        shot("01-intro")
        let ex = app.buttons["try.example"]
        XCTAssertTrue(ex.waitForExistence(timeout: 10))
        ex.tap()
        waitResult()
        sleep(2)
        shot("02-result-top")
        for i in 3...6 { app.swipeUp(); sleep(1); shot("0\(i)-result-scroll") }
        app.buttons["result.close"].tap()

        tab(2)
        let f = app.textFields["search.field"]
        XCTAssertTrue(f.waitForExistence(timeout: 10))
        f.tap(); f.typeText("leche"); dismissSystemPrompts()
        hideKeyboard()
        XCTAssertTrue(app.buttons["search.result"].firstMatch.waitForExistence(timeout: 90), "search returned nothing")
        shot("07-search")
        app.buttons["search.result"].firstMatch.tap()
        waitResult(); sleep(2); shot("08-search-result")
        app.buttons["result.close"].tap()

        tab(3); sleep(1); shot("09-history")
        tab(4); sleep(1); shot("10-settings")
        let ep = app.buttons["Editar mi perfil"].firstMatch
        XCTAssertTrue(ep.waitForExistence(timeout: 10)); ep.tap()
        sleep(1); shot("11-onboarding")
        let chip = app.buttons["chip.allergies.milk"]
        XCTAssertTrue(chip.waitForExistence(timeout: 10))
        chip.tap()
        if app.alerts.firstMatch.waitForExistence(timeout: 3) { app.alerts.buttons.firstMatch.tap() }
        sleep(1); shot("12-onboarding-allergy")
        app.buttons["ob.exit"].tap()
        sleep(1)
        tab(0); sleep(1)
        app.buttons["try.example.home"].tap()
        waitResult(); sleep(3); shot("13-result-with-profile")
    }

    func testSplashAndUpdateBanner() {
        app.launchArguments += ["-uiLang", "es-CO", "-skipIntro", "-simulateUpdate", "-slowSplash"]
        app.launch()
        XCTAssertTrue(app.staticTexts["splash.name"].waitForExistence(timeout: 8) || app.staticTexts["AlphaDog - Salud"].waitForExistence(timeout: 2), "splash not shown")
        shot("50-splash")
        let b = app.buttons["update.banner"]
        XCTAssertTrue(b.waitForExistence(timeout: 30), "update banner not shown")
        sleep(1); shot("51-update-banner")
    }

    func testScanSimulatedFlow() {
        app.launchArguments += ["-uiLang", "es-CO", "-skipIntro", "-startTab", "scan", "-simulateScan", "7702001082131"]
        app.launch()
        shot("20-scan-tab")
        waitResult()
        sleep(2)
        shot("21-scan-result")
    }

    func testTextSizeXLAndDark() {
        app.launchArguments += ["-uiLang", "es-CO", "-skipIntro", "-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryAccessibilityXL", "-AppleInterfaceStyle", "Dark", "-theme", "dark"]
        app.launch()
        shot("30-home-xl-dark")
        app.buttons["try.example.home"].tap()
        waitResult(); sleep(2)
        shot("31-result-xl-dark")
        app.swipeUp(); sleep(1); shot("32-result-xl-dark-2")
    }

    /// Each result state from a saved server response (no live data needed).
    private func launchFixture(_ name: String) throws {
        let url = try XCTUnwrap(Bundle(for: FlowUITests.self).url(forResource: name, withExtension: "json"))
        app.launchArguments = ["-uiLang", "es-CO", "-skipIntro"]
        app.launchEnvironment["UITEST_PRODUCT"] = try String(contentsOf: url, encoding: .utf8)
        app.launch()
        app.buttons["try.example.home"].tap()
        waitResult(); sleep(1)
    }

    func testResultWhyAndConfidence() throws {
        try launchFixture("why_food")
        shot("60-food-top")
        let badge = app.buttons["conf.badge"]
        XCTAssertTrue(badge.exists, "confidence badge missing")
        badge.tap(); sleep(1); shot("61-food-confidence")
        app.buttons["Cerrar"].firstMatch.tap(); sleep(1)
        app.swipeUp(); sleep(1); shot("62-food-seals")
        app.swipeUp(); sleep(1); shot("63-food-why")
        let all = app.buttons["why.all"]
        XCTAssertTrue(all.exists, "why panel missing")
    }

    func testResultNonFood() throws {
        try launchFixture("care_shampoo")
        shot("64-care-top")
        app.swipeUp(); sleep(1); shot("65-care-scroll")
        XCTAssertFalse(app.buttons["more.nutrition"].exists, "non-food must not offer a nutrition table")
        XCTAssertFalse(app.staticTexts["Sellos de advertencia"].exists, "non-food must not show seals")
    }

    func testResultNotRated() throws {
        try launchFixture("not_rated")
        shot("66-not-rated")
        XCTAssertTrue(app.staticTexts["No se califica"].exists)
        XCTAssertFalse(app.buttons["conf.badge"].exists)
        XCTAssertFalse(app.buttons["nodata.add"].exists)
    }

    func testResultUnrated() throws {
        try launchFixture("unrated_food")
        shot("67-unrated")
        XCTAssertTrue(app.buttons["nodata.add"].exists)
    }

    private func scrollTo(_ e: XCUIElement) {
        for _ in 0..<12 where !(e.exists && e.isHittable) { app.swipeUp() }
    }

    func testListsAndWhyForYou() throws {
        try launchFixture("why_food")
        let list = app.buttons["act.list"]
        XCTAssertTrue(list.exists, "list button missing")
        list.tap()
        let row = app.buttons["list.row"].firstMatch
        XCTAssertTrue(row.waitForExistence(timeout: 10))
        if !row.isSelected { row.tap() }
        sleep(1); shot("70-list-picker")
        app.buttons["list.close"].tap(); sleep(1)
        let why = app.buttons["more.why_you"]
        scrollTo(why)
        XCTAssertTrue(why.exists, "why-for-you button missing")
        why.tap(); sleep(1); shot("71-why-for-you")
        app.buttons["Cerrar"].firstMatch.tap(); sleep(1)
        app.buttons["result.close"].tap(); sleep(1)
        tab(3)
        app.segmentedControls.buttons["Listas"].tap()
        XCTAssertTrue(app.buttons["list.item"].firstMatch.waitForExistence(timeout: 10), "product not in the list")
        shot("72-history-lists")
    }

    func testResultPetFood() throws {
        try launchFixture("real_petfood")
        shot("73-pet-food")
        XCTAssertFalse(app.staticTexts["Tus alertas"].exists, "pet food must not show the human profile")
        for _ in 0..<6 { app.swipeUp() }
        XCTAssertFalse(app.buttons["more.why_you"].exists)
    }

    func testEnglish() {
        app.launchArguments += ["-uiLang", "en", "-skipIntro"]
        app.launch()
        shot("40-home-en")
        app.buttons["try.example.home"].tap()
        waitResult(); sleep(2)
        shot("41-result-en")
    }
}
