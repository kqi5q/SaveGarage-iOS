"""Experimental native shell; original engine is bundled by the build."""
import asyncio
import base64
import os
import importlib.util
import json
import sys
import threading
import traceback
import secrets
import signal
import time
import socket
from pathlib import Path
import toga

class GarageMobile(toga.App):
    def startup(self):
        # The embedded interpreter may not set CPython's normal SIGPIPE policy.
        # WebKit cancels timed-out requests; an unwritable socket must raise
        # BrokenPipeError, not kill the entire application.
        signal.signal(signal.SIGPIPE, signal.SIG_IGN)
        self.startup_started = time.monotonic()
        self.main_window = toga.MainWindow(title="Save Garage")
        self.browser = toga.WebView()
        self.status = toga.Label("Starting Save Garage…")
        self.browser.style.flex = 1
        self.engine_module = None
        self.loaded = False
        self.last_ui_probe = None
        self.startup_probe_installed = False
        self.retry_button = toga.Button('Retry original interface', on_press=self.retry_interface)
        # Separate from WebKit: rotate the actual iOS scene, not CSS coordinates.
        self.rotate_button = toga.Button("↔ Rotate / تدوير الشاشة", on_press=self.toggle_orientation,
                                         style=toga.style.Pack(height=44))
        self.rotate_button.style.display = "none"
        self.error = None
        self.stage = "Preparing local engine"
        self.ready = False
        self.port = None
        self.data = None
        self.log = toga.MultilineTextInput(readonly=True, style=toga.style.Pack(flex=1))
        self.retry_button.enabled = False
        self.retry_button.style.display = "none"
        self.layout = toga.Box(children=[self.status, self.rotate_button, self.browser, self.retry_button],
                               style=toga.style.Pack(direction="column", flex=1))
        self.main_window.content = self.layout
        self.main_window.show()

    async def toggle_orientation(self, widget, **kwargs):
        """Request portrait or landscape through the public UIKit iOS 16+ API."""
        if not self.loaded:
            return
        self.rotate_button.enabled = False
        try:
            from rubicon.objc import ObjCClass

            window = self.browser._impl.native.window
            scene = window.windowScene if window else None
            if not scene:
                raise RuntimeError("No active window scene")
            # UIInterfaceOrientationLandscapeLeft/Right == 3/4;
            # UIInterfaceOrientationMaskPortrait == 1 << 1, Landscape == both.
            was_landscape = int(scene.interfaceOrientation) in (3, 4)
            target_landscape = not was_landscape
            mask = ((1 << 3) | (1 << 4)) if target_landscape else (1 << 1)
            preferences = ObjCClass("UIWindowSceneGeometryPreferencesIOS").alloc().initWithInterfaceOrientations_(mask)
            controller = window.rootViewController
            if controller:
                controller.setNeedsUpdateOfSupportedInterfaceOrientations()
            scene.requestGeometryUpdateWithPreferences_errorHandler_(preferences, None)
            # A request is not a successful rotation: confirm the scene changed.
            for _ in range(15):
                await asyncio.sleep(0.2)
                if (int(scene.interfaceOrientation) in (3, 4)) == target_landscape:
                    return
            raise RuntimeError("iOS did not change the scene orientation")
        except Exception as exc:
            print(f"SAVEGARAGE_ROTATION_UNAVAILABLE: {type(exc).__name__}", flush=True)
            await self.main_window.dialog(toga.InfoDialog(
                "Rotation / التدوير",
                "Turn off Portrait Orientation Lock and rotate your iPhone. "
                "This container may not support app-requested rotation.\n"
                "أوقف قفل الاتجاه الطولي ولف الآيفون. قد لا يدعم المشغّل تدوير التطبيق."
            ))
        finally:
            self.rotate_button.enabled = True

    async def on_running(self, **kwargs):
        try:
            self.status.text = "Starting local engine…"
            self.data = Path(self.paths.data)
            self.token = secrets.token_urlsafe(32)
            try:
                await self.open_bundled_startup()
            except Exception as exc:
                print(f"SAVEGARAGE_BUNDLED_SHELL_ERROR: {type(exc).__name__}", flush=True)
            threading.Thread(target=self.engine, daemon=True).start()
            await self.wait_ready()
        except Exception:
            self.show_startup_error("Initialization failed", traceback.format_exc())

    def show_startup_error(self, message, detail):
        self.error_status = toga.Label(message)
        self.log.value = detail
        self.main_window.content = toga.Box(children=[self.error_status, self.log],
                                           style=toga.style.Pack(direction="column", flex=1))

    async def open_bundled_startup(self):
        from rubicon.objc import ObjCClass

        ui = Path(__file__).parent / "upstream" / "ui"
        url = ObjCClass("NSURL")
        self.browser._impl.native.loadFileURL_allowingReadAccessToURL_(
            url.fileURLWithPath_(str(ui / "ios-startup.html")),
            url.fileURLWithPath_isDirectory_(str(ui), True),
        )
        # Observe the original masthead and logo before starting the engine.
        # Slow simulator hosts may need extra time to start WebKit. Do not
        # make the production app wait longer if its bundled page fails.
        test_capture = self.simulator_capture_directory() is not None
        deadline = time.monotonic() + (55 if test_capture else 8)
        while time.monotonic() < deadline:
            await asyncio.sleep(0.15)
            try:
                visible = await asyncio.wait_for(self.browser.evaluate_javascript(
                    """(() => {
                        const logo = document.querySelector('#mast .brand img');
                        const notice = document.querySelector('#ios-bundled-launch');
                        return location.protocol === 'file:' && document.title === 'Save Garage' &&
                            !!(logo?.naturalWidth && notice?.getClientRects().length &&
                               [...document.styleSheets].some(s => s.href?.endsWith('/styles.css')));
                    })()"""
                ), timeout=3 if test_capture else 0.7)
            except (RuntimeError, TimeoutError):
                continue
            if visible and not self.ready and self.port is None:
                print(f"SAVEGARAGE_BUNDLED_SHELL: {time.monotonic()-self.startup_started:.2f}s", flush=True)
                await self.simulator_checkpoint("bundled-startup")
                return

    def engine(self):
        try:
            root = Path(__file__).parent / "upstream"
            data = self.data
            self.stage = "Allocating local server port"
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                self.port = s.getsockname()[1]
            data.mkdir(parents=True, exist_ok=True)
            os.environ.update(SAVEGARAGE_HOST="127.0.0.1", SAVEGARAGE_PORT=str(self.port),
                              SAVEGARAGE_TOKEN=self.token, SAVEGARAGE_NO_BROWSER="1",
                              SAVEGARAGE_DESKTOP="1", XDG_DATA_HOME=str(data),
                              SAVEGARAGE_SHELL="ios/1.0")
            entry = root / "engine" / "app.py"
            if not entry.is_file() or not (root / "ui").is_dir():
                raise FileNotFoundError("Original engine or UI missing from application bundle")
            for p in reversed((root/"engine", root/"engine"/"workers", root/"vendor")):
                sys.path.insert(0, str(p))
            self.stage = "Importing original engine"
            spec = importlib.util.spec_from_file_location("app", entry)
            app = importlib.util.module_from_spec(spec)
            sys.modules["app"] = app
            spec.loader.exec_module(app)
            self.engine_module = app
            app.DATA.mkdir(parents=True, exist_ok=True)
            self.stage = "Loading configuration"
            app.load_signin()
            app.keep_limits()
            # The desktop updater and process lifecycle are not appropriate on iOS.
            self.stage = "Starting HTTP server"
            # Reuse loopback connections for the UI's bundled static resources.
            # API operations and uploads keep their original close-after-response
            # semantics (including errors that may leave a request body unread).
            class MobileHandler(app.H):
                protocol_version = "HTTP/1.1"
                timeout = 10
                smoke_routes = frozenset((
                    "/api/offline-backups", "/api/local-library", "/api/platform/inspect",
                    "/api/platform/open", "/api/local-file", "/api/patch",
                ))
                smoke_enabled = (Path(__file__).parent / "simulator_ui.js").is_file()

                def _trace_smoke_route(self):
                    route = self.path.split("?", 1)[0]
                    if self.smoke_enabled and route in self.smoke_routes:
                        print(f"SAVEGARAGE_FIXTURE_HTTP_IN: {self.command} {route}", flush=True)

                def do_POST(self):
                    self._trace_smoke_route()
                    return super().do_POST()

                def do_GET(self):
                    self._trace_smoke_route()
                    if self.path.split("?", 1)[0] != "/api/state":
                        return super().do_GET()
                    started = time.monotonic()
                    try:
                        super().do_GET()
                    except (BrokenPipeError, ConnectionResetError) as exc:
                        self.close_connection = True
                        print(f"SAVEGARAGE_STATE_CLIENT_CLOSED: {type(exc).__name__}", flush=True)
                    except Exception as exc:
                        print(f"SAVEGARAGE_STATE_ERROR: {type(exc).__name__}", flush=True)
                        self.close_connection = True
                        raise
                    else:
                        if not getattr(type(self), "state_completed", False):
                            type(self).state_completed = True
                            print(f"SAVEGARAGE_STATE_SENT: {time.monotonic()-started:.2f}s", flush=True)

                def log_request(self, code="-", size="-"):
                    # Status only: do not record headers/payloads, query strings or saves.
                    route = getattr(self, "path", "").split("?", 1)[0]
                    if self.smoke_enabled and route in self.smoke_routes:
                        print(f"SAVEGARAGE_FIXTURE_HTTP_OUT: {self.command} {route} {code}", flush=True)
                    if route == "/api/state":
                        status = str(code)
                        if status != getattr(type(self), "last_state_status", None):
                            type(self).last_state_status = status
                            print(f"SAVEGARAGE_STATE_HTTP: {status}", flush=True)

                def end_headers(self):
                    if self.command != "GET" or self.path.startswith("/api/"):
                        self.send_header("Connection", "close")
                    super().end_headers()

            server = app.ThreadingHTTPServer((app.BIND, app.PORT), MobileHandler)
            app.SRV["s"] = server
            self.stage = "HTTP server listening"
            self.ready = True
            server.serve_forever()
        except BaseException:
            self.error = traceback.format_exc()

    async def wait_ready(self, *args):
        started = time.monotonic()
        while not self.ready:
            if self.error:
                self.show_startup_error("Engine startup failed", self.error)
                return
            self.status.text = self.stage
            if time.monotonic()-started > 90:
                self.show_startup_error("Engine startup timed out", self.stage)
                return
            await asyncio.sleep(0.5)

        await self.retry_interface(None)

    def _install_startup_probe(self):
        if self.startup_probe_installed:
            return
        from rubicon.objc import ObjCClass

        source = r"""
        (() => {
            const errors = [];
            Object.defineProperty(window, '__sgStartupErrors', {value: errors});
            function record(error, file, line, column) {
                if (errors.length >= 5) return;
                const script = typeof file === 'string' ? file.split('/').pop().split('?')[0] : '';
                const name = typeof error?.name === 'string' ? error.name : 'Error';
                const msg = typeof error?.message === 'string' ? error.message : '';
                // Only browser-generated diagnostics from known bundled scripts.
                if (/^(app|i18n|platform-choice|xbox-download)\.js$/.test(script))
                    errors.push({script, line, column, name, message: msg.slice(0, 140)});
            }
            window.addEventListener('error', e => record(e.error, e.filename, e.lineno, e.colno));
            const errorLog = console.error;
            console.error = (...args) => {
                if (args[0] === 'State')
                    record(args[1], 'app.js', 0, 0);
                errorLog.apply(console, args);
            };
        })();
        """
        controller = self.browser._impl.native.configuration.userContentController
        script = ObjCClass("WKUserScript").alloc().initWithSource_injectionTime_forMainFrameOnly_(
            source, 0, True
        )
        controller.addUserScript_(script)
        self.startup_probe_installed = True

    async def _set_initial_cookie(self, origin):
        # Use the same authenticated session as the desktop engine, but give
        # WKWebView the cookie natively instead of waiting for an HTTP redirect.
        from rubicon.objc import Block, ObjCClass

        url = ObjCClass("NSURL").URLWithString(origin)
        cookies = ObjCClass("NSHTTPCookie").cookiesWithResponseHeaderFields_forURL_(
            {"Set-Cookie": f"{self.engine_module.COOKIE}={self.token}; Path=/; HttpOnly; SameSite=Strict"},
            url,
        )
        if len(cookies) != 1 or not cookies[0].isHTTPOnly():
            raise RuntimeError("Could not prepare the local session cookie")
        loop = asyncio.get_running_loop()
        completed = loop.create_future()

        def finish():
            if not completed.done():
                completed.set_result(None)

        def callback():
            loop.call_soon_threadsafe(finish)

        completion = Block(callback, None)
        store = self.browser._impl.native.configuration.websiteDataStore.httpCookieStore
        store.setCookie_completionHandler_(cookies[0], completion)
        await asyncio.wait_for(completed, timeout=30)

    async def retry_interface(self, widget, **kwargs):
        if not self.ready or self.loaded:
            return
        self.retry_button.enabled = False
        self.retry_button.style.display = "none"
        self.status.text = "Opening Save Garage…"
        origin = f"http://127.0.0.1:{self.port}/"
        try:
            await self._set_initial_cookie(origin)
            self._install_startup_probe()
            if not hasattr(self, "native_export"):
                try:
                    from .export import NativeExport

                    self.native_export = NativeExport(self)
                except Exception as exc:
                    frame = traceback.extract_tb(exc.__traceback__)[-1]
                    print(f"SAVEGARAGE_NATIVE_EXPORT_SETUP_ERROR: {type(exc).__name__} "
                          f"at {Path(frame.filename).name}:{frame.lineno}", flush=True)
            self.browser.url = origin
            deadline = time.monotonic() + 360
            while time.monotonic() < deadline:
                await asyncio.sleep(2)
                if await self.interface_visible():
                    self.loaded = True
                    # Keep the native view tree intact while confirming startup.
                    print(f"SAVEGARAGE_UI_READY: {time.monotonic() - self.startup_started:.2f}s", flush=True)
                    self.status.style.display = "none"
                    self.rotate_button.style.display = "pack"
                    # Fix horizontal bounce in the native root while preserving vertical
                    # scrolling and the web content's own interactive elements.
                    try:
                        scroll = self.browser._impl.native.scrollView
                        scroll.alwaysBounceHorizontal = False
                        scroll.directionalLockEnabled = True
                    except Exception as exc:
                        print(f"SAVEGARAGE_SCROLL_SETUP: {type(exc).__name__}", flush=True)
                    smoke = Path(__file__).parent / "simulator_ui.js"
                    if smoke.is_file():
                        await self.simulator_checkpoint("original-editor")
                        if os.environ.get("SAVEGARAGE_SIM_MANUAL_IMPORT") != "1":
                            await self.run_simulator_smoke(smoke)
                    return
            if not self.loaded:
                self.status.text = "Interface didn’t finish loading."
                print("SAVEGARAGE_UI_ERROR: load deadline exceeded", flush=True)
        except Exception as exc:
            self.status.text = "Couldn’t open the local session."
            print(f"SAVEGARAGE_UI_ERROR: {type(exc).__name__}", flush=True)
        finally:
            self.retry_button.enabled = not self.loaded
            if not self.loaded:
                self.retry_button.style.display = "pack"

    @staticmethod
    def simulator_capture_directory():
        directory = os.environ.get("SAVEGARAGE_SIM_CAPTURE_DIR")
        if directory and Path(__file__).with_name("simulator_ui.js").is_file():
            return Path(directory)
        return None

    async def simulator_checkpoint(self, phase):
        # The runner takes a screenshot before allowing the simulator to advance.
        root = self.simulator_capture_directory()
        if root is None:
            return
        try:
            (root / f"{phase}.ready").write_text(
                f"{time.monotonic()-self.startup_started:.2f} seconds\n", encoding="utf-8"
            )
            deadline = time.monotonic() + 65
            while not (root / f"{phase}.captured").exists():
                if time.monotonic() >= deadline:
                    print(f"SAVEGARAGE_SIM_CAPTURE_TIMEOUT: {phase}", flush=True)
                    return
                await asyncio.sleep(0.15)
        except OSError as exc:
            print(f"SAVEGARAGE_SIM_CAPTURE_ERROR: {phase}: {type(exc).__name__}", flush=True)

    async def run_simulator_smoke(self, script):
        # This script is copied into the simulator bundle only, never the IPA.
        try:
            fixture = script.with_name("simulator_fixture.bin").read_bytes()
            encoded = json.dumps(base64.b64encode(fixture).decode("ascii"))
            source = script.read_text(encoding="utf-8").replace("__SG_FIXTURE__", encoded)
            try:
                snapshot = await asyncio.wait_for(self.browser.evaluate_javascript(source), timeout=100)
            except TimeoutError:
                # WebKit can execute the fixture before returning the first
                # evaluation result; read the recorded result, don't re-import.
                snapshot = await asyncio.wait_for(self.browser.evaluate_javascript(
                    "window.__sgSmokeChecks || '{}'"
                ), timeout=25)
            checks = json.loads(snapshot)
            expected = {"searchOpens", "searchFindsLocalPicker", "searchCloses", "localPickerOpens", "fixtureSelected", "previewViewport", "searchFitsPhone", "localFileTouchTarget", "bodySliderLayout", "pageWidthFixed"}
            passed = set(checks) == expected and all(v is True for v in checks.values())
            print("SAVEGARAGE_UI_SMOKE: " + json.dumps(checks, sort_keys=True), flush=True)
            if not passed:
                return
            print("SAVEGARAGE_UI_SMOKE_OK", flush=True)
            deadline = time.monotonic() + 250
            result = {}
            while time.monotonic() < deadline:
                await asyncio.sleep(3)
                try:
                    status = await asyncio.wait_for(self.browser.evaluate_javascript(
                        "JSON.stringify(window.__sgFixtureRoundTrip || {})"
                    ), timeout=10)
                    result = json.loads(status)
                except TimeoutError:
                    continue
                if result.get("exported") is not None:
                    break
            print("SAVEGARAGE_FIXTURE_RESULT: " + json.dumps(result, sort_keys=True), flush=True)
            if all(result.get(key) is True for key in ("imported", "editEntered", "editSaved", "exportStarted", "exported")):
                print("SAVEGARAGE_FIXTURE_ROUNDTRIP_OK", flush=True)
                await self.simulator_checkpoint("files-export")
        except Exception as exc:
            print(f"SAVEGARAGE_UI_SMOKE_ERROR: {type(exc).__name__}", flush=True)

    async def interface_visible(self):
        # A finished WebKit navigation can still be an error page; look for a
        # visible control rendered by the original application's JavaScript.
        try:
            snapshot = await asyncio.wait_for(self.browser.evaluate_javascript(
                """JSON.stringify((() => {
                    if (document.title !== 'Save Garage') return null;
                    const rendered = Array.from(document.querySelectorAll('#main button, #main a, #main input'))
                        .some(el => el.getClientRects().length && getComputedStyle(el).visibility === 'visible');
                    return {rendered, stage: document.readyState, errors: window.__sgStartupErrors || []};
                })())"""
            ), timeout=3)
            if snapshot in (None, "null"):
                return False
            if snapshot != self.last_ui_probe:
                self.last_ui_probe = snapshot
                print("SAVEGARAGE_UI_PROBE: " + snapshot, flush=True)
            return bool(json.loads(snapshot)["rendered"])
        except (RuntimeError, TimeoutError):
            return False

def main():
    return GarageMobile()
