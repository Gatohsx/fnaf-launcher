import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ps_screen as sc

TABS = ("noche", "radar", "historia", "extras")
PAGES = [(tab, page) for tab in TABS for page in [""] + [key for key, _ in sc.MENUS.get(tab, ())]]


def view(tab="noche", page="", **extra):
    base = dict(tabs=TABS, tab=tab, page=page, night=1, who={5}, keep=False, confirm=None, msg="", hover=None, day=1,
                toggles={}, radar=[(5, "Lefty", 0, "¡ENCIMA DE TI!"), (2, "Molten Freddy", 12, "sala 12")])
    return dict(base, **extra)


class RenderTests(unittest.TestCase):
    def test_every_page_draws_and_its_buttons_do_not_overlap(self):
        for tab, page in PAGES:
            image, hits = sc.render(view(tab, page, msg="una frase larga " * 12), {})
            self.assertEqual(image.size, sc.SIZE)
            self.assertIn(("close",), [a for _, a in hits])
            for i, (a, action) in enumerate(hits):
                self.assertTrue(0 <= a[0] < a[2] <= sc.SIZE[0] and 0 <= a[1] < a[3] <= sc.SIZE[1], (tab, page, action))
                for b, other in hits[i + 1:]:
                    apart = a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
                    self.assertTrue(apart, (tab, page, action, other))

    def test_rescue_meter_and_gallery(self):
        image, hits = sc.render(view("noche", "rescate", meter=(1100, 500)), {})
        self.assertNotIn(("rescue",), [a for _, a in hits])
        for category, _ in sc.CATEGORIES:
            _image, hits = sc.render(view("historia", "galeria", cat=category, picture=1), {})
            actions = [a for _, a in hits]
            self.assertIn(("picture", 1), actions)
        _image, hits = sc.render(view("extras", "demandas"), {})
        self.assertEqual(sum(a[0] == "lawsuit" for _, a in hits), 10)


class ClickTests(unittest.TestCase):
    def setUp(self):
        import customtkinter as ctk
        import ps_overlay
        self.addCleanup(mock.patch.stopall)
        mock.patch("ps_art.load", return_value={}).start()
        mock.patch("memscan.find_pid", return_value=None).start()
        mock.patch("ps_night.Setup.current", return_value=(1, {5})).start()
        self.root = ctk.CTk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.panel = ps_overlay.PsOverlay(self.root)
        self.panel._set_panel(True)

    def click(self, action):
        box = next(b for b, a in self.panel.hits if a == action)
        event = SimpleNamespace(x=(box[0] + box[2]) / 2 * self.panel.scale,
                                y=(box[1] + box[3]) / 2 * self.panel.scale, x_root=0, y_root=0)
        self.panel._press(event)
        self.panel._release(event)

    def test_clicks_walk_the_menus_and_pick_the_night(self):
        for action in (("page", "preparar"), ("night", 4), ("who", 2), ("who", 5)):
            self.click(action)
        self.assertEqual((self.panel.pick_night, self.panel.pick_who), (4, {2}))
        self.click(("back",))
        self.click(("tab", "historia"))
        self.click(("keep",))
        self.assertTrue(self.panel.keep)
        self.click(("min",))
        self.assertFalse(self.panel.open)

    def test_without_the_game_nothing_is_touched(self):
        self.click(("page", "sustos"))
        self.click(("scare", 3))
        self.assertIn("Abre Pizzeria Simulator", self.panel.message)


if __name__ == "__main__":
    unittest.main()
