import tempfile
import unittest
from pathlib import Path

import roster


class RosterTests(unittest.TestCase):
    def test_defaults_when_missing(self):
        s = roster.load_secrets(Path(tempfile.mkdtemp()) / "nada.json")
        self.assertEqual(len(s), roster.SECRET_SLOTS)
        self.assertEqual(len(roster.MAIN), 50)
        self.assertIn("Plushtrap", s)

    def test_save_and_load(self):
        p = Path(tempfile.mkdtemp()) / "r.json"
        roster.save_secrets(["A", " B ", "", "", "", "", "sobra"], p)
        self.assertEqual(roster.load_secrets(p), ["A", "B", "", "", "", ""])

    def test_corrupt_file_falls_back(self):
        p = Path(tempfile.mkdtemp()) / "r.json"
        p.write_text("{no json", encoding="utf-8")
        self.assertIn("Lolbit", roster.load_secrets(p))

    def test_filter(self):
        r = roster.filter_names("nightmare")
        self.assertTrue(r and all("nightmare" in n.lower() for _i, n in r))
        self.assertEqual(roster.filter_names("zzzz"), [])
        self.assertEqual(len(roster.filter_names("")), 50)


class LolbitGuardTests(unittest.TestCase):
    def run_guard(self, v4, v5, night=True):
        import struct
        from unittest import mock
        import ailevels as A
        writes = []

        class Fake:
            def read(self, addr, n):
                return struct.pack("<I", {0x1048: v4, 0x1058: v5}.get(addr, 0))

            def write(self, addr, data):
                writes.append(addr)
                return True

        with mock.patch.object(A, "_values", return_value=0x1000), mock.patch.object(A, "in_night", return_value=night):
            return A.LolbitGuard().step(Fake()), writes

    def test_resets_before_last_letter(self):
        done, writes = self.run_guard(1, 3)
        self.assertTrue(done)
        self.assertEqual(len(writes), 4)

    def test_leaves_other_states_alone(self):
        for args in ((1, 2), (0, 3), (1, 3, False)):
            self.assertEqual(self.run_guard(*args), (False, []))


class NightMapTests(unittest.TestCase):
    def test_every_night_slot_once(self):
        import ailevels as A
        self.assertEqual(sorted(A.NIGHT_OF_CARD), list(A.NIGHT_SLOTS))


class MinireenasTests(unittest.TestCase):
    def run_with(self, action, state=0, fade=0):
        import struct
        from unittest import mock
        import ailevels as A
        writes, opacity = [], []

        class Fake:
            def read(self, addr, n):
                return struct.pack("<I", {0x1008: state, 0x1038: fade}.get(addr, 0))

            def write(self, addr, data):
                writes.append((addr, struct.unpack("<i", data)[0]))
                return True

        with mock.patch.object(A, "_values", return_value=0x1000), mock.patch.object(A, "in_night", return_value=True),                 mock.patch.object(A, "set_opacity", lambda p, h, v: opacity.append(v)):
            result = action(A, Fake())
        return result, writes, opacity

    def test_guard_only_acts_when_almost_gone(self):
        step = lambda A, p: A.MinireenasGuard().step(p)
        self.assertEqual(self.run_with(step, 3, 220), (True, [(0x1008, 0), (0x1028, 0), (0x1038, 0)], [0]))
        for state, fade in ((2, 0), (3, 100), (0, 220)):
            self.assertEqual(self.run_with(step, state, fade), (False, [], []))

    def test_summon_makes_them_solid_again(self):
        _, writes, opacity = self.run_with(lambda A, p: A.summon_minireenas(p))
        self.assertEqual((writes, opacity), ([(0x1038, 0), (0x1008, 1)], [255]))


class SecretCounterTests(unittest.TestCase):
    def writes(self, value, body=0):
        import struct
        from unittest import mock
        import ailevels as A
        out = []

        class Fake:
            def read(self, addr, n):
                if addr == 0x2000 + A.COUNTER_OFF:
                    return struct.pack("<i", ~value)
                return struct.pack("<I", body if addr == 0x100 + 8 * A.BONNET_BODY else 0x2000)

            def write(self, addr, data):
                out.append(~struct.unpack("<i", data)[0])
                return True

        with mock.patch.object(A, "_object_list", return_value=0x100), mock.patch.object(A, "in_night", return_value=True):
            A.summon_counter(Fake(), "Bonnet")
        return out

    def test_rest_and_again(self):
        self.assertEqual(self.writes(0), [1])
        self.assertEqual(self.writes(2), [0, 1])

    def test_refuses_when_busy_or_strange(self):
        import ailevels as A
        for value, body in ((1, 0), (2, 0x3000), (500, 0)):
            with self.assertRaises(A.AiError):
                self.writes(value, body)


