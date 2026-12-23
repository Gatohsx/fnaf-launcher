import json
import tempfile
import unittest
from pathlib import Path

import epic


class EpicTest(unittest.TestCase):
    def test_juego_de_epic_se_abre_por_epic(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "a.item").write_text(json.dumps({
                "InstallLocation": str(root / "juego"), "LaunchExecutable": "Juego.exe",
                "CatalogNamespace": "ns", "CatalogItemId": "item", "AppName": "app"}), encoding="utf-8")
            (root / "roto.item").write_text("{", encoding="utf-8")
            nada = root / "installations.jsonl"
            self.assertEqual(epic.launch_uri(root / "juego" / "Juego.exe", root, nada),
                             "com.epicgames.launcher://apps/ns%3Aitem%3Aapp?action=launch&silent=true")
            self.assertIsNone(epic.launch_uri(root / "otro" / "Juego.exe", root, nada))

    def test_el_launcher_nuevo_de_epic(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            lista = root / "installations.jsonl"
            lista.write_text("roto\n" + json.dumps({
                "dir": str(root / "juego"), "launchExecutable": "Juego.exe",
                "namespace": "ns", "itemId": "item", "artifactId": "app"}) + "\n", encoding="utf-8")
            self.assertEqual(epic.launch_uri(root / "juego" / "Juego.exe", root / "no", lista),
                             "com.epicgames.launcher://apps/ns%3Aitem%3Aapp?action=launch&silent=true")


if __name__ == "__main__":
    unittest.main()
