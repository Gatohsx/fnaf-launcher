import unittest
from unittest import mock

import tga
import tga_overlay
import tga_screen


def overlay():
    ov = tga_overlay.TgaOverlay.__new__(tga_overlay.TgaOverlay)
    ov.powers = {key: False for key, _ in tga.POWERS}
    ov.state, ov.page, ov.entries, ov.top, ov.hover, ov.message = None, None, [], 0, None, ""
    ov.sent = []
    ov._send = lambda powers, action="": ov.sent.append((dict(powers), action)) or True
    ov.say = lambda text: None
    return ov


class TgaPanelTests(unittest.TestCase):
    def test_el_menu_tiene_todos_los_trucos_y_lo_experimental_solo_en_dev(self):
        ov = overlay()
        for dev in (False, True):
            with mock.patch.object(tga, "dev", return_value=dev):
                _image, hits = tga_screen.render(ov._state())
            actions = [a for _box, a in hits]
            for key, _ in tga.POWERS:
                self.assertIn(("power", key), actions)
            self.assertEqual(("action", "logros") in actions, dev)
            self.assertIn(("action", "fases"), actions)

    def test_fases_pide_confirmacion_y_copia_antes(self):
        ov = overlay()
        with mock.patch.object(tga, "dev", return_value=False), mock.patch.object(tga, "backup_save") as backup:
            ov.act(("action", "fases"))
            ov.act(("item", 1))
            self.assertEqual(len(ov.page), 2)
            self.assertEqual(ov.sent, [])
            ov.act(("item", 1))
        backup.assert_called_once()
        self.assertEqual(ov.sent[-1][1], "fase|0")
        self.assertEqual(len(ov.page), 1)

    def test_una_lista_larga_se_puede_recorrer_entera(self):
        ov = overlay()
        ov.state = {"models": [f"modelo {n}" for n in range(60)]}
        with mock.patch.object(tga, "dev", return_value=False):
            ov.act(("action", "modelos"))
            ov.wheel(None, -100)
            _image, hits = tga_screen.render(ov._state())
        self.assertIn(("item", len(ov.entries) - 1), [a for _box, a in hits])
        ov.act(("back",))
        self.assertIsNone(ov.page)


if __name__ == "__main__":
    unittest.main()
