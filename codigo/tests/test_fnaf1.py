import unittest

import ailevels
import fnaf1
import fnaf1_screen


class Fake:
    def __init__(self, screen=3):
        self._screen, self.counters, self.values, self.went = screen, {}, {}, None

    def screen(self): return self._screen
    def in_night(self): return self._screen == 3
    def set_counter(self, oi, v): self.counters[oi] = v
    def counter(self, oi): return self.counters.get(oi, 0)
    def set_value(self, oi, i, v): self.values[(oi, i)] = v
    def goto(self, s): self.went = s


class SendTests(unittest.TestCase):

    def setUp(self):
        from unittest import mock
        self.wrote = {}
        self.game = Fake()
        self.game.counters[fnaf1.POWER] = 500
        self.game._list = lambda: 1
        self.game.xy = lambda oi, lst=None: (oi, oi * 2)
        self.game.proc = mock.Mock(write=lambda a, b: self.wrote.__setitem__(a, int.from_bytes(b, "little")) or True)
        for patch in (mock.patch.object(fnaf1.ailevels, "_by_oi", lambda proc, lst, oi: (0, oi * 1000)),
                      mock.patch.object(fnaf1.time, "sleep")):
            patch.start()
            self.addCleanup(patch.stop)

    def spot(self, oi):
        return self.wrote.get(oi * 1000 + fnaf1.candy.X_OFF), self.wrote.get(oi * 1000 + fnaf1.candy.Y_OFF)

    def test_bonnie_goes_to_the_backstage(self):
        fnaf1.send(self.game, "Bonnie", "5")
        self.assertEqual(self.spot(111), (89, 178))
        self.assertIn(self.game.values[(111, 3)], (1, 2))

    def test_chica_gets_the_same_extra_pixel_as_in_the_game(self):
        fnaf1.send(self.game, "Chica", "7")
        self.assertEqual(self.spot(120), (95, 189))

    def test_nobody_leaves_their_route(self):
        for who, where in (("Bonnie", "4A"), ("Chica", "5"), ("Freddy", "puerta derecha"), ("Foxy", "6")):
            with self.assertRaises(ailevels.AiError):
                fnaf1.send(self.game, who, where)
        self.assertEqual(self.wrote, {})

    def test_foxy_is_a_counter_and_is_left_alone_while_running(self):
        fnaf1.send(self.game, "Foxy", "2A")
        self.assertEqual(self.game.counters[fnaf1.FOX], 4)
        with self.assertRaises(ailevels.AiError):
            fnaf1.send(self.game, "Foxy", "1C")

    def test_cameras_win_over_the_faces_on_top(self):
        data = {"cams": {n: (900 + i * 25, 400) for i, n in enumerate(fnaf1.CAMS)}, "who": {"Bonnie": "5", "Chica": "1A"}, "fox": 0}
        c = fnaf1_screen.Canvas(None, fnaf1_screen._static().copy())
        fnaf1_screen._radar(c, data, "Bonnie", fnaf1.ROUTES["Bonnie"])
        self.assertEqual({a[1] for _b, a in c.hits[-7:]}, set(fnaf1.ROUTES["Bonnie"]))


class EggTests(unittest.TestCase):
    def test_night_eggs_write_what_the_rules_read(self):
        g = Fake()
        fnaf1.egg(g, "golden"); fnaf1.egg(g, "halluc"); fnaf1.egg(g, "blackout"); fnaf1.egg(g, "halloween"); fnaf1.egg(g, "foxrun")
        self.assertEqual(g.values[(146, 0)], 2)
        self.assertEqual(g.values[(145, 0)], 1)
        self.assertEqual((g.counters[104], g.counters[149], g.counters[150], g.counters[128]), (0, 10, 31, 4))

    def test_title_eggs_need_the_title(self):
        with self.assertRaises(ailevels.AiError):
            fnaf1.egg(Fake(3), "unlock6")
        g = Fake(1)
        fnaf1.egg(g, "unlock6")
        self.assertEqual((g.values[(16, 0)], g.values[(18, 0)]), (1, 1))

    def test_secret_screens_only_the_listed_ones(self):
        g = Fake(1)
        with self.assertRaises(ailevels.AiError):
            fnaf1.go_secret(g, 3)
        fnaf1.go_secret(g, 16)
        self.assertEqual(g.went, 16)

    def test_photo_hold(self):
        g, c = Fake(), fnaf1.Cheats()
        c.photo = 99
        c.step(g)
        self.assertEqual(g.counters[134], 99)

    def test_panel_draws_every_page(self):
        view = dict(hover=None, message="", keys_page=False, waiting=None, keys={}, actions=(("hour", "Pasar 1 hora"),), stop_clock=False,
                    freeze=False, energy=False, photo=0, status=None, nights=[(1, "1")], levels=[0] * 4, radar=None,
                    secret_screens=fnaf1.SECRET_SCREENS)
        for section in ("main", "custom", "secrets", "notes"):
            image, hits = fnaf1_screen.render({**view, "section": section})
            self.assertEqual(image.size, fnaf1_screen.SIZE)
            self.assertTrue(hits)


