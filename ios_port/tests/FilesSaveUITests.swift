import XCTest

final class FilesSaveUITests: XCTestCase {
    @MainActor
    func testSystemSaveButtonWritesFixture() throws {
        continueAfterFailure = false
        let app = XCUIApplication(bundleIdentifier: "io.github.kqi5q.garagemobile")
        app.launchEnvironment["SAVEGARAGE_SIM_TEST_FILES_SAVE"] = "1"
        app.launch()

        let save = app.navigationBars.buttons["Save"].firstMatch
        XCTAssertTrue(save.waitForExistence(timeout: 250), "Native Files Save button did not appear")
        XCTAssertTrue(save.isHittable, "Native Files Save button was not hittable")
        let picker = XCTAttachment(screenshot: app.screenshot())
        picker.name = "Native Files picker before Save"
        picker.lifetime = .keepAlways
        add(picker)
        save.tap()

        // A dismissed sheet alone does not prove output. The runner compares
        // the destination file against the expected bytes after this test.
        let dismissed = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: save)
        wait(for: [dismissed], timeout: 30)
    }
}
