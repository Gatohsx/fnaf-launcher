import struct
import unittest
from pathlib import Path

import ailevels
import i18n
import irt
import irt_art
import irt_overlay
import irt_screen


class Memory:
    BASE = 0x20000000

    def __init__(self):
        self.data = bytearray(1 << 20)

    def read(self, addr, n):
        at = addr - self.BASE
        return bytes(self.data[at:at + n]) if 0 <= at and at + n <= len(self.data) else None

    def write(self, addr, raw):
        at = addr - self.BASE
        if not 0 <= at <= len(self.data) - len(raw):
            return False
        self.data[at:at + len(raw)] = raw
        return True

    def put(self, addr, fmt, *values):
        self.write(addr, struct.pack(fmt, *values))


NIGHT, HUB, AREAS, ITEMS = (Memory.BASE + n for n in (0x1000, 0x2000, 0x3000, 0x4000))


class FakeGame(irt.Game):

    def __init__(self, scene=irt.NIGHT):
        self.proc, self.base, self.player = Memory(), Memory.BASE, Memory.BASE
        self.originals, self.where, self.loaded, self.ready, self.rate, self.chosen = {}, scene, [], True, 1.0, None
        self._nights, self._scanning = (0, []), False
        self.proc.put(NIGHT + 0xA8, "<ii", 400, 1000)
        for i, (_n, off) in enumerate(irt.CHARS):
            self.proc.put(NIGHT + off, "<Q", NIGHT + 0x400 + i * 0x100)
        self.proc.put(HUB + 0x28, "<Q", HUB + 0x200)
        self.proc.put(HUB + 0x220, "<Q", AREAS)
        self.proc.put(AREAS + 0x10, "<Qi", ITEMS, 0)
        self.proc.put(ITEMS + 0x18, "<i", 4)

    def scene(self): return self.where
    def night(self): return NIGHT if self.where in (irt.NIGHT, irt.FINALE) else None
    def hub(self): return HUB if self.where == irt.HUB else None
    def speed(self): return self.rate
    def set_speed(self, value): self.rate = value
    def attack_classes(self): return []
    def nights_ready(self): return self.ready
    def choose_night(self, index): self.chosen = index

    def load(self, scene):
        self.loaded.append(scene)
        self.where = scene


class Clock(unittest.TestCase):
    def test_power_uses_the_full_battery_of_each_night(self):
        g, c = FakeGame(), irt.Cheats()
        c.power = True
        c.step(g)
        self.assertEqual(g.i(NIGHT + 0xA8), 1000)
        g.proc.put(NIGHT + 0xA8, "<ii", 5, 36000)
        c.step(g)
        self.assertEqual(g.i(NIGHT + 0xA8), 36000)

    def test_stopped_clock_holds_the_hour_and_never_five(self):
        for start, held in ((2, 2), (5, 4)):
            g, c = FakeGame(), irt.Cheats()
            g.proc.put(NIGHT + 0x8C, "<i", start)
            c.stop_clock = True
            c.step(g)
            g.proc.put(NIGHT + 0x8C, "<i", start + 1 if start < 5 else 5)
            c.step(g)
            self.assertEqual(irt.hour(g), held)

    def test_next_hour_runs_fast_and_safe_then_goes_back(self):
        g, c = FakeGame(), irt.Cheats()
        irt.set_levels(g, [3, 4, 5, 6, 7])
        c.next_hour(g)
        c.step(g)
        self.assertEqual((g.rate, irt.levels(g)), (100, [0] * 5))
        g.proc.put(NIGHT + 0x8C, "<i", 1)
        c.step(g)
        c.step(g)
        self.assertEqual((c.target, g.rate, irt.levels(g)), (None, 1, [3, 4, 5, 6, 7]))

    def test_paused_game_is_not_unpaused(self):
        g, c = FakeGame(), irt.Cheats()
        c.speed, g.rate = 4, 0.0
        c.step(g)
        self.assertEqual(g.rate, 0.0)

    def test_speed_goes_back_to_normal_outside(self):
        g, c = FakeGame(), irt.Cheats()
        c.speed = 4
        c.step(g)
        self.assertEqual(g.rate, 4)
        g.where = irt.TITLE
        c.step(g)
        self.assertEqual(g.rate, 1)


