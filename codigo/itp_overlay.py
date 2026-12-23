from __future__ import annotations

import tkinter as tk
from tkinter import messagebox

import uitr as ctk

import itp
import itp_explorer as ex
from i18n import tr
import itp_tools
import memscan as m
import trainer_overlay as ov


def prepare(parent) -> bool:
    title = tr("Trainer de Into the Pit")
    game = itp.find_game_dir()
    if game is None:
        messagebox.showinfo(title, tr("No encuentro el juego. Pulsa Localizar juego en su tarjeta y elige "
                                      "FNaFIntoThePit.exe."), parent=parent)
        return False
    if itp.installed(game):
        return True
    if itp.running():
        messagebox.showinfo(title, tr("Cierra Into the Pit y pulsa Trainer otra vez para instalarlo."), parent=parent)
        return False
    if not messagebox.askyesno(title, tr("Hay que instalar el trainer en el juego. Añade nuestro trainer y lo apunta en la "
                                      "lista de arranque del juego, en:") + f"\n\n{game}\n\n" + tr("¿Instalar?"),
                               parent=parent):
        return False
    try:
        itp.install(game)
    except itp.ItpError as e:
        messagebox.showerror(title, str(e), parent=parent)
        return False
    messagebox.showinfo(title, tr("Instalado. Abre Into the Pit y verás el botón TRAINER encima del juego."), parent=parent)
    return True


