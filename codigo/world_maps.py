from __future__ import annotations

import mmap
import struct
import zlib
from pathlib import Path

from PIL import Image

import ps_art
import world_art
import world_walls as ww

ZONES = (("Fazbear Hills", 2048, 1134, 0), ("Choppy's Woods", 1738, 1766, 2), ("Dusting Fields", 552, 1382, 5),
         ("Lilygear Lake", 3476, 918, 8), ("Mysterious Mine", 1164, 3004, 11), ("Blacktomb Yard", 3716, 2576, 14),
         ("Deep-Metal Mine", 3574, 3338, 17), ("Pinwheel Circus", 2586, 2758, 20), ("Geist Lair", 5228, 2360, 50))
HIDDEN = (("Glitch 1", 8, 1, (500, 260), (10, 8, 24)), ("Glitch 2", 10, 7, (600, 700), (10, 8, 24)),
          ("Glitch 3", 11, 30, (760, 880), (170, 170, 190)), ("Old Man Consequences", 15, 0, (400, 240), (10, 8, 24)))
VIEW = (900, 466)
SIZE = (216, 112)


def _pieces(exe: Path, screen: int = ww.OVERWORLD):
    table, items, chunks = ww._level(exe, screen)
    kinds, pos = {}, 4
    for _ in range(struct.unpack_from("<I", items)[0]):
        parts = {}
        while True:
            cid, flags, size = struct.unpack_from("<HHI", items, pos)
            raw, pos = items[pos + 8:pos + 8 + size], pos + 8 + size
            if cid == 0x7F7F:
                break
            if cid in (ww.ITEM_HEADER, ww.ITEM_PROPS):
                parts[cid] = ww._decode(cid, flags, raw, table)
        handle, kind = struct.unpack_from("<hh", parts[ww.ITEM_HEADER])
        props = parts.get(ww.ITEM_PROPS) or b""
        if kind == 1 and len(props) >= 18:
            kinds[handle] = (None, struct.unpack_from("<H", props, 16)[0] + 1)
        elif kind == 0 and len(props) >= 29:
            area = struct.unpack_from("<II", props, 8)
            fill = struct.unpack_from("<H", props, 24)[0]
            if fill == 3:
                kinds[handle] = (area, struct.unpack_from("<H", props, 26)[0] + 1)
    body = next(ww._decode(c, f, x, table) for c, f, x in chunks if c == ww.INSTANCES)
    placed = []
    for i in range(struct.unpack_from("<I", body)[0]):
        _h, oi, x, y, _pt, _ph, layer, _f = struct.unpack_from("<HHiiHHHH", body, 4 + 20 * i)
        if oi in kinds and layer <= 2:
            area, image = kinds[oi]
            placed.append((layer, i, x, y, area, image))
    return [(x, y, area, image) for _layer, _i, x, y, area, image in sorted(placed, key=lambda p: p[:2])]


def flat(image: Image.Image) -> bool:
    return image.getcolors(1) is not None


def _images(exe: Path, wanted: set[int]) -> dict:
    out = {}
    with open(exe, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d:
        for handle, pos, packed in ps_art.entries(d):
            if handle in wanted:
                image = ps_art.decode(zlib.decompress(d[pos:pos + packed]))
                out[handle] = None if flat(image) else image
                if len(out) == len(wanted):
                    break
    return out


def draw(pieces: list, images: dict, spots=None, back=(10, 8, 24)) -> list[Image.Image]:
    out = []
    for cx, cy in spots or [(x, y) for _name, x, y, _area in ZONES]:
        left, top = cx - VIEW[0] // 2, cy - VIEW[1] // 2
        canvas = Image.new("RGBA", VIEW, back + (255,))
        for x, y, area, image in pieces:
            tile = images.get(image)
            width, height = area or (tile.size if tile else (0, 0))
            if not (x < left + VIEW[0] and y < top + VIEW[1] and x + width > left and y + height > top):
                continue
            if tile is None:
                continue
            box = (max(x, left), max(y, top), min(x + width, left + VIEW[0]), min(y + height, top + VIEW[1]))
            for tx in range(x + (box[0] - x) // tile.width * tile.width, box[2], tile.width):
                for ty in range(y + (box[1] - y) // tile.height * tile.height, box[3], tile.height):
                    part = (max(0, box[0] - tx), max(0, box[1] - ty),
                            min(tile.width, box[2] - tx), min(tile.height, box[3] - ty))
                    if part[0] < part[2] and part[1] < part[3]:
                        canvas.alpha_composite(tile, (tx + part[0] - left, ty + part[1] - top), part)
        out.append(canvas.resize(SIZE, Image.LANCZOS))
    return out


def load(exe: Path | None, folder: Path | None = None) -> dict:
    folder = folder or world_art.cache_dir()
    paths = [folder / f"zona4_{i}.png" for i in range(len(ZONES) + len(HIDDEN))]
    try:
        return {i: Image.open(path).convert("RGBA") for i, path in enumerate(paths)}
    except (OSError, ValueError):
        pass
    if not exe or not exe.is_file():
        return {}
    try:
        screens = [ww.OVERWORLD] + [screen for _n, screen, *_rest in HIDDEN]
        pieces = {screen: _pieces(exe, screen) for screen in screens}
        images = _images(exe, {p[3] for found in pieces.values() for p in found})
        thumbs = draw(pieces[ww.OVERWORLD], images)
        for _name, screen, _go, centre, back in HIDDEN:
            thumbs += draw(pieces[screen], images, [centre], back)
        folder.mkdir(parents=True, exist_ok=True)
        for path, thumb in zip(paths, thumbs):
            thumb.save(path)
    except (OSError, ValueError, KeyError, StopIteration, zlib.error, struct.error):
        return {}
    return dict(enumerate(thumbs))
