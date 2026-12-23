import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import i18n
import tjoc
import tjoc_esp
import tjoc_talk
import tjoc_overlay
import tjoc_screen
import uebp


class FakeBlueprint:

    def __init__(self):
        self.live = {tjoc.GAMEMODE: [1], tjoc.PLAYER: [2], tjoc.CONTROL: [3], tjoc.STATE: [4], tjoc.CLOCK: [5], tjoc.INSTANCE: [6],
                     tjoc.BLACKOUT[0]: [7], tjoc.CHATPC: [8], tjoc.CHATBOX: [9]}
        self.live.update({tjoc.FOE.format(n): [20 + i] for i, n in enumerate(tjoc.FOES)})
        self.calls, self.values, self.next, self.dead = [], {(3, "Pawn"): 2}, 100, set()
        self.p = self
        self.idx = {}
        self.u = self
        self.kind = ""

    def alive(self, o): return o not in self.dead
    def cls(self, o): return o
    def name(self, o): return self.kind
    def rescan(self): pass
    def get(self, o, name): return self.values.get((o, name), o * 1000 + len(name))
    def at(self, o, name): return (o, name)
    def write(self, spot, data): self.values[spot] = data
    def read(self, spot, size): return (self.values.get(spot) if isinstance(self.values.get(spot), bytes) else b"\0" * size)[:size]

    def call(self, cls, name, *args, on=0):
        self.calls.append((name, on, args))
        return b"x"

    def run(self, *steps, wait=0): return True

    def create(self, cls, spots):
        self.next += 1
        return [self.next]

    def asked(self, name): return [c for c in self.calls if c[0] == name]


class FakeGame(tjoc.Game):
    def __init__(self):
        super().__init__(1, start=False)
        self.b, self._mode = FakeBlueprint(), 1

    def _timer(self, o, name, pause):
        self.b.calls.append(("timer", o, (name, pause)))
        return b"t"


