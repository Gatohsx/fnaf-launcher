from __future__ import annotations

import struct

import ailevels
import pizzeria as ps
import ps_night

SALVAGE_SCREEN = 15
LEGAL_SCREEN = 3
WHO = {1: 2, 2: 3, 3: 4, 4: 5}
AGGRESSION_OI, CHARGE_OI, SHOCKS_OI, EARNED_OI, DAY_OI, SCARE_OI = 707, 689, 703, 702, 701, 709
ATTACK_AT = 1000
FULL_CHARGE = 300

BONUS_ATMOS, BONUS_HEALTH, BONUS_ENT, BONUS_REVENUE, BONUS_RISK = 204, 205, 206, 207, 208
NO_RISK = -200
PERFECT = 100

UPGRADES = ("printer", "hispeed", "handyman")


class _Screen:
    SCREEN = -1
    WHERE = ""

    def __init__(self, game: ps.Game):
        self.game = game

    def active(self) -> bool:
        return self.game.screen() == self.SCREEN

    def _objects(self, *ois):
        if not self.active():
            raise ailevels.AiError(self.WHERE)
        rh, _app = self.game._state()
        lst = ailevels._u32(self.game.proc, rh + ailevels.LIST_OFF)
        if not lst:
            raise ailevels.AiError("El juego todavía está cargando.")
        return ps_night.scan(self.game.proc, rh, lst, ois)

    def _get(self, found, oi: int) -> tuple[int, int]:
        if not found[oi]:
            raise ailevels.AiError("El juego todavía está cargando.")
        address = found[oi][0][1] + ailevels.COUNTER_OFF
        return address, ~ps_night._int(self.game.proc, address)

    def _put(self, found, oi: int, value: int) -> None:
        address, old = self._get(found, oi)
        if old != value and not self.game.proc.write(address, struct.pack("<i", ~value)):
            raise ailevels.AiError("No se pudo escribir en el juego.")


class Rescue(_Screen):
    SCREEN = SALVAGE_SCREEN
    WHERE = "Solo funciona dentro de un rescate."

    def __init__(self, game: ps.Game):
        super().__init__(game)
        self.calm = self.shock = False

    def step(self) -> None:
        if not (self.calm or self.shock) or not self.active():
            return
        found = self._objects(AGGRESSION_OI, CHARGE_OI, SHOCKS_OI, SCARE_OI)
        if self._get(found, SCARE_OI)[1]:
            return
        if self.calm:
            self._put(found, AGGRESSION_OI, 0)
        if self.shock:
            self._put(found, CHARGE_OI, FULL_CHARGE)
            self._put(found, SHOCKS_OI, 0)

    def meter(self) -> tuple[int, int]:
        found = self._objects(AGGRESSION_OI, EARNED_OI)
        return self._get(found, AGGRESSION_OI)[1], self._get(found, EARNED_OI)[1]


class Office(_Screen):

    SCREEN = ps.BLUEPRINT
    WHERE = "Solo funciona en el modo blueprint."

    def __init__(self, game: ps.Game):
        super().__init__(game)
        self.no_risk = self.perfect = False

    def step(self) -> None:
        if not (self.no_risk or self.perfect) or not self.active():
            return
        found = self._objects(BONUS_ATMOS, BONUS_HEALTH, BONUS_ENT, BONUS_REVENUE, BONUS_RISK)
        if self.no_risk:
            self._put(found, BONUS_RISK, NO_RISK)
        if self.perfect:
            for oi in (BONUS_ATMOS, BONUS_HEALTH, BONUS_ENT, BONUS_REVENUE):
                self._put(found, oi, PERFECT)


def buy_upgrades(path=None) -> None:
    path = path or ps.save_dir() / "FNAF6"
    if not path.is_file():
        raise ailevels.AiError("No encuentro tu partida. Juega un poco primero.")
    for key in UPGRADES:
        ps_night.write_key(path, key, "1")


def prepare_lawsuit(severity: int, path=None) -> None:
    path = path or ps.save_dir() / "FNAF6"
    if not 1 <= severity <= 10:
        raise ailevels.AiError("Hay 10 hojas de demanda.")
    for key, value in (("maxsuits", "1"), ("suit1", str(severity)), ("status1", "0"), ("clear1", "0")):
        ps_night.write_key(path, key, value)


def clear_lawsuits(path=None) -> None:
    path = path or ps.save_dir() / "FNAF6"
    if not path.is_file():
        raise ailevels.AiError("No encuentro tu partida. Juega un poco primero.")
    ps_night.write_key(path, "maxsuits", "0")


def prepare_rescue(day: int, path=None) -> None:
    path = path or ps.save_dir() / "FNAF6"
    if day not in WHO:
        raise ailevels.AiError("El rescate va del 1 al 4.")
    ps_night.write_key(path, "night", str(day))
    ps_night.write_key(path, f"m{day + 1}", "0")
