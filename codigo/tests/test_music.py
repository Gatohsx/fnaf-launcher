import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import music


class Fake:

    def __init__(self, delay: float = 0.0):
        self.sent, self.opened, self.threads, self.delay = [], [], set(), delay

    def __call__(self, cmd):
        verb = cmd.split()[0]
        self.sent.append(verb)
        self.threads.add(threading.get_ident())
        if verb == "open":
            self.opened.append(cmd.split('"')[1])
            time.sleep(self.delay)
        return 0, "paused"


class HoldTests(unittest.TestCase):
    def test_pause_resumes_where_it_was_and_is_not_restarted(self):
        fake = Fake()
        with mock.patch.object(music, "_mci", fake):
            player = music.MusicPlayer()
            player.play(Path("tema.mp3"))
            player.wait()
            fake.sent.clear()
            player.hold(True)
            player.hold(True)
            player.wait()
            player.keep_looping()
            player.play(Path("tema.mp3"))
            player.wait()
            player.hold(False)
            player.wait()
        self.assertEqual(fake.sent, ["pause", "resume"])


class SlowWindowsTests(unittest.TestCase):
    def test_the_window_never_waits_and_skipped_tracks_are_not_opened(self):
        fake = Fake(delay=0.5)
        with mock.patch.object(music, "_mci", fake):
            player = music.MusicPlayer()
            start = time.perf_counter()
            for name in ("a.mp3", "b.mp3", "c.mp3"):
                player.play(Path(name))
                player.hold(False)
                player.keep_looping()
            self.assertLess(time.perf_counter() - start, 0.1)
            player.wait()
        self.assertEqual(fake.opened[-1], "c.mp3")
        self.assertNotIn("b.mp3", fake.opened)
        self.assertEqual(player.current, Path("c.mp3"))
        self.assertNotIn(threading.get_ident(), fake.threads)


if __name__ == "__main__":
    unittest.main()
