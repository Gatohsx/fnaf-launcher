from __future__ import annotations

import itertools
import mmap
import struct
import zlib
from pathlib import Path

import buscar_en_exe as b

OVERWORLD = 5
APP_NAME, EDITOR_FILE, COPYRIGHT, EVENTS = 0x2224, 0x222E, 0x223B, 0x333D
ITEMS, ITEM_HEADER, ITEM_PROPS, INSTANCES = 0x2229, 0x4444, 0x4446, 0x3338
MAGIC = 54

CELL = 8
BODY = (-15, -15, 16, 14)
INSET = 3
ROOMY = 400


def _rotate(v: int) -> int:
    return ((v << 7) | (v >> 1)) & 0xFF


def _table(texts) -> list[int]:
    raw = bytearray()
    for text in texts:
        for ch in text:
            raw += bytes(x for x in (ord(ch) & 0xFF, ord(ch) >> 8) if x)
    length = len(raw)
    key = (raw + bytearray(256))[:256]
    last = rot = MAGIC
    for i in range(length + 1):
        rot = _rotate(rot)
        key[i] ^= rot
        last = (last + key[i] * ((rot & 1) + 2)) & 0xFF
    key[length + 1] = last
    table = list(range(256))
    accum = hashed = MAGIC
    never_reset, i2, k = True, 0, 0
    for i in range(256):
        hashed = _rotate(hashed)
        if never_reset:
            accum = ((accum + (3 if hashed & 1 else 2)) * key[k]) & 0xFF
        if hashed == key[k]:
            hashed, k, never_reset = _rotate(MAGIC), 0, False
        i2 = (i2 + (hashed ^ key[k]) + table[i]) & 0xFF
        table[i], table[i2] = table[i2], table[i]
        k = (k + 1) & 0xFF
    return table


def _transform(data: bytearray, table: list[int]) -> bytearray:
    t, i, i2 = table[:], 0, 0
    for j in range(len(data)):
        i = (i + 1) & 0xFF
        i2 = (i2 + t[i]) & 0xFF
        t[i], t[i2] = t[i2], t[i]
        data[j] ^= t[(t[i] + t[i2]) & 0xFF]
    return data


def _decode(chunk_id: int, flags: int, data: bytes, table: list[int]) -> bytes | None:
    if flags in (0, 1):
        return b.open_chunk(flags, data)
    if flags == 2:
        return bytes(_transform(bytearray(data), table))
    body = bytearray(data[4:])
    if chunk_id & 1:
        body[0] ^= (chunk_id & 0xFF) ^ (chunk_id >> 8)
    _transform(body, table)
    stream = zlib.decompressobj()
    try:
        out = stream.decompress(bytes(body[4:]))
    except zlib.error:
        return None
    return out if stream.eof else None


