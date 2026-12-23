import unittest

import ailevels
import candy
import candy2
import candy3
import candyr


class Fake:

    def __init__(self, values=None, spots=None):
        self.values, self.spots = values or {}, spots or {}

    def _list(self):
        return 0

    def xy(self, oi, lst=None):
        return self.spots.get(oi)

    def value(self, oi, index):
        try:
            return self.values[oi, index]
        except KeyError:
            raise ailevels.AiError("no está")


class RadarTests(unittest.TestCase):
    def test_candy1_pairs_each_one_with_the_nearest_camera(self):
        spots = {68: (100, 100), 69: (300, 100), 88: (104, 96), 97: (302, 110), 98: (900, 900)}
        game = Fake(spots=spots)
        game.ANIMS, game.CAMS, game.NEAR = candy.ANIMS, {1: 68, 2: 69}, candy.NEAR
        out = candy.Game.radar(game)
        self.assertEqual(out["who"]["Candy"], 1)
        self.assertEqual(out["who"]["Cindy"], 2)
        self.assertIsNone(out["who"]["Chester"])
        self.assertIsNone(out["who"]["Penguin"])

    def test_candy2_codes(self):
        A = candy2.A
        game = Fake({(48, A): 150, (49, A): 175, (50, A): 200, (51, A): 12, (71, A): 0},
                    {42 + i: (i, i) for i in range(6)})
        who = candy2.places(game)["who"]
        self.assertEqual(who, {"Candy": 15, "Cindy": "ducto", "Blank": "oficina", "Chester": 12, "Rat": None})

    def test_candy3_phases(self):
        game = Fake({(candy3.RAT, 0): 1, (candy3.RAT, 2): 3, (candy3.CAT, 0): 30, (candy3.PUPPET, 0): 0, (candy3.PUPPET, 2): 0})
        out = candy3.places(game)
        self.assertEqual(out["Rat"], ("asomado", "derecha", True))
        self.assertEqual(out["Cat"], ("acercándose", None, True))
        self.assertEqual(out["Puppet"], ("escondido", None, False))
        game.values[candy3.CAT, 0] = 60
        self.assertEqual(candy3.places(game)["Cat"][0], "ya tiene la cinta")

    def test_remastered_cameras(self):
        B = candyr.B
        values = {(oi, B): v for (_n, oi), v in zip(candyr.CHARACTERS, (5, 100, 0, 13, 1, 9, 2))}
        out = candyr.places(Fake(values, {166: (1, 2), 180: (3, 4)}))
        self.assertEqual(out["cams"], {1: (1, 2), 13: (3, 4)})
        self.assertEqual(list(out["who"].values()), [5, "puerta", None, 13, 1, 9, 2])


if __name__ == "__main__":
    unittest.main()
