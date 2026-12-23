from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    import winreg
except ImportError:
    winreg = None


@dataclass
class DetectResult:
    installed: bool
    game_dir: Optional[Path] = None
    steam_found: bool = False
    message: str = ""
    demo: int = 0



_KV = re.compile(r'"([^"]*)"\s*"((?:[^"\\]|\\.)*)"')


def parse_vdf_pairs(text: str) -> list[tuple[str, str]]:
    return [(k, v.replace("\\\\", "\\")) for k, v in _KV.findall(text)]


def _read_text(path: Path) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None



def get_steam_path() -> Optional[Path]:
    if winreg is None:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            value, _ = winreg.QueryValueEx(key, "SteamPath")
    except OSError:
        return None
    try:
        path = Path(str(value))
        return path if path.is_dir() else None
    except (OSError, ValueError):
        return None


def get_library_folders(steam_path: Path) -> list[Path]:
    libraries: list[Path] = []

    def add(p: Path) -> None:
        if p not in libraries:
            libraries.append(p)

    add(steam_path)
    text = _read_text(steam_path / "steamapps" / "libraryfolders.vdf")
    if text:
        for key, value in parse_vdf_pairs(text):
            if key == "path" and value:
                add(Path(value))
    return libraries


DEMOS = {2948730: 3107070}


def find_game_dir(app_id: int, steam_path: Path) -> Optional[Path]:
    for lib in get_library_folders(steam_path):
        steamapps = lib / "steamapps"
        manifest = steamapps / f"appmanifest_{app_id}.acf"
        text = _read_text(manifest)
        if text is None:
            continue
        installdir = next((v for k, v in parse_vdf_pairs(text) if k.lower() == "installdir"), None)
        if not installdir:
            continue
        game_dir = steamapps / "common" / installdir
        if game_dir.is_dir():
            return game_dir
    return None


def detect_game(app_id: int, steam_path: Optional[Path] = None) -> DetectResult:
    try:
        steam = steam_path if steam_path is not None else get_steam_path()
        if steam is None:
            return DetectResult(False, None, False, "Steam no está instalado o no se encontró.")
        game_dir = find_game_dir(app_id, steam)
        demo = DEMOS.get(app_id)
        if game_dir is None and demo and (folder := find_game_dir(demo, steam)):
            return DetectResult(True, folder, True, "Instalado.", demo)
        if game_dir is None:
            return DetectResult(False, None, True, "El juego no está instalado en Steam.")
        return DetectResult(True, game_dir, True, "Instalado.")
    except Exception as exc:
        return DetectResult(False, None, False, f"Error al detectar: {exc}")


if __name__ == "__main__":
    aid = int(sys.argv[1]) if len(sys.argv) > 1 else 738060
    print(detect_game(aid))