class Ai(unittest.TestCase):
    def test_hold_and_freeze(self):
        g, c = FakeGame(), irt.Cheats()
        c.hold = [1, 2, 3, 4, 5]
        c.step(g)
        self.assertEqual(irt.levels(g), [1, 2, 3, 4, 5])
        c.freeze = True
        c.step(g)
        self.assertEqual(irt.levels(g), [0] * 5)
        c.freeze = False
        c.step(g)
        self.assertEqual(irt.levels(g), [1, 2, 3, 4, 5])

    def test_levels_are_clamped(self):
        g = FakeGame()
        irt.set_levels(g, [99, -4, 20, 0, 7])
        self.assertEqual(irt.levels(g), [20, 0, 20, 0, 7])

    def test_needs_a_night(self):
        g = FakeGame(irt.HUB)
        for call in (irt.hour, irt.levels, irt.win, irt.places):
            with self.assertRaises(ailevels.AiError):
                call(g)


class Shield(unittest.TestCase):
    def test_attack_becomes_waiting_and_comes_back(self):
        g = FakeGame()
        k = Memory.BASE + 0x8000
        g.proc.put(k + 0x1D8, "<QQ", Memory.BASE + 0x111, 1)
        g.proc.put(k + 0x1E8, "<QQ", Memory.BASE + 0x222, 2)
        irt.disarm(g, k)
        irt.disarm(g, k)
        self.assertEqual(g.q(k + 0x1E8), Memory.BASE + 0x111)
        irt.unshield(g)
        self.assertEqual((g.q(k + 0x1E8), g.q(k + 0x1F0)), (Memory.BASE + 0x222, 2))


class Hide(unittest.TestCase):
    def test_invisible_keeps_one_safe_area_and_undoes_it(self):
        g, c = FakeGame(irt.HUB), irt.Cheats()
        c.blind = True
        c.step(g)
        self.assertEqual(g.i(AREAS + 0x18), 1)
        g.proc.put(ITEMS + 0x28, "<Q", 77)
        g.proc.put(AREAS + 0x18, "<i", 2)
        c.blind = False
        c.step(g)
        self.assertEqual((g.i(AREAS + 0x18), g.q(ITEMS + 0x20)), (1, 77))

    def test_real_areas_are_not_removed(self):
        g, c = FakeGame(irt.HUB), irt.Cheats()
        g.proc.put(ITEMS + 0x20, "<Q", 55)
        g.proc.put(AREAS + 0x18, "<i", 1)
        c.blind = True
        c.step(g)
        c.blind = False
        c.step(g)
        self.assertEqual((g.i(AREAS + 0x18), g.q(ITEMS + 0x20)), (1, 55))

    def test_list_without_room_is_left_alone(self):
        g = FakeGame(irt.HUB)
        g.proc.put(ITEMS + 0x18, "<i", 0)
        g.hide(True)
        self.assertEqual(g.i(AREAS + 0x18), 0)


class Jumps(unittest.TestCase):
    def test_night_goes_through_the_pizzeria(self):
        g, c = FakeGame(irt.TITLE), irt.Cheats()
        c.go_night(g, 9)
        self.assertEqual(g.loaded, [irt.HUB])
        c.step(g)
        self.assertIsNone(g.chosen)
        c.jump["seen"] -= 5
        c.step(g)
        self.assertEqual((g.chosen, g.loaded[-1], c.jump), (9, "ShowNight", None))

    def test_jump_gives_up_after_a_while(self):
        g, c = FakeGame(irt.HUB), irt.Cheats()
        g.ready = False
        c.go_night(g, 1)
        c.jump["at"] -= 100
        c.step(g)
        self.assertIsNone(c.jump)
        self.assertTrue(c.news)

    def test_load_refuses_the_start_up_screens(self):
        g = FakeGame("Boot")
        g._instance = lambda slot: None
        with self.assertRaises(ailevels.AiError):
            irt.Game.load(g, irt.HUB)


