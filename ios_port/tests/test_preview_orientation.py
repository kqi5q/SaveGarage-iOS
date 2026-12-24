"""The retired rotate button must not reappear in the iPhone container."""
import ast
from pathlib import Path
import unittest

class PreviewLayoutTests(unittest.TestCase):
    def test_no_manual_rotation_button(self):
        source = (Path(__file__).parents[1] / "src" / "garagemobile" / "app.py").read_text()
        tree = ast.parse(source)
        self.assertNotIn("rotate_button", source)
        self.assertNotIn("toggle_orientation", source)
        self.assertNotIn("requestGeometryUpdateWithPreferences", source)
        self.assertTrue(any(isinstance(n, ast.ClassDef) and n.name == "GarageMobile" for n in tree.body))

    def test_bundled_wardrobe_hooks(self):
        root = Path(__file__).parents[1] / "src" / "garagemobile" / "upstream" / "ui"
        shell = (root / "wardrobe" / "index.js").read_text()
        browse = (root / "wardrobe" / "browse.js").read_text()
        for mode in ("peek", "half", "full"):
            self.assertIn(f'data-sg-ios-sheet="{mode}"', shell)
        self.assertIn("setSheet(ctx, sheetMode.dataset.sgIosSheet)", shell)
        self.assertIn("data-sg-ios-category", browse)
        self.assertIn("setCategory(e.target.value, 'all')", browse)
        self.assertIn("data-wdx-write", shell)
