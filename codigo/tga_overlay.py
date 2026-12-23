from __future__ import annotations

import os
from pathlib import Path

from uitr import messagebox

import memscan as m
import tga
import tga_screen
from drawn_overlay import DrawnOverlay

TITLE = "Trainer de The Glitched Attraction"
ZOOM = Path(os.environ.get("APPDATA", ".")) / "FnafLauncher" / "tga_tamano.txt"
PHOTOS = ZOOM.parent / "tga_fases"
PHASE_ART = ("Entrance", "Nightmares", "Toys", "Cursed", "Funtimes", "Vents", "LostMedia", "BackAlley", "Basement",
             "Memory")
ACTIONS = (("camara", "🎥  Cámara libre (F6)"), ("tp", "📍  Ir a la cámara (F8)"), ("caja", "🔓  Abrir caja de caras"),
           ("ocultos", "🐰  Traer a los ocultos"), ("fases", "🗺  Fases"), ("cinematicas", "🎬  Cinemáticas"),
           ("modelos", "🧸  Buscar modelos"))
DEV_ACTIONS = (("sala", "🧪  Sala de personajes"), ("zona", "🚪  Zona TEST"), ("logros", "🏆  Logros"))


def prepare(parent) -> bool:
    game = tga.find_game_dir()
    if game is None:
        messagebox.showinfo(TITLE, "No encuentro el juego. Pulsa Localizar juego en su tarjeta y elige "
                                   f"{tga.PROCESS}.", parent=parent)
        return False
    if tga.installed(game):
        return True
    if tga.running():
        messagebox.showinfo(TITLE, "Cierra el juego y pulsa Trainer otra vez para instalarlo.", parent=parent)
        return False
    if not messagebox.askyesno(TITLE, "Hay que instalar el trainer en el juego. Añade nuestro trainer y lo apunta en la "
                                      f"lista de arranque del juego, en:\n\n{game}\n\n¿Instalar?", parent=parent):
        return False
    try:
        tga.install(game)
    except tga.TgaError as e:
        messagebox.showerror(TITLE, str(e), parent=parent)
        return False
    messagebox.showinfo(TITLE, "Instalado. Abre el juego y verás la pastilla encima.", parent=parent)
    return True


