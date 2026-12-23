from __future__ import annotations

import ctypes
import io
import itertools
import re
import struct
import tempfile
import tkinter as tk
import wave
import zlib
from pathlib import Path
from tkinter import filedialog

import buscar_en_exe as game
import silencio
import steam_detect
from i18n import tr

UCN_APP_ID = 871720
_aliases = itertools.count(1)


def game_exe() -> Path:
    found = steam_detect.detect_game(UCN_APP_ID).game_dir
    exe = found / "Ultimate Custom Night.exe" if found else None
    return exe if exe and exe.is_file() else game.EXE


def extension(audio: bytes) -> str:
    return ".wav" if audio[:4] == b"RIFF" else ".ogg" if audio[:4] == b"OggS" else ".mp3"


def playable(audio: bytes) -> bytes:
    if audio[:4] != b"OggS":
        return audio
    try:
        import soundfile

        with soundfile.SoundFile(io.BytesIO(audio)) as source:
            channels, rate = source.channels, source.samplerate
            samples = bytes(source.buffer_read(dtype="int16"))
    except Exception as e:
        raise RuntimeError(f"{tr('No pude convertir este sonido:')} {e}") from e
    out = io.BytesIO()
    with wave.open(out, "wb") as target:
        target.setnchannels(channels)
        target.setsampwidth(2)
        target.setframerate(rate)
        target.writeframes(samples)
    return out.getvalue()


def file_name(number: int, name: str, audio: bytes) -> str:
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", name).strip(" .") or "sonido"
    return f"{number:03d} {clean}{extension(audio)}"


class Library:

    def __init__(self, exe: Path | None = None):
        self.exe = exe or game_exe()
        try:
            self.entries = game.sound_index(self.exe)
        except (OSError, ValueError, struct.error, zlib.error) as e:
            raise RuntimeError(f"{tr('No pude leer los sonidos de')} {self.exe}: {e}") from e
        self.names = [e[0] for e in self.entries]

    def label(self, index: int) -> str:
        return f"{index + 1:03d}  {self.names[index]}"

    def audio(self, index: int) -> bytes:
        return game.read_sound(self.exe, self.entries[index])


def mci(command: str) -> str:
    out = ctypes.create_unicode_buffer(128)
    error = ctypes.windll.winmm.mciSendStringW(command, out, 127, 0)
    if error:
        raise RuntimeError(f"Windows no pudo ({error}): {command.split()[0]}")
    return out.value


class Audio:

    def __init__(self, library: Library):
        self.library = library
        self.alias = f"ucnsonido{next(_aliases)}"
        self.folder = Path(tempfile.gettempdir()) / "ucn_sonidos" / self.alias
        self.volume = 80
        self.playing: int | None = None
        exe = getattr(library, "exe", None)
        self.game = exe.name if exe else None

    def play(self, index: int) -> None:
        self.stop()
        try:
            data = playable(self.library.audio(index))
            self.folder.mkdir(parents=True, exist_ok=True)
            path = self.folder / file_name(index + 1, self.library.names[index], data)
            path.write_bytes(data)
        except (OSError, zlib.error) as e:
            raise RuntimeError(f"{tr('No pude preparar el sonido:')} {e}") from e
        mci(f'open "{path}" type mpegvideo alias {self.alias}')
        self.playing = index
        self.set_volume(self.volume)
        mci(f"play {self.alias}")
        if self.game:
            silencio.callar(self, self.game)

    def set_volume(self, volume: float) -> None:
        self.volume = max(0, min(100, int(volume)))
        if self.playing is not None:
            try:
                mci(f"setaudio {self.alias} volume to {self.volume * 10}")
            except RuntimeError:
                pass

    def stop(self) -> None:
        if self.playing is not None:
            self.playing = None
            try:
                mci(f"close {self.alias}")
            except RuntimeError:
                pass
            silencio.soltar(self)

    def finished(self) -> int | None:
        if self.playing is None:
            return None
        try:
            if mci(f"status {self.alias} mode") != "stopped":
                return None
        except RuntimeError:
            pass
        index = self.playing
        self.stop()
        return index


