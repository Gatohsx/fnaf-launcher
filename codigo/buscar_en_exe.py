from __future__ import annotations

import mmap
import struct
import sys
import zlib
from pathlib import Path

EXE = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Ultimate Custom Night\Ultimate Custom Night.exe")
FRAME, FRAME_NAME, SOUND_BANK = 0x3333, 0x3335, 0x6668


def game_data(d: bytes) -> int:
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    count = struct.unpack_from("<H", d, pe + 6)[0]
    first = pe + 24 + struct.unpack_from("<H", d, pe + 20)[0]
    end = max(sum(struct.unpack_from("<II", d, first + 40 * i + 16)) for i in range(count))
    return min(x for x in (d.find(b"PAMU", end), d.find(b"PAME", end)) if x >= 0) + 16


def chunks(b: bytes, pos: int = 0):
    while pos + 8 <= len(b):
        cid, flags, size = struct.unpack_from("<HHI", b, pos)
        yield cid, flags, b[pos + 8:pos + 8 + size]
        pos += 8 + size
        if cid == 0x7F7F:
            return


def open_chunk(flags: int, data: bytes):
    if flags == 0:
        return data
    if flags == 1:
        try:
            return zlib.decompress(data[8:])
        except zlib.error:
            return None
    return None


def texts(b: bytes):
    for start in (0, 1):
        for piece in b[start:].decode("utf-16le", "ignore").split("\0"):
            clean = "".join(c for c in piece if c.isprintable())
            if clean:
                yield clean


def sounds(bank: bytes):
    count = struct.unpack_from("<I", bank, 0)[0]
    pos = 4
    for _ in range(count):
        if pos + 32 > len(bank):
            return
        _handle, _check, _refs, size, _flags, _res, name_len = struct.unpack_from("<7I", bank, pos)
        pos += 28
        if bank[pos + 4:pos + 5] == b"\x78":
            packed = struct.unpack_from("<I", bank, pos)[0]
            data = zlib.decompress(bank[pos + 4:pos + 4 + packed])
            pos += 4 + packed
        else:
            data = bank[pos:pos + size]
            pos += size
        yield data[:2 * name_len].decode("utf-16le", "replace").rstrip("\0"), data[2 * name_len:]


def sound_index(path: Path) -> list[tuple[str, int, int, int, bytes]]:
    out: list[tuple[str, int, int, int, bytes]] = []
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d:
        pos = game_data(d)
        while pos + 8 <= len(d):
            cid, _flags, size = struct.unpack_from("<HHI", d, pos)
            if cid == SOUND_BANK:
                count, pos = struct.unpack_from("<I", d, pos + 8)[0], pos + 12
                for _ in range(count):
                    _h, _c, _r, full, _f, _res, name_len = struct.unpack_from("<7I", d, pos)
                    pos += 28
                    if d[pos + 4:pos + 5] != b"\x78":
                        stored, start = full, pos
                        head = d[pos:pos + 2 * name_len + 4]
                    else:
                        stored, start = struct.unpack_from("<I", d, pos)[0], pos + 4
                        head = zlib.decompressobj().decompress(d[start:start + min(stored, 4096)], 2 * name_len + 4)
                    name = head[:2 * name_len].decode("utf-16le", "replace").rstrip("\0")
                    out.append((name, start, stored, name_len, bytes(head[2 * name_len:])))
                    pos = start + stored
                break
            pos += 8 + size
            if cid == 0x7F7F:
                break
    return out


def read_sound(path: Path, entry: tuple[str, int, int, int, bytes]) -> bytes:
    _name, start, stored, name_len, _head = entry
    with open(path, "rb") as f:
        f.seek(start)
        data = f.read(stored)
    if data[:1] == b"\x78":
        data = zlib.decompress(data)
    return data[2 * name_len:]


def main(argv: list[str]) -> int:
    word = (argv[0] if argv else "lost").lower()
    if not EXE.is_file():
        print("No encuentro el juego en", EXE)
        return 1
    d = EXE.read_bytes()
    found, locked, frames, names = [], 0, [], []
    for cid, flags, data in chunks(d, game_data(d)):
        if cid == FRAME:
            for sub, f2, d2 in chunks(open_chunk(flags, data) or b""):
                body = open_chunk(f2, d2)
                if body is None:
                    locked += 1
                elif sub == FRAME_NAME:
                    frames.append(body.decode("utf-16le", "replace").rstrip("\0"))
        elif cid == SOUND_BANK:
            try:
                names = [n for n, _ in sounds(data)]
            except (struct.error, zlib.error) as e:
                print("No pude leer todos los sonidos:", e)
        else:
            body = open_chunk(flags, data)
            if body is None:
                locked += 1
            else:
                found += [(f"cajón {cid:#06x}", t) for t in texts(body) if word in t.lower()]
    found += [("pantalla", n) for n in frames if word in n.lower()]
    found += [("sonido", n) for n in names if word in n.lower()]

    print(f"Revisé: {len(frames)} pantallas y {len(names)} sonidos. Cajones cifrados que NO pude leer: {locked}")
    print(f"Coincidencias con '{word}': {len(found)}")
    for where, text in found:
        print(f"  [{where}] {text[:100]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