class ChicaGuardTests(unittest.TestCase):
    def test_stops_her_only_while_retreating_near_rest(self):
        import struct
        from unittest import mock
        import ailevels as A
        counter, lower, upper = 0x2000, 0x3000, 0x4000
        mem = {0x100 + 8 * 403: counter, 0x100 + 8 * 207: lower, 0x100 + 8 * 208: upper,
               counter + A.COUNTER_OFF: ~1}
        for off in A.Y_OFFS:
            mem[lower + off], mem[upper + off] = 1083, -710

        class Fake:
            def read(self, addr, n):
                return struct.pack("<i", mem.get(addr, 0))

            def write(self, addr, data):
                mem[addr] = struct.unpack("<i", data)[0]
                return True

        guard, proc = A.ChicaGuard(), Fake()
        with mock.patch.object(A, "_object_list", return_value=0x100), mock.patch.object(A, "in_night", return_value=True):
            for y, acts in ((1080, False), (1040, False), (900, False), (950, False), (1035, True)):
                mem[lower + 84] = y
                self.assertEqual(guard.step(proc), acts, y)
        self.assertEqual(~mem[counter + A.COUNTER_OFF], 0)
        self.assertEqual(mem[lower + 84], 1083)


class PlushtrapGuardTests(unittest.TestCase):
    def test_sends_him_away_only_when_the_game_did_not(self):
        import struct
        from unittest import mock
        import ailevels as A
        counter, body, meter = 0x2000, 0x3000, 0x4000
        mem = {0x100 + 8 * 182: counter, 0x100 + 8 * 361: body, counter + A.COUNTER_OFF: ~1}

        class Fake:
            def read(self, addr, n):
                return struct.pack("<i", mem.get(addr, 0))[:n]

            def write(self, addr, data):
                mem[addr] = int.from_bytes(data, "little", signed=len(data) == 4)
                return True

        guard, proc = A.PlushtrapGuard(), Fake()
        mem[body + A.ANIM_OFF] = 13
        with mock.patch.object(A, "_object_list", return_value=0x100), \
                mock.patch.object(A, "_values", return_value=meter), mock.patch.object(A, "in_night", return_value=True):
            for seen, acts in ((0, False), (101, False), (130, True), (130, False)):
                mem[meter + 8] = seen
                self.assertEqual(guard.step(proc), acts, seen)
        self.assertEqual(mem[body + A.ANIM_OFF], 14)
        self.assertEqual(~mem[counter + A.COUNTER_OFF], 2)


class SecretPointsTests(unittest.TestCase):
    def test_pays_each_secret_once_per_night(self):
        import struct
        from unittest import mock
        import ailevels as A
        score = 0x2000
        mem = {0x100 + 8 * A.SCORE_COUNTER: score, score + A.COUNTER_OFF: ~0}

        class Fake:
            def read(self, addr, n):
                return struct.pack("<i", mem.get(addr, 0))

            def write(self, addr, data):
                mem[addr] = struct.unpack("<i", data)[0]
                return True

        points, proc = A.SecretPoints(), Fake()
        with mock.patch.object(A, "_object_list", return_value=0x100),                 mock.patch.object(A, "in_night", return_value=True) as night:
            self.assertEqual(points.award(proc, "Bonnet"), 100)
            self.assertIsNone(points.award(proc, "Bonnet"))
            self.assertEqual(points.award(proc, "Lolbit"), 200)
            night.return_value = False
            points.step(proc)
            night.return_value = True
            self.assertEqual(points.award(proc, "Bonnet"), 300)


class SceneTests(unittest.TestCase):
    def test_jumps_only_from_the_selector(self):
        import struct
        from unittest import mock
        import ailevels as A
        rh, app, table = 0x1000, 0x2000, 0x3000
        handles = (1, 2, 3, 4, 5, 6, 7, 9, 0, 8, 11, 12, 10, 13, 14, 15)
        mem = {0x10: rh, rh + A.APP_OFF: app, app + A.HANDLES_OFF: table, app + A.SCREEN_OFF: 2}

        class Fake:
            def read(self, addr, n):
                return struct.pack("<16H", *handles) if addr == table else struct.pack("<i", mem.get(addr, 0))

            def write(self, addr, data):
                mem[addr] = struct.unpack("<i", data)[0]
                return True

        with mock.patch.object(A, "rh_ptr", return_value=0x10):
            with self.assertRaises(A.AiError):
                A.play_scene(Fake(), 8)
            self.assertNotIn(rh + A.QUIT_OFF, mem)
            mem[app + A.SCREEN_OFF] = 1
            A.play_scene(Fake(), 8)
        self.assertEqual((mem[rh + A.QUIT_OFF], mem[rh + A.QUIT_PARAM]), (3, 9))


class AiMapTests(unittest.TestCase):
    def test_card_to_obj_is_a_permutation(self):
        import ailevels
        self.assertEqual(sorted(ailevels.CARD_TO_OBJ), list(range(50)))
        self.assertEqual(ailevels.CARD_TO_OBJ[49], 40)
        self.assertEqual(ailevels.CARD_TO_OBJ[31], 41)
