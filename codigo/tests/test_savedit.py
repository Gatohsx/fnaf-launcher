import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import savedit
from savedit import IniFile

SAMPLE = b"[FNAF]\r\nNight=3\r\nStars=1\r\n\r\n[Extras]\r\nCheat = 0\r\n"


class IniTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.f = self.dir / "FNAF"
        self.f.write_bytes(SAMPLE)

    def tearDown(self):
        self.tmp.cleanup()

    def test_roundtrip_is_byte_identical(self):
        self.assertEqual(IniFile(self.f).to_bytes(), SAMPLE)

    def test_non_utf8_bytes_survive(self):
        raw = b"[A]\r\nName=Caf\xe9 \xff\r\n"
        self.f.write_bytes(raw)
        self.assertEqual(IniFile(self.f).to_bytes(), raw)

    def test_get_and_set_existing(self):
        ini = IniFile(self.f)
        self.assertEqual(ini.get("FNAF", "Night"), "3")
        ini.set("FNAF", "Night", 5)
        self.assertEqual(ini.get("FNAF", "Night"), "5")
        self.assertEqual(ini.get("FNAF", "Stars"), "1")
        self.assertEqual(ini.get("Extras", "Cheat"), "0")

    def test_set_new_key_goes_inside_its_section(self):
        ini = IniFile(self.f)
        ini.set("FNAF", "Mode", 2)
        out = ini.to_bytes().decode("latin-1")
        self.assertLess(out.index("Mode=2"), out.index("[Extras]"))

    def test_set_new_section(self):
        ini = IniFile(self.f)
        ini.set("Nueva", "X", 1)
        self.assertEqual(ini.get("Nueva", "X"), "1")

    def test_save_makes_backup_then_writes_and_restore_undoes(self):
        root = self.dir / "bk"
        ini = IniFile(self.f)
        ini.set("FNAF", "Night", 7)
        bk = ini.save(root)
        self.assertEqual(IniFile(self.f).get("FNAF", "Night"), "7")
        self.assertEqual(len(list(root.iterdir())), 1)
        self.assertEqual(savedit.list_backups(root), [bk])
        savedit.restore(bk)
        self.assertEqual(self.f.read_bytes(), SAMPLE)

    def test_no_tmp_file_left_behind(self):
        ini = IniFile(self.f)
        ini.set("FNAF", "Night", 4)
        ini.save(self.dir / "bk")
        self.assertFalse((self.dir / "FNAF.tmp").exists())

    def test_diff_finds_changes(self):
        before = savedit.snapshot(self.dir)
        ini = IniFile(self.f)
        ini.set("FNAF", "Night", 4)
        ini.set("FNAF", "New", 9)
        ini.save(self.dir / "bk")
        changes = {(c.key, c.old, c.new) for c in savedit.diff(before, savedit.snapshot(self.dir))}
        self.assertIn(("Night", "3", "4"), changes)
        self.assertIn(("New", None, "9"), changes)

    def test_missing_folder_is_safe(self):
        self.assertEqual(savedit.list_saves(self.dir / "no_existe"), [])


if __name__ == "__main__":
    unittest.main()
