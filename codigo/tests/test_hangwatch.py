import faulthandler
import tempfile
import time
import unittest
from pathlib import Path

import hangwatch


class FakeWindow:
    def after(self, ms, fn):
        pass


class HangWatchTest(unittest.TestCase):
    def test_anota_donde_se_quedo(self):
        path = Path(tempfile.mkdtemp()) / "cuelgue.log"
        hangwatch.start(FakeWindow(), path, seconds=0.2)
        time.sleep(0.6)
        faulthandler.cancel_dump_traceback_later()
        text = path.read_text(encoding="utf-8")
        self.assertIn("test_anota_donde_se_quedo", text)


if __name__ == "__main__":
    unittest.main()
