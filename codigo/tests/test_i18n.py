import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import i18n
from config import UserConfig

ROOT = Path(__file__).resolve().parent.parent


class Idiomas(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("es")

    def test_traduce_y_respeta_numeros(self):
        i18n.set_language("en")
        self.assertEqual(i18n.tr("Jugar"), "Play")
        self.assertEqual(i18n.tr("Fazbear Frights, libro 12"), "Fazbear Frights, book 12")
        self.assertEqual(i18n.tr("Novela gráfica 2 de 3"), "Graphic novel 2 of 3")
        self.assertEqual(i18n.tr("algo sin traducir"), "algo sin traducir")
        i18n.set_language("zz")
        self.assertEqual(i18n.language(), "es")

    def test_todo_games_json_y_app_estan_traducidos(self):
        texts = set()

        def walk(node):
            if isinstance(node, dict):
                if node.get("info"):
                    texts.add(node["info"])
                node = list(node.values())
            if isinstance(node, list):
                for item in node:
                    walk(item)
        walk(json.loads((ROOT / "games.json").read_text(encoding="utf-8")))
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        texts |= {t.replace("\\n", "\n") for t in re.findall(r'\btr\("([^"]+)"', source)}
        missing = [t for t in texts if t not in i18n.TEXTS and re.sub(r"\d+", "#", t) not in i18n.TEXTS]
        self.assertEqual(missing, [])

    def test_los_huecos_coinciden(self):
        for key, translations in i18n.TEXTS.items():
            for text in translations:
                self.assertEqual((text.count("#"), text.count("{}")), (key.count("#"), key.count("{}")), key)

    def test_la_carga_va_de_12_a_6(self):
        from language_ui import hour_label
        self.assertEqual([hour_label(p) for p in (0, 0.2, 0.5, 0.99, 1)], ["12 AM", "1 AM", "3 AM", "5 AM", "6 AM"])

    def test_los_sonidos_se_crean(self):
        import wave
        import sfx
        with tempfile.TemporaryDirectory() as d:
            for name, seconds in (("night", 2.0), ("chime", 2.42), ("flip", 0.32)):
                with wave.open(str(sfx.sound_file(name, Path(d)))) as f:
                    self.assertAlmostEqual(f.getnframes() / f.getframerate(), seconds, places=2)

    def test_las_tarjetas_caen_hasta_su_sitio(self):
        from app import ease_bounce
        self.assertEqual((ease_bounce(-1), ease_bounce(0)), (0, 0))
        self.assertAlmostEqual(ease_bounce(1), 1)
        self.assertAlmostEqual(ease_bounce(5), 1)

    def test_el_monitor_sube_desde_abajo(self):
        from PIL import Image
        import monitor
        base, screen = Image.new("RGB", (300, 200), (0, 0, 200)), Image.new("RGB", (300, 200), (200, 0, 0))
        self.assertIs(monitor.flip(base, screen, 0), base)
        self.assertIs(monitor.flip(base, screen, 1), screen)
        half = monitor.flip(base, screen, 0.5)
        self.assertEqual(half.getpixel((150, 180)), (200, 0, 0))
        self.assertGreater(half.getpixel((150, 20))[2], 0)
        self.assertEqual(half.getpixel((150, 20))[0], 0)

    def test_el_idioma_se_guarda(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            config = UserConfig(path)
            self.assertEqual(config.language, "")
            config.language = "en"
            config.save()
            self.assertEqual(UserConfig(path).language, "en")


if __name__ == "__main__":
    unittest.main()
