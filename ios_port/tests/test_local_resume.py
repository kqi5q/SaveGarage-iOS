"""Test native resume with a synthetic save, never the owner's files."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

from test_platforms import money_jsav
import app
import money
import savedit
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src' / 'garagemobile'))
from local_resume import LocalResume


class LocalResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_data = app.DATA
        self.initial = copy.deepcopy(app.STATE)
        app.DATA = Path(self.tmp.name)
        self.raw = money_jsav()
        app.open_decrypted('SARC0005', self.raw)
        self.first = Path(app.STATE['session']).resolve()
        self.selection = app.STATE['selectionId']
        self.resume = LocalResume(app)
        self.assertTrue(self.resume.capture())

    def reset(self):
        app.STATE.clear()
        app.STATE.update(copy.deepcopy(self.initial))
        app.LOCAL_PREVIOUS.clear()
        app.CACHE.clear()

    def tearDown(self):
        self.reset()
        app.DATA = self.old_data
        self.tmp.cleanup()

    def test_import_without_edits_survives_restart_without_duplicate(self):
        self.reset()
        self.assertTrue(LocalResume(app).restore())
        self.assertEqual(Path(app.STATE['session']).resolve(), self.first)
        self.assertNotEqual(app.STATE['selectionId'], self.selection)
        self.assertEqual(len(list((app.DATA / 'decrypted-edits').iterdir())), 1)
        self.assertEqual(app.local_result(app.STATE['slots'][0]).read_bytes(), self.raw)
        self.assertTrue(app.STATE['localEdit'])

    def test_saved_edits_open_as_latest_baseline_original_untouched(self):
        cash = next(x for x in money.scan(self.raw)['items'] if x['kind']=='cash')
        change = {'inv':cash['inv'], 'idx':cash['idx'], 'value':500, 'newValue':750}
        data, _ = savedit.apply(self.raw, {'money':[change]})
        data = money.repad(data)
        edited = self.first / 'edited' / 'SARC0005'
        edited.parent.mkdir()
        edited.write_bytes(data)
        self.reset()
        self.assertTrue(LocalResume(app).restore())
        newest = Path(app.STATE['session']).resolve()
        self.assertNotEqual(newest, self.first)
        self.assertEqual(app.local_result(app.STATE['slots'][0]).read_bytes(), data)
        self.assertEqual((self.first/'dec'/'sdimg_SAVEDATASARC0005'/'SARC0005').read_bytes(),self.raw)
        self.assertEqual(edited.read_bytes(),data)
        self.reset()
        self.assertTrue(LocalResume(app).restore())
        self.assertEqual(Path(app.STATE['session']).resolve(),newest)
        self.assertEqual(len(list((app.DATA/'decrypted-edits').iterdir())),2)

    def test_explicit_close_does_not_reopen(self):
        app.close_decrypted(app.STATE['selectionId'])
        self.resume.capture(clear=True)
        self.assertFalse(self.resume.marker.exists())
        self.reset()
        self.assertFalse(LocalResume(app).restore())
        self.assertTrue(self.first.is_dir())

    def test_invalid_marker_does_not_touch_saves(self):
        self.resume.marker.write_text('{"session":"../../outside","name":"SARC0005"}')
        self.reset()
        self.assertFalse(LocalResume(app).restore())
        self.assertTrue(self.first.is_dir())


if __name__ == '__main__':
    unittest.main()
