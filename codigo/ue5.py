from __future__ import annotations

import re
import struct
from functools import lru_cache

import memscan as m
from modbase import modules

NONE_BLOCK = re.compile(rb"..None..ByteProperty", re.S)


class Ue:
    def __init__(self, proc: m.Proc, module: tuple[str, int, int]):
        self.p = proc
        self.mod, self.base, self.size = module
        self.pool = self.blocks = self.objs = None
        self._names: dict[int, str] = {}

    def u64(self, a: int) -> int:
        d = self.p.read(a, 8)
        return struct.unpack("<Q", d)[0] if d else 0

    def i32(self, a: int) -> int:
        d = self.p.read(a, 4)
        return struct.unpack("<i", d)[0] if d else 0

    def ok(self, a: int) -> bool:
        return 0x10000 < a < 0x7FFFFFFFFFFF

    def image(self) -> bytes:
        if getattr(self, "_img", None) is None:
            buf = bytearray(self.size)
            for off in range(0, self.size, 1 << 16):
                d = self.p.read(self.base + off, min(1 << 16, self.size - off))
                if d:
                    buf[off:off + len(d)] = d
            self._img = bytes(buf)
        return self._img

    def find_pool(self) -> bool:
        block0 = None
        for base, size in self.p.regions():
            for off in range(0, size, 1 << 20):
                chunk = self.p.read(base + off, min((1 << 20) + 32, size - off))
                if not chunk:
                    continue
                hit = NONE_BLOCK.search(chunk)
                if hit:
                    block0 = base + off + hit.start()
                    break
            if block0:
                break
        if not block0:
            return False
        data = self.image()
        needle = struct.pack("<Q", block0)
        i = data.find(needle)
        while i >= 0:
            if i % 8 == 0:
                self.blocks = self.base + i
                self.pool = self.blocks - 0x10
                return True
            i = data.find(needle, i + 1)
        return False

    def fname(self, index: int, number: int = 0) -> str:
        if index in self._names:
            s = self._names[index]
        else:
            block, off = index >> 16, (index & 0xFFFF) * 2
            blk = self.u64(self.blocks + block * 8)
            head = self.p.read(blk + off, 2) if blk else None
            if not head:
                return f"?{index}"
            h = struct.unpack("<H", head)[0]
            ln, wide = h >> 6, h & 1
            raw = self.p.read(blk + off + 2, ln * (2 if wide else 1)) or b""
            s = raw.decode("utf-16le" if wide else "latin-1", "replace")
            self._names[index] = s
        return s if not number else f"{s}_{number - 1}"

    def fname_at(self, a: int) -> str:
        d = self.p.read(a, 8)
        if not d:
            return "?"
        idx, num = struct.unpack("<ii", d)
        return self.fname(idx, num)

    def find_objects(self) -> bool:
        data = self.image()
        for i in range(0, len(data) - 40, 8):
            ptr, pre, mx, num, mc, nc = struct.unpack_from("<QQiiii", data, i)
            if not (self.ok(ptr) and pre == 0 and 0x10000 <= mx <= 0x800000 and 5000 < num < mx and mc == (mx + 65535) // 65536
                    and nc == (num + 65535) // 65536):
                continue
            if self.ok(self.u64(ptr)):
                self.objs = self.base + i
                return True
        return False

    def count(self) -> int:
        return self.i32(self.objs + 0x14)

    def obj(self, i: int) -> int:
        chunks = self.u64(self.objs)
        chunk = self.u64(chunks + (i >> 16) * 8)
        return self.u64(chunk + (i & 0xFFFF) * 24) if chunk else 0

    def objects(self):
        for i in range(self.count()):
            o = self.obj(i)
            if o:
                yield i, o

    def cls(self, o: int) -> int:
        return self.u64(o + 0x10)

    def name(self, o: int) -> str:
        return self.fname_at(o + 0x18)

    def outer(self, o: int) -> int:
        return self.u64(o + 0x20)

    def path(self, o: int) -> str:
        parts = []
        for _ in range(12):
            if not o:
                break
            parts.append(self.name(o))
            o = self.outer(o)
        return ".".join(reversed(parts))

    def props(self, struct_ptr: int):
        out = []
        s = struct_ptr
        for _ in range(12):
            if not s:
                break
            f = self.u64(s + 0x50)
            for _ in range(2000):
                if not f:
                    break
                fc = self.u64(f + 8)
                out.append((self.fname_at(f + 0x20), self.fname_at(fc) if fc else "?", self.i32(f + 0x44), self.i32(f + 0x34), self.name(s)))
                f = self.u64(f + 0x18)
            s = self.u64(s + 0x40)
        return out


def attach(pid: int) -> Ue:
    proc = m.Proc(pid)
    mod = next(x for x in modules(pid) if "shipping" in x[0].lower() or x[0].lower().endswith(".exe"))
    ue = Ue(proc, mod)
    if not ue.find_pool():
        raise RuntimeError("No encuentro la tabla de nombres.")
    if not ue.find_objects():
        raise RuntimeError("No encuentro la lista de objetos.")
    return ue
