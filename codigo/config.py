from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


def resource_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", app_dir()))


def data_dir() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home()) / "FnafLauncher"
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError:
        base = app_dir()
    return base


@dataclass
class Game:
    name: str
    app_id: int
    free: bool
    banner_file: str = ""
    music: str = ""
    store: str = ""
    section: str = "games"
    info: str = ""
    cover: str = ""
    graphic: Optional["Game"] = None
    classic: str = ""

    def find_local(self, rel: str) -> Optional[Path]:
        for base in (app_dir(), resource_dir()):
            p = base / rel
            if p.is_file():
                return p
        return None

    def banner_path(self) -> Optional[Path]:
        return self.find_local(self.banner_file) if self.banner_file else None

    def music_path(self) -> Optional[Path]:
        candidates = [self.music] if self.music else [f"music/{self.app_id}{e}" for e in (".mp3", ".wav", ".wma")]
        for rel in candidates:
            p = self.find_local(rel)
            if p:
                return p
        return None

    @property
    def store_url(self) -> str:
        if self.store:
            return self.store
        return f"https://store.steampowered.com/app/{self.app_id}"

    @property
    def run_url(self) -> str:
        return f"steam://rungameid/{self.app_id}"

    @property
    def banner_url(self) -> str:
        return f"https://cdn.cloudflare.steamstatic.com/steam/apps/{self.app_id}/header.jpg"


def _game(g: dict, section: str) -> Game:
    graphic = _game(g["graphic"], section) if g.get("graphic") else None
    return Game(str(g["name"]), int(g["app_id"]), bool(g.get("free", False)), str(g.get("banner_file", "")),
                str(g.get("music", "")), str(g.get("store", "")), section, str(g.get("info", "")),
                str(g.get("cover", "")), graphic, str(g.get("classic", "")))


def load_games() -> list[Game]:
    for base in (app_dir(), resource_dir()):
        path = base / "games.json"
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            return [
                _game(g, key)
                for key in ("games", "fangames", "books")
                for g in (raw[key] if key == "games" else raw.get(key, []))
            ]
        except FileNotFoundError:
            continue
        except (OSError, ValueError, KeyError, TypeError):
            return []
    return []


class UserConfig:

    def __init__(self, path: Optional[Path] = None):
        self.path = path or (data_dir() / "config.json")
        self.paths: dict[str, str] = {}
        self.music_on = True
        self.language = ""
        self.load()

    def load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            paths = data.get("paths", {})
            self.paths = {str(k): str(v) for k, v in paths.items()}
            self.music_on = bool(data.get("music_on", True))
            self.language = str(data.get("language", ""))
        except (OSError, ValueError, AttributeError):
            self.paths = {}

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = {"paths": self.paths, "music_on": self.music_on, "language": self.language}
            self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def get_valid(self, app_id: int) -> Optional[Path]:
        value = self.paths.get(str(app_id))
        if not value:
            return None
        p = Path(value)
        if p.is_file():
            return p
        self.paths.pop(str(app_id), None)
        self.save()
        return None

    def has_stale(self, app_id: int) -> bool:
        value = self.paths.get(str(app_id))
        return bool(value) and not Path(value).is_file()

    def set(self, app_id: int, exe: Path) -> None:
        self.paths[str(app_id)] = str(exe)
        self.save()
