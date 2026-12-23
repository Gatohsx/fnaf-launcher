import struct
import unittest

import gm

NT = (gm.GLOBAL, "NT")


class FakeProc:
    def __init__(self):
        self.mem = bytearray(0x40000)
        self.base = 0x20000

    def regions(self):
        yield self.base, len(self.mem)

    def read(self, addr, size):
        at = addr - self.base
        return bytes(self.mem[at:at + size]) if 0 <= at and at + size <= len(self.mem) else None

    def write(self, addr, data):
        at = addr - self.base
        self.mem[at:at + len(data)] = data
        return True

    def variable(self, entry, value_at, key, value, kind=gm.REAL):
        self.write(self.base + entry, struct.pack("<I", self.base + value_at) + gm.signature(key))
        self.write(self.base + value_at, struct.pack("<dII", value, 0, kind))


class VarsTest(unittest.TestCase):
    def test_signature_drops_top_bit(self):
        self.assertEqual(struct.unpack("<II", gm.signature(100123)), (100123, 0x6AB72CAC))
        self.assertEqual(struct.unpack("<II", gm.signature(100122))[1] >> 31, 0)

    def test_read_and_write(self):
        proc = FakeProc()
        proc.variable(0x100, 0x200, 100147, 12.0)
        v = gm.Vars(proc, {NT: 100147})
        self.assertEqual(v.locate([NT]), {NT})
        v.set(NT, 4)
        self.assertEqual(v.get(NT), 4.0)

    def test_gone_entry_is_an_error(self):
        proc = FakeProc()
        proc.variable(0x100, 0x200, 100147, 12.0)
        v = gm.Vars(proc, {NT: 100147})
        v.locate([NT])
        proc.write(proc.base + 0x104, bytes(8))
        with self.assertRaises(KeyError):
            v.get(NT)


if __name__ == "__main__":
    unittest.main()
