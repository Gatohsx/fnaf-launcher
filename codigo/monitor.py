from __future__ import annotations

import random
from functools import lru_cache

from PIL import Image, ImageDraw


@lru_cache(maxsize=2)
def _black(size: tuple) -> Image.Image:
    return Image.new("RGB", size)


def flip(base: Image.Image, screen: Image.Image, p: float) -> Image.Image:
    if p >= 1:
        return screen
    W, H = base.size
    if p <= 0:
        return base
    e = p * p * (3 - 2 * p)
    out = Image.blend(base, _black((W, H)), 0.65 * e)
    h = max(2, round(H * e))
    squeeze = round(W * 0.17 * (1 - e))
    dx = squeeze * W / (W - 2 * squeeze)
    warped = screen.transform((W, h), Image.QUAD, (-dx, 0, 0, H, W, H, W + dx, 0), Image.NEAREST)
    shape = [(squeeze, 0), (W - squeeze, 0), (W, h), (0, h)]
    mask = Image.new("L", (W, h), 0)
    ImageDraw.Draw(mask).polygon(shape, fill=255)
    out.paste(warped, (0, H - h), mask)
    d = ImageDraw.Draw(out)
    border = [(x, y + H - h) for x, y in shape]
    edge = max(6, H // 60)
    d.line(border + border[:1], fill=(38, 38, 46), width=edge, joint="curve")
    d.line(border[:2], fill=(150, 150, 165), width=max(2, edge // 3))
    return out


def static_burst(frame: Image.Image, noise: Image.Image, strength: float) -> Image.Image:
    strength = min(max(strength, 0.0), 1.0)
    W, H = frame.size
    out = Image.blend(frame, noise.point(lambda v: min(255, v * 3)), strength)
    for _ in range(int(7 * strength)):
        y = random.randrange(max(1, H - 40))
        strip = out.crop((0, y, W, y + random.randint(6, 36)))
        out.paste(strip, (random.randint(-70, 70), y))
    return out