class Player:

    def __init__(self, root, library: Library, game_name: str = "UCN"):
        self.root, self.library = root, library
        self.sound = Audio(library)
        self.shown: list[int] = []
        root.title(f"{tr('Sonidos de')} {game_name} ({len(library.names)})")
        root.geometry("460x600")

        self.search = tk.StringVar(master=root)
        self.search.trace_add("write", lambda *_: self.fill())
        tk.Label(root, text=tr("Buscar:")).pack(anchor="w", padx=8, pady=(8, 0))
        tk.Entry(root, textvariable=self.search).pack(fill="x", padx=8)

        box = tk.Frame(root)
        box.pack(fill="both", expand=True, padx=8, pady=8)
        self.list = tk.Listbox(box, activestyle="none", font=("Consolas", 10), exportselection=False)
        scroll = tk.Scrollbar(box, command=self.list.yview)
        self.list.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.list.pack(side="left", fill="both", expand=True)
        self.list.bind("<Double-Button-1>", lambda _e: self.play_selected())
        self.list.bind("<Return>", lambda _e: self.play_selected())

        bar = tk.Frame(root)
        bar.pack(fill="x", padx=8)
        for text, action in ((tr("▶ Reproducir"), self.play_selected), (tr("■ Parar"), self.stop),
                             (tr("Guardar todos…"), self.save_all)):
            tk.Button(bar, text=text, command=action).pack(side="left", padx=(0, 6))
        self.chain = tk.BooleanVar(master=root, value=False)
        tk.Checkbutton(bar, text=tr("Seguir con el siguiente"), variable=self.chain).pack(side="left")
        volume = tk.Scale(root, from_=0, to=100, orient="horizontal", label=tr("Volumen"),
                          command=lambda v: self.sound.set_volume(float(v)))
        volume.set(self.sound.volume)
        volume.pack(fill="x", padx=8)
        self.status = tk.Label(root, text=tr("Doble clic en un sonido para oírlo."), anchor="w")
        self.status.pack(fill="x", padx=8, pady=6)

        self.fill()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(250, self.watch)

    def fill(self) -> None:
        word = self.search.get().strip().lower()
        self.shown = [i for i, name in enumerate(self.library.names) if word in name.lower()]
        self.list.delete(0, "end")
        for i in self.shown:
            self.list.insert("end", self.library.label(i))

    def play_selected(self) -> None:
        picked = self.list.curselection()
        if picked:
            self.play(self.shown[picked[0]])
        elif self.shown:
            self.select(0)
            self.play(self.shown[0])

    def select(self, row: int) -> None:
        self.list.selection_clear(0, "end")
        self.list.selection_set(row)
        self.list.see(row)

    def play(self, index: int) -> None:
        try:
            self.sound.play(index)
        except RuntimeError as e:
            self.status.configure(text=str(e))
            return
        self.status.configure(text=f"{tr('Sonando:')} {self.library.names[index]}")

    def stop(self) -> None:
        self.sound.stop()
        self.status.configure(text="")

    def watch(self) -> None:
        if not self.root.winfo_exists():
            return
        index = self.sound.finished()
        if index is not None:
            self.status.configure(text="")
            if self.chain.get() and index in self.shown:
                row = self.shown.index(index) + 1
                if row < len(self.shown):
                    self.select(row)
                    self.play(self.shown[row])
        self.root.after(250, self.watch)

    def save_all(self) -> None:
        target = filedialog.askdirectory(parent=self.root, title=tr("¿En qué carpeta guardo los sonidos?"))
        if not target:
            return
        try:
            for i, name in enumerate(self.library.names):
                data = playable(self.library.audio(i))
                (Path(target) / file_name(i + 1, name, data)).write_bytes(data)
        except (OSError, RuntimeError, zlib.error) as e:
            self.status.configure(text=f"{tr('No pude guardar:')} {e}")
            return
        self.status.configure(text=tr(f"Guardados {len(self.library.names)} sonidos."))

    def close(self) -> None:
        self.sound.stop()
        self.root.destroy()


def open_window(master, exe: Path | None = None, game_name: str = "UCN") -> Player:
    library = Library(exe)
    window = tk.Toplevel(master)
    player = Player(window, library, game_name)
    window.after(150, window.focus_force)
    return player


def main() -> int:
    root = tk.Tk()
    try:
        Player(root, Library())
    except RuntimeError as e:
        tk.Label(root, text=str(e), padx=20, pady=20, wraplength=420).pack()
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