class Rares(unittest.TestCase):
    def game(self):
        g = FakeGame()
        for rva, factory, _forced in irt.RARES:
            g.base = Memory.BASE - 0x2E0000
            g.proc.write(g.base + rva, bytes.fromhex(factory))
        return g

    def read(self, g, column):
        return all(g.proc.read(g.base + r[0], len(r[column]) // 2) == bytes.fromhex(r[column]) for r in irt.RARES)

    def test_forced_and_back(self):
        g, c = self.game(), irt.Cheats()
        c.rare = True
        c.step(g)
        self.assertTrue(self.read(g, 2))
        c.release(g)
        self.assertTrue(self.read(g, 1))

    def test_unknown_bytes_are_not_touched(self):
        g, c = self.game(), irt.Cheats()
        g.proc.write(g.base + irt.RARES[0][0], bytes(6))
        c.rare = True
        c.step(g)
        self.assertFalse(c.rare)
        self.assertTrue(c.news)
        self.assertEqual(g.proc.read(g.base + irt.RARES[0][0], 6), bytes(6))


class EmptyNight(unittest.TestCase):
    def test_the_empty_seventh_night_plays_the_last_one(self):
        g = FakeGame(irt.HUB)
        nights = [Memory.BASE + 0x5000 + i * 0x100 for i in range(14)]
        for i, night in enumerate(nights):
            g.proc.put(night + 0x30, "<Q", 0 if i == 6 else 1)
        save = Memory.BASE + 0x8000
        g._nights, g.save = (HUB, nights), lambda: save
        for index, expected in ((6, 13), (2, 2)):
            irt.Game.choose_night(g, index)
            self.assertEqual(g.q(save + 0xE0), nights[expected])


class Names(unittest.TestCase):
    def test_unity_preference_names(self):
        self.assertEqual(irt.pref_name("UnlockedDebug"), "UnlockedDebug_h2506047557")
        self.assertEqual(irt.pref_name("volume"), "volume_h1979345773")

    def test_every_night_and_scene_has_a_picture(self):
        for index, _label in irt.NIGHTS + irt.CHALLENGES:
            self.assertTrue(f"n{index}" in irt_art.PIECES or index == 11)
        for i in range(len(irt.SCENES)):
            self.assertIn(f"s{i}", irt_art.PIECES)

    def test_decode_sizes(self):
        self.assertEqual(irt_art.decode(bytes(6 * 5 * 3), 6, 5, irt_art.RGB).size, (6, 5))
        self.assertEqual(irt_art.decode(bytes(4 * 8), 6, 5, irt_art.DXT1).size, (6, 5))
        self.assertEqual(irt_art.load(Path("no/existe.exe")), ({}, {}))


class Panel(unittest.TestCase):
    def view(self, **more):
        return {"hover": None, "message": "", "section": "main", "waiting": None, "keys": {"hour": "F5"}, "actions": irt_overlay.ACTIONS,
                "power": True, "stop_clock": False, "freeze": False, "safe": True, "blind": False, "rare": True, "demo": True, "skipping": False, "speed": 2,
                "speeds": irt.SPEEDS, "status": {"hour": 3, "power": 64, "levels": [5, 8, 3, 10, 0], "places": ["1B", "1B", "RIGHT", "9", None],
                                                 "name": "Noche 4"},
                "where": "", "levels": [5, 10, 20, 0, 0], "hold": False, "nights": irt.NIGHTS, "challenges": irt.CHALLENGES,
                "scenes": irt.SCENES, "debug": False,
                "progress": {"night": 7, "cash": 99999999, "six": True, "areas": 3, "papers": 11, "cutscenes": 1, "challenges": 2}, **more}

    def tearDown(self):
        i18n.set_language("es")

    def test_all_pages_draw_in_every_language_without_the_game_files(self):
        irt_screen.set_art({}, {})
        for lang in ("es", "en", "pt", "fr"):
            i18n.set_language(lang)
            for page in irt_screen.PAGES:
                for status in (self.view()["status"], None):
                    image, hits = irt_screen.render(self.view(section=page, status=status))
                    self.assertEqual(image.size, irt_screen.SIZE)
                    for (x0, y0, x1, y1), _action in hits:
                        self.assertTrue(0 <= x0 < x1 <= 900 and 0 <= y0 < y1 <= 600)

    def test_buttons_do_not_overlap(self):
        for page in irt_screen.PAGES:
            _image, hits = irt_screen.render(self.view(section=page))
            boxes = [box for box, _action in hits]
            for i, a in enumerate(boxes):
                for b in boxes[i + 1:]:
                    self.assertFalse(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3], (page, a, b))

    def test_every_text_is_translated(self):
        i18n.set_language("en")
        same = {"6 AM", "20/20/20/20", "Intro"}
        texts = [label for _k, label in irt_overlay.ACTIONS + irt.NIGHTS + irt.CHALLENGES + irt.SCENES]
        texts += [*irt_overlay.SAID.values(), *irt_overlay.LABELS.values(), *irt_screen.TIPS.values(), *(a[1] for a in irt_screen.APPS)]
        texts += ["Abre una noche para ver a los animatrónicos.", "Abriendo la noche: pasa un momento por la pizzería."]
        for text in texts:
            if text not in same:
                self.assertNotEqual(i18n.tr(text), text)
                self.assertNotRegex(i18n.tr(text), r"\b(noche|pizzería|juego|para|una)\b")


if __name__ == "__main__":
    unittest.main()
