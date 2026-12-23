import tempfile
import unittest
from pathlib import Path
from unittest import mock

import candy2_overlay
import candy2_screen


def overlay():
    ov = candy2_overlay.Candy2Overlay.__new__(candy2_overlay.Candy2Overlay)
    ov.cheats = candy2_overlay.candy2.Cheats()
    ov.keys, ov.waiting, ov.keys_page, ov._down = {}, None, False, set()
    ov.hover, ov.message, ov.game = None, "", None
    ov.say = lambda text: None
    ov.ran = []
    ov.run = ov.ran.append
    ov._save_keys = lambda: None
    return ov


class Candy2PanelTests(unittest.TestCase):
    def test_paginas_de_extras_y_sonidos(self):
        ov = overlay()
        ov.sound_names = [f"{i} x" for i in range(30)]
        for section, wanted in (("main", ("section", "extras")), ("extras", ("unlock",)), ("sounds", ("sound", 0))):
            ov.section = section
            self.assertIn(wanted, [a for _box, a in candy2_screen.render(ov._state())[1]])

    def test_el_panel_tiene_noches_minijuegos_y_acciones(self):
        ov = overlay()
        actions = [a for _box, a in candy2_screen.render(ov._state())[1]]
        for wanted in [("night", 8), ("minigame", 6), ("page",), *[("do", k) for k, _ in candy2_overlay.ACTIONS]]:
            self.assertIn(wanted, actions)

    def test_asignar_una_tecla_y_usarla_una_vez_por_pulsacion(self):
        ov = overlay()
        down = set()
        with mock.patch.object(candy2_overlay, "pressed", lambda code: code in down):
            ov.keys = {"die": "F5"}
            ov.act(("bind", "hour"))
            down.add(candy2_overlay.KEY_CODES["F5"])
            ov.read_keys(True)
            self.assertEqual(ov.keys, {"hour": "F5"})
            down.clear(), ov.read_keys(True)
            down.add(candy2_overlay.KEY_CODES["F5"])
            ov.read_keys(True), ov.read_keys(True)
            self.assertEqual(ov.ran, ["hour"])
            down.clear(), ov.read_keys(False)
            down.add(candy2_overlay.KEY_CODES["F5"])
            ov.read_keys(False)
            self.assertEqual(ov.ran, ["hour"])

    def test_copia_antes_de_las_6(self):
        with tempfile.TemporaryDirectory() as folder:
            save = Path(folder) / "fivecandys2"
            save.write_text("[fivecandys2]\nbeat=2\n", encoding="utf-8")
            candy2_overlay.backup_save(save, Path(folder) / "copias")
            self.assertEqual(len(list((Path(folder) / "copias").iterdir())), 1)


if __name__ == "__main__":
    unittest.main()