class Engine(unittest.TestCase):
    def test_nobody_can_kill_you_in_the_room(self):
        g = FakeGame()
        g.go_room()
        gone = {c[1] for c in g.b.asked("K2_DestroyActor")}
        self.assertEqual(gone, {7, 20, 21, 22, 23})
        self.assertIn(("timer", 1, ("Main Power Charge Timer", None)), g.b.calls)
        self.assertTrue(g.in_room)
        self.assertEqual(g.foes(), [])

    def test_light_timer_born_late_is_removed_too(self):
        g = FakeGame()
        g.go_room()
        g.b.calls.clear()
        g._read_status = lambda: {}
        g._keep()
        self.assertIn(("timer", 1, ("Main Power Charge Timer", None)), g.b.calls)

    def test_blackout_killer_is_removed_if_power_already_out(self):
        for power in ("safe", "light"):
            g = FakeGame()
            g._read_status = lambda: {}
            g.b.values[(1, "PowerOut")] = b"\1"
            g._keep()
            self.assertEqual(g.b.asked("K2_DestroyActor"), [])
            g.powers[power] = True
            g._keep()
            self.assertEqual([c[1] for c in g.b.asked("K2_DestroyActor")], [7])

    def test_room_needs_standing_up(self):
        g = FakeGame()
        g.b.values[(3, "Pawn")] = 99
        with self.assertRaises(tjoc.TjocError):
            g.go_room()
        self.assertEqual(g.b.calls, [])

    def test_the_button_gets_you_up_from_the_chair(self):
        g = FakeGame()
        g.b.values[(3, "Pawn")], g.b.kind = 99, tjoc.SEAT
        g.go_room()
        self.assertEqual(len(g.b.asked("Possess")), 1)
        self.assertTrue(g.in_room)

    def test_dolls_come_pick_and_go(self):
        g = FakeGame()
        with self.assertRaises(tjoc.TjocError):
            g.add_doll("foxy")
        g.go_room()
        g.where, g.yaw = lambda o: (0.0, 0.0, 0.0), lambda: 90.0
        for key, *_ in tjoc.DOLLS:
            g.add_doll(key)
        g.add_thing("Silla")
        self.assertEqual((len(g.dolls), g.sel), (8, 7))
        with self.assertRaises(tjoc.TjocError):
            g.play("foxy_o_running")
        g.drop()
        g.next_clip()
        self.assertEqual(g.sel, 6)
        g.drop_all()
        self.assertEqual((g.dolls, g.sel), ([], -1))

    def test_every_first_clip_exists(self):
        for _k, _n, _m, bones, clip in tjoc.DOLLS:
            self.assertIn(clip, tjoc.CLIPS[bones])
        for clips in tjoc.CLIPS.values():
            for clip, path in clips.items():
                self.assertIn(clip, tjoc.CLIP_NAMES)
                self.assertTrue(path.endswith("/" + clip), path)

    def test_enter_starts_a_new_message(self):
        g, made = FakeGame(), []
        g.refresh = lambda: None
        g.new_line = lambda color, text: (made.append(text), g.lines.append(len(made)))
        g._paint = lambda line, text, color: made.append((line, text)) or b""
        g._write_line("ho")
        g._write_line("hola")
        g.end_line("hola!")
        g._write_line("q")
        self.assertEqual(made, ["ho", (1, "hola"), (1, "hola!"), "q"])

    def test_hours_stop_at_eleven(self):
        g = FakeGame()
        g.b.values[(5, "Hour Count")] = struct.pack("<i", 11)
        with self.assertRaises(tjoc.TjocError):
            g.next_hour()

    def test_script_bytes(self):
        self.assertEqual(uebp.text("ñ"), b"\x34\xf1\x00\x00\x00")
        self.assertEqual(uebp.vector(1, 0, 0), b"\x23" + struct.pack("<3d", 1, 0, 0))
        self.assertEqual(len(uebp.transform(0, 0, 0)), 81)

    def test_scripts_never_share_their_place(self):
        b = object.__new__(uebp.Blueprint)
        b.room, b.used = 0x1000, 0
        last = (0, 0)
        for size in (100, 285, 5000, 17) * 50:
            spot = b.slot(size)
            self.assertGreaterEqual(spot, last[1])
            last = (spot, spot + size)
        b.used = uebp.ROOM - 10
        self.assertEqual(b.slot(100), 0x1000)
        with self.assertRaises(MemoryError):
            b.slot(uebp.ROOM)


BASE = dict(hover=None, message="", section="main", waiting=None, keys={}, actions=tjoc_overlay.DEV_ACTIONS, dev=True, online=True, busy=False, where="Abre The Joy of Creation.",
            switches=tjoc_overlay.SWITCHES, orders=tjoc_overlay.ORDERS, powers={}, in_room=True, tab="bring", top=0, color="#ffffff", typing=False,
            dolls=["Chica"], sel=0, clips=list(tjoc.CLIPS["ignited"]), clip="", rate=1.0, lamp=2, walls=False, status=None)
VIEWS = [dict(section="main", dev=False, in_room=False), dict(section="keys", dev=False, actions=tjoc_overlay.ACTIONS)] + [dict(section=s) for s in ("main", "chat", "keys")] + [dict(section="room", in_room=False)] + [dict(section="room", tab=t) for t in ("bring", "move", "clips")]


def night(**more):
    return {**dict(hour=0, torch=100, charges=0, places={"Freddy": "Ventana", "Bonnie": "Fuera"}, room=False, foxy=None, chica=False, power=200.0, held=False), **more}


