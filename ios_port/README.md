# Garage Mobile: experimental iOS port

Based on [Save Garage by NotHGM](https://github.com/NotHGM/save-garage). This is a modified, unofficial build. GPLv3; see LICENSE and NOTICE.

The iOS app initially renders the original masthead and style from bundled files before starting the Python editor, then opens the interactive interface in the same native WebKit view. The engine listens only on loopback and requires a per-launch session token. The iOS copy of the interface opens the native Files export sheet for an already-open decrypted local save. The original desktop interface is not modified.

## What has been verified

- [One cold simulator run](https://github.com/kqi5q/SaveGarage-iOS/actions/runs/48734277065) rendered the bundled first screen in 3.97 seconds and reached the original controls in 9.87 seconds.
- The simulator selected a synthetic decrypted story save, imported it, and opened the native “On My iPhone” Files export sheet with a byte-identical staged file. A second check edited the synthetic save through the original controls and verified that the staged export matched the expected edited bytes. The simulator test did not tap Save in the system sheet.
- The cloud build runs representative offline engine tests with made-up saves. The Actions artifact named `GarageMobile-experimental-unsigned` is an unsigned build, not a signed, tested iPhone release.

No physical iPhone or PS5 has been tested. PS5 discovery, pairing, transfers, online services, encrypted-save operations, and LiveContainer compatibility aren't covered by these simulator results. Don't test with valuable saves; use a disposable fixture.
