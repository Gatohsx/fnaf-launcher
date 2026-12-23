import unittest

import ailevels
import fnaf2
import fnaf2_screen


class Fake:
    def __init__(self, screen=3):
        self._screen, self.counters, self.values, self.went, self.fail = screen, {}, {}, None, False
        self.positions = {}

    def screen(self): return self._screen
    def in_night(self): return self._screen == 3
    def set_counter(self, oi, v):
        if self.fail:
            raise ailevels.AiError("no")
        self.counters[oi] = v
    def counter(self, oi): return self.counters.get(oi, 0)
    def set_value(self, oi, i, v): self.values[(oi, i)] = v
    def value(self, oi, i): return self.values.get((oi, i), 0)
    def goto(self, s): self.went, self._screen = s, s
    def _list(self): return None
    def xy(self, oi, lst=None): return self.positions.get(oi)


class RareTests(unittest.TestCase):
    def test_paper_pals_go_to_the_top(self):
        g = Fake(3)
        fnaf2.egg(g, "paperpals")
        self.assertEqual(g.counters[fnaf2.PAPER_PALS], 20)

    def test_rare_dice_is_pinned_only_when_it_can_work(self):
        g, c = Fake(3), fnaf2.Cheats()
        c.rare = "jj"
        g.counters[fnaf2.VIEWING] = 4
        c.step(g)
        self.assertNotEqual(g.counters.get(fnaf2.RANDOM_IMAGE), 9)
        g.counters[fnaf2.VIEWING] = 0
        c.step(g)
        self.assertEqual(g.counters[fnaf2.RANDOM_IMAGE], 9)
        c.rare = "cams"
        g.counters[fnaf2.VIEWING] = 8
        c.step(g)
        self.assertEqual(g.counters[fnaf2.RANDOM_IMAGE], 3)
        c.rare = None
        g.counters[fnaf2.RANDOM_IMAGE] = 500
        c.step(g)
        self.assertEqual(g.counters[fnaf2.RANDOM_IMAGE], 500)


class NightTests(unittest.TestCase):
    def setUp(self):
        self._backup = fnaf2.backup
        fnaf2.backup = lambda *a, **k: None

    def tearDown(self):
        fnaf2.backup = self._backup

    def test_hours_go_12_1_to_6_and_reset_the_second(self):
        g = Fake()
        g.counters[fnaf2.HOUR] = 12
        self.assertEqual(fnaf2.next_hour(g), 1)
        g.counters[fnaf2.HOUR] = 5
        self.assertEqual(fnaf2.next_hour(g), 6)
        self.assertEqual(g.values[(fnaf2.SECOND, 0)], 0)

    def test_win_night_sets_the_last_hour(self):
        g = Fake()
        fnaf2.win_night(g)
        self.assertEqual(g.counters[fnaf2.HOUR], 6)

    def test_battery_full_changes_with_the_night(self):
        self.assertEqual([fnaf2.battery_full(n) for n in (1, 2, 3, 4, 5, 7)], [7000, 6000, 5000, 4000, 3000, 3000])
        g = Fake()
        g.counters.update({fnaf2.NIGHT: 2, fnaf2.BATTERY: 1500})
        self.assertEqual(fnaf2.battery(g), 25)
        fnaf2.full_battery(g)
        self.assertEqual(g.counters[fnaf2.BATTERY], 6000)

    def test_music_box_percent_and_wind(self):
        g = Fake()
        g.values[(fnaf2.MUSIC, 0)] = 500
        self.assertEqual(fnaf2.music(g), 25)
        fnaf2.wind_music(g)
        self.assertEqual(g.values[(fnaf2.MUSIC, 0)], 2000)

    def test_go_night_sets_the_global_night_number_and_goes_to_what_day(self):
        g = Fake(1)
        fnaf2.go_night(g, 4)
        self.assertEqual((g.counters[fnaf2.NIGHT_NUMBER], g.went), (4, fnaf2.WHAT_DAY))
        with self.assertRaises(ailevels.AiError):
            fnaf2.go_night(g, 7)
        with self.assertRaises(ailevels.AiError):
            fnaf2.go_night(Fake(2), 1)

    def test_eggs_write_what_the_rules_read(self):
        g = Fake()
        fnaf2.egg(g, "golden"); fnaf2.egg(g, "puppet"); fnaf2.egg(g, "dark"); fnaf2.egg(g, "halloween"); fnaf2.egg(g, "plush")
        self.assertEqual(g.counters[178], 10)
        self.assertEqual(g.values[(fnaf2.MUSIC, 0)], 60)
        self.assertEqual((g.counters[fnaf2.BATTERY], g.counters[fnaf2.MONTH], g.counters[fnaf2.DAY]), (1, 10, 31))
        self.assertEqual([g.values[(fnaf2.PLUSH, i)] for i in range(10)], [1] * 10)
        with self.assertRaises(ailevels.AiError):
            fnaf2.egg(Fake(1), "golden")

    def test_secret_screens_only_the_listed_ones(self):
        g = Fake(1)
        with self.assertRaises(ailevels.AiError):
            fnaf2.go_secret(g, 3)
        fnaf2.go_secret(g, 26)
        self.assertEqual(g.went, 26)
        for screen, _name, _what in fnaf2.MINIGAMES:
            fnaf2.go_secret(Fake(1), screen)


