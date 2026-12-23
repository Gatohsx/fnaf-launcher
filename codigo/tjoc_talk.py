from __future__ import annotations

import random

from i18n import tr

SHOW = 6.0
GAP = 3.0
STALE = 12.0
TIP_EVERY = 70.0
WIDTH = 54
TIPS = ("Cada flash que acierta a Freddy es una hora. Con 12, ganas.", "Si fallas el flash, Freddy huye a otro sitio.",
        "Si la luz se acaba, mueres. Dura 200 segundos: cambia el fusible MAIN.", "Cada fusible MAIN despierta a uno más: Bonnie, Foxy y Chica.",
        "Las magdalenas temen a la luz: alúmbralas y Chica se va.", "No alumbres a Bonnie: te tira al suelo de un puñetazo.",
        "Mira a Foxy por las cámaras y no se acercará.", "No uses el flash en la puerta donde está Foxy: te mata.",
        "Cada flash gasta un 15 % de la linterna.", "Si la linterna se queda floja, cámbiale el fusible.",
        "La tecla S te levanta de la silla y te saca de lo que mires.", "Retroceso también pausa el juego.",
        "Hay un logro por usar la linterna sin batería.", "Hay un logro por intentar pausar durante un susto.")


def wrap(text: str, width: int = WIDTH) -> str:
    if len(text) <= width:
        return text
    cuts = [i for i, letter in enumerate(text) if letter == " " and i <= width and len(text) - i - 1 <= width]
    cuts = [i for i in cuts if text[i - 1] in ".:," and text[i + 1:i + 2] not in ("?", "!", ":")] or cuts
    cut = min(cuts, key=lambda i: abs(i - len(text) / 2), default=0)
    return text[:cut] + "\n" + text[cut + 1:] if cut else text


class Announcer:
    def __init__(self, dice: random.Random | None = None):
        self.dice = dice or random.Random()
        self.pending: dict[str, tuple[float, str]] = {}
        self.places: dict[str, str] = {}
        self.told: set[str] = set()
        self.free = 0.0
        self.tip_at: float | None = None
        self.tips: list[str] = []

    def tip(self) -> str:
        if not self.tips:
            self.tips = self.dice.sample(TIPS, len(TIPS))
        return tr("Consejo: {}").format(tr(self.tips.pop()))

    def _once(self, now: float, key: str, true: bool, text: str) -> None:
        if true and key not in self.told:
            self.told.add(key)
            self.pending[key] = (now, text)
        elif not true:
            self.told.discard(key)

    def _watch(self, now: float, s: dict) -> None:
        for name, spot in s["places"].items():
            if spot == self.places.get(name):
                continue
            self.places[name] = spot
            text = {"Freddy": "Freddy está aquí: {}. Apúntale con el flash.", "Bonnie": "Bonnie está aquí: {}. No lo alumbres."}.get(name)
            if text and spot != "Fuera":
                self.pending[name] = (now, tr(text).format(tr(spot)))
            else:
                self.pending.pop(name, None)
        self._once(now, "foxy", s["foxy"] is not None and s["foxy"] < 25, tr("Foxy se acerca. Míralo por las cámaras."))
        self._once(now, "chica", s["chica"], tr("Chica ha soltado magdalenas. Alúmbralas todas, rápido."))
        left = s["power"]
        self._once(now, "power", left is not None and left < 45, tr("A la luz le quedan {} segundos. Cambia el fusible MAIN.").format(round(left or 0)))
        self._once(now, "torch", s["torch"] < 15, tr("La linterna no tiene batería. Cámbiale el fusible."))
        self._once(now, "half", s["hour"] == 6, tr("Vas por la mitad: 6 de 12."))
        self._once(now, "last", s["hour"] == 11, tr("Ciega a Freddy una vez más y ganas."))

    def step(self, now: float, s: dict | None) -> str | None:
        if not s or s["room"] or s["power"] is None and not s["held"]:
            return None
        if self.tip_at is None:
            self.tip_at = now + 15
        self._watch(now, s)
        self.pending = {k: v for k, v in self.pending.items() if now - v[0] < STALE}
        if now < self.free:
            return None
        for key in ("power", "chica", "foxy", "last", "torch", "Bonnie", "Freddy", "half"):
            if key in self.pending:
                return self._say(now, self.pending.pop(key)[1])
        if now >= self.tip_at:
            text = self._say(now, self.tip())
            self.tip_at = now + TIP_EVERY
            return text
        return None

    def _say(self, now: float, text: str) -> str:
        self.free, self.tip_at = now + SHOW + GAP, max(self.tip_at or 0, now + TIP_EVERY / 2)
        return wrap(text)