if __name__ == "__main__":
    unittest.main()


class ModeTests(unittest.TestCase):
    def setUp(self):
        self._backup = fnaf1.backup
        fnaf1.backup = lambda *a, **k: None

    def tearDown(self):
        fnaf1.backup = self._backup

    def test_demo_mode_holds_the_switch_on_any_screen(self):
        c, g = fnaf1.Cheats(), Fake(screen=1)
        c.set_demo(True); c.step(g)
        self.assertEqual(g.counters[31], 1)
        g._screen = 6; g.counters[31] = 0; c.step(g)
        self.assertEqual(g.counters[31], 1)

    def test_lives_drop_on_game_over_and_refill_at_night_one(self):
        c, g = fnaf1.Cheats(), Fake(screen=1)
        c.set_lives(True)
        for _ in range(5):
            g._screen = 3; c.step(g); g._screen = 8; c.step(g)
        self.assertEqual(c.lives, 0)
        g._screen = 1; c.step(g)
        self.assertEqual(g.counters[15], 0)
        g._screen = 3; c.step(g)
        self.assertEqual(c.lives, 5)


class SafeModeTests(unittest.TestCase):
    def test_scare_that_closes_the_game_goes_to_the_title(self):
        c, g = fnaf1.Cheats(), Fake(screen=3)
        c.safe = True
        c.step(g)
        self.assertIsNone(g.went)
        g._screen = 15; c.step(g)
        self.assertEqual(g.went, fnaf1.TITLE)
        self.assertEqual(c.saved, 1)

    def test_without_safe_mode_nothing_happens(self):
        c, g = fnaf1.Cheats(), Fake(screen=15)
        c.step(g)
        self.assertIsNone(g.went)


class PendingLevelsTests(unittest.TestCase):
    def test_levels_go_in_a_few_seconds_after_the_custom_night_starts(self):
        c, g = fnaf1.Cheats(), Fake(screen=3)
        c.pending = [9, 8, 7, 1]
        old = fnaf1.PENDING_DELAY
        fnaf1.PENDING_DELAY = 0.0
        try:
            c.step(g)
            self.assertIsNone(g.counters.get(112))
            c.step(g)
        finally:
            fnaf1.PENDING_DELAY = old
        self.assertEqual([g.counters[oi] for _n, oi in fnaf1.ACTIVITY], [9, 8, 7, 1])
        self.assertIsNone(c.pending)

    def test_not_in_a_night_nothing_is_written(self):
        c, g = fnaf1.Cheats(), Fake(screen=1)
        c.pending = [5, 5, 5, 5]
        c.step(g); c.step(g)
        self.assertEqual(c.pending, [5, 5, 5, 5])


class ScrollTests(unittest.TestCase):

    class Pan:
        def __init__(self, dx):
            base = {75: (983, 353), 81: (983, 643), 86: (1089, 644), 111: (983, 353), 120: (1089, 644), 139: (983, 643)}
            self.pos = {oi: (x + dx, y) for oi, (x, y) in base.items()}

        def _list(self): return 0
        def xy(self, oi, lst=None): return self.pos.get(oi)
        def counter(self, oi): return 0

    def test_places_do_not_move_with_the_camera(self):
        rest = fnaf1.places(self.Pan(0))
        for dx in (6, 60, 136):
            moved = fnaf1.places(self.Pan(dx))
            self.assertEqual(moved["cams"], rest["cams"])
            self.assertEqual(moved["who"], rest["who"])
        self.assertEqual(rest["who"]["Bonnie"], "1A")
        self.assertEqual(rest["who"]["Chica"], "4B")
