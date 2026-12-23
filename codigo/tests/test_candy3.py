import struct
import tempfile
import unittest
from pathlib import Path

import ailevels
import candy3
from test_candy2 import FakeGame


class Game(FakeGame):
    def set_global(self, index, value):
        self.counters[index] = value

    def in_night(self):
        return self.now in candy3.Game.NIGHTS


class Candy3Tests(unittest.TestCase):
    def test_tabla_de_pantallas(self):
        self.assertEqual(sorted(candy3.Game.HANDLES), list(range(candy3.Game.SCREENS)))

    def test_pasar_hora_y_6am(self):
        game = Game(candy3.HOUSE)
        game.values[candy3.NIGHT, candy3.E] = 8000
        self.assertEqual(candy3.next_hour(game), 2)
        self.assertEqual(candy3.hour(game), 2)
        candy3.win_night(game)
        self.assertEqual(candy3.hour(game), candy3.LAST_HOUR)

    def test_parar_reloj(self):
        game = Game(candy3.HOUSE)
        game.values[candy3.NIGHT, candy3.E] = 500
        cheats = candy3.Cheats()
        cheats.stop_clock = True
        cheats.step(game)
        game.values[candy3.NIGHT, candy3.E] = 900
        cheats.step(game)
        self.assertEqual(game.values[candy3.NIGHT, candy3.E], 500)

    def test_fuera_de_la_noche_no_se_escribe(self):
        game = Game(candy3.MENU)
        with self.assertRaises(ailevels.AiError):
            candy3.next_hour(game)
        self.assertEqual(game.values, {})

    def test_ir_a_una_noche_pone_el_global_y_salta(self):
        game = Game(candy3.MENU)
        candy3.go_night(game, 3)
        self.assertEqual((game.counters[candy3.G_NIGHT], game.jumps), (3, [candy3.NIGHT_INTRO]))
        self.assertNotIn(candy3.G_LEVEL, game.counters)
        with self.assertRaises(ailevels.AiError):
            candy3.go_night(game, 9)

    def test_congelar_depende_de_donde_esta_cada_uno(self):
        game = Game(candy3.HOUSE)
        game.values[candy3.PUPPET, candy3.A] = 3
        game.values[candy3.CAT, candy3.D] = candy3.RETREATING
        cheats = candy3.Cheats()
        cheats.freeze = True
        cheats.step(game)
        self.assertEqual(game.values[candy3.RAT, candy3.G], candy3.HOLD)
        self.assertNotIn((candy3.RAT, candy3.I), game.values)
        self.assertEqual(game.values[candy3.PUPPET, candy3.J], candy3.HOLD)
        self.assertNotIn((candy3.PUPPET, candy3.P), game.values)
        self.assertNotIn((candy3.CAT, candy3.C), game.values)

    def test_un_valor_decimal_se_escribe_como_decimal(self):
        class Proc:
            memory = bytearray(struct.pack("<IId", candy3.DECIMAL, 0, 72.0))

            def read(self, address, size):
                return bytes(self.memory[address:address + size])

            def write(self, address, data):
                self.memory[address:address + len(data)] = data
                return True

        game = candy3.Game(Proc(), 0)
        game._put(8, 600)
        self.assertEqual((game._slot(8), struct.unpack_from("<d", game.proc.memory, 8)[0]), ((candy3.DECIMAL, 600), 600.0))

    def test_noche_personalizada_pone_niveles_retos_y_salta(self):
        game = Game(candy3.MENU)
        game.globals = {}
        game.set_global = game.globals.__setitem__
        candy3.go_custom(game, [25, 3, 0], (True, False, False))
        self.assertEqual([game.globals[i] for i in (0, 1, 2, 4, 6, 7, 8)], [20, 3, 0, 0, 1, 0, 0])
        with self.assertRaises(candy3.ailevels.AiError):
            candy3.go_custom(game, [0, 0, 0])

    def test_desbloquear_guarda_copia_y_no_borra_lo_demas(self):
        with tempfile.TemporaryDirectory() as folder:
            save = Path(folder) / "fivecandys3"
            save.write_text("[fivecandys3]\nVsync=1\nlvl=25\n", encoding="utf-8")
            copy = candy3.unlock_all(save, Path(folder) / "copias")
            self.assertIn("lvl=25", copy.read_text(encoding="utf-8"))
            text = save.read_text(encoding="utf-8")
            for line in ("Vsync=1", "lvl=58103", "bc4=28104", "gue=437997218"):
                self.assertIn(line, text)

    def test_historia_pone_la_noche_antes_de_saltar(self):
        game = Game(candy3.MENU)
        game.globals, jumps = {}, []
        game.set_global = game.globals.__setitem__
        game.goto = jumps.append
        candy3.go_story(game, 28, 3)
        candy3.go_story(game, candy3.THEATER_INTRO, 6)
        self.assertEqual((jumps, game.globals[candy3.G_NIGHT]), ([28, 20], 6))
        with self.assertRaises(candy3.ailevels.AiError):
            candy3.go_story(game, 28, 1)


if __name__ == "__main__":
    unittest.main()