class LevelTests(unittest.TestCase):
    def test_ten_animatronics_map_to_the_game_counters(self):
        self.assertEqual(len(fnaf2.ANIMATRONICS), 10)
        self.assertEqual({fnaf2.CUSTOM[n] for n in fnaf2.CUSTOM}, set(range(181, 191)))
        self.assertEqual({oi for _n, oi in fnaf2.ACTIVITY}, {124, 125, 126, 127, 128, 129, 130, 131, 132, 178})

    def test_challenges_match_the_game(self):
        self.assertEqual(len(fnaf2.CHALLENGES), 10)
        self.assertEqual(fnaf2.challenge_levels(9), [20] * 10)
        self.assertEqual(fnaf2.challenge_levels(7), [5] * 10)
        fever = dict(zip([n for n, _a, _b in fnaf2.ANIMATRONICS], fnaf2.challenge_levels(2)))
        self.assertEqual((fever["Old Bonnie"], fever["Toy Bonnie"], fever["Old Foxy"], fever["Mangle"]), (20, 20, 5, 0))

    def test_set_levels_clamps_to_0_20(self):
        g = Fake()
        fnaf2.set_levels(g, [99, -4] + [7] * 8)
        self.assertEqual((g.counters[128], g.counters[129], g.counters[130]), (20, 0, 7))


class CheatTests(unittest.TestCase):
    def test_infinite_flashlight_and_music(self):
        g, c = Fake(), fnaf2.Cheats()
        g.counters.update({fnaf2.NIGHT: 1, fnaf2.BATTERY: 10})
        g.values[(fnaf2.MUSIC, 0)] = 50
        c.flashlight = c.music = True
        c.step(g)
        self.assertEqual((g.counters[fnaf2.BATTERY], g.values[(fnaf2.MUSIC, 0)]), (7000, 2000))

    def test_freeze_zeroes_the_ai_and_gives_it_back(self):
        g, c = Fake(), fnaf2.Cheats()
        g.counters.update({128: 6, 124: 9, fnaf2.PUPPET: 15})
        c.freeze = True
        c.step(g)
        self.assertEqual((g.counters[128], g.counters[124], g.counters[fnaf2.PUPPET]), (0, 0, 0))
        g.counters[128] = 12
        c.step(g)
        c.freeze = False
        c.step(g)
        self.assertEqual((g.counters[128], g.counters[124], g.counters[fnaf2.PUPPET]), (12, 9, 15))

    def test_stop_clock_holds_hour_and_second(self):
        g, c = Fake(), fnaf2.Cheats()
        g.counters[fnaf2.HOUR] = 3
        g.values[(fnaf2.SECOND, 0)] = 30
        c.stop_clock = True
        c.step(g)
        g.counters[fnaf2.HOUR] = 4
        g.values[(fnaf2.SECOND, 0)] = 60
        c.step(g)
        self.assertEqual((g.counters[fnaf2.HOUR], g.values[(fnaf2.SECOND, 0)]), (3, 30))

    def test_hold_reapplies_levels_every_tick_but_not_while_frozen(self):
        g, c = Fake(), fnaf2.Cheats()
        c.hold = [5] * 10
        c.step(g)
        self.assertEqual(g.counters[128], 5)
        g.counters[128] = 1
        c.step(g)
        self.assertEqual(g.counters[128], 5)

    def test_safe_mode_leaves_the_scare_screen(self):
        g, c = Fake(fnaf2.SCARE_EXIT), fnaf2.Cheats()
        c.safe = True
        c.step(g)
        self.assertEqual((g.went, c.saved), (fnaf2.TITLE, 1))
        g2, c2 = Fake(fnaf2.SCARE_EXIT), fnaf2.Cheats()
        c2.step(g2)
        self.assertIsNone(g2.went)

    def test_custom_night_goes_through_its_screen(self):
        g, c = Fake(1), fnaf2.Cheats()
        fnaf2.start_custom(g, c, [20, 0, 1, 2, 3, 4, 5, 6, 7, 8])
        self.assertEqual(g.went, fnaf2.CUSTOM_SCREEN)
        c.step(g)
        self.assertEqual(g.went, fnaf2.CUSTOM_SCREEN)
        c._pending_since -= fnaf2.PENDING_DELAY + 1
        c.step(g)
        self.assertEqual(g.went, fnaf2.WHAT_DAY)
        self.assertEqual([g.counters[fnaf2.CUSTOM[n]] for n, _a, _b in fnaf2.ANIMATRONICS], [20, 0, 1, 2, 3, 4, 5, 6, 7, 8])
        self.assertIsNone(c.pending)

    def test_custom_night_retries_if_the_counters_are_not_there_yet(self):
        g, c = Fake(fnaf2.CUSTOM_SCREEN), fnaf2.Cheats()
        c.pending, c._pending_since = [3] * 10, 0.0
        g.fail = True
        c.step(g)
        self.assertEqual(c.pending, [3] * 10)
        self.assertNotEqual(g.went, fnaf2.WHAT_DAY)


