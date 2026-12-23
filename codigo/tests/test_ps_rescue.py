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
import ps_rescue as pr
from test_pizzeria import BASE
from test_ps_night import counter, fake, obj


class RescueTests(unittest.TestCase):
    OBJECTS = (obj(pr.AGGRESSION_OI, 800), obj(pr.CHARGE_OI, 0), obj(pr.SHOCKS_OI, 5), obj(pr.SCARE_OI),
               obj(pr.EARNED_OI, 500))

    def test_calm_and_shock_hold_only_inside_a_rescue(self):
        proc = fake(pr.SALVAGE_SCREEN, self.OBJECTS)
        rescue = pr.Rescue(ps.Game(proc, BASE))
        self.assertEqual(rescue.meter(), (800, 500))
        rescue.calm = rescue.shock = True
        rescue.step()
        self.assertEqual([counter(proc, i) for i in range(3)], [0, pr.FULL_CHARGE, 0])
        outside = fake(ps.SHOP, self.OBJECTS)
        other = pr.Rescue(ps.Game(outside, BASE))
        other.calm = True
        other.step()
        self.assertEqual(counter(outside, 0), 800)
        with self.assertRaises(ailevels.AiError):
            other.meter()

    def test_office_tricks_only_in_blueprint(self):
        objects = tuple(obj(oi, 1) for oi in (204, 205, 206, 207, 208))
        proc = fake(ps.BLUEPRINT, objects)
        office = pr.Office(ps.Game(proc, BASE))
        office.no_risk = office.perfect = True
        office.step()
        self.assertEqual([counter(proc, i) for i in range(5)], [pr.PERFECT] * 4 + [pr.NO_RISK])

    def test_lawsuits_in_the_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            save = Path(tmp) / "FNAF6"
            save.write_text("[FNAF6]\nmoney=100\n", encoding="ascii")
            pr.prepare_lawsuit(7, save)
            self.assertEqual([pn.read_key(save, k) for k in ("maxsuits", "suit1", "status1")], ["1", "7", "0"])
            pr.clear_lawsuits(save)
            self.assertEqual(pn.read_key(save, "maxsuits"), "0")
            with self.assertRaises(ailevels.AiError):
                pr.prepare_lawsuit(11, save)

    def test_save_helpers(self):
        with tempfile.TemporaryDirectory() as tmp:
            save = Path(tmp) / "FNAF6"
            save.write_text("[FNAF6]\nnight=1\nm3=1\n", encoding="ascii")
            pr.prepare_rescue(2, save)
            pr.buy_upgrades(save)
            self.assertEqual([pn.read_key(save, k) for k in ("night", "m3", "printer", "hispeed", "handyman")],
                             ["2", "0", "1", "1", "1"])
            with self.assertRaises(ailevels.AiError):
                pr.prepare_rescue(9, save)


if __name__ == "__main__":
    unittest.main()
