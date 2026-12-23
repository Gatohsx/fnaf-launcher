import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import temas

FLUMPTY = 900124881


class ThemesTests(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.box = Path(box.name)
        self.game = self.box / "juego"
        self.game.mkdir()
        self.exe = self.game / "ONAF1.exe"
        self.asked = []
        self.themes = temas.Themes(self.box / "music", self.detect)

    def detect(self, app_id):
        self.asked.append(app_id)
        return SimpleNamespace(game_dir=None)

    def ask(self, app_id, exe):
        path = self.themes.get(app_id, lambda _a: exe)
        self.themes._jobs.join()
        return path

    def test_it_is_taken_from_the_game_once(self):
        (self.game / "msc_menu.ogg").write_bytes(b"RIFFcancion")
        self.assertIsNone(self.ask(FLUMPTY, self.exe))
        self.assertTrue(self.themes.fresh)
        path = self.ask(FLUMPTY, self.exe)
        self.assertEqual((path.name, path.read_bytes()), (f"{FLUMPTY}-{temas.LEVEL}.wav", b"RIFFcancion"))
        self.assertEqual([p.suffix for p in path.parent.iterdir()], [".wav"])

    def test_without_the_game_it_is_silent_and_does_not_insist(self):
        for _ in range(3):
            self.assertIsNone(self.ask(FLUMPTY, None))
        self.assertEqual(self.asked, [FLUMPTY])
        self.assertFalse(self.themes.fresh)
        self.themes.forget(FLUMPTY)
        self.ask(FLUMPTY, None)
        self.assertEqual(len(self.asked), 2)

    def test_sister_location_comes_from_ucn(self):
        self.ask(506610, None)
        self.assertEqual(self.asked, [temas.UCN])

    def test_an_exe_that_is_not_the_game_is_skipped(self):
        for name in ("a.exe", "b.exe"):
            (self.game / name).write_bytes(b"")
        good = SimpleNamespace(names=["x", "title"], audio=lambda i: b"RIFF%d" % i)
        with mock.patch.object(temas.sonidos, "Library", side_effect=[RuntimeError("no"), good]):
            self.assertEqual(temas.read("title", None, self.game), b"RIFF1")

    def test_quiet_and_deep_songs_end_up_as_loud_as_the_rest(self):
        import io
        import numpy as np
        import soundfile
        t = np.arange(8000 * 4) / 8000
        loud = []
        for bass, rest in ((0.0, 0.5), (0.0, 0.01), (0.6, 0.03)):
            box = io.BytesIO()
            soundfile.write(box, bass * np.sin(2 * np.pi * 50 * t) + rest * np.sin(2 * np.pi * 440 * t), 8000, format="WAV")
            out, _ = soundfile.read(io.BytesIO(temas.level(box.getvalue())))
            self.assertLess(abs(out).max(), 1)
            loud.append(abs(np.fft.rfft(out))[440 * 4])
        self.assertLess(max(loud) / min(loud), 1.15)

    def test_unknown_games_are_ignored(self):
        self.assertIsNone(self.ask(1, None))
        self.assertEqual(self.asked, [])


if __name__ == "__main__":
    unittest.main()
