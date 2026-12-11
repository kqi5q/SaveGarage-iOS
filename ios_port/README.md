# Garage Mobile: experimental iOS port

Based on [Save Garage by NotHGM](https://github.com/NotHGM/save-garage). This is a modified, unofficial build. GPLv3; see LICENSE and NOTICE.

The iOS app initially renders the original masthead and style from bundled files before starting the Python editor, then opens the interactive interface in the same native WebKit view. The engine listens only on loopback and requires a per-launch session token. The iOS copy of the interface opens the native Files export sheet for an already-open decrypted local save. The original desktop interface is not modified.

## What has been verified

- GitHub Actions captures the branded startup screen, the original interactive editor, and the native Files picker. The app opens from its own bundle without an external web server; its interactive editor uses the session-bound loopback engine inside the app.
- [Simulator check](https://github.com/kqi5q/SaveGarage-iOS/actions/runs/48790476892): imported a synthetic decrypted story save, changed its cash from 500 to 750 using the original editor, then tapped the system Save button. A new file in the simulator’s local Files storage matched the expected edited bytes.
- The cloud build also runs representative offline engine tests, including clothing, hair, cash, garage edits, activity unlocks, and checklist tools, with synthetic data. These engine tests do not verify each tool through its iPhone UI.
- `GarageMobile-experimental-unsigned` is an unsigned test build, not a verified release for a physical iPhone.

- [Simulator reopen check](https://github.com/kqi5q/SaveGarage-iOS/actions/runs/48835539187/attempts/2): reopened the exported extensionless story file through the native iOS picker and confirmed the edited amount in the original Money tool. This export is one decrypted slot file, not a complete transfer package. Source review of GarlicTransfer iOS 0.4.100 (112) shows that its Encrypt import rejects a bare decrypted slot; its inputs are a decrypted ZIP or a complete workspace folder. A complete workspace handoff and console transfer have not been tested.

A pilot opened on a physical iPhone via SideStore. The later account-test build also opened on the owner's iPhone, but Find my PS5 produced an error. Real account approval, editing and Files operations on physical hardware, PS5 discovery, pairing and both transfer directions, encrypted-save operations, and LiveContainer compatibility remain unverified. The [verification checklist](VERIFICATION.md) separates these results. Don't test with valuable saves; use a disposable fixture.
