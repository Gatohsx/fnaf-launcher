import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import i18n
import pizzeria as ps
import ps_night
import ps_screen as sc

SAME = {"Completion", "Mediocrity", "Blacklisted", "Bankruptcy", "Insanity", "Ballpit", "Ballpit deluxe", "Candy Cadet",
        "Ladder Castle", "Rocket Riders", "Prize King", "Gravity Vortex", "Midnight Motorist", "Fruity Maze"}


class TranslationTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("es")

    def test_menus_and_lists_are_translated(self):
        texts = [name for items in sc.LISTS.values() for name, *_ in items] + [name for name, _ in ps.PLACES]
        texts += [text for menu in sc.MENUS.values() for _, text in menu] + list(sc.TAB_NAMES.values())
        texts += [text for _, text in sc.TOGGLES + sc.RESCUE_TOGGLES + sc.OFFICE_TOGGLES] + list(ps_night.ROOM_NOTES.values())
        i18n.set_language("en")
        import re
        missing = [t for t in texts if t not in SAME and t not in i18n.TEXTS
                   and re.sub(r"\d+", "#", t) not in i18n.TEXTS]
        self.assertEqual(missing, [])

    def test_radar_and_screen_follow_the_language(self):
        i18n.set_language("en")
        self.assertEqual(ps_night.Night.describe(12), "room 12 (LEFT GRATE!)")
        self.assertEqual(sc.up("Jugar esta noche >"), "PLAY THIS NIGHT >")
        self.assertEqual(i18n.tr("Ahora tienes $912124"), "You now have $912124")


if __name__ == "__main__":
    unittest.main()
