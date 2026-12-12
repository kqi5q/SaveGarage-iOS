"""Account lifecycle checks using only a private temporary config and fake approval."""
import json
import stat
import threading
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import garlic


class AccountStateTests(unittest.TestCase):
    approved = {
        "worker_key": "wk_" + "x" * 40,
        "installation_id": "i_" + "y" * 22,
        "username": "synthetic-account",
    }

    def setUp(self):
        self.folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(self.folder) / "config.json"
        self.enterContext(patch.multiple(
            app, DATA=Path(self.folder), CFG={}, ACCOUNT={"signin": None}, DEV_KEY=None,
            G=garlic.Garlic(proxy=""), SIGNIN=dict(app.SIGNIN),
            JOB={"status": "idle"},
        ))
        self.enterContext(patch.object(app, "account_check"))
        self.stop = threading.Event()
        app.SIGNIN.update(run=1, status="starting", stop=self.stop, code=None, link=None, until=None)

    def test_approved_session_can_reload_and_sign_out(self):
        def approve(on_code, stop, **kwargs):
            on_code("TEST-CODE", "https://garlicsaves.com/device", 90)
            self.assertEqual(app.garlic_state()["signin"]["status"], "waiting")
            return dict(self.approved)

        with patch.object(app.G, "sign_in", side_effect=approve):
            app.signin_run(1, self.stop)
        state = app.garlic_state()
        self.assertTrue(state["signedIn"])
        self.assertEqual(state["signin"]["status"], "done")
        self.assertIsNone(state["signin"]["code"])
        self.assertNotIn(self.approved["worker_key"], json.dumps(state))
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

        app.G.set_signin(None, None)
        self.assertIsNotNone(app.load_signin())
        self.assertTrue(app.garlic_state()["signedIn"])

        app.sign_out()
        self.assertFalse(app.garlic_state()["signedIn"])
        self.assertNotIn(app.SIGNED_IN, json.loads(self.path.read_text()))
        self.assertIsNone(app.load_signin())
        self.assertEqual(app.garlic_state()["signin"]["status"], "idle")

    def test_cancel_does_not_store_late_approval(self):
        def approve_late(on_code, stop, **kwargs):
            app.signin_cancel()
            return dict(self.approved)

        with patch.object(app.G, "sign_in", side_effect=approve_late):
            app.signin_run(1, self.stop)
        self.assertTrue(self.stop.is_set())
        self.assertFalse(app.garlic_state()["signedIn"])
        self.assertFalse(self.path.exists())

    def test_sign_out_is_refused_while_a_save_job_is_running(self):
        app.keep_signin(self.approved)
        app.JOB["status"] = "running"
        with self.assertRaises(app.Fail):
            app.sign_out()
        self.assertTrue(app.garlic_state()["signedIn"])
        self.assertIn(app.SIGNED_IN, json.loads(self.path.read_text()))


if __name__ == "__main__":
    unittest.main()
