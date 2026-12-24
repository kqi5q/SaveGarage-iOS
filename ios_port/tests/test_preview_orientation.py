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

    def test_task_rail_and_classic_wardrobe(self):
        root = Path(__file__).parents[1] / "src" / "garagemobile" / "upstream" / "ui"
        app = (root / "app.js").read_text()
        css = (root / "ios-layout-preview.css").read_text()
        self.assertIn('data-act="ios-nav-toggle"', app)
        self.assertIn("iosNavCollapsed = !iosNavCollapsed", app)
        self.assertIn('aria-controls="sg-ios-edit-sections"', app)
        self.assertIn('data-sg-ios-wd-cat', app)
        self.assertIn("b.dataset.cat === cat", app)
        self.assertIn('data-sg-ios-collapsed="true"', css)
        self.assertIn('grid-template-columns:repeat(2,minmax(0,1fr))', css)
        self.assertIn("Open save from Files", app)
