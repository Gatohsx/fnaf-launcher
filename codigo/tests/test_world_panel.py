import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import i18n
import world as w
import world_panel
import world_screen as sc


def view(tab, **extra):
    base = dict(tab=tab, fights="boss", level=1000, picked=None, msg="", hover=None, confirm=None, noclip=False, toggles={})
    base.update(extra)
    return base


class ScreenTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("es")

    def test_every_page_draws_without_overlapping_buttons(self):
        pages = [view(tab) for tab, _ in sc.TABS] + [view("pelea", fights=key) for key, _, _ in sc.FIGHTS]
        for language in ("es", "fr"):
            i18n.set_language(language)
            for page in pages:
                _image, hits = sc.render(page, {})
                for i, (a, _) in enumerate(hits):
                    self.assertTrue(0 <= a[0] < a[2] <= sc.W and 0 <= a[1] < a[3] <= sc.H, (page["tab"], a))
                    for b, _ in hits[i + 1:]:
                        self.assertFalse(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3], (page["tab"], a, b))

    def test_all_characters_and_enemies_are_reachable(self):
        _image, hits = sc.render(view("equipo"), {})
        self.assertEqual(sum(a[0] == "face" for _, a in hits), w.CHARACTERS)
        for key, _, items in sc.FIGHTS:
            _image, hits = sc.render(view("pelea", fights=key), {})
            self.assertEqual(sum(a[0] == "fight" for _, a in hits), len(items))

    def test_labels_are_translated(self):
        texts = [t for _, t in sc.TABS] + [t for _, t, _ in sc.FIGHTS] + [t for _, t in sc.TOGGLES]
        texts += [name for name, _, _ in w.SPOTS] + [name for name, _ in w.PLACES + w.ENDINGS]
        self.assertEqual([t for t in texts if t not in i18n.TEXTS], [])


class ZoneScrollTests(unittest.TestCase):
    def test_scrolling_reaches_every_zone(self):
        seen = set()
        for scroll in (0, sc.max_scroll("zonas") // 2, sc.max_scroll("zonas")):
            _image, hits = sc.render(view("zonas", scroll=scroll), {})
            for box, action in hits:
                if action[0] in ("zone", "hidden"):
                    self.assertTrue(sc.VIEWPORT[0] <= box[1] < box[3] <= sc.VIEWPORT[1], box)
                    seen.add(action)
        self.assertEqual(len(seen), len(sc.world_maps.ZONES) + len(sc.world_maps.HIDDEN))


class SaveTests(unittest.TestCase):
    def test_character_gear_and_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "fnafw1").write_bytes(b"[fnafw]\r\ntokens=5\r\n")
            with mock.patch.object(w, "save_dir", return_value=folder), mock.patch.object(w, "_backup"):
                w.set_character(7, 100)
                w.give_gear()
                self.assertEqual(w.add_tokens(1000), 1005)
                _path, values = w._read_save()
            self.assertEqual((values["7lv"], values["7have"], values["c21"], values["p1"], values["tokens"]),
                             ("99", "1", "1", "1", "1005"))


class SlotTests(unittest.TestCase):
    def test_writes_go_to_the_save_the_game_has_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for n in (1, 2):
                (folder / f"fnafw{n}").write_bytes(b"[fnafw]\r\n1lv=99999\r\n")
            p = world_panel.WorldPanel.__new__(world_panel.WorldPanel)
            p.level = p.picked = p.current = None
            p.slot, p.message, p._redraw = 1, "", lambda: None
            p.game = mock.Mock(file_slot=mock.Mock(return_value=2))
            with mock.patch.object(w, "save_dir", return_value=folder), mock.patch.object(w, "_backup"):
                p.act(("face", 1))
                p.act(("level", 16))
                self.assertEqual((w.character_level(1, 1), w.character_level(1, 2)), (100000, 16))


class LevelClickTests(unittest.TestCase):

    def panel(self):
        p = world_panel.WorldPanel.__new__(world_panel.WorldPanel)
        p.level = p.picked = p.current = p.game = None
        p.slot = 1
        p.message, p._redraw = "", lambda: None
        return p

    def test_both_orders_write_once(self):
        for clicks in ((("face", 7), ("level", 16)), (("level", 16), ("face", 7))):
            p = self.panel()
            with mock.patch.object(w, "set_character") as write, mock.patch.object(w, "character_level", return_value=16):
                for click in clicks:
                    p.act(click)
            write.assert_called_once_with(7, 16, 1)


if __name__ == "__main__":
    unittest.main()
