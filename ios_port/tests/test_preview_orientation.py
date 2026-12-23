"""Exercise the scene request without UIKit, a simulator, or a real save."""
import ast
import asyncio
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest import IsolatedAsyncioTestCase, mock

SOURCE = Path(__file__).parents[1] / "src" / "garagemobile" / "app.py"
tree = ast.parse(SOURCE.read_text())
app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "GarageMobile")
method = next(n for n in app.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "toggle_orientation")
module = ast.Module(body=[method], type_ignores=[])


class Scene:
    def __init__(self, orientation, denied=False):
        self.interfaceOrientation = orientation
        self.denied = denied
        self.requests = []

    def requestGeometryUpdateWithPreferences_errorHandler_(self, mask, handler):
        self.requests.append(mask)
        if not self.denied:
            self.interfaceOrientation = 3 if mask == 24 else 1


class OrientationTests(IsolatedAsyncioTestCase):
    async def exercise(self, value, expected, denied=False):
        scene = Scene(value, denied)
        controller = SimpleNamespace(setNeedsUpdateOfSupportedInterfaceOrientations=mock.Mock())
        window = SimpleNamespace(windowScene=scene, rootViewController=controller)
        button = SimpleNamespace(enabled=True)
        dialog = mock.AsyncMock()
        instance = SimpleNamespace(loaded=True, rotate_button=button,
                                    browser=SimpleNamespace(_impl=SimpleNamespace(native=SimpleNamespace(window=window))),
                                    main_window=SimpleNamespace(dialog=dialog))
        ns = {"asyncio": SimpleNamespace(sleep=mock.AsyncMock()),
              "toga": SimpleNamespace(InfoDialog=lambda *args: args)}
        objc = ModuleType("rubicon.objc")
        objc.ObjCClass = lambda name: SimpleNamespace(alloc=lambda: SimpleNamespace(
            initWithInterfaceOrientations_=lambda mask: mask))
        exec(compile(module, str(SOURCE), "exec"), ns)
        with mock.patch.dict("sys.modules", {"rubicon.objc": objc}):
            await ns["toggle_orientation"](instance, button)
        self.assertEqual(scene.requests, [expected])
        self.assertTrue(button.enabled)
        controller.setNeedsUpdateOfSupportedInterfaceOrientations.assert_called_once()
        if denied:
            dialog.assert_awaited_once()
        else:
            dialog.assert_not_awaited()

    async def test_portrait_to_landscape(self):
        await self.exercise(1, 24)

    async def test_landscape_to_portrait(self):
        await self.exercise(3, 2)

    async def test_denied_rotation_explains_and_restores_button(self):
        await self.exercise(1, 24, True)
