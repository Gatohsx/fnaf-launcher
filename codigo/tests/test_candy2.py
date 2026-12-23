import tempfile
import unittest
from pathlib import Path

import ailevels
import candy2


class FakeGame:
    def __init__(self, screen):
        self.now, self.counters, self.values, self.jumps = screen, {}, {}, []

    def screen(self):
        return self.now

    def in_night(self):
        return self.now in candy2.Game.NIGHTS

    def set_counter(self, oi, value):
        self.counters[oi] = value

    def value(self, oi, index):
        return self.values.get((oi, index), 0)

    def set_value(self, oi, index, value):
        self.values[oi, index] = value

    def goto(self, screen):
        self.jumps.append(screen)


class Candy2Tests(unittest.TestCase):
    def test_historia_pone_la_noche_antes_de_saltar(self):
        game = FakeGame(candy2.MENU)
        candy2.go_story(game, candy2.ENDING, 6)
        self.assertEqual((game.counters[candy2.NIGHT], game.jumps), (6, [candy2.ENDING]))
        with self.assertRaises(ailevels.AiError):
            candy2.go_story(game, candy2.ENDING, 1)

    def test_desbloquear_guarda_copia_de_la_partida(self):
        with tempfile.TemporaryDirectory() as folder:
            save = Path(folder) / "fivecandys2"
            save.write_text("[fivecandys2]\nsound=1\nlevel=2\n", encoding="utf-8")
            copy = candy2.unlock_all(save, Path(folder) / "copias")
            self.assertIn("level=2", copy.read_text(encoding="utf-8"))
            for line in ("sound=1", "level=5", "beat=2", "beat220=1"):
                self.assertIn(line, save.read_text(encoding="utf-8"))

    def test_todas_las_pantallas_a_las_que_saltamos_estan_en_la_tabla(self):
        for screen in (candy2.NIGHT_INTRO, candy2.MINIGAME_INTRO, candy2.GAME_OVER):
            self.assertIn(screen, candy2.Game.HANDLES)

    def test_ir_a_una_noche_pone_el_numero_y_salta(self):
        game = FakeGame(candy2.MENU)
        candy2.go_night(game, 7)
        self.assertEqual((game.counters[candy2.NIGHT], game.jumps), (7, [candy2.NIGHT_INTRO]))
        with self.assertRaises(ailevels.AiError):
            candy2.go_minigame(game, 7)

    def test_en_otra_pantalla_no_se_escribe(self):
        game = FakeGame(candy2.MINIGAME_INTRO)
        for action in (lambda: candy2.go_night(game, 1), lambda: candy2.win_night(game), lambda: candy2.die(game)):
            with self.assertRaises(ailevels.AiError):
                action()
        self.assertEqual((game.counters, game.values, game.jumps), ({}, {}, []))

    def test_reloj(self):
        game = FakeGame(candy2.HOUSE)
        self.assertEqual(candy2.next_hour(game), 1)
        game.values[candy2.CLOCK, candy2.TICKS] = 900
        cheats = candy2.Cheats()
        cheats.stop_clock = True
        cheats.step(game)
        self.assertEqual(game.values[candy2.CLOCK, candy2.TICKS], 0)
        candy2.win_night(game)
        self.assertEqual(game.values[candy2.CLOCK, candy2.HOUR], candy2.LAST_HOUR)

    def test_congelar_sujeta_a_cat_y_a_penguin(self):
        cheats = candy2.Cheats()
        cheats.freeze = True
        house = FakeGame(candy2.HOUSE)
        house.values.update({(72, candy2.P): 1, (72, candy2.Q): 1, (72, candy2.B): 1})
        cheats.step(house)
        self.assertEqual([house.values[72, i] for i in (candy2.N, candy2.P, candy2.Q, candy2.B)],
                         [600, candy2.CAT_HOLD, 0, 0])
        shop = FakeGame(candy2.SHOP)
        cheats.step(shop)
        self.assertEqual((shop.values[52, candy2.C], shop.values[52, candy2.B]), (1200, 85))
        self.assertEqual(shop.values[51, candy2.B], 600)

    def test_congelar_no_quita_la_espera_del_conducto(self):
        game = FakeGame(candy2.HOUSE)
        game.values.update({(72, candy2.A): 200, (72, candy2.B): 2})
        cheats = candy2.Cheats()
        cheats.freeze = True
        cheats.step(game)
        self.assertEqual(game.values[72, candy2.B], 2)
        self.assertNotIn((72, candy2.P), game.values)

    def test_congelar_para_el_margen_de_la_oficina(self):
        for screen in (candy2.SHOP, candy2.HOUSE):
            game = FakeGame(screen)
            cheats = candy2.Cheats()
            cheats.freeze = True
            cheats.step(game)
            self.assertEqual(game.values[candy2.OMEGA, candy2.K], 120)


if __name__ == "__main__":
    unittest.main()
