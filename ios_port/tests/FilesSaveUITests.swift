import XCTest

final class FilesSaveUITests: XCTestCase {
    @MainActor
    func testSystemSaveButtonWritesFixture() throws {
        continueAfterFailure = false
        let app = XCUIApplication(bundleIdentifier: "io.github.kqi5q.preview5.garagemobile")
        app.launch()

        let save = app.buttons.matching(NSPredicate(format: "label ==[c] %@", "Save")).firstMatch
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
        // Preview 5 must restore the edited baseline before the explicit
        // Files re-import. This is the visible overview, not a stale DOM.
        let resumedName = web.staticTexts["SARC0005"].firstMatch
        XCTAssertTrue(resumedName.waitForExistence(timeout: 230), "Edited save was not restored on restart")
        // iOS exposes Cash and its sibling dollar value as separate StaticText elements
        // (Build 7's report contained both). Do not expect a combined label.
        let resumedCash = web.staticTexts.matching(NSPredicate(format:"label CONTAINS[c] %@", "Cash")).firstMatch
        let resumedValue = web.staticTexts.matching(NSPredicate(format:"label == %@", "$750")).firstMatch
        XCTAssertTrue(resumedCash.exists && resumedValue.exists, "Restored cash does not match edited value")
        let close = web.buttons["Close the file"].firstMatch
        let fold = web.descendants(matching: .any).matching(NSPredicate(
            format: "label CONTAINS[c] %@ OR label CONTAINS[c] %@", "A save file on this computer", "Send, export or close"
        ))
        if !close.isHittable {
            for _ in 0..<12 where !close.isHittable {
                if let summary = fold.allElementsBoundByIndex.first(where: { $0.isHittable }) {
                    summary.tap()
                    break
                }
                web.swipeUp()
            }
        }
        for _ in 0..<6 where !close.isHittable { web.swipeUp() }
        XCTAssertTrue(close.isHittable, "Close the restored save before testing Files re-import")
        close.tap()
        // The desktop update introduced the top "Got a save file" button and
        // a persisted details fold. Do not tap a collapsed/expanded summary
        // blindly: the real input may already be visible on relaunch.
        let chooseCandidates = web.descendants(matching: .any).matching(NSPredicate(
            format: "identifier == %@ OR label ==[c] %@", "ios-local-file", "Choose a file"
        ))
        func visibleChoose() -> XCUIElement? {
            chooseCandidates.allElementsBoundByIndex.first { $0.isHittable && $0.isEnabled }
        }
        let actions = web.buttons.matching(NSPredicate(
            format: "label CONTAINS[c] %@ OR label ==[c] %@ OR label ==[c] %@", "Got a save file someone sent you", "Open a save on this computer", "Open save from Files"
        ))
        let launchReady = actions.firstMatch.waitForExistence(timeout: 230) || chooseCandidates.firstMatch.exists
        XCTAssertTrue(launchReady, "Original local import controls did not appear")
        if visibleChoose() == nil {
            // Prefer the new explicit action which opens (doesn't toggle) the fold.
            let link = actions.allElementsBoundByIndex.first { $0.label.localizedCaseInsensitiveContains("Got a save file someone sent you") && $0.isHittable }
            let action = link ?? actions.allElementsBoundByIndex.first { $0.isHittable }
            if let action { action.tap() }
        }
        for _ in 0..<8 where visibleChoose() == nil { web.swipeUp() }
        if visibleChoose() == nil {
            let attachment = XCTAttachment(screenshot: app.screenshot())
            attachment.name = "Local picker after relaunch"
            attachment.lifetime = .keepAlways
            add(attachment)
            print("Local picker hierarchy: \(app.debugDescription)")
        }
        guard let choose = visibleChoose() else {
            XCTFail("Original file input did not open or become tappable")
            return
        }
        // A pinch on the web view must not magnify the page controls.
        let widthBeforePinch = choose.frame.width
        XCTAssertGreaterThan(widthBeforePinch, 20, "File picker control is too narrow")
        web.pinch(withScale: 1.6, velocity: 1)
        XCTAssertEqual(choose.frame.width, widthBeforePinch, accuracy: 3,
                       "Pinching magnified the app interface")
        for _ in 0..<5 where !choose.isHittable { web.swipeUp() }
        XCTAssertTrue(choose.isHittable, "File picker control was not tappable after pinch")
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

        let confirm = app.navigationBars.buttons["Open"].firstMatch
        if confirm.waitForExistence(timeout: 8) && confirm.isHittable { confirm.tap() }

        // The overview money card has a combined accessible name (title,
        // description and current bank amount), not an exact "Money" label.
        let overview = web.staticTexts["What do you want to change?"].firstMatch
        let money = web.descendants(matching: .any).matching(NSPredicate(
            format: "identifier IN %@ OR (elementType == %d AND label BEGINSWITH[c] %@)",
            ["task-money", "tab-money"], XCUIElement.ElementType.button.rawValue, "Money"
        )).firstMatch
        let opened = overview.waitForExistence(timeout: 85) || money.waitForExistence(timeout: 25)
        if !opened || !money.waitForExistence(timeout: 15) {
            let attachment = XCTAttachment(screenshot: app.screenshot())
            attachment.name = "Application after choosing exported file"
            attachment.lifetime = .keepAlways
            add(attachment)
            print("Import hierarchy: \(app.debugDescription)")
            XCTFail("Imported fixture did not display the edit tools")
            return
        }
        let moneyChoices = web.descendants(matching: .any).matching(NSPredicate(
            format: "identifier IN %@ OR (elementType == %d AND label BEGINSWITH[c] %@)",
            ["task-money", "tab-money"], XCUIElement.ElementType.button.rawValue, "Money"
        ))
        var actionable = moneyChoices.allElementsBoundByIndex.first { $0.isHittable }
        for _ in 0..<5 where actionable == nil {
            web.swipeDown()
            actionable = moneyChoices.allElementsBoundByIndex.first { $0.isHittable }
        }
        for _ in 0..<5 where actionable == nil {
            web.swipeUp()
            actionable = moneyChoices.allElementsBoundByIndex.first { $0.isHittable }
        }
        guard let choice = actionable else {
            let attachment = XCTAttachment(screenshot: app.screenshot())
            attachment.name = "Money tool location after reopened save"
            attachment.lifetime = .keepAlways
            add(attachment)
            XCTFail("Money tool was visible to accessibility but not tappable")
            return
        }
        choice.tap()
        let balance = web.staticTexts["$750"].firstMatch
        let editedBalanceShown = balance.waitForExistence(timeout: 60)
        if !editedBalanceShown { print("Money screen hierarchy: \(app.debugDescription)") }
        XCTAssertTrue(editedBalanceShown, "Reopened save does not show the edited cash")
        let reopened = XCTAttachment(screenshot: app.screenshot())
        reopened.name = "Reopened exported save shows adjusted cash"
        reopened.lifetime = .keepAlways
        add(reopened)
    }
}

