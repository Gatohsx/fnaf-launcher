import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import trainer as tr


class FakeTrainer:
    installed = False
    energy_flag = False
    skipped = False
    removed = False

    def __init__(self):
        pass

    def close(self):
        pass

    def sites(self):
        st = "patched" if FakeTrainer.installed else "original"
        return {"energy": tr.Site("energy", 1, st), "time": tr.Site("time", 2, st)}

    def install(self):
        FakeTrainer.installed = True
        return "Instalado."

    def energy(self, on):
        FakeTrainer.energy_flag = on

    def energy_on(self):
        return FakeTrainer.energy_flag

    def skip_night(self):
        FakeTrainer.skipped = True

    def uninstall(self):
        FakeTrainer.installed = False
        FakeTrainer.removed = True
        return "Quitado."


class TrainerUiTests(unittest.TestCase):
    def setUp(self):
        import customtkinter as ctk
        FakeTrainer.installed = FakeTrainer.energy_flag = FakeTrainer.skipped = FakeTrainer.removed = False
        self.patch = mock.patch.object(tr, "Trainer", FakeTrainer)
        self.patch.start()
        self.root = ctk.CTk()
        self.root.withdraw()
        import trainer_ui
        self.win = trainer_ui.TrainerWindow(self.root)
        self.win.update()

    def tearDown(self):
        if self.win.winfo_exists():
            self.win.destroy()
        self.root.destroy()
        self.patch.stop()

    def test_controls_locked_until_installed(self):
        self.assertEqual(str(self.win.skip_btn.cget("state")), "disabled")
        self.win.on_install()
        self.win.update()
        self.assertTrue(FakeTrainer.installed)
        self.assertEqual(str(self.win.skip_btn.cget("state")), "normal")

    def test_energy_and_skip(self):
        self.win.on_install()
        self.win.energy_var.set(True)
        self.win.on_energy()
        self.assertTrue(FakeTrainer.energy_flag)
        self.win.on_skip()
        self.assertTrue(FakeTrainer.skipped)

    def test_close_restores_game(self):
        self.win.on_install()
        self.win.close()
        self.assertTrue(FakeTrainer.removed)
        self.assertFalse(FakeTrainer.installed)


class CaveCodeTests(unittest.TestCase):
    def test_signatures_start_with_the_instruction_that_gets_replaced(self):
        self.assertEqual(len(tr.ORIG_ENERGY), 6)
        self.assertEqual(len(tr.ORIG_TIME), 6)
        self.assertEqual(tr.ORIG_ENERGY[:2], b"\x8b\x87")
        self.assertEqual(tr.ORIG_TIME[:2], b"\x2b\xb2")


if __name__ == "__main__":
    unittest.main()


class OverlayPositionTests(unittest.TestCase):
    def test_compute_position(self):
        import trainer_overlay as o
        self.assertEqual(o.compute_position((0, 0, 1920, 1080), (0, 0)), (8, 8))
        self.assertEqual(o.compute_position((100, 50, 1100, 850), (5, 7)), (113, 65))


class OverlayMenuTests(unittest.TestCase):
    def test_only_one_panel_and_levels(self):
        import customtkinter as ctk
        import ailevels
        import trainer_overlay as o
        root = ctk.CTk()
        root.withdraw()
        levels = [0] * 50
        night = {}
        self.addCleanup(mock.patch.stopall)
        is_night = mock.patch.object(ailevels, "in_night", return_value=False).start()
        mock.patch.object(ailevels, "read_night", lambda p: [0] * 50).start()
        mock.patch.object(ailevels, "set_night", lambda p, lv: night.update(lv)).start()
        mock.patch.object(ailevels, "read_levels", lambda p: list(levels)).start()
        mock.patch.object(ailevels, "set_level", lambda p, i, v: levels.__setitem__(i - 1, v)).start()
        with mock.patch.object(o.m, "find_pid", return_value=None):
            ov = o.GameOverlay(root)
            ov.trainer = mock.Mock()
            ov._set_panel(True)
            for key in ("noche", "secretos", "sustos", "ia"):
                ov.show_section(key)
                self.assertIn(("tab", key), [action for _box, action in ov.hits])
            self.assertIn(("card", 49), [action for _box, action in ov.hits])
            ov.change_level(2, 5)
            ov.change_level(2, -1)
            ov.change_level(3, -1)
            self.assertEqual(levels[2:4], [4, 0])
            is_night.return_value = True
            ov.change_level(2, 5)
            self.assertEqual(night, {3: 5})
            self.assertEqual(levels[2], 4)
            ov.set_all(0)
            self.assertEqual(len(night), 50)
            ov.trainer = None
            ov.close()
        root.destroy()


class CoinTemplateTests(unittest.TestCase):
    def test_template(self):
        import trainer as t
        self.assertEqual(len(t.COIN_TMPL), 25)
        self.assertTrue(all(o % 4 == 0 and o + 4 <= t.COIN_SPAN for o, _ in t.COIN_TMPL))
        self.assertTrue(t.COIN_MIN_SCORE <= len(t.COIN_TMPL))
