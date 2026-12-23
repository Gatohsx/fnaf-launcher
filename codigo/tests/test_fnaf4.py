import tempfile
import unittest
from pathlib import Path

import ailevels
import fnaf4
import fnaf4_overlay
import fnaf4_screen


class Fake:
    def __init__(self, screen=3):
        self._screen, self.counters, self.values, self.went, self.fail = screen, {}, {}, None, False

    def screen(self): return self._screen
    def in_night(self): return self._screen == fnaf4.NIGHT_SCREEN
    def set_counter(self, oi, v):
        if self.fail:
            raise ailevels.AiError("no")
        self.counters[oi] = v
    def counter(self, oi): return self.counters.get(oi, 0)
    def set_value(self, oi, i, v): self.values[(oi, i)] = v
    def value(self, oi, i): return self.values.get((oi, i), 0)
    def goto(self, s): self.went, self._screen = s, s


class NightTests(unittest.TestCase):
    def setUp(self):
        self._backup = fnaf4.backup
        fnaf4.backup = lambda *a, **k: None

    def tearDown(self):
        fnaf4.backup = self._backup

    def test_hours_go_12_1_to_6(self):
        g = Fake()
        g.counters[fnaf4.HOUR] = 12
        self.assertEqual(fnaf4.next_hour(g), 1)
        g.counters[fnaf4.HOUR] = 5
        self.assertEqual(fnaf4.next_hour(g), 6)

    def test_win_night_sets_the_last_hour(self):
        g = Fake()
        fnaf4.win_night(g)
        self.assertEqual(g.counters[fnaf4.HOUR], 6)

    def test_needs_a_night(self):
        for call in (fnaf4.hour, fnaf4.next_hour, fnaf4.win_night, fnaf4.levels, fnaf4.night):
            with self.assertRaises(ailevels.AiError):
                call(Fake(fnaf4.TITLE))

    def test_levels_are_written_and_clamped(self):
        g = Fake()
        fnaf4.set_levels(g, [5, 99, -3, 6, 20])
        self.assertEqual(fnaf4.levels(g), [5, 20, 0, 6, 20])

    def test_switches_flip_the_value_a_of_the_game_objects(self):
        g = Fake()
        self.assertTrue(fnaf4.switch(g, "house_map"))
        self.assertEqual(g.values[(41, 0)], 1)
        self.assertFalse(fnaf4.switch(g, "house_map"))
        self.assertTrue(fnaf4.switch(g, "blind", True))
        self.assertTrue(fnaf4.switches(g)["blind"])

    def test_eggs(self):
        g = Fake()
        self.assertIn("encendidos", fnaf4.egg(g, "cheats"))
        self.assertEqual(g.counters[fnaf4.CHEAT_MODE], 1)
        self.assertIn("apagados", fnaf4.egg(g, "cheats"))
        fnaf4.egg(g, "demo")
        self.assertEqual(g.counters[fnaf4.DEMO], 1)
        g.fail = True
        with self.assertRaises(ailevels.AiError):
            fnaf4.egg(g, "demo")
        with self.assertRaises(ailevels.AiError):
            fnaf4.egg(g, "nada")


