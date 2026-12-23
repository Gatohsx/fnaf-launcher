from __future__ import annotations

import hashlib
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from config import data_dir

ENCODING = "latin-1"


def saves_dir() -> Path:
    return Path(os.environ.get("APPDATA") or Path.home()) / "MMFApplications"


def list_saves(folder: Optional[Path] = None) -> list[Path]:
    folder = folder or saves_dir()
    try:
        return sorted(p for p in folder.iterdir() if p.is_file())
    except OSError:
        return []



class IniFile:

    def __init__(self, path: Path):
        self.path = path
        raw = path.read_bytes().decode(ENCODING)
        self.newline = "\r\n" if "\r\n" in raw else "\n"
        self.lines: list[str] = raw.splitlines()
        self.trailing_newline = raw.endswith(("\n", "\r"))

    def _sections(self) -> dict[str, tuple[int, int]]:
        heads = [(i, ln.strip()[1:-1]) for i, ln in enumerate(self.lines)
                 if ln.strip().startswith("[") and ln.strip().endswith("]")]
        out = {}
        for n, (i, name) in enumerate(heads):
            end = heads[n + 1][0] if n + 1 < len(heads) else len(self.lines)
            out.setdefault(name, (i, end))
        return out

    def get(self, section: str, key: str) -> Optional[str]:
        rng = self._sections().get(section)
        if not rng:
            return None
        for ln in self.lines[rng[0] + 1:rng[1]]:
            k, sep, v = ln.partition("=")
            if sep and k.strip() == key:
                return v.strip()
        return None

    def items(self) -> dict[str, dict[str, str]]:
        res: dict[str, dict[str, str]] = {}
        for name, (a, b) in self._sections().items():
            d = res.setdefault(name, {})
            for ln in self.lines[a + 1:b]:
                k, sep, v = ln.partition("=")
                if sep and k.strip():
                    d[k.strip()] = v.strip()
        return res

    def set(self, section: str, key: str, value: str | int) -> None:
        value = str(value)
        rng = self._sections().get(section)
        if not rng:
            self.lines += [f"[{section}]", f"{key}={value}"]
            return
        a, b = rng
        for i in range(a + 1, b):
            k, sep, _ = self.lines[i].partition("=")
            if sep and k.strip() == key:
                self.lines[i] = f"{k}={value}"
                return
        end = b
        while end > a + 1 and not self.lines[end - 1].strip():
            end -= 1
        self.lines.insert(end, f"{key}={value}")

    def to_bytes(self) -> bytes:
        text = self.newline.join(self.lines) + (self.newline if self.trailing_newline else "")
        return text.encode(ENCODING)

    def save(self, backup_root: Optional[Path] = None) -> Path:
        bk = backup([self.path], backup_root)
        write_atomic(self.path, self.to_bytes())
        return bk


def write_atomic(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)



def backups_dir() -> Path:
    return data_dir() / "backups"


def backup(files: list[Path], root: Optional[Path] = None) -> Path:
    root = root or backups_dir()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest, n = root / stamp, 1
    while dest.exists():
        dest, n = root / f"{stamp}-{n}", n + 1
    dest.mkdir(parents=True)
    index = []
    for i, f in enumerate(files):
        if f.is_file():
            shutil.copy2(f, dest / f"{i}_{f.name}")
            index.append(f"{i}_{f.name}\t{f}")
    (dest / "index.txt").write_text("\n".join(index), encoding="utf-8")
    return dest


def list_backups(root: Optional[Path] = None) -> list[Path]:
    root = root or backups_dir()
    try:
        return sorted((p for p in root.iterdir() if (p / "index.txt").is_file()), reverse=True)
    except OSError:
        return []


def restore(backup_dir: Path) -> list[Path]:
    restored = []
    for line in (backup_dir / "index.txt").read_text(encoding="utf-8").splitlines():
        name, _, original = line.partition("\t")
        src = backup_dir / name
        if name and original and src.is_file():
            write_atomic(Path(original), src.read_bytes())
            restored.append(Path(original))
    return restored



@dataclass(frozen=True)
class Change:
    file: str
    section: str
    key: str
    old: Optional[str]
    new: Optional[str]

    def __str__(self) -> str:
        return f"{self.file} [{self.section}] {self.key}: {self.old!r} -> {self.new!r}"


def snapshot(folder: Optional[Path] = None) -> dict[str, dict[str, dict[str, str]]]:
    snap = {}
    for p in list_saves(folder):
        try:
            snap[p.name] = IniFile(p).items()
        except OSError:
            continue
    return snap


def diff(before: dict, after: dict) -> list[Change]:
    changes: list[Change] = []
    for fname in sorted(set(before) | set(after)):
        b, a = before.get(fname, {}), after.get(fname, {})
        for sec in sorted(set(b) | set(a)):
            bs, as_ = b.get(sec, {}), a.get(sec, {})
            for key in sorted(set(bs) | set(as_)):
                if bs.get(key) != as_.get(key):
                    changes.append(Change(fname, sec, key, bs.get(key), as_.get(key)))
    return changes


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]
