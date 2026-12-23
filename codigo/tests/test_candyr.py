import tempfile
import unittest
from pathlib import Path

import ailevels
import candyr
import candyr_screen
from test_candy2 import FakeGame


class Game(FakeGame):
    def __init__(self, screen):
        super().__init__(screen)
        self.globals = {}

    def global_value(self, index):
        return self.globals.get(index, 0)

    def set_global(self, index, value):
        self.globals[index] = value

    def in_night(self):
        return self.now in candyr.Game.NIGHTS


class CandyRTests(unittest.TestCase):
    def setUp(self):
        self._backup, candyr.backup = candyr.backup, lambda *a, **k: None

    def tearDown(self):
        candyr.backup = self._backup

    def test_tabla_de_pantallas(self):
        self.assertEqual(sorted(candyr.Game.HANDLES), list(range(candyr.Game.SCREENS)))

    def test_hora_y_6am(self):
        game = Game(candyr.NIGHT_SCREEN)
        game.values[candyr.CLOCK, candyr.C] = 1
        self.assertEqual(candyr.next_hour(game), 2)
        self.assertEqual(game.values[candyr.CLOCK, candyr.A], 0)
        candyr.win_night(game)
        self.assertEqual(candyr.hour(game), candyr.LAST_HOUR)
        with self.assertRaises(ailevels.AiError):
            candyr.next_hour(Game(candyr.TITLE))

    def test_noche_y_personalizada(self):
        game = Game(candyr.TITLE)
        candyr.go_night(game, 3)
        self.assertEqual((game.globals[candyr.G_NIGHT], game.jumps), (3, [candyr.LOADING]))
        candyr.go_custom(game, [20, 0, 0, 0, 0, 0, 25])
        self.assertEqual((game.globals[candyr.G_NIGHT], game.globals[1], game.globals[7]), (candyr.CUSTOM, 20, 20))
        with self.assertRaises(ailevels.AiError):
            candyr.go_custom(game, [0] * 7)
        with self.assertRaises(ailevels.AiError):
            candyr.go_night(Game(candyr.SIX_AM), 2)

    def test_niveles_en_marcha(self):
        game = Game(candyr.NIGHT_SCREEN)
        candyr.set_levels(game, [5, 6, 7, 8, 9, 10, 11])
        self.assertEqual(candyr.levels(game), [5, 6, 7, 8, 9, 10, 11])
        self.assertEqual(game.globals[3], 7)

    def test_congelar_sujeta_esperas_y_ataques(self):
        game = Game(candyr.NIGHT_SCREEN)
        cheats = candyr.Cheats()
        cheats.freeze = cheats.energy = True
        candy, rat = candyr.CHARACTERS[0][1], candyr.CHARACTERS[-1][1]
        game.values[candy, candyr.LEVEL] = 10
        game.values[candy, candyr.MOVE] = 5
        game.values[candy, candyr.ATTACK_H] = 30
        game.values[rat, candyr.MOVE] = 5
        game.values[candyr.BATTERY, candyr.A] = 40
        cheats.step(game)
        self.assertEqual((game.values[candy, candyr.MOVE], game.values[candy, candyr.ATTACK_H],
                          game.value(candy, candyr.ATTACK_I)), (candyr.HOLD, candyr.HOLD, 0))
        self.assertEqual(game.values[rat, candyr.MOVE], 5)
        self.assertEqual(game.values[candyr.BATTERY, candyr.A], candyr.FULL_POWER)

    def test_parar_reloj_y_no_escribe_fuera_de_la_noche(self):
        game = Game(candyr.NIGHT_SCREEN)
        game.values[candyr.CLOCK, candyr.A], game.values[candyr.CLOCK, candyr.C] = 500, 2
        cheats = candyr.Cheats()
        cheats.stop_clock = True
        cheats.step(game)
        game.values[candyr.CLOCK, candyr.A] = 900
        cheats.step(game)
        self.assertEqual(game.values[candyr.CLOCK, candyr.A], 500)
        game.now = candyr.TITLE
        game.values[candyr.CLOCK, candyr.A] = 7
        cheats.step(game)
        self.assertEqual(game.values[candyr.CLOCK, candyr.A], 7)

    def test_raton_libre_con_el_panel_abierto(self):
        game = Game(candyr.NIGHT_SCREEN)
        game.globals[candyr.G_FANCY] = 1
        game.values[candyr.CURSOR, candyr.A] = 1
        cheats = candyr.Cheats()
        cheats.free_mouse = True
        cheats.step(game)
        self.assertEqual(game.values[candyr.CURSOR, candyr.A], 0)
        cheats.free_mouse = False
        cheats.step(game)
        self.assertEqual(game.values[candyr.CURSOR, candyr.A], 1)

    def test_un_fallo_no_deja_sin_hacer_los_otros_trucos(self):
        class Broken(Game):
            def value(self, oi, index):
                if oi == candyr.CURSOR:
                    raise ailevels.AiError("No encuentro ese objeto en la pantalla.")
                return super().value(oi, index)

            def set_value(self, oi, index, value):
                if oi == candyr.CURSOR:
                    raise ailevels.AiError("No encuentro ese objeto en la pantalla.")
                super().set_value(oi, index, value)
        game = Broken(candyr.NIGHT_SCREEN)
        game.values[candyr.BATTERY, candyr.A] = 10
        cheats = candyr.Cheats()
        cheats.energy = True
        cheats.step(game)
        self.assertEqual(game.values[candyr.BATTERY, candyr.A], candyr.FULL_POWER)

    def test_pasar_hora_con_el_reloj_parado(self):
        game = Game(candyr.NIGHT_SCREEN)
        game.values[candyr.CLOCK, candyr.A], game.values[candyr.CLOCK, candyr.C] = 500, 2
        cheats = candyr.Cheats()
        cheats.stop_clock = True
        cheats.step(game)
        candyr.next_hour(game)
        cheats.rebase()
        cheats.step(game)
        self.assertEqual(game.values[candyr.CLOCK, candyr.C], 3)
        candyr.win_night(game)
        cheats.rebase()
        cheats.step(game)
        self.assertEqual(game.values[candyr.CLOCK, candyr.C], candyr.LAST_HOUR)

    def test_raton_libre_se_puede_apagar(self):
        game = Game(candyr.NIGHT_SCREEN)
        game.globals[candyr.G_FANCY] = 1
        cheats = candyr.Cheats()
        cheats.free_mouse = False
        cheats.step(game)
        self.assertEqual(game.values.get((candyr.CURSOR, candyr.A), 1), 1)

    def test_fuera_de_la_noche_no_escribe_nada(self):
        for screen in (candyr.TITLE, candyr.LOADING, candyr.SIX_AM, candyr.GAME_OVER, 0, 5, 13, 14, 15):
            game = Game(screen)
            cheats = candyr.Cheats()
            cheats.stop_clock = cheats.freeze = cheats.energy = True
            cheats.step(game)
            self.assertEqual((game.values, game.globals, game.jumps), ({}, {}, []), screen)

    def test_desbloquear_desde_el_menu(self):
        game = Game(candyr.TITLE)
        candyr.unlock_all(game)
        self.assertEqual((game.globals[candyr.G_BEAT], game.globals[candyr.G_CAM13], game.jumps),
                         (3, 1, [candyr.SIX_AM]))
        with self.assertRaises(ailevels.AiError):
            candyr.unlock_all(Game(candyr.NIGHT_SCREEN))

    def test_copia_del_guardado(self):
        with tempfile.TemporaryDirectory() as folder:
            save = Path(folder) / "game.save"
            self.assertIsNone(self._backup(save, Path(folder) / "c"))
            save.write_bytes(b"abc")
            copy = self._backup(save, Path(folder) / "c")
            self.assertEqual(copy.read_bytes(), b"abc")

    def test_todo_el_panel_se_traduce(self):
        import i18n
        drawn = []
        orig = {n: getattr(candyr_screen.Canvas, n) for n in ("text", "option", "chip")}

        def spy(name):
            def call(self, box, text, *a, **k):
                drawn.append(text)
                return orig[name](self, box, text, *a, **k)
            return call
        for name in orig:
            setattr(candyr_screen.Canvas, name, spy(name) if name != "text" else
                    (lambda self, xy, text, *a, **k: (drawn.append(text), orig["text"](self, xy, text, *a, **k))[1]))
        base = {"hover": None, "message": "", "keys_page": False, "waiting": None, "keys": {}, "status": "",
                "actions": [("hour", "Pasar 1 hora"), ("win", "6 AM (guarda)"), ("stop", "Parar el reloj"),
                            ("freeze", "Congelar"), ("energy", "Energía infinita"), ("restart", "Repetir la noche"),
                            ("menu", "Ir al menú")], "stop_clock": False, "freeze": False, "energy": False,
                "nights": [(n, str(n) if n < 7 else "Personalizada" if n == 7 else "Shadow") for n in range(1, 9)],
                "section": "main", "levels": [3] * 7}
        try:
            for lang in ("en", "pt", "fr"):
                i18n.set_language(lang)
                for patch in ({}, {"section": "custom"}, {"section": "secrets"}, {"keys_page": True},
                              {"message": "Vuelve al menú o entra a una noche."},
                              {"message": "Sube algún nivel primero."}):
                    drawn.clear()
                    candyr_screen.render({**base, **patch, "message": i18n.tr(patch.get("message", ""))})
                    left = [t for t in drawn if t in i18n.TEXTS and i18n.TEXTS[t][("en", "pt", "fr").index(lang)] != t]
                    self.assertEqual(left, [], lang)
                    accents = [t for t in drawn if lang == "en" and any(ch in str(t) for ch in "áéíóúñ¿¡")]
                    self.assertEqual(accents, [], lang)
        finally:
            i18n.set_language("es")
            for n, f in orig.items():
                setattr(candyr_screen.Canvas, n, f)

    def test_pantallas_dibujadas(self):
        view = {"hover": None, "message": "", "keys_page": False, "waiting": None, "keys": {}, "status": "2 AM   90 %",
                "actions": [("hour", "Pasar 1 hora"), ("freeze", "Congelar")], "stop_clock": False, "freeze": True,
                "energy": False, "nights": [(1, "1"), (7, "Personalizada")], "section": "main", "levels": [3] * 7}
        for patch in ({}, {"section": "custom"}, {"section": "secrets"}, {"keys_page": True}):
            image, hits = candyr_screen.render({**view, **patch})
            self.assertEqual(image.size, candyr_screen.SIZE)
            self.assertTrue(hits)
        self.assertEqual(candyr_screen.pill(view).size, (210, 46))


if __name__ == "__main__":
    unittest.main()