class GoNightTests(unittest.TestCase):
    def test_go_night_waits_for_what_night_and_writes_the_night_there(self):
        g, c = Fake(fnaf4.TITLE), fnaf4.Cheats()
        fnaf4.go_night(g, c, 4)
        self.assertEqual((g.went, c.pending_night), (fnaf4.WHAT_NIGHT, 4))
        c.step(g)
        self.assertEqual((g.counters[fnaf4.NIGHT], g.counters[fnaf4.SHADOW]), (4, 0))
        g._screen = fnaf4.NIGHT_SCREEN
        c.step(g)
        self.assertEqual((c.pending_night, c.last_night), (None, 4))

    def test_from_inside_a_night_the_old_screen_does_not_count(self):
        g, c = Fake(fnaf4.NIGHT_SCREEN), fnaf4.Cheats()
        fnaf4.go_night(g, c, 6)
        g._screen = fnaf4.NIGHT_SCREEN
        c.step(g)
        self.assertEqual(c.pending_night, 6)
        g._screen = fnaf4.WHAT_NIGHT
        c.step(g)
        self.assertEqual(g.counters[fnaf4.NIGHT], 6)
        g._screen = fnaf4.NIGHT_SCREEN
        c.step(g)
        self.assertIsNone(c.pending_night)

    def test_nights_7_and_8_use_the_shadow_value(self):
        for n, shadow in ((7, 1), (8, 2)):
            g, c = Fake(fnaf4.EXTRAS), fnaf4.Cheats()
            fnaf4.go_night(g, c, n)
            c.step(g)
            self.assertEqual(g.counters[fnaf4.SHADOW], shadow)

    def test_go_night_refuses_bad_places_and_numbers(self):
        c = fnaf4.Cheats()
        with self.assertRaises(ailevels.AiError):
            fnaf4.go_night(Fake(fnaf4.PLUSH), c, 1)
        with self.assertRaises(ailevels.AiError):
            fnaf4.go_night(Fake(fnaf4.TITLE), c, 9)

    def test_pending_night_is_dropped_if_the_user_goes_elsewhere(self):
        g, c = Fake(fnaf4.TITLE), fnaf4.Cheats()
        c.pending_night = 3
        g._screen = fnaf4.PLUSH
        c.step(g)
        self.assertIsNone(c.pending_night)

    def test_secret_screens_only_the_listed_ones(self):
        g = Fake(fnaf4.TITLE)
        fnaf4.go_secret(g, fnaf4.DEMO_END)
        self.assertEqual(g.went, fnaf4.DEMO_END)
        with self.assertRaises(ailevels.AiError):
            fnaf4.go_secret(Fake(fnaf4.TITLE), fnaf4.NIGHT_SCREEN)
        with self.assertRaises(ailevels.AiError):
            fnaf4.go_secret(Fake(fnaf4.PLUSH), fnaf4.DEMO_END)


class CheatTests(unittest.TestCase):
    def test_stop_clock_holds_the_hour_and_never_sits_on_five(self):
        g, c = Fake(), fnaf4.Cheats()
        c.stop_clock = True
        g.counters[fnaf4.HOUR] = 2
        c.step(g)
        g.counters[fnaf4.HOUR] = 3
        c.step(g)
        self.assertEqual(g.counters[fnaf4.HOUR], 2)
        c.rebase()
        g.counters[fnaf4.HOUR] = 5
        c.step(g)
        self.assertEqual(g.counters[fnaf4.HOUR], 4)

    def test_stop_clock_does_not_touch_the_start_of_the_night(self):
        g, c = Fake(), fnaf4.Cheats()
        c.stop_clock = True
        g.counters[fnaf4.HOUR] = 12
        c.step(g)
        self.assertEqual(g.counters[fnaf4.HOUR], 12)

    def test_freeze_zeroes_the_ai_and_gives_it_back(self):
        g, c = Fake(), fnaf4.Cheats()
        g.counters.update({96: 10, 95: 7})
        c.freeze = True
        c.step(g)
        self.assertEqual((g.counters[96], g.counters[95]), (0, 0))
        g.counters[96] = 12
        c.step(g)
        self.assertEqual(g.counters[96], 0)
        c.freeze = False
        c.step(g)
        self.assertEqual((g.counters[96], g.counters[95]), (12, 7))

    def test_hold_keeps_the_levels(self):
        g, c = Fake(), fnaf4.Cheats()
        c.hold = [1, 2, 3, 4, 5]
        g.counters[96] = 20
        c.step(g)
        self.assertEqual(fnaf4.levels(g), [1, 2, 3, 4, 5])

    def test_safe_mode_replays_the_same_night(self):
        g, c = Fake(), fnaf4.Cheats()
        g.counters[fnaf4.NIGHT] = 3
        c.step(g)
        self.assertEqual(c.last_night, 3)
        c.safe = True
        g._screen = fnaf4.GAME_OVER
        c.step(g)
        self.assertEqual((g.went, c.pending_night, c.saved), (fnaf4.WHAT_NIGHT, 3, 1))
        c.safe = False
        g.went = None
        g._screen = fnaf4.GAME_OVER
        c.step(g)
        self.assertIsNone(g.went)

    def test_remembers_nights_7_and_8(self):
        g, c = Fake(), fnaf4.Cheats()
        g.counters.update({fnaf4.NIGHT: 8, fnaf4.SHADOW: 2})
        c.step(g)
        self.assertEqual(c.last_night, 8)

    def test_step_survives_a_game_that_is_loading(self):
        g, c = Fake(), fnaf4.Cheats()
        g.fail = True
        c.freeze = c.stop_clock = True
        c.step(g)


