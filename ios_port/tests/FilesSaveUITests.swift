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

        // A fresh launch must import from the actual iOS picker, not from
        // the previous WebView nor the simulator's JS-injected fixture.
        app.terminate()
        app.launchEnvironment["SAVEGARAGE_SIM_MANUAL_IMPORT"] = "1"
        app.launch()
        let web = app.webViews.firstMatch
        let local = web.buttons["Open a save on this computer"].firstMatch
        XCTAssertTrue(local.waitForExistence(timeout: 230), "Original local import button did not appear")
        for _ in 0..<4 where !local.isHittable { web.swipeUp() }
        XCTAssertTrue(local.isHittable, "Original local import button is offscreen")
        local.tap()

        let choose = web.staticTexts["Choose a file"].firstMatch
        XCTAssertTrue(choose.waitForExistence(timeout: 30), "Original file input did not open")
        for _ in 0..<4 where !choose.isHittable { web.swipeUp() }
        XCTAssertTrue(choose.isHittable, "Original file input is offscreen")
        choose.tap()

        let chooseFiles = app.buttons.matching(NSPredicate(
            format: "label ==[c] %@ OR label ==[c] %@", "Choose File", "Browse"
        )).firstMatch
        if chooseFiles.waitForExistence(timeout: 20) && chooseFiles.isHittable {
            chooseFiles.tap()
        }

        let saved = app.descendants(matching: .any).matching(NSPredicate(
            format: "label CONTAINS[c] %@", "SARC0005"
        )).firstMatch
        if !saved.waitForExistence(timeout: 15) {
            // File import usually opens Recents. The export was written to
            // On My iPhone, so navigate to that location explicitly.
            let browse = app.tabBars.buttons["Browse"].firstMatch
            if browse.waitForExistence(timeout: 15) && browse.isHittable { browse.tap() }
            let locations = app.descendants(matching: .any).matching(NSPredicate(
                format: "label ==[c] %@", "On My iPhone"
            ))
            let location = locations.firstMatch
            if !location.waitForExistence(timeout: 8) && !saved.exists {
                let back = app.navigationBars.buttons["Browse"].firstMatch
                if back.exists && back.isHittable { back.tap() }
            }
            if !saved.exists && location.waitForExistence(timeout: 15) && location.isHittable {
                location.tap()
            }
        }
        let fixtureListed = saved.waitForExistence(timeout: 45)
        if !fixtureListed {
            let attachment = XCTAttachment(screenshot: app.screenshot())
            attachment.name = "Native picker when exported fixture was not listed"
            attachment.lifetime = .keepAlways
            add(attachment)
            print("Picker hierarchy: \(app.debugDescription)")
        }
        XCTAssertTrue(fixtureListed, "Exported fixture is missing from iOS Files")
        XCTAssertTrue(saved.isHittable, "Exported fixture is not selectable")
        saved.tap()

        let money = web.buttons["Money"].firstMatch
        XCTAssertTrue(money.waitForExistence(timeout: 90), "Imported fixture did not open in the editor")
        for _ in 0..<4 where !money.isHittable { web.swipeUp() }
        XCTAssertTrue(money.isHittable, "Money tab is offscreen")
        money.tap()
        let balance = web.staticTexts["$750"].firstMatch
        XCTAssertTrue(balance.waitForExistence(timeout: 60), "Reopened save does not show the edited cash")
        let reopened = XCTAttachment(screenshot: app.screenshot())
        reopened.name = "Reopened exported save shows adjusted cash"
        reopened.lifetime = .keepAlways
        add(reopened)
    }
}
