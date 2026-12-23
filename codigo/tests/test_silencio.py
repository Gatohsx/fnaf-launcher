import tempfile
import unittest
from pathlib import Path
from unittest import mock

import silencio


class SilencioTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.mark = Path(folder.name) / "callado.txt"
        self.muted, self.running = False, True

        def apply(_game, on):
            if on is None:
                return self.muted if self.running else None
            changed = self.running and self.muted != on
            self.muted = on if self.running else self.muted
            return changed

        for patch in (mock.patch.object(silencio, "_mark", return_value=self.mark),
                      mock.patch.object(silencio, "_apply", apply),
                      mock.patch.object(silencio.m, "find_pid", lambda _n: 1 if self.running else None)):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(silencio._holders.clear)

    def test_calla_mientras_suena_y_devuelve_al_parar(self):
        silencio.callar("a", "juego.exe")
        self.assertTrue(self.muted)
        silencio.soltar("a")
        self.assertFalse(self.muted)
        self.assertFalse(self.mark.exists())

    def test_si_el_juego_se_cierra_callado_se_recupera_al_volver(self):
        silencio.callar("a", "juego.exe")
        self.running = False
        silencio.soltar("a")
        self.assertTrue(self.mark.exists())
        self.running = True
        silencio.recuperar()
        self.assertFalse(self.muted)
        self.assertFalse(self.mark.exists())

    def test_no_toca_un_juego_que_ya_estaba_silenciado(self):
        self.muted = True
        silencio.callar("a", "juego.exe")
        silencio.soltar("a")
        self.assertTrue(self.muted)


if __name__ == "__main__":
    unittest.main()
