from __future__ import annotations

import struct
from pathlib import Path

GLOBAL, SELF = -5, -1
FIRST_KEY = 100000
REAL = 0


def variables(data_win: Path) -> dict:
    data = data_win.read_bytes()
    pos = 8
    while pos < len(data):
        tag, size = data[pos:pos + 4], struct.unpack_from("<I", data, pos + 4)[0]
        if tag == b"VARI":
            break
        pos += 8 + size
    else:
        raise ValueError("data.win sin lista de variables.")
    out = {}
    for at in range(pos + 20, pos + 8 + size - 19, 20):
        name_at, scope, number = struct.unpack_from("<Iii", data, at)
        length = struct.unpack_from("<I", data, name_at - 4)[0]
        if number >= 0:
            out[(scope, data[name_at:name_at + length].decode("utf-8"))] = FIRST_KEY + number
    return out


def variables_yyc(exe: Path) -> dict:
    data = exe.read_bytes()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    count, opt = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
    base = struct.unpack_from("<I", data, pe + 24 + 28)[0]
    sections = []
    for i in range(count):
        o = pe + 24 + opt + 40 * i
        vsize, va, rsize, raw = struct.unpack_from("<IIII", data, o + 8)
        sections.append((base + va, max(vsize, rsize), raw))

    def text(va: int):
        for start, size, raw in sections:
            if start <= va < start + size and raw + (va - start) < len(data):
                at = raw + va - start
                end = data.find(b"\0", at, at + 80)
                chunk = data[at:end] if end > at else b""
                word = chunk.decode("ascii", "replace")
                return word if word.isascii() and word.isidentifier() else None
        return None

    words = struct.unpack_from("<%dI" % ((len(data) - 8) // 4), data, 0)
    best: list = []
    run: list = []
    last_at = -10
    for i in range(len(words) - 1):
        va, number = words[i], words[i + 1]
        if not FIRST_KEY <= number < FIRST_KEY + 20000:
            continue
        name = text(va)
        if name is None:
            continue
        if run and i == last_at + 2 and number == run[-1][1] + 1:
            run.append((name, number))
        else:
            if len(run) > len(best):
                best = run
            run = [(name, number)]
        last_at = i
    best = run if len(run) > len(best) else best
    return {(GLOBAL, name): number for name, number in best}


def signature(key: int) -> bytes:
    return struct.pack("<II", key, (key * 0x9E3779B1 + 1) & 0x7FFFFFFF)


class Vars:

    def __init__(self, proc, keys: dict):
        self.proc, self.keys = proc, keys
        self.entries: dict = {}

    def locate(self, wanted) -> set:
        import numpy as np
        by_key = {self.keys[w]: w for w in wanted if w in self.keys}
        found = {w: [] for w in by_key.values()}
        lo, hi = min(by_key, default=0), max(by_key, default=0)
        for base, size in self.proc.regions():
            data = self.proc.read(base, size) if by_key else None
            if not data:
                continue
            words = np.frombuffer(data[:len(data) // 4 * 4], dtype="<u4")
            if len(words) < 3:
                continue
            key, nxt = words[:-1], words[1:]
            with np.errstate(over="ignore"):
                hit = (key >= lo) & (key <= hi) & (nxt == ((key * np.uint32(0x9E3779B1) + np.uint32(1)) & np.uint32(0x7FFFFFFF)))
            for at in np.nonzero(hit)[0]:
                name = by_key.get(int(key[at]))
                if name and at >= 1:
                    found[name].append(base + (int(at) - 1) * 4)
        for name, addresses in found.items():
            self.entries[name] = [a for a in addresses if self._value(a, self.keys[name]) is not None]
        return {name for name in found if self.entries[name]}

    def _value(self, entry: int, key: int):
        raw = self.proc.read(entry, 12)
        if not raw or raw[4:] != signature(key):
            return None
        pointer = struct.unpack_from("<I", raw)[0]
        kind = self.proc.read(pointer + 12, 4) if pointer > 0x10000 else None
        return pointer if kind and struct.unpack("<I", kind)[0] & 0xFFFFFF == REAL else None

    def _pointers(self, name) -> list:
        key = self.keys[name]
        out = [p for p in (self._value(e, key) for e in self.entries.get(name, [])) if p]
        if not out:
            raise KeyError(f"No encuentro la variable {name[1]} (¿otra pantalla?).")
        return out

    def get(self, name) -> float:
        return struct.unpack("<d", self.proc.read(self._pointers(name)[0], 8))[0]

    def set(self, name, value: float) -> None:
        for pointer in self._pointers(name):
            self.proc.write(pointer, struct.pack("<d", float(value)))
