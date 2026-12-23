import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import savedit
import ucn_save as u

SAMPLE = b"[CN]\r\nadjust=1\r\nch0=1\r\nhs=50\r\ni1=2\r\ni2=1\r\ni3=0\r\n"


class EditorUiTests(unittest.TestCase):
    def setUp(self):
        import customtkinter as ctk
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        (base / "saves").mkdir()
        self.cn = base / "saves" / "CN"
        self.cn.write_bytes(SAMPLE)
        self.patches = [
            mock.patch.object(savedit, "saves_dir", return_value=base / "saves"),
            mock.patch.object(savedit, "backups_dir", return_value=base / "bk"),
            mock.patch.object(u, "game_running", return_value=False),
        ]
        for p in self.patches:
            p.start()
        self.root = ctk.CTk()
        self.root.withdraw()
        import editor
        self.win = editor.UcnEditor(self.root)
        self.win.update()

    def tearDown(self):
        self.win.destroy()
        self.root.destroy()
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def set_entry(self, key, value):
        e = self.win.entries[key]
        e.delete(0, "end")
        e.insert(0, str(value))

    def test_loads_current_values(self):
        self.assertEqual(self.win.entries["hs"].get(), "50")
        self.assertEqual(self.win.entries["i1"].get(), "2")

    def test_save_changes_only_what_changed_and_restore(self):
        self.set_entry("i3", 3)
        self.win.on_save()
        out = self.cn.read_bytes().decode("latin-1")
        self.assertIn("i3=3", out)
        self.assertIn("ch0=1", out)
        self.assertIn("hs=50", out)
        self.assertNotIn("i4", out)
        self.win.on_restore()
        self.assertEqual(self.cn.read_bytes(), SAMPLE)

    def test_rejects_bad_input(self):
        self.set_entry("i1", "abc")
        self.win.on_save()
        self.assertEqual(self.cn.read_bytes(), SAMPLE)
        self.set_entry("i1", 500)
        self.win.on_save()
        self.assertEqual(self.cn.read_bytes(), SAMPLE)

    def test_refuses_when_game_open(self):
        self.set_entry("i3", 3)
        with mock.patch.object(u, "game_running", return_value=True):
            self.win.on_save()
        self.assertEqual(self.cn.read_bytes(), SAMPLE)


if __name__ == "__main__":
    unittest.main()