class SaveTests(unittest.TestCase):
    def test_unlock_adds_the_keys_and_keeps_the_rest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "MMFApplications" / "fn4"
            path.parent.mkdir()
            path.write_bytes(b"[fn4]\r\ntest=1\r\nnight=2\r\nbeat5=0\r\n")
            copy = fnaf4.unlock_all(path, Path(tmp) / "copias")
            data = fnaf4.read_save(path)
            self.assertTrue(copy and copy.is_file())
            self.assertEqual((data["night"], data["test"], data["beat5"]), ("2", "1", "1"))
            self.assertTrue(all(data[k] == "1" for k in fnaf4.SAVE_KEYS))
            raw = path.read_bytes()
            self.assertEqual(raw.count(b"beat5"), 1)
            self.assertTrue(raw.startswith(b"[fn4]\r\ntest=1\r\nnight=2\r\n") and b"\r\r" not in raw and b"\n" not in raw.replace(b"\r\n", b""))
            self.assertEqual(fnaf4.saved_night(path), 2)

    def test_unlock_creates_a_missing_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fn4"
            self.assertIsNone(fnaf4.unlock_all(path, Path(tmp) / "c"))
            self.assertEqual(fnaf4.read_save(path)["s6"], "1")


class ScreenTests(unittest.TestCase):
    def view(self, **extra):
        view = {"hover": None, "message": "", "keys_page": False, "waiting": None, "keys": {}, "actions": fnaf4_overlay.ACTIONS,
                "stop_clock": False, "freeze": False, "safe": False, "status": None, "section": "main", "levels": [0] * 5,
                "nights": [(n, str(n)) for n in fnaf4.NIGHTS], "secret_screens": fnaf4.SECRET_SCREENS, "hold": False, "switches": {},
                "switch_list": [(k, label) for k, _o, label, _n in fnaf4.SWITCHES], "cheats": False}
        view.update(extra)
        return view

    def test_every_page_draws_with_and_without_the_game(self):
        status = {"hour": 12, "night": 8, "levels": [20, 20, 20, 6, 0]}
        for section in ("main", "ai", "secrets", "screens"):
            for st in (None, status):
                image, hits = fnaf4_screen.render(self.view(section=section, status=st))
                self.assertEqual(image.size, fnaf4_screen.SIZE)
                self.assertTrue(hits)
        image, hits = fnaf4_screen.render(self.view(keys_page=True))
        self.assertTrue(hits)

    def test_clickable_boxes_stay_inside_the_window(self):
        for section in ("main", "ai", "secrets", "screens"):
            _image, hits = fnaf4_screen.render(self.view(section=section))
            for box, _action in hits:
                self.assertTrue(0 <= box[0] < box[2] <= fnaf4_screen.SIZE[0] and 0 <= box[1] < box[3] <= fnaf4_screen.SIZE[1], (section, box))

    def test_the_night_buttons_are_the_eight_nights(self):
        _image, hits = fnaf4_screen.render(self.view())
        self.assertEqual(sorted(a[1] for _b, a in hits if a[0] == "night"), list(range(1, 9)))

    def test_halloween_warning_draws(self):
        image, _hits = fnaf4_screen.render(self.view(halloween=True))
        self.assertEqual(image.size, fnaf4_screen.SIZE)

    def test_pill_draws(self):
        self.assertEqual(fnaf4_screen.pill({"hover": None}).size, (210, 46))


if __name__ == "__main__":
    unittest.main()