class RadarTests(unittest.TestCase):
    def test_who_is_where(self):
        g = Fake()
        g.positions = {fnaf2.CAMS["09"]: (915, 390), fnaf2.CAMS["08"]: (603, 420), fnaf2.MAP_OBJECT: (727, 499), fnaf2.IN_OFFICE: (668, 612),
                       fnaf2.BODIES["Toy Bonnie"]: (915, 390), fnaf2.BODIES["Old Chica"]: (603, 420),
                       fnaf2.BODIES["Mangle"]: (660, 610), fnaf2.BODIES["Puppet"]: (400, 100)}
        who = fnaf2.places(g)["who"]
        self.assertEqual((who["Toy Bonnie"], who["Old Chica"], who["Mangle"], who["Puppet"]), ("09", "08", "oficina", None))


class PanelTests(unittest.TestCase):
    def view(self, **extra):
        base = dict(hover=None, message="", keys_page=False, waiting=None, keys={}, actions=fnaf2_screen_actions(), stop_clock=False,
                    freeze=False, flashlight=False, music=False, status=None, nights=[(1, "1"), (7, "C")], levels=[0] * 10,
                    radar=None, secret_screens=fnaf2.SECRET_SCREENS, minigames=fnaf2.MINIGAMES, rare=None, rare_list=fnaf2.RARE, challenges=fnaf2.CHALLENGES, hold=False, safe=False, saved=0)
        return {**base, **extra}

    def test_panel_draws_every_page(self):
        for section in ("main", "custom", "secrets", "notes", "minigames", "rare"):
            image, hits = fnaf2_screen.render(self.view(section=section))
            self.assertEqual(image.size, fnaf2_screen.SIZE)
            self.assertTrue(hits)

    def test_main_page_with_a_night_and_radar(self):
        radar = {"origin": (727, 499), "cams": {"08": (603, 420), "05": (608, 651)}, "who": {"Toy Bonnie": "08", "Mangle": "oficina", "Puppet": None}}
        status = {"hour": 12, "night": 3, "battery": 15, "music": 10}
        image, hits = fnaf2_screen.render(self.view(section="main", status=status, radar=radar))
        self.assertEqual(image.size, fnaf2_screen.SIZE)
        self.assertTrue(any(action == ("section", "custom") for _box, action in hits))

    def test_pill_draws(self):
        self.assertEqual(fnaf2_screen.pill({"hover": True}).size, (210, 46))


def fnaf2_screen_actions():
    import fnaf2_overlay
    return fnaf2_overlay.ACTIONS


if __name__ == "__main__":
    unittest.main()
