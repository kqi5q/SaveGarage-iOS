"""Local regression tests for the pre-picker export operation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from types import SimpleNamespace
import unittest

from garagemobile.export import stage_export


class NativeExportStagingTests(unittest.TestCase):
    selection = "a" * 24

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.source = root / "source"
        self.source.write_bytes(b"synthetic export bytes")
        self.staging = root / "export"
        self.staging.mkdir()
        self.lookups = []
        self.slot = {"inner": "SARC0005"}
        self.engine = SimpleNamespace(
            LOCK=Lock(),
            STATE={"localEdit": True, "selectionId": self.selection, "slots": [self.slot]},
            MAX_RECOVERY=64,
            local_result=self.lookup,
        )

    def lookup(self, slot):
        self.assertIs(slot, self.slot)
        self.assertTrue(self.engine.LOCK.locked())
        self.lookups.append(slot)
        return self.source

    def assert_rejected(self, selection, reason, *, looked_up=False):
        with self.assertRaisesRegex(ValueError, reason):
            stage_export(self.engine, selection, self.staging)
        self.assertFalse(list(self.staging.iterdir()))
        self.assertEqual(bool(self.lookups), looked_up)

    def test_exact_bytes_for_supported_local_formats(self):
        for basename in ("SARC0005", "memory.dat"):
            with self.subTest(basename=basename):
                self.slot["inner"] = basename
                output = stage_export(self.engine, self.selection, self.staging)
                self.assertEqual(output, self.staging / basename)
                self.assertEqual(output.read_bytes(), self.source.read_bytes())

    def test_stale_selection_is_rejected_before_read(self):
        self.assert_rejected("b" * 24, "selected save has changed")

    def test_non_local_state_is_rejected_before_read(self):
        self.engine.STATE["localEdit"] = False
        self.assert_rejected(self.selection, "selected save has changed")

    def test_missing_slot_is_rejected_before_read(self):
        self.engine.STATE["slots"] = []
        self.assert_rejected(self.selection, "selected save has changed")

    def test_invalid_selection_types_and_path_are_rejected(self):
        for value in (None, {"selectionId": self.selection}, "../SARC0005"):
            with self.subTest(value=value):
                self.assert_rejected(value, "Invalid save selection")

    def test_invalid_filenames_are_rejected_before_read(self):
        for basename in ("../SARC0005", "/SARC0005", "SARC0005.exe", "SARC0005/SARC0006"):
            with self.subTest(basename=basename):
                self.slot["inner"] = basename
                self.assert_rejected(self.selection, "Unexpected save filename")

    def test_empty_data_is_rejected(self):
        self.source.write_bytes(b"")
        self.assert_rejected(self.selection, "Invalid save size", looked_up=True)

    def test_large_data_is_rejected(self):
        self.source.write_bytes(b"x" * (self.engine.MAX_RECOVERY + 1))
        self.assert_rejected(self.selection, "Invalid save size", looked_up=True)


if __name__ == "__main__":
    unittest.main()
