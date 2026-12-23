import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import savedit
import ucn_save as u

SAMPLE = b"[CN]\r\nadjust=1\r\nch0=1\r\nhs=50\r\ni1=2\r\ni2=1\r\n"


class UcnTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "CN").write_bytes(SAMPLE)
        self.bk = self.dir / "bk"

    def tearDown(self):
        self.tmp.cleanup()

    def test_read(self):
        s = u.UcnSave(self.dir)
        self.assertEqual(s.high_score(), 50)
        self.assertEqual(s.owned_items(), {1: 2, 2: 1})

    def test_edit_keeps_everything_else_and_backs_up(self):
        s = u.UcnSave(self.dir)
        s.set_item(3, 3)
        s.set_high_score(120)
        with mock.patch.object(u, "game_running", return_value=False):
            bk = s.save(self.bk)
        out = (self.dir / "CN").read_bytes().decode("latin-1")
        self.assertIn("ch0=1", out)
        self.assertIn("adjust=1", out)
        self.assertIn("i3=3", out)
        self.assertIn("hs=120", out)
        self.assertEqual((bk / "0_CN").read_bytes(), SAMPLE)
        savedit.restore(bk)
        self.assertEqual((self.dir / "CN").read_bytes(), SAMPLE)

    def test_refuses_to_write_if_game_running(self):
        s = u.UcnSave(self.dir)
        s.set_item(1, 9)
        with mock.patch.object(u, "game_running", return_value=True):
            with self.assertRaises(u.EditError):
                s.save(self.bk)
        self.assertEqual((self.dir / "CN").read_bytes(), SAMPLE)
        self.assertFalse(self.bk.exists())

    def test_limits_and_allowed_keys(self):
        s = u.UcnSave(self.dir)
        for bad in (lambda: s.set_item(1, -1), lambda: s.set_item(1, 100), lambda: s.set_item(0, 1),
                    lambda: s.set_high_score(-5), lambda: s.set_high_score(10**6),
                    lambda: s.set_key("ch0", 5), lambda: s.set_key("adjust", 0)):
            with self.assertRaises(u.EditError):
                bad()

    def test_names_resolve(self):
        self.assertEqual(u.resolve_key("Battery"), "i3")
        self.assertEqual(u.resolve_key("DD Repel"), "i4")
        self.assertEqual(u.resolve_key("3 coins"), "i2")
        self.assertEqual(u.resolve_key("hs"), "hs")
        self.assertEqual(u.resolve_key("i7"), "i7")
        with self.assertRaises(u.EditError):
            u.resolve_key("ch0")

    def test_set_by_name(self):
        s = u.UcnSave(self.dir)
        s.set_key("frigid", 9)
        self.assertEqual(s.item_qty(1), 9)

    def test_missing_save(self):
        with self.assertRaises(u.EditError):
            u.UcnSave(self.dir / "nada")


if __name__ == "__main__":
    unittest.main()
