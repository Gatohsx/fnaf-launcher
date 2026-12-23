import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

CHILD = r'''
import ctypes, sys, time
energy = ctypes.c_double(100.0)
print(ctypes.addressof(energy), flush=True)
path = sys.argv[1]
t0 = time.time()
while time.time() - t0 < 40:
    if energy.value > 60:
        energy.value -= 1.0
    with open(path, "w") as f:
        f.write(repr(energy.value))
    time.sleep(0.1)
'''


@unittest.skipUnless(sys.platform == "win32", "solo Windows")
class MemscanTests(unittest.TestCase):
    def setUp(self):
        import memscan
        self.m = memscan
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "energy.txt"
        real_python = getattr(sys, "_base_executable", sys.executable)
        self.child = subprocess.Popen([real_python, "-c", CHILD, str(self.out)], stdout=subprocess.PIPE, text=True)
        self.addr = int(self.child.stdout.readline())
        time.sleep(0.3)
        self.proc = self.m.Proc(self.child.pid)

    def tearDown(self):
        self.proc.close()
        self.child.kill()
        self.child.wait()
        self.tmp.cleanup()

    def energy(self) -> float:
        return float(self.out.read_text())

    def test_find_narrow_write_and_freeze(self):
        m = self.m
        cands = m.first_scan(self.proc, 100.0, kinds=("f64",))
        cur = m.read_value(self.proc, self.addr, "f64")
        self.assertLess(cur, 100.0)
        cands = m.first_scan(self.proc, cur, kinds=("f64",))
        self.assertIn(self.addr, [c.addr for c in cands])

        for _ in range(3):
            time.sleep(0.4)
            cands = m.next_scan(self.proc, cands, "decreased")
            self.assertIn(self.addr, [c.addr for c in cands])
        self.assertLess(len(cands), 50)

        target = next(c for c in cands if c.addr == self.addr)
        self.assertTrue(m.write_value(self.proc, target, 500.0))
        time.sleep(0.4)
        self.assertGreater(self.energy(), 400.0)

        fz = m.Freezer(self.proc)
        fz.start([(target, 100.0)])
        time.sleep(0.8)
        self.assertTrue(fz.active)
        self.assertAlmostEqual(self.energy(), 100.0, delta=1.5)
        fz.stop()
        self.assertFalse(fz.active)
        time.sleep(0.6)
        self.assertLess(self.energy(), 99.0)

    def test_first_range_finds_inexact_value(self):
        m = self.m
        cur = m.read_value(self.proc, self.addr, "f64")
        cands = m.first_range(self.proc, cur - 40, cur + 2, kinds=("f64",))
        self.assertIn(self.addr, [c.addr for c in cands])

    def test_refuses_unknown_process(self):
        self.assertEqual(self.m.repl("notepad.exe"), 1)


if __name__ == "__main__":
    unittest.main()
