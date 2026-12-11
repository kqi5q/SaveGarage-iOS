# iOS verification checklist

Use disposable synthetic story saves and a clean simulator. Passing the build does not prove that the app opens, and a successful simulator run is not a real-account or physical-console test.

| Check | Current evidence |
| --- | --- |
| Cold launch and original editor | iPhone simulator screenshots verify both screens. The user confirmed their ARM64 pilot opened via SideStore on a physical iPhone. The revised account build needs its own launch check. |
| Original search and local picker | Simulator checks open and close search and locate the original local-file controls. XCUITest reached the actual iOS file picker and selected the previously exported synthetic file. |
| Offline story save tools | The expanded engine suite covers representative edits across money, clothing, hair, garage changes, activities, consumables, and checklists. This is not proof of every screen or every game-save format. |
| Save and export to Files | [Run 48790476892](https://github.com/kqi5q/SaveGarage-iOS/actions/runs/48790476892) changed the disposable fixture, tapped native Save, and compared the written bytes. |
| Reopen the exported file | [Run 48835539187, attempt 2](https://github.com/kqi5q/SaveGarage-iOS/actions/runs/48835539187/attempts/2) relaunched, reopened the previously exported synthetic file through the native picker, and checked the edited amount in the original Money tool. |
| Account approval and re-login | Mocked approval exercises the normal verified iOS HTTPS transport and cancellation. Real account approval needs the account owner after the revised IPA is installed. |
| Sign out and relaunch | Isolated tests verify local removal, cold reload after sign-out, deferred sign-out while busy, and cancellation without storing late approval. A physical-account check remains. |
| PS5 discovery | The account-test IPA launched on a physical iPhone, but the user reported an internal error on Find my PS5. Automatic discovery and manual address entry call the desktop helper; a successful iOS discovery has not been demonstrated. |
| PS5 pairing | Not verified. Finding an address or reaching a device would not establish pairing. |
| Download from PS5 / upload to PS5 | Neither direction was verified on hardware. Local iOS Files import/export is separate. Do not assume the resulting file is interchangeable with another transfer app. |
