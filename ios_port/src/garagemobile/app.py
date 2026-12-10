"""Experimental native shell; original engine is bundled by the build."""
import os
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
        self.status = toga.Label("Starting original engine (experimental)…")
        self.main_window.content = toga.Box(children=[self.status, self.browser], style=toga.style.Pack(direction="column", flex=1))
        self.browser.style.flex = 1
        self.main_window.show()
        self.error = None
        self.stage = "Preparing local engine"
        self.ready = False
        self.port = None
        self.data = Path(self.paths.data)
        self.log = toga.MultilineTextInput(readonly=True, style=toga.style.Pack(flex=1))
        self.main_window.content = toga.Box(children=[self.status, self.log], style=toga.style.Pack(direction="column", flex=1))
        self.token = secrets.token_urlsafe(32)
        self.add_background_task(self.wait_ready)
        threading.Thread(target=self.engine, daemon=True).start()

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
            for p in (root/"engine", root/"engine"/"workers", root/"vendor"):
                sys.path.insert(0, str(p))
            self.stage = "Importing original engine"
            import app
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
        import urllib.request
        import time
        started = time.monotonic()
        def probe():
            try:
                op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/state", headers={"X-SaveGarage-Token": self.token})
                with op.open(req, timeout=2) as response:
                    return response.status == 200, ""
            except Exception as exc:
                return False, type(exc).__name__ + ": " + str(exc)
        detail = ""
        while True:
            if self.error:
                self.status.text = "Engine startup failed"
                self.log.value = self.error
                return
            self.status.text = self.stage + f" ({int(time.monotonic()-started)}s)"
            self.log.value = self.stage + ("\n" + detail if detail else "")
            if self.ready:
                ok, detail = await asyncio.to_thread(probe)
                if ok:
                    self.browser.url = f"http://127.0.0.1:{self.port}/?sg_token={self.token}"
                    self.status.text = "Based on Save Garage by NotHGM • Unofficial experimental port"
                    self.main_window.content = toga.Box(children=[self.status, self.browser], style=toga.style.Pack(direction="column", flex=1))
                    return
            if time.monotonic()-started > 90:
                self.status.text = "Engine startup timed out"
                self.log.value = self.stage + "\n" + detail
                return
            await asyncio.sleep(0.5)

def main():
    return GarageMobile()
