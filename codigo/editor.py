from __future__ import annotations

import uitr as ctk

import savedit
import ucn_save as u

UCN_APP_ID = 871720


class UcnEditor(ctk.CTkToplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Editor de partida - Ultimate Custom Night")
        self.geometry("460x660")
        self.resizable(False, False)
        self.transient(master)
        self.entries: dict[str, ctk.CTkEntry] = {}
        self.original: dict[str, int] = {}

        ctk.CTkLabel(self, text="Editor de partida", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(18, 2))
        ctk.CTkLabel(self, text="Cierra el juego antes de guardar. Se hace una copia de seguridad cada vez.",
                     text_color="#9a9aa6", wraplength=400).pack(pady=(0, 10))

        self.form = ctk.CTkFrame(self)
        self.form.pack(padx=24, fill="x")
        self.status = ctk.CTkLabel(self, text="", wraplength=410, justify="left")
        self.status.pack(padx=24, pady=(12, 4), anchor="w")

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=8)
        self.save_btn = ctk.CTkButton(row, text="Guardar cambios", width=150, command=self.on_save)
        self.save_btn.grid(row=0, column=0, padx=6)
        ctk.CTkButton(row, text="Restaurar última copia", width=170, fg_color="#3a3a46", hover_color="#4d4d5c",
                      command=self.on_restore).grid(row=0, column=1, padx=6)
        ctk.CTkButton(self, text="Trainer en vivo...", width=170, fg_color="#2f5d8a", hover_color="#3b75ad",
                      command=self.open_trainer).pack(pady=(2, 4))
        ctk.CTkButton(self, text="Animatrónicos...", width=170, fg_color="#2f5d8a", hover_color="#3b75ad",
                      command=self.open_roster).pack(pady=(2, 4))
        ctk.CTkButton(self, text="Sonidos del juego...", width=170, fg_color="#2f5d8a", hover_color="#3b75ad",
                      command=self.open_sounds).pack(pady=(2, 4))
        ctk.CTkButton(self, text="Cerrar", width=100, fg_color="#3a3a46", hover_color="#4d4d5c",
                      command=self.destroy).pack(pady=(4, 14))
        self.load()
        self.after(150, self._focus)

    def open_trainer(self) -> None:
        import trainer_ui
        trainer_ui.TrainerWindow(self.master)

    def open_roster(self) -> None:
        import roster
        roster.RosterWindow(self.master)

    def open_sounds(self) -> None:
        import sonidos
        try:
            sonidos.open_window(self.master)
        except RuntimeError as e:
            self.set_status(str(e), error=True)

    def _focus(self) -> None:
        if self.winfo_exists():
            self.focus_force()

    def _field(self, r: int, key: str, label: str, hint: str, value: int) -> None:
        ctk.CTkLabel(self.form, text=label, anchor="w").grid(row=r, column=0, padx=(14, 8), pady=7, sticky="w")
        e = ctk.CTkEntry(self.form, width=90, justify="center")
        e.insert(0, str(value))
        e.grid(row=r, column=1, pady=7)
        ctk.CTkLabel(self.form, text=hint, text_color="#7d8594", anchor="w").grid(row=r, column=2, padx=10, sticky="w")
        self.entries[key] = e
        self.original[key] = value

    def load(self) -> None:
        for w in self.form.winfo_children():
            w.destroy()
        self.entries.clear()
        self.original.clear()
        try:
            s = u.UcnSave()
        except u.EditError as e:
            self.set_status(str(e), error=True)
            self.save_btn.configure(state="disabled")
            return
        self.save_btn.configure(state="normal")
        self._field(0, "hs", "High Score", f"0 - {u.MAX_HS}", s.high_score())
        for i, n in enumerate(sorted(u.ITEMS)):
            name, sure = u.ITEMS[n]
            self._field(i + 1, f"i{n}", name, f"0 - {u.MAX_QTY}" + ("" if sure else "   (sin confirmar)"),
                        s.item_qty(n))
        self.form.grid_columnconfigure(2, weight=1)
        self.set_status("Partida leída. Cambia los números y pulsa Guardar.")

    def set_status(self, text: str, error: bool = False, ok: bool = False) -> None:
        self.status.configure(text=text, text_color="#e07070" if error else ("#7fd18b" if ok else "#c9d1dc"))

    def on_save(self) -> None:
        if u.game_running():
            self.set_status("Ultimate Custom Night está abierto. Ciérralo del todo y vuelve a intentarlo.", error=True)
            return
        try:
            s = u.UcnSave()
            changed = []
            for key, entry in self.entries.items():
                raw = entry.get().strip()
                if not raw.lstrip("-").isdigit():
                    raise u.EditError(f"'{raw}' no es un número ({key}).")
                value = int(raw)
                if value != self.original[key]:
                    s.set_key(key, value)
                    changed.append(key)
            if not changed:
                self.set_status("No hay cambios que guardar.")
                return
            bk = s.save()
        except u.EditError as e:
            self.set_status(str(e), error=True)
            return
        self.load()
        self.set_status(f"Guardado ({len(changed)} cambio/s). Copia de seguridad: {bk.name}", ok=True)

    def on_restore(self) -> None:
        if u.game_running():
            self.set_status("Ultimate Custom Night está abierto. Ciérralo del todo y vuelve a intentarlo.", error=True)
            return
        backups = savedit.list_backups()
        if not backups:
            self.set_status("Todavía no hay copias de seguridad.", error=True)
            return
        try:
            latest = backups[0]
            savedit.backup([u.UcnSave().path])
            names = [p.name for p in savedit.restore(latest)]
        except Exception as e:
            self.set_status(f"No se pudo restaurar: {e}", error=True)
            return
        self.load()
        self.set_status(f"Repuesta la copia {latest.name} ({', '.join(names)}).", ok=True)
