import unittest
from unittest import mock

import candy3_overlay
import candy3_screen


class Candy3PanelTests(unittest.TestCase):
    def test_el_panel_tiene_noches_acciones_y_teclas(self):
        ov = candy3_overlay.Candy3Overlay.__new__(candy3_overlay.Candy3Overlay)
        ov.cheats = candy3_overlay.candy3.Cheats()
        ov.keys, ov.waiting, ov.keys_page, ov.hover, ov.message = {}, None, False, None, ""
        ov._fresh()
        ov.sound_names = [f"{i} x" for i in range(30)]
        ov.section = "main"
        self.assertIn(("unlock",), [a for _box, a in candy3_screen.render(ov._state())[1]])
        for section, wanted in (("story", ("story", 20, 6)), ("custom", ("custom",)), ("extras", ("unlock",)), ("sounds", ("sound", 0))):
            ov.section = section
            self.assertIn(wanted, [a for _box, a in candy3_screen.render(ov._state())[1]])
        ov.section = "main"
        actions = [a for _box, a in candy3_screen.render(ov._state())[1]]
        for wanted in [("night", 7), ("page",), *[("do", k) for k, _ in candy3_overlay.ACTIONS]]:
            self.assertIn(wanted, actions)
        ov.keys_page = True
        actions = [a for _box, a in candy3_screen.render(ov._state())[1]]
        self.assertIn(("bind", "freeze"), actions)

    def test_los_botones_usan_la_logica_de_candys_3(self):
        ov = candy3_overlay.Candy3Overlay.__new__(candy3_overlay.Candy3Overlay)
        ov._fresh()
        ov.game, ov.message, used = object(), "", []
        with mock.patch.object(candy3_overlay.candy3, "go_night", lambda game, night, mods: used.append(night)):
            ov.act(("night", 7))
        self.assertEqual(used, [7])


if __name__ == "__main__":
    unittest.main()
