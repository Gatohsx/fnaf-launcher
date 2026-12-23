import struct
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ailevels as a

LST, OBJ = 0x1000, 0x9000


class FakeProc:
    def __init__(self):
        self.mem = bytearray(0x20000)
        self.write(LST + 8 * 311, struct.pack("<I", OBJ))
        self.write(OBJ, struct.pack("<H", 311))
        self.write(OBJ + a.OI_OFF, struct.pack("<H", a.DEBUG_OI))
        self.write(OBJ + a.COUNTER_OFF, struct.pack("<i", ~0))

    def read(self, addr, n):
        return bytes(self.mem[addr:addr + n])

    def write(self, addr, data):
        self.mem[addr:addr + len(data)] = data
        return True

    def value(self):
        return ~struct.unpack("<i", self.read(OBJ + a.COUNTER_OFF, 4))[0]


class BasuraTests(unittest.TestCase):
    def test_no_confunde_basura_con_un_objeto(self):
        proc = FakeProc()
        junk = OBJ + 0x5000
        proc.write(LST + 8 * 5, struct.pack("<I", junk))
        proc.write(junk + a.OI_OFF, struct.pack("<H", a.DEBUG_OI))
        self.assertEqual(a._by_oi(proc, LST, a.DEBUG_OI), (311, OBJ))


class DebugModeTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.night = mock.patch.object(a, "in_night", return_value=True).start()
        mock.patch.object(a, "_object_list", return_value=LST).start()

    def test_on_and_off_during_a_night(self):
        proc, debug = FakeProc(), a.DebugMode()
        self.assertTrue(debug.step(proc, True))
        self.assertEqual(proc.value(), 1)
        self.assertTrue(debug.step(proc, False))
        self.assertEqual(proc.value(), 0)

    def test_never_writes_outside_a_night(self):
        self.night.return_value = False
        proc = FakeProc()
        self.assertFalse(a.DebugMode().step(proc, True))
        self.assertEqual(proc.value(), 0)

class SummonTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(a, "in_night", return_value=True).start()
        mock.patch.object(a, "_object_list", return_value=LST).start()
        self.proc = FakeProc()
        for handle, oi in enumerate((a.DEEDEE_OI, a.DEEDEE_LEVEL_OI, a.XOR_OI), 1):
            ptr = OBJ + 0x1000 * handle
            self.proc.write(LST + 8 * handle, struct.pack("<I", ptr))
            self.proc.write(ptr, struct.pack("<H", handle))
            self.proc.write(ptr + a.OI_OFF, struct.pack("<H", oi))
            self.proc.write(ptr + a.COUNTER_OFF, struct.pack("<i", ~0))

    def value(self, oi):
        return a._counter_of(self.proc, LST, oi)[1]

    def test_deedee_gets_a_level_and_enters(self):
        a.summon_deedee(self.proc)
        self.assertEqual(self.value(a.DEEDEE_OI), 1)
        self.assertIn(self.value(a.DEEDEE_LEVEL_OI), range(5, 11))
        with self.assertRaises(a.AiError):
            a.summon_deedee(self.proc)

    def test_xor_only_once_and_blocks_deedee(self):
        a.summon_xor(self.proc)
        self.assertEqual(self.value(a.XOR_OI), 2)
        with self.assertRaises(a.AiError):
            a.summon_xor(self.proc)
        with self.assertRaises(a.AiError):
            a.summon_deedee(self.proc)

class DeeDeeWatchTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(a, "in_night", return_value=True).start()

    def visit(self, before, after):
        watch = a.DeeDeeWatch()
        mock.patch.object(watch, "_state", side_effect=[0, 1, 2, 0, 0]).start()
        mock.patch.object(watch, "_snapshot", side_effect=[before, after]).start()
        return [watch.step(None) for _ in range(5)]

    def test_reports_character_and_secret_once(self):
        out = self.visit(([0, 3, 20], {"Lolbit": 0}), ([0, 9, 20], {"Lolbit": 1}))
        self.assertEqual(out, [None, None, None, [(2, 9), ("Lolbit", None)], None])

    def test_reports_nobody(self):
        self.assertEqual(self.visit(([0], {}), ([0], {}))[3], [])

    def test_notice_text(self):
        import trainer_overlay as ov
        self.assertEqual(ov.deedee_text([]), "Dee Dee no puso a nadie")
        self.assertEqual(ov.deedee_text([(1, 7)]), f"Dee Dee puso a {ov.MAIN[0].split(' (')[0]} (7)")
        self.assertEqual(ov.deedee_text([("Lolbit", None)]), "Dee Dee sacó a Lolbit")

class HighLevelsTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.night = mock.patch.object(a, "in_night", return_value=True).start()
        self.set_night = mock.patch.object(a, "set_night").start()
        self.set_level = mock.patch.object(a, "set_level").start()

    def test_applies_high_level_once_the_night_starts(self):
        mock.patch.object(a, "read_night", return_value=[20, 15] + [0] * 48).start()
        high = a.HighLevels()
        high.remember({1: 999, 2: 500, 3: 7})
        for _ in range(high.SETTLE * 2):
            high.step(None)
        self.set_night.assert_called_once_with(None, {1: 999})

    def test_back_in_selector_goes_down_to_20_but_remembers(self):
        mock.patch.object(a, "read_levels", return_value=[999] + [0] * 49).start()
        high = a.HighLevels()
        high.step(None)
        self.night.return_value = False
        high.step(None)
        self.set_level.assert_called_once_with(None, 1, 20)
        self.assertEqual(high.shown([20] + [0] * 49)[0], 999)

    def test_lowering_forgets(self):
        high = a.HighLevels()
        high.remember({1: 999})
        high.remember({1: 20})
        self.assertEqual(high.wanted, {})

class TemperatureTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(a, "in_night", return_value=True).start()
        mock.patch.object(a, "_object_list", return_value=LST).start()
        self.proc = FakeProc()
        self.proc.write(OBJ + a.OI_OFF, struct.pack("<H", a.TEMP_OI))

    def test_write_is_limited_and_read_back(self):
        temp = a.Temperature()
        temp.write(self.proc, 75)
        self.assertEqual(temp.read(self.proc), 75)
        temp.write(self.proc, 5000)
        self.assertEqual(temp.read(self.proc), a.TEMP_MAX)

class OfficeTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.night = mock.patch.object(a, "in_night", return_value=True).start()
        mock.patch.object(a, "_object_list", return_value=LST).start()
        self.proc = FakeProc()
        self.proc.write(OBJ + a.OI_OFF, struct.pack("<H", a.OFFICE_OI))

    def test_writes_the_office_only_during_a_night(self):
        a.set_office(self.proc, "FNaF 4")
        self.assertEqual(self.proc.value(), 3)
        self.night.return_value = False
        with self.assertRaises(a.AiError):
            a.set_office(self.proc, "FNaF 3")
        self.assertEqual(self.proc.value(), 3)


class FaceTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.night = mock.patch.object(a, "in_night", return_value=True).start()
        self.screen = mock.patch.object(a, "screen_of", return_value=a.DEATH_SCREEN).start()
        self.address = mock.patch.object(a, "_face_value", return_value=OBJ).start()
        mock.patch.object(a, "rh_ptr", return_value=0x100).start()
        mock.patch.object(a, "_u32", side_effect=lambda proc, addr: 0x200 if addr == 0x100 else 0).start()
        self.goto = mock.patch.object(a, "_goto").start()
        self.proc = FakeProc()
        self.proc.write(OBJ, bytes(4))

    def stored(self):
        return struct.unpack("<i", self.proc.read(OBJ, 4))[0]

    def test_show_face_writes_its_value_only_during_a_night(self):
        a.show_face(self.proc, "En la puerta")
        self.assertEqual(self.stored(), 1)
        self.night.return_value = False
        with self.assertRaises(a.AiError):
            a.show_face(self.proc, "Grande (monitor)")
        self.assertEqual(self.stored(), 1)

    def test_game_over_face_is_set_once_and_left_to_fade(self):
        face = a.GameOverFace()
        face.arm(0.0)
        face.step(self.proc, 1.0)
        self.assertEqual(self.stored(), 0)
        self.proc.write(OBJ, struct.pack("<i", 250))
        face.step(self.proc, 1.1)
        self.assertEqual(self.stored(), face.VALUE)
        self.assertIsNone(face.deadline)
        self.proc.write(OBJ, struct.pack("<i", 245))
        face.step(self.proc, 1.2)
        self.assertEqual(self.stored(), 245)
        self.goto.assert_not_called()

    def test_game_over_screen_repeats_when_the_face_is_gone(self):
        self.address.return_value = None
        face = a.GameOverFace()
        face.arm(0.0)
        face.step(self.proc, 1.0)
        face.step(self.proc, 3.0)
        self.goto.assert_called_once()
        self.assertEqual(face.tries, 1)

    def test_does_nothing_when_not_armed(self):
        a.GameOverFace().step(self.proc, 1.0)
        self.address.assert_not_called()


class JumpscareTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(a, "in_night", return_value=True).start()
        mock.patch.object(a, "_object_list", return_value=LST).start()
        self.proc = FakeProc()
        self.proc.write(OBJ + a.OI_OFF, struct.pack("<H", a.JUMPSCARE_OI))

    def test_writes_the_number_once(self):
        a.jumpscare(self.proc, 34)
        self.assertEqual(self.proc.value(), 34)
        with self.assertRaises(a.AiError):
            a.jumpscare(self.proc, 1)

    def test_unknown_number(self):
        with self.assertRaises(a.AiError):
            a.jumpscare(self.proc, 99)


if __name__ == "__main__":
    unittest.main()
