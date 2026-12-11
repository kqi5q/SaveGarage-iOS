import XCTest

final class FilesSaveUITests: XCTestCase {
    @MainActor
    func testSystemSaveButtonWritesFixture() throws {
        continueAfterFailure = false
        let app = XCUIApplication(bundleIdentifier: "io.github.kqi5q.garagemobile")
        app.launch()

        let save = app.navigationBars.buttons["Save"].firstMatch
        let enabled = XCTNSPredicateExpectation(
            predicate: NSPredicate(format: "exists == true AND enabled == true"),
            object: save
        )
        let readiness = XCTWaiter.wait(for: [enabled], timeout: 300)
        if readiness != .completed {
            let failure = XCTAttachment(screenshot: app.screenshot())
            failure.name = "Files picker did not enable Save"
            failure.lifetime = .keepAlways
            add(failure)
        }
        XCTAssertEqual(readiness, .completed, "Native Files Save button did not become enabled")
        XCTAssertTrue(save.isHittable, "Native Files Save button was not hittable")
        save.tap()

        // The host checks the actual copied bytes; disappearance of the
        // accessibility element can lag and is only a diagnostic here.
        let dismissed = XCTNSPredicateExpectation(predicate: NSPredicate(format: "exists == false"), object: save)
        _ = XCTWaiter.wait(for: [dismissed], timeout: 60)
        let screenshot = XCTAttachment(screenshot: app.screenshot())
        screenshot.name = "After tapping native Files Save"
        screenshot.lifetime = .keepAlways
        add(screenshot)
    }
}