class Talk(unittest.TestCase):
    def test_quiet_until_the_night_starts_and_in_the_plot(self):
        a = tjoc_talk.Announcer()
        self.assertIsNone(a.step(0, night(power=None)))
        self.assertIsNone(a.step(0, night(room=True)))
        self.assertIsNone(a.step(0, None))

    def test_tells_once_and_leaves_time_to_read(self):
        a = tjoc_talk.Announcer()
        self.assertIn("Freddy está aquí: Ventana", a.step(1, night()).replace("\n", " "))
        self.assertIsNone(a.step(2, night(power=40)))
        self.assertIn("40 segundos", a.step(11, night(power=40)))
        self.assertIsNone(a.step(20.5, night(power=30)))

    def test_urgent_first_and_old_news_are_dropped(self):
        a = tjoc_talk.Announcer()
        a.free = 10
        a.step(1, night(chica=True))
        self.assertIn("magdalenas", a.step(10, night(chica=True)))
        self.assertIsNone(a.step(20, night(chica=True)))

    def test_tips_do_not_repeat(self):
        a = tjoc_talk.Announcer()
        self.assertEqual(len({a.tip() for _i in tjoc_talk.TIPS}), len(tjoc_talk.TIPS))

    def test_every_line_fits_in_every_language(self):
        for lang in ("es", "en", "pt", "fr"):
            i18n.set_language(lang)
            for text in tjoc_talk.TIPS:
                lines = tjoc_talk.wrap(i18n.tr("Consejo: {}").format(i18n.tr(text))).split("\n")
                self.assertTrue(len(lines) <= 2 and max(map(len, lines)) <= tjoc_talk.WIDTH, (lang, lines))
        i18n.set_language("es")


class Repair(unittest.TestCase):

    def test_the_original_comes_back_even_if_there_are_two(self):
        bp, orig = tjoc.bp, struct.pack("<Qii", 0x9000, 40, 40)
        first, second = struct.pack("<Qii", 0x5020, 60, 60), struct.pack("<Qii", 0x6020, 80, 80)
        mem = {0x160: second, 0x260: orig, 0x6000: bp.MARK + first, 0x5000: bp.MARK + orig}
        b = bp.Blueprint.__new__(bp.Blueprint)
        b.fn = {("A", "ReceiveTick"): 0x100, ("B", "ReceiveTick"): 0x200}
        b.p = type("Mem", (), {"read": staticmethod(lambda a, n: mem.get(a, bytes(n))[:n]), "write": staticmethod(mem.__setitem__)})
        b.heal()
        self.assertEqual((mem[0x160], mem[0x260]), (orig, orig))


class Esp(unittest.TestCase):
    CAM = ((0, 0, 0), (0, 0, 0), 90)

    def test_scared_cupcakes_are_not_painted(self):
        g = FakeGame()
        g.powers["esp"], g.foes = True, lambda: []
        g.b.live[tjoc.CUPCAKE] = [50, 51]
        g.b.values.update({(50, "RootComponent"): 500, (51, "RootComponent"): 510, (51, "Flashed"): b"\1"})
        g.b.cl, g.b.prop, g.b.i32 = {"SceneComponent": 0}, lambda *a: 0, lambda *a: 0x38
        g._aim()
        self.assertEqual(g.targets, (("Magdalena", "", 500),))

    def near(self, a, b):
        for x, y in zip(a, b):
            self.assertAlmostEqual(x, y, 3)

    def test_projection(self):
        self.near(tjoc_esp.project((100, 0, 0), self.CAM, 1600, 900), (800, 450))
        self.near(tjoc_esp.project((100, 50, 25), self.CAM, 1600, 900), (1200, 250))
        self.assertIsNone(tjoc_esp.project((-100, 0, 0), self.CAM, 1600, 900))
        self.near(tjoc_esp.project((0, 100, 0), ((0, 0, 0), (0, 90, 0), 90), 1600, 900), (800, 450))
        self.near(tjoc_esp.project((100, 0, 100), ((0, 0, 0), (45, 0, 0), 90), 1600, 900), (800, 450))

    def test_box_and_arrow(self):
        self.assertIsNotNone(tjoc_esp.frame((300, 0, 0, 20, 50, 90), self.CAM, 1600, 900))
        self.assertIsNone(tjoc_esp.frame((-300, 0, 0, 20, 50, 90), self.CAM, 1600, 900))
        self.assertEqual(tjoc_esp.edge((-300, -50, 0), self.CAM, 1600, 900)[2], -1)
        self.assertEqual(tjoc_esp.edge((-300, 50, 0), self.CAM, 1600, 900)[2], 1)

    def test_bad_camera(self):
        self.assertIsNone(tjoc_esp.camera(None))
        self.assertIsNone(tjoc_esp.camera(bytes(52)))


