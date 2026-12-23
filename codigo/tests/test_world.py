import unittest

import world as w


class WorldTests(unittest.TestCase):
    def test_unlock_gives_all_characters_at_the_level(self):
        keys = w.unlock("1have=1\r\n1lv=3\r\n", 99)
        self.assertEqual(keys["48have"], "1")
        self.assertEqual(keys["1lv"], "99")
        self.assertNotIn("1have", keys)
        self.assertEqual(len([k for k in keys if k.endswith("lv")]), w.CHARACTERS)

    def test_enemy_tables_have_unique_numbers(self):
        for table in (w.NORMAL, w.BOSSES, w.CAST):
            numbers = [n for _name, n in table]
            self.assertEqual(len(numbers), len(set(numbers)))
        self.assertIn(("Chica's Magic Rainbow", w.RAINBOW_FIGHT), w.BOSSES)

    def test_camera_patch_values_fit_the_expected_bytes(self):
        for _va, expected, skip, _value in w.CODE_LIMITS:
            self.assertEqual(len(expected) // 2 - skip, 4)


if __name__ == "__main__":
    unittest.main()
