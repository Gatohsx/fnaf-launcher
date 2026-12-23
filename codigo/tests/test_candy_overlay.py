import unittest
from unittest import mock

import candy
import candy_overlay
import candy_screen


class CandyPanelTests(unittest.TestCase):
    def test_cada_pagina_dibuja_sus_botones(self):
        view = {"hover": None, "status": "Noche en marcha", "message": "", "notice": "", "levels": [0] * 7,
                "energy": False, "freeze": False, "secrets": False, "big": False, "watch": True,
                "sounds": ["001  a"], "sound_top": 0, "sound_sel": 0, "sound_chain": False, "volume": 80}
        wanted = {"custom": ("level", 6, 1), "night": ("scare", 1), "extra": ("go", 2, "Extras del juego"), "story": ("story", 12, 7, 1), "sounds": ("sound", 0)}
        for section, action in wanted.items():
            _image, hits = candy_screen.render({**view, "section": section})
            actions = [a for _box, a in hits]
            self.assertIn(("tab", section), actions)
            self.assertIn(action, actions)

    def test_con_el_juego_cerrado_los_botones_no_fallan(self):
        overlay = candy_overlay.CandyOverlay.__new__(candy_overlay.CandyOverlay)
        overlay.game, overlay.cheats, overlay.sound, overlay.message = None, candy.Cheats(), None, ""
        overlay._redraw = lambda: None
        overlay.watch_only, overlay.open, overlay.section, overlay.hover = True, True, "custom", None
        for action in (("card", 0), ("all", 20), ("random",), ("hour",), ("skip",), ("blackout",), ("restart",),
                       ("scare", 0), ("go", 1, "Título")):
            with mock.patch.object(overlay, "say") as say:
                overlay.act(action)
            say.assert_any_call("Abre Five Nights at Candy's.")


if __name__ == "__main__":
    unittest.main()
