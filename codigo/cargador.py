"""Nuestro cargador para juegos Unity (2020 o más nuevo): hace que el juego abra nuestras DLL al arrancar.

Unity lee al abrirse dos listas de su carpeta _Data: qué DLL cargar y qué funciones llamar. Aquí se copia la DLL a
_Data/Managed y se apunta en las dos. No hay programas ocultos ni se cambia ningún archivo de código del juego.
Quitarlo: python cargador.py quitar "<carpeta del juego>"
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ASSEMBLIES, STARTUP = "ScriptingAssemblies.json", "RuntimeInitializeOnLoads.json"
USER_DLL = 16
BEFORE_SCENE = 1
OURS = ("TrainerITP.dll", "ExploradorITP.dll", "TrainerTGA.dll")


def data_folder(game: Path) -> Path:
    for folder in sorted(game.glob("*_Data")):
        if (folder / ASSEMBLIES).is_file() and (folder / STARTUP).is_file():
            return folder
    raise FileNotFoundError(ASSEMBLIES)


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _write(path: Path, content: dict) -> None:
    """De golpe: si algo falla a medias, el archivo del juego queda como estaba."""
    temp = path.with_name(path.name + ".nuevo")
    temp.write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(temp, path)


def _entry(dll: str) -> dict:
    return {"assemblyName": Path(dll).stem, "nameSpace": "", "className": "Arranque", "methodName": "Iniciar",
            "loadTypes": BEFORE_SCENE, "isUnityClass": False}


def installed(game: Path, dlls: list[Path]) -> bool:
    """¿Están nuestras DLL, en su versión actual, y apuntadas en las dos listas?"""
    try:
        data = data_folder(game)
        names, root = _read(data / ASSEMBLIES)["names"], _read(data / STARTUP)["root"]
        return all(dll.name in names and _entry(dll.name) in root and not (game / "BepInEx/plugins" / dll.name).exists()
                   and (data / "Managed" / dll.name).read_bytes() == dll.read_bytes() for dll in dlls)
    except (OSError, ValueError, KeyError):
        return False


def _forget(assemblies: dict, startup: dict, names: set[str]) -> None:
    keep = [i for i, name in enumerate(assemblies["names"]) if name not in names]
    assemblies["names"], assemblies["types"] = ([assemblies[key][i] for i in keep] for key in ("names", "types"))
    stems = {Path(name).stem for name in names}
    startup["root"] = [x for x in startup["root"] if x["assemblyName"] not in stems]


def install(game: Path, dlls: list[Path]) -> None:
    data = data_folder(game)
    assemblies, startup = _read(data / ASSEMBLIES), _read(data / STARTUP)
    _forget(assemblies, startup, {dll.name for dll in dlls})
    for dll in dlls:
        (data / "Managed" / dll.name).write_bytes(dll.read_bytes())
        assemblies["names"].append(dll.name)
        assemblies["types"].append(USER_DLL)
        startup["root"].append(_entry(dll.name))
        (game / "BepInEx/plugins" / dll.name).unlink(missing_ok=True)
    _write(data / ASSEMBLIES, assemblies)
    _write(data / STARTUP, startup)


def remove(game: Path) -> None:
    """Deja las listas del juego sin nada nuestro y borra nuestras DLL."""
    data = data_folder(game)
    assemblies, startup = _read(data / ASSEMBLIES), _read(data / STARTUP)
    _forget(assemblies, startup, set(OURS))
    _write(data / STARTUP, startup)
    _write(data / ASSEMBLIES, assemblies)
    for name in OURS:
        (data / "Managed" / name).unlink(missing_ok=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "quitar":
        sys.exit(__doc__)
    remove(Path(sys.argv[2]))
    print("Quitado.")