class ItpOverlay:
    PROCESS = itp.PROCESS

    def __init__(self, root, on_close=None):
        self.root, self.on_close = root, on_close
        self.pid = self.hwnd = None
        self.powers = {key: False for key, _ in itp.POWERS}
        self.state: dict | None = None
        self.rooms: list[str] = []
        self.page: list | None = None
        self.achievements = False
        self.open = self._shown = self._closed = False
        self.offset = [0, 0]
        self._drag, self._moved, self._tick_n, self._wait = None, False, 0, 0

        win = self.win = tk.Toplevel(root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=ov.BG)
        outer = ctk.CTkFrame(win, fg_color=ov.BG, border_color=ov.ACCENT, border_width=2, corner_radius=0)
        outer.pack()
        left = ctk.CTkFrame(outer, fg_color="transparent")
        left.grid(row=0, column=0, sticky="n", padx=6, pady=6)
        self.flyout = ctk.CTkFrame(outer, fg_color=ov.CARD, corner_radius=10)
        self.page_title = ctk.CTkLabel(self.flyout, text="", font=("Segoe UI", 13, "bold"), text_color=ov.FG,
                                       wraplength=200, justify="left")
        self.page_title.pack(anchor="w", padx=10, pady=(8, 0))
        self.page_list = ctk.CTkScrollableFrame(self.flyout, fg_color="transparent", width=210, height=340)
        self.page_list.pack(padx=6, pady=6)
        self.pill = ctk.CTkLabel(left, text="⚡ Trainer", text_color=ov.FG, font=("Segoe UI", 14, "bold"), width=190,
                                 height=28, cursor="hand2")
        self.pill.pack()
        self.menu = ctk.CTkFrame(left, fg_color="transparent")
        self.power_btns = {key: self._button(self.menu, "", lambda k=key: self.toggle(k), ov.HOVER)
                           for key, _ in itp.POWERS}
        self.achievements_btn = self._button(self.menu, "", self.toggle_achievements, ov.CARD)
        self._button(self.menu, "🛠  Herramientas de dev  ›", self.open_tools, ov.CARD)
        self._button(self.menu, "🚪  Ir a una sala  ›", self.open_rooms, ov.CARD)
        self._button(self.menu, "🖼  Guardar imágenes", lambda: self.act("imagenes"), ov.CARD)
        self._button(self.menu, "🔭  Explorador (F7)", self.toggle_explorer, ov.CARD)
        self._button(self.menu, "✕  Cerrar trainer", self.close, "transparent")
        self.msg = ctk.CTkLabel(self.menu, text="", text_color=ov.MUTED, font=("Segoe UI", 11), wraplength=185,
                                justify="left")
        self.msg.pack(pady=(4, 0), anchor="w")
        self._paint()

        self.pill.bind("<ButtonPress-1>", self._press)
        self.pill.bind("<B1-Motion>", self._motion)
        self.pill.bind("<ButtonRelease-1>", self._release)
        win.update_idletasks()
        self._style()
        self.root.after(300, self._tick)

    def _button(self, parent, text, cmd, color):
        b = ctk.CTkButton(parent, text=text, command=cmd, fg_color=color, hover_color=ov.HOVER, text_color=ov.FG,
                          font=("Segoe UI", 12), corner_radius=8, height=30, width=180, anchor="w")
        b.pack(pady=3)
        return b

    def _paint(self) -> None:
        self.achievements_btn.configure(text="🏆  Logros: " + ("activados" if self.achievements else "bloqueados"))
        for key, text in itp.POWERS:
            on = self.powers[key]
            self.power_btns[key].configure(text=f"{text}: {'sí' if on else 'no'}",
                                           fg_color=ov.ACCENT if on else ov.HOVER)

    def _send(self, powers: dict, action: str = "", achievements: bool | None = None) -> bool:
        try:
            itp.send(powers, action, achievements=achievements)
        except OSError as e:
            self.msg.configure(text=str(e))
            return False
        self._wait = 4
        return True

    def toggle(self, key: str) -> None:
        wanted = {**self.powers, key: not self.powers[key]}
        if self._send(wanted):
            self.powers = wanted
            self._paint()

    def toggle_achievements(self) -> None:
        if self._send(self.powers, achievements=not self.achievements):
            self.achievements = not self.achievements
            self._paint()

    def act(self, action: str) -> None:
        self._send(self.powers, action)

    def open_tools(self) -> None:
        self._open_root("Herramientas de desarrollador", self._tool_groups)

    def open_rooms(self) -> None:
        self._open_root("Ir a una sala", self._room_page)

    def _open_root(self, title: str, paint) -> None:
        if self.page and self.page[0][0] == title:
            self.close_page()
            return
        self.page = [(title, paint)]
        self._show_page()
        self.flyout.grid(row=0, column=1, sticky="n", padx=(0, 6), pady=6)
        self._place()

    def _push(self, title: str, paint) -> None:
        self.page.append((title, paint))
        self._show_page()

    def _back(self) -> None:
        self.page.pop()
        self._show_page()

    def close_page(self) -> None:
        self.page = None
        self.flyout.grid_forget()
        self._place()

    def _show_page(self) -> None:
        title, paint = self.page[-1]
        self.page_title.configure(text=title)
        for child in self.page_list.winfo_children():
            child.destroy()
        if len(self.page) > 1:
            self._item("‹  Volver", self._back, "transparent")
        paint()

    def _item(self, text, cmd, color=ov.HOVER):
        b = self._button(self.page_list, text, cmd, color)
        b.configure(width=200)
        return b

    def _note(self, text: str) -> None:
        ctk.CTkLabel(self.page_list, text=text, text_color=ov.MUTED, wraplength=190, justify="left").pack(pady=4)

    def _tool_groups(self) -> None:
        for title, entries in itp_tools.GROUPS:
            self._item(f"{title}  ›", lambda t=title, e=entries: self._push(t, lambda: self._entries(e)))
        self._note("───────────")
        self._item("🏆  Todos los logros  ›",
                   lambda: self._push("Todos los logros", lambda: self._achievement_step(0)), "transparent")

    def _achievement_step(self, step: int) -> None:
        question, yes = itp_tools.ALL_ACHIEVEMENTS_STEPS[step]
        self._note(f"⚠ Paso {step + 1} de {len(itp_tools.ALL_ACHIEVEMENTS_STEPS)}\n\n{question}")
        buttons = [("No, mejor no", self._back, ov.ACCENT), (yes, lambda: self._achievement_yes(step), ov.HOVER)]
        if step == 1:
            buttons.reverse()
        for text, command, color in buttons:
            self._item(text, command, color)

    def _achievement_yes(self, step: int) -> None:
        if step + 1 < len(itp_tools.ALL_ACHIEVEMENTS_STEPS):
            self.page[-1] = ("Todos los logros", lambda: self._achievement_step(step + 1))
            self._show_page()
        else:
            self._do_dangerous(itp_tools.ALL_ACHIEVEMENTS)

    def _entries(self, entries: list) -> None:
        if not entries:
            self._note("La lista está vacía. Entra a la partida y vuelve a abrirla.")
        for text, target, warning in entries:
            if isinstance(target, list):
                self._item(text, lambda t=text, x=target: self._push(t, lambda: self._entries(x)))
            elif target.startswith("@"):
                self._item(text, lambda t=text, x=target: self._push(
                    t, lambda: self._entries(itp_tools.dynamic(x, self.state))))
            elif warning:
                self._item(text, lambda t=text, a=target, w=warning: self._push(t, lambda: self._confirm(a, w)))
            else:
                self._item(text, lambda a=target: self.act(a))

    def _confirm(self, action: str, warning: str) -> None:
        self._note(f"⚠ {warning}\n\nAntes guardo una copia de tu partida.")
        self._item("Sí, hacerlo", lambda: self._do_dangerous(action), ov.ACCENT)
        self._item("No, cancelar", self._back)

    def _do_dangerous(self, action: str) -> None:
        try:
            itp.backup_save()
        except itp.ItpError as e:
            self.msg.configure(text=str(e))
            return
        self.act(action)
        self._back()

    def _room_page(self) -> None:
        if not self.rooms:
            self._note("Entra a la partida para ver las salas.")
        for room in self.rooms:
            self._item(room.replace("_", " "), lambda r=room: self.act(f"sala|{r}"), ov.ACCENT)

    def toggle_explorer(self) -> None:
        try:
            ex.send("menu")
        except OSError as e:
            self.msg.configure(text=str(e))

    def _refresh(self) -> None:
        if self._wait > 0:
            self._wait -= 1
            return
        state = self.state = itp.read_state()
        if state is None:
            self.msg.configure(text="El juego no contesta. Si acabas de instalar, ciérralo y ábrelo otra vez.")
            return
        self.powers = state["powers"]
        self.achievements = state["achievements_on"]
        self._paint()
        if state["rooms"] != self.rooms:
            self.rooms = state["rooms"]
            if self.page and self.page[-1][1] == self._room_page:
                self._show_page()
        battery = state["battery"]
        lines = ["Entra a la partida." if battery < 0 else f"Batería: {battery}%"]
        if any(self.powers.values()) and state["achievements_safe"] and not self.achievements:
            lines.append("Con trucos no se guardan logros.")
        if state["message"]:
            lines.append(state["message"])
        self.msg.configure(text="\n".join(lines))

    def _press(self, e):
        self._drag, self._moved = (e.x_root, e.y_root, *self.offset), False

    def _motion(self, e):
        x, y, ox, oy = self._drag
        if abs(e.x_root - x) + abs(e.y_root - y) > 4:
            self._moved = True
            self.offset = [ox + e.x_root - x, oy + e.y_root - y]
            self._place()

    def _release(self, _e):
        if not self._moved:
            self.open = not self.open
            if self.open:
                self.menu.pack()
            else:
                if self.page:
                    self.close_page()
                self.menu.pack_forget()
            self._place()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        if self.on_close:
            self.on_close()

    def _style(self) -> None:
        self._own = ov.U.GetAncestor(self.win.winfo_id(), 2)
        style = ov.U.GetWindowLongPtrW(self._own, ov.GWL_EXSTYLE)
        ov.U.SetWindowLongPtrW(self._own, ov.GWL_EXSTYLE, style | ov.WS_EX_NOACTIVATE | ov.WS_EX_TOOLWINDOW)

    def _place(self) -> None:
        if not self.hwnd:
            return
        self.win.update_idletasks()
        x, y = ov.compute_position(ov.window_rect(self.hwnd), tuple(self.offset))
        ov.U.SetWindowPos(self._own, ov.HWND_TOPMOST, x, y, 0, 0, ov.SWP_NOSIZE | ov.SWP_NOACTIVATE)

    def _tick(self) -> None:
        if self._closed:
            return
        self._tick_n += 1
        try:
            if self._tick_n % 5 == 1:
                self.pid = m.find_pid(self.PROCESS)
                if not self.pid:
                    self.hwnd = None
                self._refresh()
            if self.pid and (not self.hwnd or not ov.U.IsWindowVisible(self.hwnd)):
                self.hwnd = ov.game_window(self.pid)
            fg = ov.U.GetForegroundWindow()
            in_game = bool(self.hwnd) and fg == self.hwnd and not ov.U.IsIconic(self.hwnd)
            if self.hwnd and (in_game or fg == self._own):
                self._place()
                if not self._shown:
                    self.win.deiconify()
                    self.win.attributes("-topmost", True)
                    self._place()
                    self._shown = True
            elif self._shown:
                self.win.withdraw()
                self._shown = False
        except Exception as e:
            self.msg.configure(text=f"Error: {e}")
        self.root.after(200, self._tick)