def _level(exe: Path, screen: int):
    texts, frames, items = {}, [], None
    with open(exe, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d:
        pos = b.game_data(d)
        while pos + 8 <= len(d):
            cid, flags, size = struct.unpack_from("<HHI", d, pos)
            if cid in (APP_NAME, EDITOR_FILE, COPYRIGHT):
                body = b.open_chunk(flags, d[pos + 8:pos + 8 + size])
                texts[cid] = (body or b"").decode("utf-16le", "ignore").split("\0")[0]
            elif cid == ITEMS:
                items = d[pos + 8:pos + 8 + size]
            elif cid == b.FRAME and len(frames) <= screen:
                frames.append((flags, d[pos + 8:pos + 8 + size]))
            pos += 8 + size
            if cid == 0x7F7F:
                break
    if items is None or len(frames) <= screen:
        raise ValueError("no encuentro el mapa en el juego")
    first = list(b.chunks(b.open_chunk(*frames[0]) or b""))
    probe = next(c for c in first if c[0] == EVENTS)
    for order in itertools.permutations([texts.get(i, "") for i in (APP_NAME, COPYRIGHT, EDITOR_FILE)]):
        table = _table(order)
        if _decode(*probe, table) is not None:
            return table, items, list(b.chunks(b.open_chunk(*frames[screen]) or b""))
    raise ValueError("no pude abrir el mapa del juego")


def solid_rects(exe: Path, screen: int = OVERWORLD) -> list[tuple[int, int, int, int]]:
    table, items, chunks = _level(exe, screen)
    sizes, pos = {}, 4
    for _ in range(struct.unpack_from("<I", items)[0]):
        parts = {}
        while True:
            cid, flags, size = struct.unpack_from("<HHI", items, pos)
            raw, pos = items[pos + 8:pos + 8 + size], pos + 8 + size
            if cid == 0x7F7F:
                break
            if cid in (ITEM_HEADER, ITEM_PROPS):
                parts[cid] = _decode(cid, flags, raw, table)
        handle, kind = struct.unpack_from("<hh", parts[ITEM_HEADER])
        props = parts.get(ITEM_PROPS) or b""
        if kind in (0, 1) and len(props) >= 16 and struct.unpack_from("<H", props, 4)[0] == 1:
            sizes[handle] = struct.unpack_from("<II", props, 8)
    body = next(_decode(c, f, x, table) for c, f, x in chunks if c == INSTANCES)
    rects = []
    for i in range(struct.unpack_from("<I", body)[0]):
        _h, oi, x, y, _pt, _ph, _layer, _f = struct.unpack_from("<HHiiHHHH", body, 4 + 20 * i)
        if oi in sizes:
            w, h = sizes[oi]
            rects.append((x, y, x + w, y + h))
    return rects


class Walls:
    def __init__(self, rects):
        left, top, right, bottom = BODY
        self.blocked: set[tuple[int, int]] = set()
        for x0, y0, x1, y1 in rects:
            x0, y0, x1, y1 = x0 + INSET, y0 + INSET, x1 - INSET, y1 - INSET
            if x1 <= x0 or y1 <= y0:
                continue
            for cx in range((x0 - right) // CELL + 1, -((left - x1) // CELL)):
                for cy in range((y0 - bottom) // CELL + 1, -((top - y1) // CELL)):
                    self.blocked.add((cx, cy))
        xs = [c[0] for c in self.blocked] or [0]
        ys = [c[1] for c in self.blocked] or [0]
        self.limits = (min(xs), min(ys), max(xs), max(ys))

    def stuck(self, x: int, y: int) -> bool:
        return (round(x / CELL), round(y / CELL)) in self.blocked

    def _roomy(self, start: tuple[int, int]) -> bool:
        x0, y0, x1, y1 = self.limits
        seen, queue = {start}, [start]
        while queue and len(seen) < ROOMY:
            cx, cy = queue.pop()
            for nxt in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if nxt not in seen and nxt not in self.blocked and x0 <= nxt[0] <= x1 and y0 <= nxt[1] <= y1:
                    seen.add(nxt)
                    queue.append(nxt)
        return len(seen) >= ROOMY

    def escape(self, x: int, y: int) -> tuple[int, int] | None:
        if not self.stuck(x, y):
            return None
        cx, cy = round(x / CELL), round(y / CELL)
        closed: set[tuple[int, int]] = set()
        for radius in range(1, 200):
            ring = [(cx + dx, cy + dy) for dx in range(-radius, radius + 1) for dy in range(-radius, radius + 1)
                    if max(abs(dx), abs(dy)) == radius]
            ring.sort(key=lambda c: (c[0] - cx) ** 2 + (c[1] - cy) ** 2)
            for cell in ring:
                x0, y0, x1, y1 = self.limits
                if cell in self.blocked or cell in closed or not (x0 <= cell[0] <= x1 and y0 <= cell[1] <= y1):
                    continue
                if self._roomy(cell):
                    return cell[0] * CELL, cell[1] * CELL
                closed.add(cell)
        return None