class TgaOverlay(DrawnOverlay):
    def __init__(self, root, on_close=None):
        super().__init__(root, tga_screen, ZOOM, on_close)
        self.pid = None
        self.powers = {key: False for key, _ in tga.POWERS}
        self.state: dict | None = None
        self.page: list | None = None
        self.entries: list = []
        self.top = 0
        self._tick_n, self._wait = 0, 0
        self._start()
        self.root.after(300, self._tick)

    def _state(self) -> dict:
        actions = ACTIONS + (DEV_ACTIONS if tga.dev() else ())
        return {"hover": self.hover, "title": self.page[-1][0] if self.page else "Trainer", "message": self.message,
                "powers": [(key, text, self.powers[key]) for key, text in tga.POWERS], "actions": list(actions),
                "entries": None if not self.page else [(e[0], e[1]) if e[0] == "note" else (e[0], e[1], e[3], e[4])
                                                        for e in self.entries],
                "top": self.top, "any_on": any(self.powers.values())}

    def act(self, action: tuple) -> None:
        kind, *args = action
        if kind == "power":
            self.toggle(args[0])
        elif kind == "action":
            self._action(args[0])
        elif kind == "item":
            if args[0] < len(self.entries):
                self.entries[args[0]][2]()
                if self.page:
                    self._show_page()
        elif kind == "back":
            self._back()
        elif kind == "scroll":
            self.scroll(args[0])

    def wheel(self, action: tuple | None, step: int) -> None:
        self.scroll(-step)

    def scroll(self, rows: int) -> None:
        if self.page:
            last = tga_screen.last_top(tga_screen.layout(self._state()["entries"]))
            self.top = max(0, min(last, self.top + rows))

    def _action(self, key: str) -> None:
        pages = {"fases": self._phases, "cinematicas": self._cinematics, "modelos": self._models,
                 "sala": self._room, "zona": self._zone, "logros": self._achievements}
        if key in pages:
            title = dict(ACTIONS + DEV_ACTIONS)[key]
            self._open_root(title, pages[key])
        else:
            self._send(self.powers, key)

    def toggle(self, key: str) -> None:
        wanted = {**self.powers, key: not self.powers[key]}
        if self._send(wanted):
            self.powers = wanted

    def _item(self, text: str, command, color=None, art: str | None = None) -> None:
        self.entries.append(("item", text, command, color == "strong", art))

    def _note(self, text: str) -> None:
        self.entries.append(("note", text))

    def _open_root(self, title: str, paint) -> None:
        self.page, self.top = [(title, paint)], 0
        self._show_page()

    def _push(self, title: str, paint) -> None:
        self.page.append((title, paint))
        self.top = 0
        self._show_page()

    def _back(self) -> None:
        if self.page:
            self.page.pop()
        self.page, self.top = self.page or None, 0
        self._show_page()

    def _show_page(self) -> None:
        self.entries = []
        if self.page:
            self.page[-1][1]()

    def _room(self) -> None:
        state = self.state or {}
        self._note("Elegido: " + (state.get("chosen") or "(el que tengas delante)") +
                   "\nEn el juego: flechas mueven, RePág/AvPág suben y bajan, Inicio/Fin giran, "
                   "coma y punto eligen al anterior y al siguiente.")
        self._item("🧍  Poner a todos en fila", self._lineup, "strong")
        self._item("🎯  Elegir personaje  ›", lambda: self._push("Elegir personaje", self._pick))
        self._item("◀  Anterior", lambda: self._send(self.powers, "sel|ant"))
        self._item("▶  Siguiente", lambda: self._send(self.powers, "sel|sig"))
        self._item("🎞  Animaciones  ›", lambda: self._push("Animaciones", self._anims))
        self._item("🕴  Pose T", lambda: self._send(self.powers, "pose"))
        self._item("↺  Volver a su animación", lambda: self._send(self.powers, "normal"))
        self._item("⏯  Congelar / soltar a todos", lambda: self._send(self.powers, "quietos"))
        self._item("✋  Mover, girar, tamaño  ›", lambda: self._push("Mover, girar, tamaño", self._move))
        self._item("🏛  Salas  ›", lambda: self._push("Salas", self._themes))
        self._item("💡  Luz y sombras  ›", lambda: self._push("Luz y sombras", self._light))
        self._item("🔦  Lámpara (L)  ›", lambda: self._push("Lámpara", self._lamp))
        self._item("🔁  Reiniciar a este", lambda: self._send(self.powers, "reiniciar"))
        self._item("💾  Guardar acomodo", lambda: self._send(self.powers, "guardar"))
        self._item("↩  Orden original (todos)", lambda: self._send(self.powers, "orden"))

    def _zone(self) -> None:
        self._note("Un lugar hecho por el trainer, dentro del juego de verdad: caminas con tu personaje y su linterna, "
                   "abres puertas y entras a cada sección. En el juego, F11 vuelve al vestíbulo. "
                   "Mientras estés ahí no te pasa nada (sin daño, sin cordura baja, reloj parado).")
        self._item("🚪  Entrar a la zona TEST ahora", lambda: self._send(self.powers, "zona"), "strong")
        self._item("Abrir el juego directo ahí: " + ("sí" if tga.zone_start() else "no"), self._toggle_zone_start,
                   "strong" if tga.zone_start() else None)
        self._item("🏠  Ir al vestíbulo", lambda: self._send(self.powers, "zona|0"))
        self._item("🎭  Personajes (con animaciones)", lambda: self._send(self.powers, "zona|1"))
        self._item("🧸  Utilería (modelos sin nada)", lambda: self._send(self.powers, "zona|2"))
        self._item("🖼  Sprites del juego", lambda: self._send(self.powers, "zona|3"))
        self._item("🕹  Probador de minijuegos", lambda: self._send(self.powers, "zona|4"))

    def _achievements(self) -> None:
        self._note("Pone o quita las marcas de logros de la partida (cartel de logros del menú principal). "
                   "Si ya estás en el menú, vuelve a entrar a «Logros» del juego para verlos actualizados.")
        self._item("🏆  Dar todos los logros", lambda: self._send(self.powers, "logros|todos"), "strong")
        self._item("🗑  Quitar todos los logros", lambda: self._send(self.powers, "logros|nada"))

    def _toggle_zone_start(self) -> None:
        try:
            tga.set_zone_start(not tga.zone_start())
        except OSError as e:
            self.say(e)
        self._show_page()

    def _pick(self) -> None:
        state = self.state or {}
        room, groups = state.get("room", []), state.get("groups", [])
        if not room:
            self._note("Primero pulsa «Poner a todos en fila».")
            return
        self._item("👁  El que tengo delante", lambda: self._send(self.powers, "sel|auto"), "strong")
        for number, title in enumerate(groups):
            names = [n for g, n in room if g == str(number)]
            if names:
                self._item(f"{title.capitalize()}  ({len(names)})  ›",
                           lambda t=title, x=names: self._push(t.capitalize(), lambda: self._pick_group(x)))

    def _pick_group(self, names: list) -> None:
        for name in names:
            self._item(name, lambda n=name: self._send(self.powers, f"sel|{n}"))

    def _anims(self) -> None:
        state = self.state or {}
        self._note("Las propias primero; con 🔗 las de otros que encajan con su esqueleto; con 🛏 las que lo dejan "
                   "acostado (van al final y «Siguiente» las salta). Pulsa una para verla en bucle.")
        self._item("▶  Siguiente", lambda: self._send(self.powers, "animar"), "strong")
        self._item("◀  Anterior", lambda: self._send(self.powers, "animar|<"))
        self._item("🕴  Pose T", lambda: self._send(self.powers, "pose"))
        self._item("↺  Como estaba", lambda: self._send(self.powers, "normal"))
        clips = state.get("clips", [])
        self._note(f"{state.get('chosen', '')}: {len(clips)} animaciones" if clips else
                   "Buscando animaciones... (si sigue vacío, no tiene ninguna)")
        for index, name in enumerate(clips):
            extra = (" (de otro)" if name.startswith("~") else "") + (" (acostado)" if name.lstrip("~").startswith("_") else "")
            self._item(name.lstrip("~_") + extra, lambda i=index: self._send(self.powers, f"animar|#{i}"),
                       "strong" if name.lstrip("~_") == state.get("playing_clip") else None)

    def _move(self) -> None:
        self._note("Adelante es hacia donde mira la cámara. Elige el tamaño del paso:")
        for text, how in (("Fino (10 cm, 5°)", "fino"), ("Normal (50 cm, 15°)", "normal"), ("Grueso (2 m, 45°)", "grueso")):
            self._item(text, lambda h=how: self._send(self.powers, f"paso|{h}"))
        self._note("Mover")
        for text, how in (("⬅  Izquierda", "izq"), ("➡  Derecha", "der"), ("⬆  Adelante", "ade"), ("⬇  Atrás", "atr"),
                          ("🔼  Subir", "sub"), ("🔽  Bajar", "baj")):
            self._item(text, lambda h=how: self._send(self.powers, f"mover|{h}"))
        self._note("Girar (en los tres ejes)")
        for text, how in (("↶  Girar a la izquierda", "y+"), ("↷  Girar a la derecha", "y-"),
                          ("⤵  Inclinar hacia delante", "x+"), ("⤴  Inclinar hacia atrás", "x-"),
                          ("↩  Ladear a la izquierda", "z+"), ("↪  Ladear a la derecha", "z-")):
            self._item(text, lambda h=how: self._send(self.powers, f"rot|{h}"))
        self._item("🔄  Un cuarto de vuelta", lambda: self._send(self.powers, "girar"))
        self._note("Tamaño")
        self._item("➕  Más grande", lambda: self._send(self.powers, "tam|+"))
        self._item("➖  Más pequeño", lambda: self._send(self.powers, "tam|-"))

    THEMES = ("🍕  Pizzería", "🎭  Escenario con cortinas", "🏛  Galería de estatuas", "⬜  Estudio blanco",
              "🟦  Cuadrícula oscura")

    def _themes(self) -> None:
        self._note("Cambia el decorado; los personajes se quedan donde están. La galería les pone un plato de piedra debajo.")
        for number, text in enumerate(self.THEMES):
            on = (self.state or {}).get("theme") == number
            self._item(text + ("   ✓" if on else ""), lambda n=number: self._send(self.powers, f"sala|{n}"),
                       "strong" if on else None)

    def _lamp(self) -> None:
        lamp = (self.state or {}).get("lamp") or ["0", "8.0", "3.0", "70", "1"]
        on = lamp[0] == "1"
        self._note(f"Una linterna pegada a la cámara: alumbra a donde miras.\nRadio {lamp[1]} m · fuerza {lamp[2]} · "
                   f"{'foco, ' + lamp[3] + '°' if lamp[4] == '1' else 'bombilla (alumbra a todos lados)'}")
        self._item("💡  " + ("Apagar" if on else "Encender"), lambda: self._send(self.powers, "lampara|onoff"),
                   "strong" if on else None)
        for text, how in (("➕  Más radio", "r+"), ("➖  Menos radio", "r-"), ("🔆  Más fuerza", "f+"), ("🔅  Menos fuerza", "f-"),
                          ("📐  Cono más ancho", "a+"), ("📐  Cono más estrecho", "a-"),
                          ("🔀  Foco ↔ bombilla", "tipo")):
            self._item(text, lambda h=how: self._send(self.powers, f"lampara|{h}"))

    def _light(self) -> None:
        self._note("Estudio: tres lámparas, luz pareja para ver todo.\nFoco: sala a oscuras y un foco de teatro sobre el "
                   "elegido, con sombras.\nSombras fuertes: una sola luz dura, casi sin ambiente.")
        for number, text in enumerate(("☀  Estudio", "🔦  Foco sobre el elegido", "🌘  Sombras fuertes")):
            on = (self.state or {}).get("light") == number
            self._item(text + ("   ✓" if on else ""), lambda n=number: self._send(self.powers, f"luz|{n}"),
                       "strong" if on else None)
        self._note("Mover la luz principal")
        for text, how in (("⬅  Luz a la izquierda", "izq"), ("➡  Luz a la derecha", "der"),
                          ("⬆  Luz más alta", "arr"), ("⬇  Luz más baja", "aba")):
            self._item(text, lambda h=how: self._send(self.powers, f"luz|{h}"))

    def _lineup(self) -> None:
        try:
            tga.backup_save()
        except tga.TgaError as e:
            self.say(e)
            return
        self._send(self.powers, "fila")

    def _phases(self) -> None:
        self._note("Carga el nivel desde esa zona.")
        for number, name in enumerate(tga.PHASES):
            photo = PHOTOS / f"BackgroundButton_{PHASE_ART[number]}.png"
            self._item(f"{number + 1}. {name}",
                       lambda n=number, t=name: self._push(t, lambda: self._confirm_phase(n)),
                       art=str(photo) if photo.is_file() else None)

    def _confirm_phase(self, number: int) -> None:
        self._note("⚠ Esto cambia por dónde va tu partida.\n\nAntes guardo una copia.")
        self._item("Sí, ir ahí", lambda: self._go_phase(number), "strong")
        self._item("No, cancelar", self._back)

    def _go_phase(self, number: int) -> None:
        try:
            tga.backup_save()
        except tga.TgaError as e:
            self.say(e)
            return
        self._send(self.powers, f"fase|{number}")
        self._back()

    def _cinematics(self) -> None:
        for scene, text in tga.SCENES:
            self._item(text, lambda s=scene: self._send(self.powers, f"escena|{s}"))
        found = (self.state or {}).get("cinematics", [])
        self._note("Escenas de este nivel (de prueba: pueden salir raras)" if found
                   else "Dentro de un nivel salen aquí sus escenas.")
        for name in found:
            self._item("▶  " + tga.CINEMATICS.get(name, name),
                       lambda n=name: self._send(self.powers, f"cine|{n}"), "strong")

    def _models(self) -> None:
        found = (self.state or {}).get("models", [])
        if not found:
            self._note("Aquí no hay ninguno. Espera unos segundos o entra a un nivel.")
            return
        self._note("Pulsa uno y la cámara libre te lleva a verlo, aunque esté escondido.")
        for name in found:
            self._item(name, lambda n=name: self._send(self.powers, f"modelo|{n}"))

    def _send(self, powers: dict, action: str = "") -> bool:
        try:
            tga.send(powers, action)
        except OSError as e:
            self.say(e)
            return False
        self._wait = 2
        return True

    def _refresh(self) -> None:
        if self._wait > 0:
            self._wait -= 1
            return
        old = self.state or {}
        state = tga.read_state()
        if state is None:
            self.message = "El juego no contesta. Si acabas de instalar, ciérralo y ábrelo otra vez."
            return
        self.state, self.powers = state, state["powers"]
        watched = ("models", "cinematics", "clips", "playing_clip", "chosen", "room", "light", "theme", "lamp")
        if self.page and any(old.get(key) != state.get(key) for key in watched):
            self._show_page()
        lines = []
        if not state["playing"]:
            lines.append("Entra a un nivel.")
        elif state["nearby"]:
            lines.append("Cerca: " + ", ".join(state["nearby"][:4]))
        else:
            lines.append("Aquí no hay animatrónicos.")
        if state["message"]:
            lines.append(state["message"])
        self.message = "\n".join(lines)

    def _tick(self) -> None:
        if self._closed:
            return
        self._tick_n += 1
        try:
            if self._tick_n % 5 == 1:
                self.pid = m.find_pid(tga.PROCESS)
                if not self.pid:
                    self.hwnd = None
                self._refresh()
            self._follow(self.pid)
            self._redraw()
        except Exception as e:
            self.message = f"Error: {e}"
        self.root.after(200, self._tick)

    def close(self) -> None:
        if not self._closed:
            self._send({})
        super().close()
