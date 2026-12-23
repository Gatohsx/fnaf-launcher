import tempfile
import unittest
from pathlib import Path

import itp
import itp_tools


class ItpTest(unittest.TestCase):
    def test_orden_y_estado(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            itp.send({"linterna": True, "dios": False}, "sala|Cocina", folder)
            lines = (folder / "itp_orden.txt").read_text().splitlines()
            self.assertEqual(lines[:4], ["linterna=1", "dios=0", "velocidad=0", "congelar=0"])
            self.assertTrue(lines[4].startswith("accion=") and lines[4].endswith("|sala|Cocina"))
            self.assertIsNone(itp.read_state(folder))
            (folder / "itp_estado.txt").write_text(
                "linterna=1\ndios=0\nvelocidad=0\ncongelar=1\nbateria=87\nlogros=1\nsalas=Cocina;Sala_1\nmensaje=Hola que tal\n",
                encoding="utf-8-sig")
            state = itp.read_state(folder)
            self.assertEqual(state["powers"], {"linterna": True, "dios": False, "velocidad": False, "congelar": True})
            self.assertEqual((state["battery"], state["rooms"], state["message"]),
                             (87, ["Cocina", "Sala_1"], "Hola que tal"))

    def test_catalogo_de_herramientas(self):
        def walk(entries):
            for text, target, warning in entries:
                if isinstance(target, list):
                    yield from walk(target)
                else:
                    yield target, warning
        found = [x for _, entries in itp_tools.GROUPS for x in walk(entries)]
        found += list(walk(itp_tools.dynamic("@scene", {"scenes": ["Menu"]})))
        for target, warning in found:
            self.assertRegex(target, r"^(cmd\||ver\||@|puertas$|logros_todos$|estrellas$)")
            if any(x in target for x in ("|Load", "|GameEnd", "|DebugSave", "|DebugLoad", "Achievements", "logros", "estrellas")) \
                    and not target.startswith("ver|"):
                self.assertIsNotNone(warning, target)

    def test_todos_los_logros_pide_tres_veces(self):
        targets = [target for _, entries in itp_tools.GROUPS for _t, target, _w in entries]
        self.assertNotIn(itp_tools.ALL_ACHIEVEMENTS, targets)
        self.assertEqual(len(itp_tools.ALL_ACHIEVEMENTS_STEPS), 3)

    def test_copia_de_la_partida(self):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d) / "datos"
            source.mkdir()
            (source / "FNAFGameSaves").write_text("partida")
            copy = itp.backup_save(source, Path(d))
            self.assertEqual((copy / "FNAFGameSaves").read_text(), "partida")
            with self.assertRaises(itp.ItpError):
                itp.backup_save(Path(d) / "no_existe", Path(d))


if __name__ == "__main__":
    unittest.main()