class Public(unittest.TestCase):
    def test_no_plot_and_no_typing(self):
        shown = [h[1] for v in VIEWS if v.get("dev") is False for h in tjoc_screen.render({**BASE, **v})[1]]
        for banned in (("section", "chat"), ("section", "room"), ("do", "room"), ("do", "leave"), ("bind", "room"), ("bind", "pc")):
            self.assertNotIn(banned, shown)


class Panel(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("es")

    def test_buttons_are_inside_and_do_not_overlap(self):
        for lang in ("es", "en", "pt", "fr"):
            i18n.set_language(lang)
            for view in VIEWS:
                image, hits = tjoc_screen.render({**BASE, **view})
                self.assertEqual(image.size, tjoc_screen.SIZE)
                for i, (a, act) in enumerate(hits):
                    self.assertTrue(0 <= a[0] < a[2] <= 860 and 0 <= a[1] < a[3] <= 580, act)
                    for b, other in hits[i + 1:]:
                        self.assertFalse(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3], (lang, act, other))

    def test_every_order_goes_somewhere(self):
        for key, _label in tjoc_overlay.DEV_ACTIONS:
            self.assertTrue(key in dict(tjoc_overlay.SWITCHES) or key in tjoc_overlay.CALLS or key in ("here", "next", "panel"), key)
        for call in tjoc_overlay.CALLS.values():
            self.assertTrue(callable(getattr(tjoc.Game, call)))

    def test_everything_is_translated(self):
        words = {v for _k, v in tjoc_overlay.DEV_ACTIONS + tjoc_screen.PAGES + tjoc_screen.MOVES + tjoc_screen.LAMPS} | set(tjoc.THINGS) | set(tjoc.CLIP_NAMES.values())
        words |= set(tjoc_screen.TIPS.values()) | set(tjoc_overlay.SAID.values()) | set(tjoc.SPOTS.values()) | set(tjoc_talk.TIPS) | set(tjoc.NAMES.values()) | {'Fusible'} | {d[1] for d in tjoc.DOLLS} - {"Freddy", "Bonnie", "Chica", "Foxy", "The Creator"}
        for name in ("tjoc.py", "tjoc_overlay.py", "tjoc_screen.py", "tjoc_talk.py"):
            source = (ROOT / name).read_text(encoding="utf-8")
            words |= set(re.findall(r'(?:\btr|TjocError|self\.say|self\.news =)\(?\s*f?"([^"]+)"', source))
        i18n.set_language("en")
        self.assertEqual(i18n.tr("Hora {} de 12").format(3), "Hour 3 of 12")
        self.assertEqual(i18n.tr("Hora 4 de 12."), "Hour 4 of 12.")
        missing = sorted(w for w in words if "{" not in w and w not in i18n.TEXTS and re.sub(r"\d+", "#", w) not in i18n.TEXTS)
        self.assertEqual(missing, [])


class DevOnly(unittest.TestCase):
    def test_art_stays_in_dev(self):
        self.assertIn("return path if tga.dev() and path.is_dir() else None", (ROOT / "tjoc_overlay.py").read_text(encoding="utf-8"))
        self.assertIn("self.actions = DEV_ACTIONS if self.dev else ACTIONS", (ROOT / "tjoc_overlay.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
