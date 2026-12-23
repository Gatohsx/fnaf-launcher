from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import memscan
import savedit

SECTION = "CN"
EXE_NAME = "Ultimate Custom Night.exe"
MAX_HS, MAX_QTY = 99999, 99

ITEMS: dict[int, tuple[str, bool]] = {
    1: ("Frigid", True),
    2: ("3 Coins", True),
    3: ("Battery", True),
    4: ("DD Repel", True),
}

_ITEM_KEY = re.compile(r"^i(\d{1,3})$")

ALIASES = {"frigid": 1, "3coins": 2, "coins": 2, "coin": 2, "battery": 3, "bateria": 3,
           "ddrepel": 4, "repel": 4}


def resolve_key(name: str) -> str:
    raw = name.strip().lower()
    if raw == "hs" or _ITEM_KEY.match(raw):
        return raw
    squashed = re.sub(r"[\s_\-]+", "", raw)
    if squashed in ALIASES:
        return f"i{ALIASES[squashed]}"
    raise EditError(f"No conozco '{name}'. Usa: hs, frigid, coins, battery, ddrepel (o i1..i4).")


class EditError(Exception):
    pass


def game_running() -> bool:
    return memscan.find_pid(EXE_NAME) is not None


class UcnSave:
    def __init__(self, folder: Optional[Path] = None):
        self.folder = folder or savedit.saves_dir()
        self.path = self.folder / "CN"
        if not self.path.is_file():
            raise EditError(f"No existe {self.path}. Juega una partida primero para que se cree.")
        self.ini = savedit.IniFile(self.path)

    def values(self) -> dict[str, str]:
        return self.ini.items().get(SECTION, {})

    def high_score(self) -> int:
        return int(self.values().get("hs", "0") or 0)

    def item_qty(self, n: int) -> int:
        return int(self.values().get(f"i{n}", "0") or 0)

    def owned_items(self) -> dict[int, int]:
        out = {}
        for k, v in self.values().items():
            m = _ITEM_KEY.match(k)
            if m and v.lstrip("-").isdigit():
                out[int(m.group(1))] = int(v)
        return dict(sorted(out.items()))

    def set_high_score(self, value: int) -> None:
        if not 0 <= value <= MAX_HS:
            raise EditError(f"El High Score debe estar entre 0 y {MAX_HS}.")
        self.ini.set(SECTION, "hs", value)

    def set_item(self, n: int, qty: int) -> None:
        if not 1 <= n <= 999:
            raise EditError("Número de ítem no válido.")
        if not 0 <= qty <= MAX_QTY:
            raise EditError(f"La cantidad debe estar entre 0 y {MAX_QTY}.")
        self.ini.set(SECTION, f"i{n}", qty)

    def set_key(self, key: str, value: int) -> None:
        key = resolve_key(key)
        if key == "hs":
            self.set_high_score(value)
        elif _ITEM_KEY.match(key):
            self.set_item(int(key[1:]), value)
        else:
            raise EditError(f"Clave '{key}' no permitida. Solo: hs, i1, i2, i3...")

    def save(self, backup_root: Optional[Path] = None, check_running: bool = True) -> Path:
        if check_running and game_running():
            raise EditError("Ultimate Custom Night está abierto. Ciérralo del todo y vuelve a intentarlo.")
        return self.ini.save(backup_root)


def describe_item(n: int) -> str:
    name, sure = ITEMS.get(n, ("(desconocido)", False))
    return f"{name}{'' if sure else ' [por confirmar]'}"
