from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

import cargador
import epic
import itp_explorer
from i18n import language, tr
import memscan as m
from config import UserConfig, data_dir, resource_dir

APP_ID = 2638370
PROCESS = "FNaFIntoThePit.exe"
SAVE_DIR = Path(os.environ.get("USERPROFILE", "")) / "AppData/LocalLow/Mega Cat Studios/FNaFIntoThePit/datastorage"


class ItpError(Exception):
    pass


def files_dir() -> Path:
    return resource_dir() / "itp"


def find_game_dir(manifests: Path = epic.MANIFESTS, installations: Path = epic.INSTALLATIONS) -> Path | None:
    exe = UserConfig().get_valid(APP_ID)
    if exe and (exe.parent / PROCESS).is_file():
        return exe.parent
    for game in epic.installed_games(manifests, installations):
        if (game.folder / PROCESS).is_file():
            return game.folder
    return None


def running() -> bool:
    return m.find_pid(PROCESS) is not None


def dlls() -> list[Path]:
    return [files_dir() / "TrainerITP.dll", itp_explorer.dll()]


def installed(game: Path) -> bool:
    return cargador.installed(game, dlls())


def install(game: Path) -> None:
    write_language()
    try:
        cargador.install(game, dlls())
    except PermissionError as e:
        raise ItpError(tr("Windows no me dejó escribir en la carpeta del juego. Cierra Into the Pit y prueba "
                          "otra vez; si sigue, abre el launcher como administrador.")) from e
    except (OSError, ValueError, KeyError) as e:
        raise ItpError(f"{tr('No pude instalar el trainer')}: {e}") from e


def backup_save(source: Path = SAVE_DIR, folder: Path | None = None) -> Path:
    target = (folder or data_dir()) / "copias_itp" / time.strftime("%Y-%m-%d_%H-%M-%S")
    try:
        shutil.copytree(source, target, dirs_exist_ok=True)
    except (OSError, shutil.Error) as e:
        raise ItpError(f"{tr('No pude copiar tu partida, así que no hago nada')}: {e}") from e
    return target


POWERS = (("linterna", "🔦  Linterna infinita"), ("dios", "🛡  Modo dios"), ("velocidad", "⚡  Super velocidad"),
          ("congelar", "❄  Animatrónicos quietos"))


def write_language(folder: Path | None = None) -> None:
    try:
        target = (folder or data_dir()) / "idioma.txt"
        if not target.is_file() or target.read_text(encoding="utf-8") != language():
            target.write_text(language(), encoding="utf-8")
    except OSError:
        pass


def send(powers: dict, action: str = "", folder: Path | None = None, achievements: bool | None = None) -> None:
    write_language(folder)
    lines = [f"{key}={int(bool(powers.get(key)))}" for key, _ in POWERS]
    if achievements is not None:
        lines.append(f"logros_on={int(achievements)}")
    if action:
        lines.append(f"accion={time.time_ns()}|{action}")
    ((folder or data_dir()) / "itp_orden.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _names(pairs: dict, key: str) -> list[str]:
    return [x for x in pairs.get(key, "").split(";") if x]


def read_state(folder: Path | None = None) -> dict | None:
    path = (folder or data_dir()) / "itp_estado.txt"
    try:
        if time.time() - path.stat().st_mtime > 3:
            return None
        pairs = dict(line.split("=", 1) for line in path.read_text(encoding="utf-8-sig").splitlines() if "=" in line)
        return {"powers": {key: pairs[key] == "1" for key, _ in POWERS}, "battery": int(pairs["bateria"]),
                "achievements_safe": pairs.get("logros") == "1", "achievements_on": pairs.get("logros_on") == "1",
                "rooms": _names(pairs, "salas"), "map": pairs.get("mapa", ""), "items": _names(pairs, "objetos"),
                "scenes": _names(pairs, "escenas"), "used": _names(pairs, "usados"),
                "message": pairs.get("mensaje", "")}
    except (OSError, ValueError, KeyError):
        return None
