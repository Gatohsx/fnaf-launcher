import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app


class SoonTapeTests(unittest.TestCase):
    def test_it_crosses_the_cover_without_leaving_it(self):
        for text in ("PRÓXIMAMENTE", "COMING SOON", "EM BREVE", "BIENTÔT"):
            tape = app.soon_tape(text)
            self.assertEqual(tape.size, (app.BANNER_W * 2, app.BANNER_H * 2))
            alpha = tape.getchannel("A")
            left, top, right, bottom = alpha.point(lambda v: 255 * (v > 200)).getbbox()
            self.assertEqual((left, right), (0, tape.width))
            self.assertGreater(top, tape.height * 0.4)
            self.assertLess(bottom, tape.height)

    def test_only_games_without_trainer_wear_it(self):
        plain = app.make_base("x", None, "", "")
        soon = app.make_base("x", None, "", "", soon=True)
        box = app.ImageChops.difference(plain.convert("RGB"), soon.convert("RGB")).getbbox()
        self.assertLessEqual(box[3], (app.PAD + app.BANNER_H) * 2)


if __name__ == "__main__":
    unittest.main()
