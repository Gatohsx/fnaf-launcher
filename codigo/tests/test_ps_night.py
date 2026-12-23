import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ailevels
import pizzeria as ps
import ps_night as pn
from test_pizzeria import BASE, LST, RH, FakeProc


def fake(screen=ps.NIGHT, objects=()):
    proc = FakeProc(screen)
    for slot in range(ailevels.LIST_SIZE):
        proc.put(LST + 8 * slot, bytes(4))
    for slot, (oi, counter, x, y, who, alive) in enumerate(objects):
        obj = 0x100000 + slot * 0x2000
        proc.put(LST + 8 * slot, struct.pack("<I", obj))
        proc.put(obj + ailevels.OI_OFF, struct.pack("<H", oi))
        proc.put(obj + pn.RH_PTR, struct.pack("<I", RH if alive else 0))
        proc.put(obj + ailevels.COUNTER_OFF, struct.pack("<i", ~counter))
        proc.put(obj + pn.X_OFF, struct.pack("<i", x))
        proc.put(obj + pn.Y_OFF, struct.pack("<i", y))
        proc.put(obj + ailevels.VALS_OFF, struct.pack("<I", 0x400))
        proc.put(obj + 0x400, struct.pack("<II", obj + 0x800, ailevels.VALUE_COUNT))
        proc.put(obj + 0x800 + 16 * pn.WHO_VALUE + 8, struct.pack("<i", who))
    return proc


def counter(proc, slot):
    return ~struct.unpack("<i", proc.read(0x100000 + slot * 0x2000 + ailevels.COUNTER_OFF, 4))[0]


def night(proc):
    return pn.Night(ps.Game(proc, BASE))


def obj(oi, value=0, x=0, y=0, who=0, alive=True):
    return (oi, value, x, y, who, alive)


BASICS = (obj(pn.TEMP_OI, 95), obj(pn.AD_OI, 2), obj(pn.AD_READY_OI, 3), obj(pn.NIGHT_OI, 4),
          obj(pn.MONOTONY_OI, 40), obj(pn.SELECTION_OI, 0))


class NightTests(unittest.TestCase):
    def test_nothing_is_written_outside_a_night(self):
        proc = fake(ps.SHOP, BASICS)
        n = night(proc)
        n.cool = n.no_ads = n.frozen = True
        n.step()
        self.assertEqual(counter(proc, 0), 95)
        with self.assertRaises(ailevels.AiError):
            n.scare(2)

    def test_toggles_hold_their_values_and_unfreeze_gives_the_night_back(self):
        proc = fake(objects=BASICS)
        n = night(proc)
        n.cool = n.no_ads = True
        n.set_frozen(True)
        n.step()
        n.step()
        self.assertEqual([counter(proc, i) for i in range(5)], [pn.COOL, 0, 0, 0, 0])
        self.assertEqual(counter(proc, 5), 1)
        n.set_frozen(False)
        self.assertEqual(counter(proc, 3), 4)

    def test_radar_names_the_nearest_room_and_skips_old_entries(self):
        proc = fake(objects=(obj(826, x=100, y=100), obj(837, x=300, y=100), obj(pn.GOT_YOU_OI, x=500, y=100),
                             obj(pn.ENEMY_OI, x=301, y=100, who=4), obj(pn.ENEMY_OI, x=501, y=100, who=2),
                             obj(pn.ENEMY_OI, x=100, y=100, who=0), obj(pn.ENEMY_OI, x=100, y=100, who=5, alive=False)))
        rows = night(proc).radar()
        self.assertEqual(rows, [("Molten Freddy", 0), ("Scrap Baby", 12)])
        self.assertIn("REJILLA IZQ", pn.Night.describe(12))

    def test_scare_and_finish_only_once(self):
        proc = fake(objects=(obj(pn.SCARE_OI), obj(pn.EXIT_OI)))
        n = night(proc)
        n.scare(3)
        n.finish()
        self.assertEqual((counter(proc, 0), counter(proc, 1)), (3, 1))
        with self.assertRaises(ailevels.AiError):
            n.scare(2)
        with self.assertRaises(ailevels.AiError):
            n.finish()

    def test_backup_copies_the_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / "a", Path(tmp) / "b"
            source.mkdir()
            (source / "FNAF6").write_bytes(b"partida")
            pn.backup(source, target)
            self.assertEqual((target / "FNAF6").read_bytes(), b"partida")

    def test_setup_changes_the_save_only_until_the_night_loads(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, note = Path(tmp), Path(tmp) / "respaldo" / "noche_pendiente.json"
            (folder / "FNAF6").write_text("[FNAF6]\nmoney=5\nnight=2\nm5=1\n", encoding="ascii")
            before = (folder / "FNAF6").read_text(encoding="ascii")
            now = [0.0]
            setup = pn.Setup(folder, note, lambda: now[0])
            self.assertEqual(setup.current(), (2, {5}))
            setup.arm(6, {2, 3, 4, 5})
            self.assertEqual(setup.current(), (6, {2, 3, 4, 5}))
            self.assertFalse(setup.step(ps.SHOP))
            self.assertFalse(setup.step(ps.NIGHT))
            self.assertEqual(pn.Setup(folder, note).original["night"], "2")
            now[0] = 2.5
            self.assertTrue(setup.step(ps.NIGHT))
            self.assertEqual((folder / "FNAF6").read_text(encoding="ascii"), before)
            self.assertFalse(note.exists())

    def test_setup_gives_the_save_back_if_the_night_never_opens(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "FNAF6").write_text("[FNAF6]\nnight=1\n", encoding="ascii")
            now = [0.0]
            setup = pn.Setup(folder, folder / "p.json", lambda: now[0])
            setup.arm(4, {2})
            now[0] = 16
            self.assertTrue(setup.step(ps.SHOP))
            self.assertEqual(setup.current(), (1, set()))
            with self.assertRaises(ailevels.AiError):
                setup.arm(9, set())
            setup.keep_night(3)
            self.assertEqual(setup.current()[0], 3)


if __name__ == "__main__":
    unittest.main()
