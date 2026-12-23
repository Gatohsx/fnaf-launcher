import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ailevels
import pizzeria as ps

BASE, RH, APP, TABLE, LST = 0x400000, 0x10000, 0x20000, 0x30000, 0x40000


class FakeProc:
    def __init__(self, screen: int):
        self.mem = {}
        self.put(BASE, b"MZ")
        for addr, value in ((BASE + ps.RH_OFF, RH), (RH + ailevels.APP_OFF, APP), (RH + ailevels.QUIT_OFF, 0),
                            (APP + ailevels.SCREEN_OFF, screen), (APP + ailevels.HANDLES_OFF, TABLE),
                            (RH + ailevels.LIST_OFF, LST)):
            self.put(addr, struct.pack("<I", value))
        self.handles = list(range(ps.SCREENS))[::-1]
        self.put(TABLE, struct.pack(f"<{ps.SCREENS}H", *self.handles))
        for slot, (oi, value) in enumerate(((ps.MONEY_OI, 500), (ps.SHOWN_MONEY_OI, 500), (ps.BONUS_OIS[0], 25000))):
            obj = 0x50000 + slot * 0x1000
            self.put(LST + 8 * slot, struct.pack("<I", obj))
            self.put(obj, struct.pack("<H", slot))
            self.put(obj + ailevels.OI_OFF, struct.pack("<H", oi))
            self.put(obj + ailevels.COUNTER_OFF, struct.pack("<i", ~value))

    def put(self, addr, data):
        for i, byte in enumerate(data):
            self.mem[addr + i] = byte

    def read(self, addr, size):
        if any(addr + i not in self.mem for i in range(size)):
            return None
        return bytes(self.mem[addr + i] for i in range(size))

    def write(self, addr, data):
        self.put(addr, data)
        return True


class GameTests(unittest.TestCase):
    def test_goto_writes_the_internal_number(self):
        proc = FakeProc(ps.TITLE)
        ps.Game(proc, BASE).goto(53)
        self.assertEqual(ailevels._u32(proc, RH + ailevels.QUIT_PARAM), proc.handles.index(53))
        self.assertEqual(ailevels._u32(proc, RH + ailevels.QUIT_OFF), ailevels.GOTO_SCREEN)

    def test_money_only_in_the_shop_and_capped(self):
        with self.assertRaises(ailevels.AiError):
            ps.Game(FakeProc(ps.TITLE), BASE).add_money(100)
        game = ps.Game(FakeProc(ps.SHOP), BASE)
        self.assertEqual(game.add_money(1000), 1500)
        self.assertEqual(game.add_money(10 ** 8), ps.MONEY_MAX)


    def test_bonus_is_cleared_and_counters_can_be_set(self):
        proc = FakeProc(ps.BLUEPRINT)
        game = ps.Game(proc, BASE)
        game.clear_bonus()
        self.assertEqual(ailevels._counter_of(proc, LST, ps.BONUS_OIS[0])[1], 0)
        game.set_counter(ps.MONEY_OI, 7)
        self.assertEqual(ailevels._counter_of(proc, LST, ps.MONEY_OI)[1], 7)

    def test_scene_lists_point_to_real_screens(self):
        for entry in ps.ENDINGS + ps.SCENES + ps.MINIGAMES + ps.SECRETS:
            self.assertTrue(0 <= entry[1] < ps.SCREENS, entry)


class ShieldTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "FNAF6").write_bytes(b"money=500")
        self.now = 0.0
        self.shield = ps.SaveShield(self.root, self.root / "copia", clock=lambda: self.now)

    def test_restores_after_the_scene(self):
        self.shield.arm(53)
        self.assertFalse(self.shield.step(ps.TITLE))
        self.shield.step(53)
        (self.root / "FNAF6").write_bytes(b"money=0")
        (self.root / "CERT").write_bytes(b"com=1")
        self.shield.arm(24)
        self.shield.step(24)
        self.assertFalse(self.shield.step(ps.TITLE))
        self.now += ps.SaveShield.SETTLE
        self.assertTrue(self.shield.step(ps.TITLE))
        self.assertEqual((self.root / "FNAF6").read_bytes(), b"money=500")
        self.assertFalse((self.root / "CERT").exists())

    def test_keep_and_failed_jump_leave_files_alone(self):
        self.shield.arm(53)
        self.shield.drop()
        self.assertFalse(self.shield.restore())
        self.shield.arm(53)
        self.now += ps.SaveShield.GIVE_UP + 1
        (self.root / "FNAF6").write_bytes(b"money=900")
        self.shield.step(ps.SHOP)
        self.assertFalse(self.shield.pending)
        self.assertEqual((self.root / "FNAF6").read_bytes(), b"money=900")


if __name__ == "__main__":
    unittest.main()
