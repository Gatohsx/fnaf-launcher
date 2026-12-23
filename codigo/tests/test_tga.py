import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tga


class GlitchedAttraction(unittest.TestCase):
    def test_ordenes_y_estado(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            tga.send({"cordura": True, "reloj": True}, "camara", folder)
            order = (folder / "tga_orden.txt").read_text(encoding="utf-8")
            self.assertIn("cordura=1", order)
            self.assertIn("velocidad=0", order)
            self.assertIn("|camara", order)
            self.assertIsNone(tga.read_state(folder))
            (folder / "tga_estado.txt").write_text(
                "cordura=1\nresistencia=0\nvelocidad=0\ncongelar=1\nreloj=0\nparedes=0\ninfo=1\nbrillo=0\njugando=1\n"
                "cerca=Springtrap (4 m);Mangle (9 m)\nmodelos=Foxy\ncinematicas=\nmensaje=hola\n", encoding="utf-8-sig")
            state = tga.read_state(folder)
            self.assertEqual((state["powers"]["congelar"], state["playing"], state["nearby"], state["message"]),
                             (True, True, ["Springtrap (4 m)", "Mangle (9 m)"], "hola"))
            self.assertEqual((state["models"], state["cinematics"]), (["Foxy"], []))

    def test_copia_de_la_partida(self):
        values = [("spawn_h1", 4, bytes([0, 0, 0, 0, 0, 0, 8, 64])), ('con "comillas"', 3, b"\x01\xff")]
        with tempfile.TemporaryDirectory() as d:
            text = tga.backup_save(Path(d), read=lambda: values).read_text(encoding="utf-16")
        self.assertIn('"spawn_h1"=hex(4):00,00,00,00,00,00,08,40', text)
        self.assertIn('"con \\"comillas\\""=hex(3):01,ff', text)
        self.assertIn(tga.SAVE_KEY, text)


if __name__ == "__main__":
    unittest.main()
