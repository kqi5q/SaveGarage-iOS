"""Experimental native shell; original engine is bundled by the build."""
import os
import importlib.util
import sys
import threading
import traceback
import secrets
import socket
from pathlib import Path
import toga

class GarageMobile(toga.App):
    def startup(self):
        self.main_window = toga.MainWindow(title=self.formal_name)
        self.browser = toga.WebView()
        self.status = toga.Label("iOS diagnostic build 13: initializing")
        self.browser.style.flex = 1
        self.engine_module = None
        self.loaded = False
        self.test_button = toga.Button('Test direct engine', on_press=self.test_direct_engine)
        self.retry_button = toga.Button('Retry original interface', on_press=self.retry_interface)
        self.error = None
        self.stage = "Preparing local engine"
        self.ready = False
        self.port = None
        self.data = None
        self.log = toga.MultilineTextInput(readonly=True, style=toga.style.Pack(flex=1))
        self.main_window.content = toga.Box(children=[self.status, self.log], style=toga.style.Pack(direction="column", flex=1))
        self.main_window.show()

    async def on_running(self, **kwargs):
        try:
            self.status.text = "Build 13: starting Python engine"
            self.data = Path(self.paths.data)
            self.token = secrets.token_urlsafe(32)
            threading.Thread(target=self.engine, daemon=True).start()
            await self.wait_ready()
        except Exception:
            self.status.text = "Build 13: initialization failed"
            self.log.value = traceback.format_exc()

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
            server = app.ThreadingHTTPServer((app.BIND, app.PORT), app.H)
            app.SRV["s"] = server
            self.stage = "HTTP server listening"
            self.ready = True
            server.serve_forever()
        except BaseException:
            self.error = traceback.format_exc()

    async def wait_ready(self, *args):
        import asyncio
        import time
        started = time.monotonic()
        while not self.ready:
            if self.error:
                self.status.text = "Engine startup failed"
                self.log.value = self.error
                return
            self.status.text = "Build 13: " + self.stage + f" ({int(time.monotonic()-started)}s)"
            self.log.value = self.stage
            if time.monotonic()-started > 90:
                self.status.text = "Engine startup timed out"
                return
            await asyncio.sleep(0.5)

        # The server has already bound and activated its socket. Do not block
        # the UI on /api/state, which can invoke desktop-only operations.
        self.status.text = "Build 13: opening original interface"
        self.browser.on_webview_load = self.page_loaded
        self.main_window.content = toga.Box(children=[self.status, self.browser, self.test_button, self.retry_button], style=toga.style.Pack(direction="column", flex=1))
        self.retry_interface(None)
        await asyncio.sleep(15)
        if not self.loaded:
            self.status.text = "Build 13: WebView has not reported loading. Test direct engine or retry."

    def retry_interface(self, widget, **kwargs):
        if not self.ready:
            return
        self.loaded = False
        self.status.text = "Build 13: opening original interface"
        self.browser.url = f"http://127.0.0.1:{self.port}/?sg_token={self.token}"

    def test_direct_engine(self, widget, **kwargs):
        # Read a bundled UI resource directly through the imported engine.
        try:
            module = self.engine_module
            if module is None:
                raise RuntimeError("Engine has not loaded")
            html = (module.UI / "index.html").read_text(encoding="utf-8")
            if not html or "<html" not in html.lower():
                raise ValueError("Original UI missing or invalid")
            self.status.text = f"Direct engine test passed: {len(html)} characters; HTTP not used"
        except Exception:
            self.status.text = "Direct engine test failed: " + traceback.format_exc().splitlines()[-1]

    def page_loaded(self, widget, **kwargs):
        self.loaded = True
        self.status.text = "Save Garage by NotHGM • Experimental iOS port"

def main():
    return GarageMobile()
