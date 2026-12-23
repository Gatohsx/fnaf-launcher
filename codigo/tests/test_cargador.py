import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cargador
import itp
import tga


def fake_game(folder) -> Path:
    data = Path(folder) / "Juego_Data"
    (data / "Managed").mkdir(parents=True)
    (data / cargador.ASSEMBLIES).write_text('{"names":["UnityEngine.dll","Assembly-CSharp.dll"],"types":[2,16]}', "utf-8")
    (data / cargador.STARTUP).write_text('{"root":[{"assemblyName":"Otro","nameSpace":"","className":"A",'
                                         '"methodName":"B","loadTypes":0,"isUnityClass":true}]}', "utf-8")
    return Path(folder)


class Loader(unittest.TestCase):
    def test_instala_actualiza_y_quita_sin_dejar_rastro(self):
        for module in (itp, tga):
            with self.subTest(module.__name__), tempfile.TemporaryDirectory() as d:
                game = fake_game(d)
                lists = [game / "Juego_Data" / name for name in (cargador.ASSEMBLIES, cargador.STARTUP)]
                before = [path.read_bytes() for path in lists]
                self.assertFalse(module.installed(game))
                module.install(game)
                module.install(game)
                self.assertTrue(module.installed(game))
                names = json.loads(lists[0].read_text("utf-8"))
                self.assertEqual(len(names["names"]), len(set(names["names"])))
                self.assertEqual(len(names["names"]), len(names["types"]))
                cargador.remove(game)
                self.assertEqual([path.read_bytes() for path in lists], before)
                self.assertEqual(list((game / "Juego_Data/Managed").iterdir()), [])

    def test_quita_nuestro_plugin_del_bepinex_viejo_y_respeta_los_demas(self):
        with tempfile.TemporaryDirectory() as d:
            game = fake_game(d)
            plugins = game / "BepInEx/plugins"
            plugins.mkdir(parents=True)
            for name in ("TrainerTGA.dll", "DeOtro.dll"):
                (plugins / name).write_bytes(b"x")
            tga.install(game)
            self.assertEqual([p.name for p in plugins.iterdir()], ["DeOtro.dll"])

    def test_si_una_actualizacion_pisa_las_listas_lo_nota(self):
        with tempfile.TemporaryDirectory() as d:
            game = fake_game(d)
            tga.install(game)
            (game / "Juego_Data" / cargador.STARTUP).write_text('{"root":[]}', "utf-8")
            self.assertFalse(tga.installed(game))

    def test_un_juego_que_no_es_unity_da_un_aviso(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(tga.installed(Path(d)))
            self.assertRaises(tga.TgaError, tga.install, Path(d))
            self.assertRaises(itp.ItpError, itp.install, Path(d))


if __name__ == "__main__":
    unittest.main()
