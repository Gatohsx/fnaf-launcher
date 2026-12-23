from __future__ import annotations

import uitr as ctk

import trainer as tr


class TrainerWindow(ctk.CTkToplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("Trainer en vivo - Ultimate Custom Night")
        self.geometry("460x450")
        self.resizable(False, False)
        self.transient(master)
        self.installed = False
        self.overlay = None

        ctk.CTkLabel(self, text="Trainer en vivo", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=(18, 2))
        ctk.CTkLabel(self, text="Solo para tu partida de un jugador. Cierra Wand u otros trainers antes.",
                     text_color="#9a9aa6", wraplength=400).pack(pady=(0, 10))

        self.state_lbl = ctk.CTkLabel(self, text="", wraplength=410, justify="left")
        self.state_lbl.pack(padx=24, pady=(0, 8), anchor="w")

        self.install_btn = ctk.CTkButton(self, text="Activar trainer", width=200, command=self.on_install)
        self.install_btn.pack(pady=4)

        self.anchor_btn = ctk.CTkButton(self, text="Anclar al juego (overlay + F1/F3)", width=260,
                                        fg_color="#2e9e5b", hover_color="#38b86b", command=self.on_anchor)
        self.anchor_btn.pack(pady=(2, 4))

        box = ctk.CTkFrame(self)
        box.pack(padx=24, pady=10, fill="x")
        self.energy_var = ctk.BooleanVar(value=False)
        self.energy_sw = ctk.CTkSwitch(box, text="Energía infinita", variable=self.energy_var,
                                       command=self.on_energy, state="disabled")
        self.energy_sw.pack(anchor="w", padx=16, pady=(14, 6))
        ctk.CTkLabel(box, text="Mantiene la energía al máximo (99 %).", text_color="#7d8594").pack(anchor="w", padx=16)
        self.skip_btn = ctk.CTkButton(box, text="Saltar noche", width=160, command=self.on_skip, state="disabled")
        self.skip_btn.pack(anchor="w", padx=16, pady=(14, 14))

        self.status = ctk.CTkLabel(self, text="", wraplength=410, justify="left")
        self.status.pack(padx=24, anchor="w")
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=10)
        self.remove_btn = ctk.CTkButton(row, text="Quitar trainer", width=140, fg_color="#3a3a46",
                                        hover_color="#4d4d5c", command=self.on_remove, state="disabled")
        self.remove_btn.grid(row=0, column=0, padx=6)
        ctk.CTkButton(row, text="Cerrar", width=100, fg_color="#3a3a46", hover_color="#4d4d5c",
                      command=self.close).grid(row=0, column=1, padx=6)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()
        self.after(150, lambda: self.winfo_exists() and self.focus_force())
        self._tick()

    def say(self, text: str, error: bool = False, ok: bool = False) -> None:
        self.status.configure(text=text, text_color="#e07070" if error else ("#7fd18b" if ok else "#c9d1dc"))

    def _open(self):
        try:
            return tr.Trainer()
        except tr.TrainerError as e:
            self.say(str(e), error=True)
            return None

    def refresh(self) -> None:
        t = None
        foreign = False
        try:
            t = tr.Trainer()
            sites = t.sites()
            states = {s.state for s in sites.values()}
            foreign = "foreign" in states and states != {"patched"}
            if states == {"patched"}:
                self.installed = True
                self.state_lbl.configure(text="Juego detectado. Trainer activo.", text_color="#7fd18b")
                self.energy_var.set(t.energy_on())
            elif "foreign" in states:
                self.installed = False
                self.state_lbl.configure(text="Otro programa (¿Wand?) ya modifica el juego. Ciérralo y reinicia UCN.",
                                         text_color="#e0b070")
            else:
                self.installed = False
                self.state_lbl.configure(text="Juego detectado. Trainer sin activar.", text_color="#c9d1dc")
            found = True
        except tr.TrainerError as e:
            found = False
            self.installed = False
            self.state_lbl.configure(text=str(e), text_color="#e0b070")
        finally:
            if t:
                t.close()
        can_install = found and not self.installed and not foreign
        self.install_btn.configure(state="normal" if can_install else "disabled")
        for w in (self.energy_sw, self.skip_btn, self.remove_btn):
            w.configure(state="normal" if self.installed else "disabled")

    def _tick(self) -> None:
        if not self.winfo_exists():
            return
        self.refresh()
        self.after(2000, self._tick)

    def on_install(self) -> None:
        t = self._open()
        if not t:
            return
        try:
            self.say(t.install(), ok=True)
        except tr.TrainerError as e:
            self.say(str(e), error=True)
        finally:
            t.close()
        self.refresh()

    def on_energy(self) -> None:
        t = self._open()
        if not t:
            self.energy_var.set(False)
            return
        try:
            t.energy(bool(self.energy_var.get()))
            self.say("Energía infinita " + ("activada." if self.energy_var.get() else "desactivada."), ok=True)
        except tr.TrainerError as e:
            self.say(str(e), error=True)
        finally:
            t.close()

    def on_skip(self) -> None:
        t = self._open()
        if not t:
            return
        try:
            t.skip_night()
            self.say("Saltando la noche...", ok=True)
        except tr.TrainerError as e:
            self.say(str(e), error=True)
        finally:
            t.close()

    def on_remove(self) -> None:
        t = self._open()
        if not t:
            return
        try:
            t.energy(False)
            self.say(t.uninstall(), ok=True)
        except tr.TrainerError as e:
            self.say(str(e), error=True)
        finally:
            t.close()
        self.refresh()

    def on_anchor(self) -> None:
        import trainer_overlay
        if self.overlay is None:
            self.overlay = trainer_overlay.GameOverlay(self.master, on_close=self._overlay_closed)
        self.withdraw()

    def _overlay_closed(self) -> None:
        self.overlay = None
        if self.winfo_exists():
            self.deiconify()
            self.refresh()

    def close(self) -> None:
        if self.overlay is not None:
            self.destroy()
            return
        try:
            t = tr.Trainer()
        except tr.TrainerError:
            t = None
        if t:
            try:
                if any(s.state == "patched" for s in t.sites().values()):
                    t.energy(False)
                    t.uninstall()
            except tr.TrainerError:
                pass
            finally:
                t.close()
        self.destroy()
