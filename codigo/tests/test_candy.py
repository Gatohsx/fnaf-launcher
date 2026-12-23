import io
import tempfile
import unittest
from unittest import mock
import wave
from pathlib import Path

import ailevels
import candy
import sonidos
import winfit


class FakeGame:
    def __init__(self, night=True):
        self.night = night
        self.other_screen = candy.TITLE_SCREEN
        self.counters = {candy.POWER: 1200, **{oi: 3 for oi in candy.ACTIVITIES}}
        self.values = {}

    def in_night(self):
        return self.night

    def screen(self):
        return candy.NIGHT_SCREEN if self.night else self.other_screen

    def counter(self, oi):
        return self.counters[oi]

    def set_counter(self, oi, value):
        self.counters[oi] = value

    def set_value(self, oi, index, value):
        self.values[oi, index] = value

    def value(self, oi, index):
        return self.values.get((oi, index), 0)

    def goto(self, screen):
        self.went = screen


class CandyTests(unittest.TestCase):
    def test_custom_night_usa_sus_contadores(self):
        game, cheats = FakeGame(night=False), candy.Cheats()
        game.other_screen = candy.CUSTOM_SCREEN
        game.counters.update({oi: 0 for oi in candy.CUSTOM.values()})
        cheats.set_level(game, candy.ACTIVITIES[0], 99)
        self.assertEqual(game.counters[89], candy.MAX_ACTIVITY)
        self.assertEqual(cheats.level(game, candy.ACTIVITIES[0]), candy.MAX_ACTIVITY)
        self.assertEqual(game.counters[candy.ACTIVITIES[0]], 3)

    def test_energy_refills_but_does_not_revive_a_blackout(self):
        game, cheats = FakeGame(), candy.Cheats()
        cheats.energy = True
        cheats.step(game)
        self.assertEqual(game.counters[candy.POWER], candy.POWER_FULL)
        game.counters[candy.POWER] = 0
        cheats.step(game)
        self.assertEqual(game.counters[candy.POWER], 0)

    def test_freeze_keeps_increases_and_gives_them_back(self):
        game, cheats = FakeGame(), candy.Cheats()
        cheats.freeze = True
        cheats.step(game)
        game.counters[90] = 4
        cheats.step(game)
        self.assertEqual(game.counters[90], 0)
        cheats.freeze = False
        cheats.step(game)
        self.assertEqual(game.counters[90], 7)
        self.assertEqual(game.counters[92], 3)

    def test_nothing_is_written_outside_a_night(self):
        game, cheats = FakeGame(night=False), candy.Cheats()
        cheats.energy = cheats.freeze = True
        before = dict(game.counters)
        cheats.step(game)
        self.assertEqual(game.counters, before)
        with self.assertRaises(ailevels.AiError):
            cheats.skip_night(game)
        self.assertEqual(game.values, {})

    def test_level_while_frozen_is_applied_on_unfreeze(self):
        game, cheats = FakeGame(), candy.Cheats()
        cheats.freeze = True
        cheats.step(game)
        self.assertEqual(cheats.set_level(game, 90, 99), 20)
        self.assertEqual((game.counters[90], cheats.level(game, 90)), (0, 20))
        cheats.freeze = False
        cheats.step(game)
        self.assertEqual(game.counters[90], 20)

    def test_hour_blackout_and_jumpscare(self):
        game, cheats = FakeGame(), candy.Cheats()
        game.counters[candy.WHO_SCARES] = 0
        self.assertEqual(cheats.next_hour(game), 1)
        cheats.energy = True
        cheats.blackout(game)
        cheats.step(game)
        self.assertEqual(game.counters[candy.POWER], 0)
        cheats.jumpscare(game, 1)
        self.assertEqual((game.counters[candy.WHO_SCARES], game.went), (1, candy.DEATH_SCREEN))

    def test_unlock_backs_up_the_save_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            save = Path(tmp) / "fivecandys"
            save.write_text("[fivecandys]\nlevel=1\n")
            copy = candy.unlock_all(save, Path(tmp) / "copias")
            self.assertIn("level=1", copy.read_text())
            self.assertIn("level=5", save.read_text())
            self.assertIn("beatgame=3", save.read_text())

    def test_big_window_keeps_the_proportion(self):
        self.assertEqual(winfit.target((0, 0, 1920, 1080), (6, 29), (1024, 720)), (209, 0, 1495, 1051))
        _x, _y, width, height = winfit.target((0, 0, 800, 1080), (0, 0), (1024, 720))
        self.assertEqual((width, height), (800, 562))

    def test_ogg_sounds_become_wav(self):
        import soundfile
        ogg = io.BytesIO()
        with soundfile.SoundFile(ogg, "w", 22050, 1, format="OGG", subtype="VORBIS") as f:
            f.buffer_write(bytes(4410), dtype="int16")
        with wave.open(io.BytesIO(sonidos.playable(ogg.getvalue()))) as out:
            self.assertEqual((out.getnchannels(), out.getframerate(), out.getnframes()), (1, 22050, 2205))
        self.assertEqual(sonidos.playable(b"RIFFxxxx"), b"RIFFxxxx")

    def test_secrets_force_the_rare_die(self):
        game, cheats = FakeGame(), candy.Cheats()
        cheats.step(game)
        self.assertEqual(game.values, {})
        cheats.secrets = True
        cheats.step(game)
        self.assertEqual(game.values, {(candy.RARE, 0): 0})

    def test_skip_sets_the_clock_to_six(self):
        game = FakeGame()
        candy.Cheats().skip_night(game)
        self.assertEqual(game.values, {(candy.CLOCK, 1): 6})


class HistoriaTest(unittest.TestCase):
    def test_pone_la_noche_antes_de_saltar(self):
        game, counters, jumps = mock.Mock(), {}, []
        game.set_counter.side_effect = counters.__setitem__
        game.goto.side_effect = jumps.append
        candy.go_story(game, candy.ENDING, 7, 1)
        candy.go_story(game, candy.DREAM_INTRO, 3)
        self.assertEqual((jumps, counters[candy.NIGHT_NUMBER], counters[candy.SEVEN_TWENTY]), ([12, 14], 3, 1))


if __name__ == "__main__":
    unittest.main()
