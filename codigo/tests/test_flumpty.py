import tempfile
import unittest
from pathlib import Path

import flumpty
import flumpty_screen


class FakeGame:
    def __init__(self, night=True):
        self.night, self.g, self.s = night, {"NT": 3, "dpower": 100, "nighttimer": 0, "KILLSCREEN": 0}, {}

    def in_night(self):
        return self.night

    def need_night(self):
        if not self.night:
            raise flumpty.NoNight("no")

    def get(self, name, own=False):
        return (self.s if own else self.g).get(name)

    def set(self, name, value, own=False):
        (self.s if own else self.g)[name] = value
        return True


class ButtonsTest(unittest.TestCase):
    def test_hour_and_win(self):
        game = FakeGame()
        flumpty.go_hour(game, 4)
        self.assertEqual((game.g["NT"], game.g["nighttimer"]), (4, 0))
        flumpty.win_night(game)
        self.assertEqual((game.g["NT"], game.g["nighttimer"]), (5, flumpty.TICKS_PER_HOUR - 1))

    def test_needs_a_night(self):
        for call in (flumpty.full_power, flumpty.next_hour, flumpty.send_away, lambda g: flumpty.scare(g, 1)):
            with self.assertRaises(flumpty.NoNight):
                call(FakeGame(night=False))

    def test_send_away_all_and_one(self):
        game = FakeGame()
        game.g.update(POSflum=0, POSblam=8, DPflum=1, STAbeav=4, KILLSCREEN=2)
        flumpty.send_away(game, "flumpty")
        self.assertEqual((game.g["POSflum"], game.g["DPflum"], game.g["POSblam"]), (100, 0, 8))
        flumpty.send_away(game)
        self.assertEqual((game.g["POSblam"], game.g["STAbeav"], game.g["KILLSCREEN"]), (100, 0, 0))
        self.assertEqual(game.s["Rm_delay"], flumpty.HOLD)

    def test_unlock_keeps_the_rest_of_the_save(self):
        with tempfile.TemporaryDirectory() as folder:
            save = Path(folder) / "x" / "savedata_onaf1.ini"
            save.parent.mkdir()
            save.write_text('[Section1]\nVolume="0.500000"\n', encoding="utf-8")
            self.assertEqual(flumpty.unlocked(save), (False, False))
            flumpty.unlock_all(save)
            text = save.read_text(encoding="utf-8")
            self.assertIn('Volume="0.500000"', text)
            self.assertEqual(flumpty.unlocked(save), (True, True))


class CheatsTest(unittest.TestCase):
    def test_nothing_outside_a_night(self):
        game, cheats = FakeGame(night=False), flumpty.Cheats()
        cheats.power = cheats.god = True
        cheats.toggle_all()
        cheats.step(game)
        self.assertEqual(game.s, {})
        self.assertEqual(game.g["dpower"], 100)

    def test_holds(self):
        game, cheats = FakeGame(), flumpty.Cheats()
        cheats.power = cheats.god = cheats.debug = True
        cheats.toggle_all()
        self.assertTrue(cheats.freeze)
        game.g["KILLSCREEN"] = 3
        cheats.step(game)
        self.assertEqual((game.g["dpower"], game.g["KILLSCREEN"], game.g["debugmode"]), (flumpty.FULL_POWER, 0, 1))
        self.assertEqual({game.s[d] for d in flumpty.DELAYS}, {flumpty.HOLD})
        self.assertEqual((game.g["STAwall"], game.g["RANgold"]), (-1, 0))
        cheats.toggle_all()
        self.assertFalse(cheats.freeze)


class FakeVars:
    def __init__(self):
        self.values, self.entries, self.located = {}, {("s", "x"): 1, (gm_GLOBAL, "g"): 2}, 0

    def get(self, name):
        if name not in self.values:
            raise KeyError(name)
        return self.values[name]

    def locate(self, wanted):
        self.located += 1


gm_GLOBAL = flumpty.gm.GLOBAL


class HeartbeatTest(unittest.TestCase):
    def game(self):
        game = flumpty.Game.__new__(flumpty.Game)
        game.vars = FakeVars()
        game._busy, game._last, game._was, game._beat_value, game._beat_time = False, 0.0, False, None, 0.0
        game.refresh = lambda selves=True: None
        game.vars.values = {(gm_GLOBAL, "ended"): 0.0, (gm_GLOBAL, "nighttimer"): 1.0, (gm_GLOBAL, "dpower"): 5.0,
                            (flumpty.gm.SELF, "Fl_delay"): 9.0}
        return game

    def test_a_dead_night_is_not_a_night(self):
        game = self.game()
        self.assertTrue(game.in_night())
        flumpty.BEAT, old = 0.05, flumpty.BEAT
        try:
            import time
            time.sleep(0.1)
            self.assertFalse(game.in_night())
            game.vars.values[(gm_GLOBAL, "nighttimer")] = 2.0
            self.assertTrue(game.in_night())
            self.assertNotIn(("s", "x"), game.vars.entries)
        finally:
            flumpty.BEAT = old

    def test_ended_means_no_night(self):
        game = self.game()
        game.vars.values[(gm_GLOBAL, "ended")] = 1.0
        self.assertFalse(game.in_night())


class ScreenTest(unittest.TestCase):
    VIEW = dict(hover=None, message="", keys={}, bindable=(("hour", "Pasar 1 hora"),), actions=(("hour", "Pasar 1 hora"),),
                waiting=None, on={}, hours=flumpty.HOURS, hour=None, status="", still=[], freeze=False, debug=False,
                unlocked=(False, False), characters=[(k, n, kill) for k, n, _d, kill, _h in flumpty.CHARACTERS])

    def test_every_page_draws_with_its_buttons(self):
        for section in ("main", "characters", "game", "keys"):
            image, hits = flumpty_screen.render({**self.VIEW, "section": section})
            self.assertEqual(image.size, flumpty_screen.SIZE)
            self.assertTrue(any(a == ("zoom", 0.1) for _b, a in hits))
        self.assertEqual(flumpty_screen.pill(self.VIEW).size, (210, 46))


if __name__ == "__main__":
    unittest.main()
