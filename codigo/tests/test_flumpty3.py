import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import flumpty3 as f3
import flumpty3_screen


class Fake:

    def __init__(self, live=True, **values):
        self.live, self.anchor, self.values = live, 1, dict(values)

    def in_night(self):
        return self.live

    def need_night(self):
        if not self.live:
            raise f3.NoNight("no")

    def get(self, name):
        return self.values.get(name)

    def set(self, name, value):
        self.values[name] = value
        return True


class ButtonsTest(unittest.TestCase):
    def test_hours(self):
        game = Fake()
        f3.go_hour(game, 3)
        self.assertEqual((game.values["currHour"], game.values["hourCounter"]), (3, 0))
        f3.win_night(game)
        self.assertEqual((game.values["currHour"], game.values["hourCounter"]), (5, f3.HOUR_TICKS - 1))
        self.assertRaises(f3.NoNight, f3.go_hour, game, 7)

    def test_scares(self):
        game = Fake()
        f3.scare(game, 5)
        self.assertEqual(game.values, {"jumpscarer": 5, "jumpscareF": 0, "nightStatus": 1})
        self.assertRaises(f3.NoNight, f3.scare, game, 6)
        f3.golden_flash(game)
        self.assertEqual(game.values["goldFlumpscareF"], 1)
        f3.die(game)
        self.assertIn(game.values["jumpscarer"], f3.SCARES)

    def test_nothing_written_without_a_night(self):
        game = Fake(live=False)
        for call in (f3.next_hour, f3.win_night, f3.full_doors, f3.die):
            self.assertRaises(f3.NoNight, call, game)
        cheats = f3.Cheats()
        cheats.god = cheats.doors = cheats.photos = True
        cheats.step(game)
        self.assertEqual(game.values, {})


class ClockTest(unittest.TestCase):
    def game(self, memory):
        game = f3.Game.__new__(f3.Game)
        game.anchor, game._seen, game._busy, game._last, game._beat = None, {}, True, 0.0, 0.0

        class Vars:
            keys = {(f3.gm.GLOBAL, f3.CLOCK): 1}
            entries = {(f3.gm.GLOBAL, f3.CLOCK): list(memory)}

            class proc:
                @staticmethod
                def read(pointer, size):
                    return f3.struct.pack("<d", memory[pointer])
        game.vars = Vars
        game._value_at = lambda name, entry: entry
        return game

    def test_place_of(self):
        self.assertIsNone(f3.place_of(0))
        self.assertEqual(f3.place_of(12), 1)
        self.assertEqual(f3.place_of(52), 5)
        self.assertEqual(f3.place_of(44), 4)
        self.assertEqual(f3.place_of(100), "puerta")
        self.assertEqual(f3.place_of(105), "puerta")

    def test_places_reads_each_walker(self):
        values = {"posBlam": 22, "posBeavowl": 71, "posGrunkfuss": 0, "posRedman": 100, "posFlumpty3": 1, "posGolden": 1}

        class Fake:
            @staticmethod
            def get(name):
                return values.get(name, 0)
        out = f3.places(Fake)
        self.assertEqual(out["who"], {"Blam": 2, "Beaver": 7, "Grunkfuss": None, "Redman": "puerta"})
        self.assertEqual(out["flumpty"], 3)
        self.assertTrue(out["golden"])

    def test_plausible(self):
        for good in (0.0, 1.0, 2699.0, 2700.0):
            self.assertTrue(f3.plausible_clock(good))
        for bad in (-1.0, 8.4e-313, 0.5, 1e9, float("nan")):
            self.assertFalse(f3.plausible_clock(bad))

    def test_follows_only_the_moving_clock(self):
        memory = {10: 100.0, 20: 500.0}
        game = self.game(memory)
        game.in_night()
        memory[20] = 530.0
        self.assertTrue(game.in_night())
        self.assertEqual(game.anchor, 20)

    def test_garbage_in_an_old_copy_does_not_steal_the_anchor(self):
        memory = {10: 100.0, 20: 500.0}
        game = self.game(memory)
        game.in_night()
        memory[20] = 530.0
        game.in_night()
        memory[10] = 8.4e-313
        memory[20] = 560.0
        game.in_night()
        self.assertEqual(game.anchor, 20)
        memory[10] = 1234.0
        memory[20] = 590.0
        game.in_night()
        self.assertEqual(game.anchor, 20)


class CheatsTest(unittest.TestCase):
    def test_freeze_holds_only_running_timers(self):
        game = Fake(posBlamT=30, posRedmanT=500, posEyesaurT=0, posBeavowlT=900)
        cheats = f3.Cheats()
        cheats.still = {"blam", "redman", "eyes"}
        cheats.step(game)
        game.values.update(posBlamT=5, posRedmanT=400, posBeavowlT=800)
        cheats.step(game)
        self.assertEqual(game.values["posBlamT"], f3.MIN_HOLD)
        self.assertEqual(game.values["posRedmanT"], 500)
        self.assertEqual(game.values["posEyesaurT"], 0)
        self.assertEqual(game.values["posBeavowlT"], 800)

    def test_new_night_forgets_held_values(self):
        game = Fake(posRedmanT=500)
        cheats = f3.Cheats()
        cheats.toggle_all()
        cheats.step(game)
        game.anchor, game.values = 2, {"posRedmanT": 3000}
        cheats.step(game)
        self.assertEqual(game.values["posRedmanT"], 3000)

    def test_photos_never_go_down(self):
        game = Fake(snapshotNum=25)
        cheats = f3.Cheats()
        cheats.photos = True
        cheats.step(game)
        game.values["snapshotNum"] = 20
        cheats.step(game)
        self.assertEqual(game.values["snapshotNum"], 25)


class SaveAndScreenTest(unittest.TestCase):
    def test_nights_beaten(self):
        with tempfile.TemporaryDirectory() as folder:
            save = Path(folder) / "s.ini"
            self.assertEqual(f3.nights_beaten(save), 0)
            save.write_text('[Section1]\nNightsBeaten="2.000000"\n', encoding="utf-8")
            self.assertEqual(f3.nights_beaten(save), 2)

    def test_every_page_draws(self):
        actions = (("hour", "Pasar 1 hora"), ("warm", "Sin frío"))
        view = {"hover": None, "message": "", "section": "main", "waiting": None, "keys": {}, "bindable": actions,
                "actions": actions, "on": {}, "hours": f3.HOURS, "hour": 0, "status": "N1", "still": [],
                "freeze": False, "beaten": 1, "characters": [(k, n) for k, n, _t in f3.CHARACTERS]}
        for section in ("main", "monitor", "keys"):
            image, hits = flumpty3_screen.render({**view, "section": section})
            self.assertEqual(image.size, flumpty3_screen.SIZE)
            self.assertIn(("close",), [a for _box, a in hits])


if __name__ == "__main__":
    unittest.main()
