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
        self.token = secrets.token_urlsafe(32)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        threading.Thread(target=self.engine, daemon=True).start()
        import asyncio
        asyncio.get_event_loop().create_task(self.wait_ready())

    def engine(self):
        try:
            root = Path(__file__).parent / "upstream"
            data = Path(self.paths.data)
            data.mkdir(parents=True, exist_ok=True)
            os.environ.update(SAVEGARAGE_HOST="127.0.0.1", SAVEGARAGE_PORT=str(self.port),
                              SAVEGARAGE_TOKEN=self.token, SAVEGARAGE_NO_BROWSER="1",
                              SAVEGARAGE_DESKTOP="1", XDG_DATA_HOME=str(data),
                              SAVEGARAGE_SHELL="ios/1.0")
            for p in (root/"engine", root/"engine"/"workers", root/"vendor"):
                sys.path.insert(0, str(p))
            import app
            app.DATA.mkdir(parents=True, exist_ok=True)
            app.load_signin()
            app.keep_limits()
            # The desktop updater and process lifecycle are not appropriate on iOS.
            server = app.ThreadingHTTPServer((app.BIND, app.PORT), app.H)
            app.SRV["s"] = server
            server.serve_forever()
        except BaseException:
            self.error = traceback.format_exc()

    async def wait_ready(self, *args):
        import asyncio
        import urllib.request
        for _ in range(120):
            if self.error:
                self.status.text = "Engine startup failed: " + self.error.splitlines()[-1]
                return
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/state", headers={"X-SaveGarage-Token": self.token})
                with urllib.request.urlopen(req, timeout=0.2) as response:
                    if response.status == 200:
                        self.browser.url = f"http://127.0.0.1:{self.port}/?sg_token={self.token}"
                        self.status.text = "Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage) • Unofficial experimental port"
                        return
            except Exception:
                pass
            await asyncio.sleep(0.5)
        self.status.text = "Engine did not start."

def main():
    return GarageMobile()
