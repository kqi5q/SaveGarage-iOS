"""Local-only, native export for an already open decrypted story save."""
import asyncio
import os
import re
import tempfile
from pathlib import Path

HANDLER = "saveGarageLocalFileExport"


def stage_export(engine, selection, folder):
    """Copy exactly the currently selected save, without accepting a path from the WebView."""
    if not isinstance(selection, str) or not re.fullmatch(r"[0-9a-f]{24}", selection):
        raise ValueError("Invalid save selection")
    with engine.LOCK:
        state = engine.STATE
        if not state.get("localEdit") or state.get("selectionId") != selection or not state.get("slots"):
            raise ValueError("The selected save has changed")
        slot = state["slots"][0]
        filename = slot["inner"]
        if not re.fullmatch(r"(?:SARC[0-9]{4}|memory\.dat)", filename):
            raise ValueError("Unexpected save filename")
        with engine.local_result(slot).open("rb") as source:
            contents = source.read(engine.MAX_RECOVERY + 1)
        if not 0 < len(contents) <= engine.MAX_RECOVERY:
            raise ValueError("Invalid save size")
    destination = folder / filename
    destination.write_bytes(contents)
    return destination


class NativeExport:
    def __init__(self, app):
        from rubicon.objc import ObjCClass, objc_method, py_from_ns

        self.app = app
        self.loop = asyncio.get_running_loop()
        self.working = None
        self.picker = None
        owner = self

        # UIKit/WebKit use selector checks for these callbacks. Do not require
        # runtime registration of optional Objective-C protocol metadata.
        class GarageExportMessageHandler(ObjCClass("NSObject")):
            @objc_method
            def userContentController_didReceiveScriptMessage_(self, controller, message) -> None:
                frame = message.frameInfo
                origin = frame.securityOrigin
                if not frame.isMainFrame() or str(origin.protocol) != "http":
                    return
                if str(origin.host) != "127.0.0.1" or origin.port != owner.app.port:
                    return
                selection = py_from_ns(message.body)
                if isinstance(selection, str) and re.fullmatch(r"[0-9a-f]{24}", selection):
                    owner.loop.call_soon_threadsafe(owner.begin, selection)

        class GarageExportPickerDelegate(ObjCClass("NSObject")):
            @objc_method
            def documentPicker_didPickDocumentsAtURLs_(self, controller, urls) -> None:
                owner.finish()

            @objc_method
            def documentPickerWasCancelled_(self, controller) -> None:
                owner.finish()

        self.message_handler = GarageExportMessageHandler.alloc().init()
        self.picker_delegate = GarageExportPickerDelegate.alloc().init()
        config = app.browser._impl.native.configuration
        config.userContentController.addScriptMessageHandler_name_(self.message_handler, HANDLER)

    def begin(self, selection):
        if self.working is None:
            cache = Path(self.app.paths.cache)
            cache.mkdir(parents=True, exist_ok=True)
            self.working = tempfile.TemporaryDirectory(prefix="save-export-", dir=cache)
            self.loop.create_task(self.present(selection))

    def finish(self):
        if self.working is not None:
            self.working.cleanup()
            self.working = None
        self.picker = None
        self.presentation_completed = None

    async def present(self, selection):
        from rubicon.objc import Block, ObjCClass

        try:
            file = await asyncio.to_thread(stage_export, self.app.engine_module, selection, Path(self.working.name))
            test_fixture = Path(__file__).with_name("simulator_expected.bin")
            checks_fixture = test_fixture.is_file()
            fixture_matches = checks_fixture and file.read_bytes() == test_fixture.read_bytes()
            url = ObjCClass("NSURL").fileURLWithPath_(str(file))
            picker = ObjCClass("UIDocumentPickerViewController").alloc().initForExportingURLs_asCopy_([url], True)
            if picker is None:
                raise RuntimeError("Could not create native Files picker")
            if checks_fixture and os.environ.get("SAVEGARAGE_SIM_TEST_FILES_SAVE") == "1":
                # Only the synthetic simulator bundle has an expected fixture.
                # Use a disposable app folder, never a caller-provided path.
                manager = ObjCClass("NSFileManager").defaultManager
                documents = manager.URLsForDirectory_inDomains_(9, 1)[0]
                destination = documents.URLByAppendingPathComponent_isDirectory_("Save Garage CI", True)
                Path(str(destination.path)).mkdir(parents=True, exist_ok=True)
                picker.directoryURL = destination
            self.picker = picker
            picker.delegate = self.picker_delegate
            root = self.app.main_window._impl.native.rootViewController
            if root.presentedViewController is not None:
                raise RuntimeError("Another dialog is open")

            def completed():
                if checks_fixture and root.presentedViewController == picker:
                    print(f"SAVEGARAGE_NATIVE_EXPORT_PRESENTED: {'match' if fixture_matches else 'mismatch'}", flush=True)
                    self.loop.call_soon_threadsafe(self.set_fixture_result, fixture_matches)

            self.presentation_completed = Block(completed, None)
            root.presentViewController_animated_completion_(picker, True, self.presentation_completed)
        except Exception as exc:
            self.finish()
            print(f"SAVEGARAGE_NATIVE_EXPORT_ERROR: {type(exc).__name__}", flush=True)
            alert = ObjCClass("UIAlertController").alertControllerWithTitle_message_preferredStyle_(
                "Couldn’t export the save", "Make sure the save is still open, then try again.", 1
            )
            alert.addAction_(ObjCClass("UIAlertAction").actionWithTitle_style_handler_("OK", 0, None))
            root = self.app.main_window._impl.native.rootViewController
            if root.presentedViewController is None:
                root.presentViewController_animated_completion_(alert, True, None)

    def set_fixture_result(self, matches):
        value = "true" if matches else "false"
        self.loop.create_task(self.report_fixture_result(value))

    async def report_fixture_result(self, value):
        await self.app.browser.evaluate_javascript(
            f"if (window.__sgFixtureRoundTrip) window.__sgFixtureRoundTrip.exported = {value};"
        )
