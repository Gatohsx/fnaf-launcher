import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import UserConfig
from steam_detect import detect_game, find_game_dir, get_library_folders

VDF = '''"libraryfolders"
{
	"0"
	{
		"path"		"%s"
		"apps" { "738060" "1234" }
	}
	"1"
	{
		"path"		"%s"
	}
}
'''
ACF = '"AppState"\n{\n\t"appid"\t"738060"\n\t"installdir"\t"Freddy Fazbear\'s Pizzeria Simulator"\n}\n'


class DetectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.steam = root / "Steam"
        self.lib2 = root / "Juegos" / "SteamLibrary"
        (self.steam / "steamapps").mkdir(parents=True)
        (self.lib2 / "steamapps").mkdir(parents=True)
        esc = lambda p: str(p).replace("\\", "\\\\")
        (self.steam / "steamapps" / "libraryfolders.vdf").write_text(
            VDF % (esc(self.steam), esc(self.lib2)), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_libraries_found(self):
        libs = get_library_folders(self.steam)
        self.assertIn(self.lib2, libs)
        self.assertEqual(len(libs), 2)

    def test_installed_in_second_library(self):
        (self.lib2 / "steamapps" / "appmanifest_738060.acf").write_text(ACF, encoding="utf-8")
        game = self.lib2 / "steamapps" / "common" / "Freddy Fazbear's Pizzeria Simulator"
        game.mkdir(parents=True)
        res = detect_game(738060, self.steam)
        self.assertTrue(res.installed)
        self.assertEqual(res.game_dir, game)

    def test_manifest_but_folder_missing(self):
        (self.lib2 / "steamapps" / "appmanifest_738060.acf").write_text(ACF, encoding="utf-8")
        self.assertIsNone(find_game_dir(738060, self.steam))
        self.assertFalse(detect_game(738060, self.steam).installed)

    def test_not_installed(self):
        res = detect_game(738060, self.steam)
        self.assertFalse(res.installed)
        self.assertTrue(res.steam_found)

    def test_missing_vdf_does_not_crash(self):
        (self.steam / "steamapps" / "libraryfolders.vdf").unlink()
        self.assertFalse(detect_game(738060, self.steam).installed)

    def test_garbage_vdf_does_not_crash(self):
        (self.steam / "steamapps" / "libraryfolders.vdf").write_bytes(b"\xff\x00{{{")
        self.assertFalse(detect_game(738060, self.steam).installed)


class ConfigTests(unittest.TestCase):
    def test_stale_path_is_forgotten(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = UserConfig(Path(d) / "c.json")
            exe = Path(d) / "game.exe"
            exe.write_text("x")
            cfg.set(738060, exe)
            self.assertEqual(UserConfig(Path(d) / "c.json").get_valid(738060), exe)
            exe.unlink()
            cfg2 = UserConfig(Path(d) / "c.json")
            self.assertTrue(cfg2.has_stale(738060))
            self.assertIsNone(cfg2.get_valid(738060))
            self.assertFalse(cfg2.has_stale(738060))

    def test_corrupt_config(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"
            p.write_text("{no json")
            self.assertEqual(UserConfig(p).paths, {})


if __name__ == "__main__":
    unittest.main()
