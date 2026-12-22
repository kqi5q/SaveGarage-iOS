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

## 1.59.1 candidate — local save recovery

- Baseline: the successful `ios-native` build at `434cfaa2`. The iOS Files bridge and original editor are retained. The upgrade does not include changes to the vendored console-transfer helpers.
- Reported on physical iPhone with 1.56.0: `request_failed / Load failed` while saving. The UI sends that request to the embedded engine over loopback. A lost fetch response does not establish whether the write ran, why the connection failed, or whether an internet service was down.
- The iOS bundle makes a fresh, bounded read-only health/selection check before sending a local save. It does not replay a write after a lost response. The transport tests inject both transient and persistent read failures and a lost write response.
- A simulator pass on this candidate is required for local editing, system Files export, and reopen. The exact physical-device failure and service status at the time of the report remain unverified.
- GarlicTransfer iOS 0.4.100 (112) rejects the standalone decrypted slot produced by Files export for encryption import. That output is not a complete transfer package; no edited PS5 upload has been verified.

## 1.59.3 candidate — upstream update

- Base: the iOS 1.59.1 candidate at `d6630d2`, which [passed its simulator Files round trip](https://github.com/kqi5q/SaveGarage-iOS/actions/runs/48903405818).
- Apply the official 1.59.1 → 1.59.3 delta without changing the iOS bridge or vendored console helpers. The 1.59.3 service-response fix does not establish a cause for the separate local iOS save error.
- Re-run local save transport, export staging, mocked sign-in including an unavailable-service response, and the native simulator Files save and reopen before releasing this version.
- Live account checks, physical iPhone checks, and compatibility with GarlicTransfer's import are separate from the simulator. The existing local export is still a standalone decrypted slot.

## 1.67.0 candidate — local editor and interface update (2026-12-22)
- Pinned the official v1.67.0 engine, UI, assets and offline test suite (ebad89a7f68daa5a670082b6d8c63e228e199aa1), preserving the existing iOS native shell, bundle ID, local export bridge, and iOS device-approval transport with TLS verification.
- Retained the prior iOS port's vendored console helpers. No new console discovery, pairing, entitlement, key or encryption implementation is enabled or tested. The existing iOS discovery restriction remains.
- Verified locally on Linux: compile/import, patched UI hook applicability, four save-transport JS tests, five mock sign-in transport tests, three mock account state tests; 205 representative offline engine tests ran (186 passed, 19 skipped). This is not an iOS build or device run.
- Pending: macOS GitHub Actions build, simulator cold launch/import/edit/Files export/reopen, physical iPhone, and real account. Synthetic fixtures only. Do not overwrite a console save for this candidate.
