import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import world_walls as ww


class EscapeTests(unittest.TestCase):
    def setUp(self):
        ring = [(x, y, x + 50, y + 50) for x in range(400, 650, 50) for y in range(400, 650, 50) if (x, y) != (500, 500)]
        self.walls = ww.Walls(ring + [(0, 0, 50, 50), (1000, 1000, 1050, 1050)])

    def test_free_spot_is_left_alone(self):
        self.assertIsNone(self.walls.escape(200, 200))

    def test_inside_a_wall_goes_out_to_open_ground(self):
        x, y = self.walls.escape(420, 525)
        self.assertFalse(self.walls.stuck(x, y))
        self.assertTrue(x < 400, "debe salir por el lado más cercano, no al hueco encerrado")


if __name__ == "__main__":
    unittest.main()
