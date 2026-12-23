from __future__ import annotations

import ctypes
import time
import winreg
from pathlib import Path

import cargador
import memscan as m
from config import UserConfig, data_dir, resource_dir

APP_ID = 900528354
PROCESS = "The Glitched Attraction.exe"
SAVE_KEY = r"Software\PowerLine Studios\The Glitched Attraction"

POWERS = (("cordura", "🧠  Cordura infinita"), ("resistencia", "🏃  Correr sin cansarte"),
          ("velocidad", "⚡  Super velocidad"), ("congelar", "❄  Animatrónicos quietos"),
          ("reloj", "⏱  Parar el reloj"), ("paredes", "👻  Atravesar paredes (F7)"),
          ("info", "📊  Ver info y RNG (F9)"),
          ("brillo", "💡  Ver todo iluminado (F10)"))

PHASES = ("Entrada", "Pesadillas", "Toys", "Cursed", "Funtimes", "Accidente", "Lost Media", "Callejón", "Sótano",
          "El recuerdo")

SCENES = (("Intro Cutscene", "🎬  Cinemática de introducción"), ("Credits", "📜  Créditos"),
          ("Extras", "🖼  Sala de extras"), ("Main Menu", "🏠  Menú principal"))

CINEMATICS = {
    "BackAlley_CinematicEnd": "Final del callejón",
    "Basement_Cinematic_CameraEvents": "Escena del sótano",
    "ElevatorCrashCinematic_SetPlayer": "El ascensor se estrella",
    "End_Cinematic": "Cinemática final",
    "Ennard_CinematicAnimationEvents": "Aparece Ennard",
    "FNAF3_EndCinematic": "Final de FNaF 3",
    "Mind_FinalCutsceneManager": "Final de la mente",
    "Mind_IntroCinematic_Events": "Entrada a la mente",
    "Mind_StartCinematic_CameraEvents": "Comienzo en la mente",
    "Warehouse_FinalCinematicManager": "Final del almacén",
    "Warehouse_LadderCinematicEvents": "La escalera del almacén",
}


class TgaError(Exception):
    pass


def dev() -> bool:
    return (resource_dir() / "dev.flag").is_file()


def plugin_file() -> Path:
    return resource_dir() / ("tga_dev" if dev() else "tga") / "TrainerTGA.dll"


def find_game_dir() -> Path | None:
    exe = UserConfig().get_valid(APP_ID)
    if exe and (exe.parent / PROCESS).is_file():
        return exe.parent
    return None


def running() -> bool:
    return m.find_pid(PROCESS) is not None


def installed(game: Path) -> bool:
    return cargador.installed(game, [plugin_file()])


def install(game: Path) -> None:
    try:
        cargador.install(game, [plugin_file()])
    except PermissionError as e:
        raise TgaError("Windows no me dejó escribir en la carpeta del juego. Ciérralo y prueba otra vez.") from e
    except (OSError, ValueError, KeyError) as e:
        raise TgaError(f"No pude instalar el trainer: {e}") from e


def reg_text(values: list) -> str:
    lines = ["Windows Registry Editor Version 5.00", "", f"[HKEY_CURRENT_USER\\{SAVE_KEY}]"]
    for name, kind, data in values:
        quoted = name.replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'"{quoted}"=hex({kind:x}):' + ",".join(f"{b:02x}" for b in data))
    return "\r\n".join(lines) + "\r\n"


def _raw_values() -> list:
    advapi = ctypes.windll.advapi32
    values = []
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SAVE_KEY) as key:
        for i in range(winreg.QueryInfoKey(key)[1]):
            name = ctypes.create_unicode_buffer(16384)
            name_len, kind, size = ctypes.c_ulong(16384), ctypes.c_ulong(), ctypes.c_ulong(65536)
            data = (ctypes.c_ubyte * 65536)()
            if advapi.RegEnumValueW(ctypes.c_void_p(int(key)), i, name, ctypes.byref(name_len), None,
                                    ctypes.byref(kind), data, ctypes.byref(size)):
                raise OSError("no pude leer un dato de la partida")
            values.append((name.value, kind.value, bytes(data[:size.value])))
    return values


def backup_save(folder: Path | None = None, read=_raw_values) -> Path:
    target = (folder or data_dir()) / "copias_tga" / (time.strftime("%Y-%m-%d_%H-%M-%S") + ".reg")
    try:
        text = reg_text(read())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-16", newline="")
    except OSError as e:
        raise TgaError(f"No pude copiar tu partida, así que no hago nada: {e}") from e
    return target


ZONE_FLAG = "tga_zona_inicio.txt"


def zone_start(folder: Path | None = None) -> bool:
    return ((folder or data_dir()) / ZONE_FLAG).is_file()


def set_zone_start(on: bool, folder: Path | None = None) -> None:
    path = (folder or data_dir()) / ZONE_FLAG
    if on:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("1\n", encoding="utf-8")
    elif path.is_file():
        path.unlink()


def send(powers: dict, action: str = "", folder: Path | None = None) -> None:
    lines = [f"{key}={int(bool(powers.get(key)))}" for key, _ in POWERS]
    if action:
        lines.append(f"accion={time.time_ns()}|{action}")
    ((folder or data_dir()) / "tga_orden.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_state(folder: Path | None = None) -> dict | None:
    path = (folder or data_dir()) / "tga_estado.txt"
    try:
        if time.time() - path.stat().st_mtime > 3:
            return None
        pairs = dict(line.split("=", 1) for line in path.read_text(encoding="utf-8-sig").splitlines() if "=" in line)
        names = lambda key: [x for x in pairs.get(key, "").split(";") if x]
        return {"powers": {key: pairs[key] == "1" for key, _ in POWERS}, "playing": pairs["jugando"] == "1",
                "nearby": names("cerca"), "models": names("modelos"), "cinematics": names("cinematicas"),
                "message": pairs.get("mensaje", ""),
                "room": [tuple(x.split("|", 1)) for x in names("fila") if "|" in x],
                "groups": names("grupos"), "chosen": pairs.get("elegido", ""), "clips": names("clips"),
                "playing_clip": pairs.get("animando", ""), "light": int(pairs.get("luz", "0") or 0),
                "theme": int(pairs.get("sala", "0") or 0), "lamp": pairs.get("lampara", "0|8.0|3.0|70|1").split("|")}
    except (OSError, ValueError, KeyError):
        return None
