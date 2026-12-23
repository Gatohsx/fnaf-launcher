import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import flumpty2 as f2
import flumpty2_screen


class Fake:

    def __init__(self, live=True, **values):
        self.live, self.values = live, dict(values)

    def in_night(self):
        return self.live

    def need_night(self):
        if not self.live:
            raise f2.NoNight("no")

    def get(self, name, own=False):
        return self.values.get(name)

    def set(self, name, value, own=False):
        self.values[name] = value
        return True


class ButtonsTest(unittest.TestCase):
    def test_hours(self):
        game = Fake(nighttime=100)
        f2.go_hour(game, 3)
        self.assertEqual((game.values["nighttime"], game.values["hour"]), (3 * f2.HOUR_TICKS, 3))
        f2.next_hour(game)
        self.assertEqual(game.values["nighttime"], 4 * f2.HOUR_TICKS - 1)
        f2.win_night(game)
        self.assertEqual(game.values["nighttime"], f2.NIGHT_END - 1)

    def test_needs_a_night(self):
        with self.assertRaises(f2.NoNight):
            f2.win_night(Fake(live=False))

    def test_scare_and_away(self):
        game = Fake(flum_status=13, flum_timer=3)
        f2.scare(game, 4)
        self.assertEqual((game.values["KILLSCREEN"], game.values["ended"]), (4, 1))
        f2.send_away(game, "flumpty")
        self.assertEqual((game.values["flum_status"], game.values["flum_timer"]), (0, f2.HOLD))

    def test_places(self):
        game = Fake(flum_status=13, blam_status=4, owl_status=3, grunk_status=1, eyes_status=3, redm_status=1,
                    gold_status=0)
        self.assertEqual(f2.places(game), {"flumpty": "puerta", "blam": 7, "owl": 5, "grunk": 2, "eyes": 6,
                                           "redman": "oficina", "gold": None})
        home = Fake(flum_status=0, blam_status=0, owl_status=1, grunk_status=0, eyes_status=0, redm_status=0, gold_status=0)
        self.assertEqual(f2.places(home), {"flumpty": 3, "blam": 6, "owl": 3, "grunk": 2, "eyes": 1,
                                           "redman": None, "gold": None})
        self.assertTrue(all(v is None for v in f2.places(Fake()).values()))

    def test_god_sends_away_the_one_about_to_kill(self):
        game = Fake(battery=0.2, exposure=0.8, blam_status=6, blam_timer=0, flum_status=2, flum_timer=500)
        cheats = f2.Cheats()
        cheats.god = True
        cheats.step(game)
        self.assertEqual((game.values["battery"], game.values["exposure"]), (1, 0))
        self.assertEqual(game.values["blam_status"], 0)
        self.assertEqual(game.values["flum_status"], 2)
        self.assertGreaterEqual(game.values["flum_timer"], f2.HOLD // 2)

    def test_freeze_only_holds_timers(self):
        game = Fake(blam_timer=10, flum_timer=10)
        cheats = f2.Cheats()
        cheats.still = {"blam"}
        cheats.step(game)
        self.assertEqual((game.values["blam_timer"], game.values["flum_timer"]), (f2.HOLD, 10))


class SaveAndScreenTest(unittest.TestCase):
    def test_unlock(self):
        with tempfile.TemporaryDirectory() as folder:
            save = Path(folder) / "s.ini"
            self.assertEqual(f2.unlocked(save), (False, False))
            f2.unlock_all(save)
            self.assertEqual(f2.unlocked(save), (True, True))

    def test_every_page_draws(self):
        actions = (("hour", "Pasar 1 hora"), ("infinite", "Batería infinita"))
        view = {"hover": None, "message": "", "section": "main", "waiting": None, "keys": {}, "bindable": actions,
                "actions": actions, "on": {}, "hours": f2.HOURS, "hour": 1, "battery": .5, "where": {"blam": 3},
                "status": "1 AM", "still": [], "freeze": False, "unlocked": (False, False)}
        for section in ("main", "cams", "game", "keys"):
            image, hits = flumpty2_screen.render({**view, "section": section})
            self.assertEqual(image.size, flumpty2_screen.SIZE)
            self.assertIn(("close",), [a for _box, a in hits])
        self.assertEqual(flumpty2_screen.pill(view).size, (210, 46))


if __name__ == "__main__":
    unittest.main()
