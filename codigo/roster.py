from __future__ import annotations

import json
import os
from pathlib import Path

import uitr as ctk

MAIN = [
    "Freddy Fazbear", "Bonnie", "Chica", "Foxy", "Toy Freddy", "Toy Bonnie", "Toy Chica", "Mangle",
    "Balloon Boy (BB)", "JJ", "Withered Chica", "Withered Bonnie", "The Marionette (Puppet)", "Golden Freddy",
    "Springtrap", "Phantom Mangle", "Phantom Freddy", "Phantom Balloon Boy", "Nightmare Freddy",
    "Nightmare Bonnie", "Nightmare Fredbear", "Nightmare", "Jack-O-Chica", "Nightmare Mangle", "Nightmarionne",
    "Nightmare Balloon Boy", "Old Man Consequences (OMC)", "Circus Baby", "Ballora", "Funtime Foxy", "Ennard",
    "Trash and the Gang", "Helpy", "Happy Frog", "Mr. Hippo", "Pigpatch", "Nedd Bear", "Orville Elephant",
    "Rockstar Freddy", "Rockstar Bonnie", "Rockstar Chica", "Rockstar Foxy", "Music Man", "El Chip",
    "Funtime Chica", "Molten Freddy", "Scrap Baby", "Scraptrap (Afton)", "Lefty", "Phone Guy",
]
SECRET_SLOTS = 6
DEFAULT_SECRETS = ["RWQFSFASXC (Shadow Bonnie)", "Plushtrap", "Nightmare Chica", "Bonnet", "The Minireenas", "Lolbit"]


def store_path() -> Path:
    base = Path(os.environ.get("APPDATA", str(Path.home()))) / "FnafLauncher"
    return base / "roster.json"


def load_secrets(path: Path | None = None) -> list[str]:
    path = path or store_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))["secrets"]
        out = [str(x).strip() for x in data][:SECRET_SLOTS]
    except (OSError, ValueError, KeyError, TypeError):
        out = list(DEFAULT_SECRETS)
    return out + [""] * (SECRET_SLOTS - len(out))


def save_secrets(names: list[str], path: Path | None = None) -> None:
    path = path or store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = [n.strip() for n in names][:SECRET_SLOTS]
    path.write_text(json.dumps({"secrets": clean}, ensure_ascii=False, indent=2), encoding="utf-8")


def filter_names(query: str) -> list[tuple[int, str]]:
    q = query.strip().lower()
    return [(i, n) for i, n in enumerate(MAIN, 1) if q in n.lower()]


class RosterWindow(ctk.CTkToplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Animatrónicos - Ultimate Custom Night")
        self.geometry("520x640")
        self.transient(master)
        self.entries: list[ctk.CTkEntry] = []
        self.level_entries: dict[int, ctk.CTkEntry] = {}

        ctk.CTkLabel(self, text="Animatrónicos", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(16, 2))
        ctk.CTkLabel(self, text="50 personajes en el orden del selector del juego; secretos según el wiki.",
                     text_color="#9a9aa6", wraplength=470).pack()

        box = ctk.CTkFrame(self)
        box.pack(padx=18, pady=(12, 6), fill="x")
        ctk.CTkLabel(box, text="Secretos de Dee Dee (solo salen con su cartel)", font=ctk.CTkFont(weight="bold")
                     ).pack(anchor="w", padx=12, pady=(10, 2))
        ctk.CTkLabel(box, text="Según el wiki de Dee Dee. Puedes corregir cualquier nombre. (Fredbear no es uno de ellos.)",
                     text_color="#7d8594", wraplength=440, justify="left").pack(anchor="w", padx=12)
        for i, name in enumerate(load_secrets()):
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=2)
            ctk.CTkLabel(row, text=f"Secreto {i + 1}", width=80, anchor="w").pack(side="left")
            e = ctk.CTkEntry(row, placeholder_text="(sin identificar)")
            if name:
                e.insert(0, name)
            e.pack(side="left", fill="x", expand=True)
            self.entries.append(e)
        self.status = ctk.CTkLabel(box, text="", text_color="#7fd18b")
        ctk.CTkButton(box, text="Guardar secretos", width=150, command=self.on_save).pack(pady=(8, 2))
        self.status.pack(pady=(0, 8))

        self.query = ctk.StringVar()
        ctk.CTkEntry(self, textvariable=self.query, placeholder_text="Buscar...", width=300).pack(pady=(6, 4))
        self.query.trace_add("write", lambda *_: self.fill())
        self.levels: dict[int, int] = {}
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=18)
        ctk.CTkButton(bar, text="Leer niveles del juego", width=170, command=self.read_levels).pack(side="left")
        self.lvl_status = ctk.CTkLabel(bar, text="Abre el selector de noche del juego y pulsa leer.",
                                       text_color="#9a9aa6", wraplength=260, justify="left")
        self.lvl_status.pack(side="left", padx=10)
        self.list = ctk.CTkScrollableFrame(self)
        self.list.pack(padx=18, pady=(2, 14), fill="both", expand=True)
        self.fill()
        self.after(150, lambda: self.winfo_exists() and self.focus_force())

    def fill(self) -> None:
        for w in self.list.winfo_children():
            w.destroy()
        for i, n in filter_names(self.query.get()):
            row = ctk.CTkFrame(self.list, fg_color="transparent")
            row.pack(fill="x")
            ctk.CTkLabel(row, text=f"{i:>2}.  {n}", anchor="w").pack(side="left")
            if self.levels:
                ctk.CTkButton(row, text="Poner", width=52, height=22,
                              command=lambda i=i: self.set_level(i)).pack(side="right")
                e = ctk.CTkEntry(row, width=44, height=22, justify="center")
                e.insert(0, str(self.levels.get(i, 0)))
                e.pack(side="right", padx=4)
                self.level_entries[i] = e

    def _with_game(self, fn):
        import ailevels
        import memscan
        pid = memscan.find_pid(memscan.DEFAULT_PROCESS)
        if not pid:
            raise ailevels.AiError("Ultimate Custom Night no está abierto.")
        proc = memscan.Proc(pid)
        try:
            return fn(ailevels, proc)
        finally:
            proc.close()

    def read_levels(self) -> None:
        try:
            vals = self._with_game(lambda a, p: a.read_levels(p))
        except Exception as e:
            self.lvl_status.configure(text=str(e), text_color="#e07070")
            return
        self.levels = {i: v for i, v in enumerate(vals, 1)}
        self.lvl_status.configure(text="Niveles leídos (0-20).", text_color="#7fd18b")
        self.fill()

    def set_level(self, i: int) -> None:
        try:
            n = int(self.level_entries[i].get())
            self._with_game(lambda a, p: a.set_level(p, i, n))
            self.lvl_status.configure(text=f"{MAIN[i - 1]} -> {max(0, min(20, n))}", text_color="#7fd18b")
        except Exception as e:
            self.lvl_status.configure(text=str(e), text_color="#e07070")

    def on_save(self) -> None:
        try:
            save_secrets([e.get() for e in self.entries])
            self.status.configure(text="Guardado.", text_color="#7fd18b")
        except OSError as e:
            self.status.configure(text=f"No se pudo guardar: {e}", text_color="#e07070")
