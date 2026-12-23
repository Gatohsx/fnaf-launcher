from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Iterator, NamedTuple
from urllib.parse import quote

MANIFESTS = Path(os.environ.get("PROGRAMDATA", "C:/ProgramData")) / "Epic/EpicGamesLauncher/Data/Manifests"
INSTALLATIONS = Path(os.environ.get("LOCALAPPDATA", "")) / "com.epicgames.eglv2/installations.jsonl"


class Installed(NamedTuple):
    folder: Path
    exe: Path
    ids: tuple[str, str, str]


def installed_games(manifests: Path = MANIFESTS, installations: Path = INSTALLATIONS) -> Iterator[Installed]:
    try:
        lines = installations.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        lines = []
    for line in lines:
        try:
            data = json.loads(line)
            folder = Path(data["dir"])
            yield Installed(folder, folder / data["launchExecutable"],
                            (data["namespace"], data["itemId"], data["artifactId"]))
        except (ValueError, KeyError, TypeError):
            continue
    for item in manifests.glob("*.item"):
        try:
            data = json.loads(item.read_text(encoding="utf-8"))
            folder = Path(data["InstallLocation"])
            yield Installed(folder, folder / data["LaunchExecutable"],
                            (data["CatalogNamespace"], data["CatalogItemId"], data["AppName"]))
        except (OSError, ValueError, KeyError, TypeError):
            continue


def launch_uri(exe: Path, manifests: Path = MANIFESTS, installations: Path = INSTALLATIONS) -> str | None:
    target = os.path.normcase(os.path.abspath(exe))
    for game in installed_games(manifests, installations):
        if os.path.normcase(os.path.abspath(game.exe)) == target:
            return "com.epicgames.launcher://apps/" + quote(":".join(game.ids), safe="") + "?action=launch&silent=true"
    return None
