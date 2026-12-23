from __future__ import annotations

import atexit
import math
import queue
import struct
import threading
import time

import memscan as m
import tjoc_talk
import uebp as bp
from ailevels import AiError
from i18n import tr

PROCESS = "JOY-Win64-Shipping.exe"
GAMEMODE, PLAYER, CONTROL = "BP_GameMode_Office_C", "BP_PlayerCharacter_SM_Office_Roaming_C", "BP_PlayerController_Classic_Office_C"
STATE, CLOCK, SCREEN = "BP_SM_Office_PlayerState_C", "BP_Office_Clock_C", "BP_SM_Office_Screen_C"
CUPCAKE, FUSE, SAVE, INSTANCE = "BP_SM_Office_ChicaCupcake_C", "BP_SM_Office_Fuse_Pickup_C", "BP_SaveGame_C", "BP_GameInstance_C"
CHATBOX, CHATPC, MESSAGE = "WBP_ChatBox_Main_C", "BP_SM_Office_Screen_ChatBox_C", "WBP_ChatMessage_C"
SUBTITLES, CAMERA = "WBP_Subtitles_C", "PlayerCameraManager_Roaming_Office_C"
TIMERS = 0xF0
NOTE = "#30ff60"
FOE = "BP_Enemy_Stationary_Base_Office_{}_C"
BLACKOUT = ("BP_InnerFreddy_Toreador_C", "BP_InnerFreddy_JS_C")
FOES = ("Freddy", "Bonnie", "Foxy", "Chica")
SPOTS = {1: "Puerta izquierda", 7: "Puerta izquierda", 5: "Puerta izquierda", 6: "Ventana", 8: "Ventana", 4: "Ventana",
         3: "Puerta principal", 2: "Puerta principal", 0: "Puerta principal"}
SEAT = "BP_Pawn_SM_Office_Stationary_C"
LEVEL = "/Game/Game/Levels/StoryMode/Office/Maps/Office_Full"
_CH, _LR = "/Game/Game/Characters/", "/Game/Game/Levels/StoryMode/LivingRoom/"
_OF = "/Game/Game/Levels/StoryMode/Office/"

PC_TURN = -90
ROOM = (0.0, 30000.0, 3000.0)
IGNITED, CREATOR, CAKE = "ignited", "creator", "cake"
DOLLS = (("freddy", "Freddy", _CH + "Ignited/Freddy/SK_Ignited_Freddy", IGNITED, "freddy_lr_room_idle"),
         ("bonnie", "Bonnie", _CH + "Ignited/Bonnie/SK_Ignited_Bonnie", IGNITED, "SK_Bonnie_Office_Center_Right"),
         ("chica", "Chica", _CH + "Ignited/Chica/Ignited_Chica_send", IGNITED, "freddy_lr_room_idle"),
         ("foxy", "Foxy", _CH + "Ignited/Foxy/SK_Ignited_Foxy_OLD", IGNITED, "Foxy_Office_Idle_1"),
         ("inner", "Freddy interior", _CH + "Inner/Freddy/SK_Inner_Freddy", IGNITED, "Inner_freddy_JS"),
         ("cake", "Magdalena", _CH + "Ignited/Cupcakes/SK_IgnitedCupcake_3", CAKE, "SK_IgnitedCupcake_idle1"),
         ("creator", "The Creator", _CH + "Player/Full/SK_TheCreator", CREATOR, "SK_TheCreator_phonecall_loop"))

CLIPS = {
    IGNITED: {
        "freddy_lr_room_idle": "/Game/Game/Levels/StoryMode/LivingRoom/Animations/Freddy/freddy_lr_room_idle",
        "freddy_lr_room_walk": "/Game/Game/Levels/StoryMode/LivingRoom/Animations/Freddy/freddy_lr_room_walk",
        "freddy_lr_room_run": "/Game/Game/Levels/StoryMode/LivingRoom/Animations/Freddy/freddy_lr_room_run",
        "freddy_lr_room_js": "/Game/Game/Levels/StoryMode/LivingRoom/Animations/Freddy/freddy_lr_room_js",
        "bonnie_lr_room_walk": "/Game/Game/Levels/StoryMode/LivingRoom/Animations/Bonnie/bonnie_lr_room_walk",
        "bonnie_lr_room_run": "/Game/Game/Levels/StoryMode/LivingRoom/Animations/Bonnie/bonnie_lr_room_run",
        "bonnie_lr_room_spotted": "/Game/Game/Levels/StoryMode/LivingRoom/Animations/Bonnie/bonnie_lr_room_spotted",
        "bonnie_lr_room_js": "/Game/Game/Levels/StoryMode/LivingRoom/Animations/Bonnie/bonnie_lr_room_js",
        "bonnie_lr_walk": "/Game/Game/Levels/StoryMode/LivingRoom/Animations/Bonnie/bonnie_lr_walk",
        "SK_Bonnie_Office_Center_Right": "/Game/Game/Characters/Ignited/Bonnie/SK_Bonnie_Office_Center_Right",
        "SM_Office_BonnieAnim_FrontHall_Left": "/Game/Game/Levels/StoryMode/Office/AI/Bonnie/SM_Office_BonnieAnim_FrontHall_Left",
        "SM_Office_BonnieAnim_Outside_Left": "/Game/Game/Levels/StoryMode/Office/AI/Bonnie/SM_Office_BonnieAnim_Outside_Left",
        "Ignited_Bonnie_send_office_cambreak": "/Game/Game/Levels/StoryMode/Office/AI/Bonnie/Ignited_Bonnie_send_office_cambreak",
        "Ignited_Bonnie_send_office_JS": "/Game/Game/Characters/Ignited/Bonnie/Ignited_Bonnie_send_office_JS",
        "freddy_stun": "/Game/Game/Characters/Ignited/Freddy/freddy_stun",
        "Inner_freddy_Flash": "/Game/Game/Characters/Inner/Freddy/Inner_freddy_Flash",
        "Inner_freddy_JS": "/Game/Game/Characters/Inner/Freddy/Inner_freddy_JS",
        "Foxy_Office_Idle_1": "/Game/Game/Levels/StoryMode/Office/AI/Foxy/Foxy_Office_Idle_1",
        "SK_Ignited_Foxy_Office_shake": "/Game/Game/Characters/Ignited/Foxy/SK_Ignited_Foxy_Office_shake",
        "foxy_o_running": "/Game/Game/Levels/StoryMode/Office/AI/Foxy/foxy_o_running",
        "foxy_o_js_gen": "/Game/Game/Levels/StoryMode/Office/AI/Foxy/foxy_o_js_gen",
        "SK_Ignited_Foxy_JS": "/Game/Game/Characters/Ignited/Foxy/SK_Ignited_Foxy_JS",
        "chica_o_ceiling_1_start": "/Game/Game/Levels/StoryMode/Office/AI/Chica/chica_o_ceiling_1_start",
        "chica_o_ceiling_1_loop": "/Game/Game/Levels/StoryMode/Office/AI/Chica/chica_o_ceiling_1_loop",
        "chica_o_ceiling_2_loop": "/Game/Game/Levels/StoryMode/Office/AI/Chica/chica_o_ceiling_2_loop",
        "chica_o_shake_loop": "/Game/Game/Levels/StoryMode/Office/AI/Chica/chica_o_shake_loop",
        "chica_o_burst": "/Game/Game/Levels/StoryMode/Office/AI/Chica/chica_o_burst",
        "chica_o_js": "/Game/Game/Levels/StoryMode/Office/AI/Chica/chica_o_js",
    },
    CREATOR: {
        "SK_TheCreator_phonecall": "/Game/Game/Characters/Player/Full/SK_TheCreator_phonecall",
        "SK_TheCreator_phonecall_loop": "/Game/Game/Characters/Player/Full/SK_TheCreator_phonecall_loop",
        "SK_TheCreator_phonecall_gust": "/Game/Game/Characters/Player/Full/SK_TheCreator_phonecall_gust",
        "The_Creator_lr_couch_enter": "/Game/Game/Levels/StoryMode/LivingRoom/Blueprints/Couch/The_Creator_lr_couch_enter",
        "The_Creator_lr_couch_enter_right": "/Game/Game/Levels/StoryMode/LivingRoom/Blueprints/Couch/The_Creator_lr_couch_enter_right",
        "The_Creator_lr_couch_leave": "/Game/Game/Levels/StoryMode/LivingRoom/Blueprints/Couch/The_Creator_lr_couch_leave",
    },
    CAKE: {
        "SK_IgnitedCupcake_idle1": "/Game/Game/Characters/Ignited/Cupcakes/SK_IgnitedCupcake_idle1",
        "SK_IgnitedCupcake_idle2": "/Game/Game/Characters/Ignited/Cupcakes/SK_IgnitedCupcake_idle2",
        "SK_IgnitedCupcake_idle3": "/Game/Game/Characters/Ignited/Cupcakes/SK_IgnitedCupcake_idle3",
        "SK_IgnitedCupcake_scared": "/Game/Game/Characters/Ignited/Cupcakes/SK_IgnitedCupcake_scared",
        "SK_IgnitedCupcake_angry_shake": "/Game/Game/Characters/Ignited/Cupcakes/SK_IgnitedCupcake_angry_shake",
        "SK_IgnitedCupcake_angry_jump": "/Game/Game/Characters/Ignited/Cupcakes/SK_IgnitedCupcake_angry_jump",
        "SK_IgnitedCupcake_dies": "/Game/Game/Characters/Ignited/Cupcakes/SK_IgnitedCupcake_dies",
        "SK_IgnitedCupcake_angry_dies": "/Game/Game/Characters/Ignited/Cupcakes/SK_IgnitedCupcake_angry_dies",
    },
}
THINGS = {
    "Mesa": "/Game/ThirdParty/OfficeMedley/Meshes/Basic_Components/SM_Table_014",
    "Silla": "/Game/ThirdParty/AtmosphericHouse/Meshes/Meshes_props/Furniture/SM_Chair_wooden",
    "Ordenador": "/Game/ThirdParty/OfficeMedley/Meshes/Basic_Components/SM_PC_Desktop_001",
    "Teclado": "/Game/ThirdParty/AtmosphericHouse/Meshes/Meshes_props/Electronics/SM_Computer_keyboard",
    "Taza": "/Game/ThirdParty/OfficeMedley/Meshes/Basic_Components/SM_Mug_002",
    "Lámpara de pie": "/Game/ThirdParty/AtmosphericHouse/Meshes/Meshes_props/Lamps/SM_Lamp_standing",
    "Planta": "/Game/ThirdParty/AtmosphericHouse/Meshes/Meshes_props/Interior_plants/SM_Interior_plant_A",
    "Estantería": "/Game/ThirdParty/AtmosphericHouse/Meshes/Meshes_props/Furniture/SM_Bookcase_B",
    "Caja": "/Game/ThirdParty/AtmosphericHouse/Meshes/Meshes_props/Basement_props/SM_Cardboard_box_B",
    "Pizza": "/Game/ThirdParty/AtmosphericHouse/Meshes/Meshes_props/Kitchen_supplies/SM_Pizza_box",
    "Puerta": "/Game/ThirdParty/AtmosphericHouse/Meshes/Meshes_doors/SM_Door_mesh_A_L",
    "Árbol": "/Game/ThirdParty/PN_interactiveSpruceForest/Meshes/half/high/spruce_half_04",
    "Despertador": "/Game/Game/Levels/StoryMode/Office/Models/Alarm/SM_Alarm",
    "Luna": "/Game/ThirdParty/GoodSky/Resource/ArrowTool/SM_GoodSky_Moon",
    "Mando de la tele": _LR + "Models/Remote/SM_lr_remote",
    "Fusible": "/Game/Game/Levels/StoryMode/Office/Models/Fusebox/SM_Office_Fuse",
}
SIZES = {"Mando de la tele": 5.0, "Fusible": 4.0, "Despertador": 2.0, "Taza": 2.0}
CLIP_NAMES = {
    "freddy_lr_room_idle": "Quieto (salón)", "freddy_lr_room_walk": "Freddy anda (salón)", "freddy_lr_room_run": "Freddy corre (salón)",
    "freddy_lr_room_js": "Susto de Freddy (salón)", "bonnie_lr_room_walk": "Bonnie anda (salón)", "bonnie_lr_room_run": "Bonnie corre (salón)",
    "bonnie_lr_room_spotted": "Bonnie te ve (salón)", "bonnie_lr_room_js": "Susto de Bonnie (salón)", "bonnie_lr_walk": "Bonnie anda 2 (salón)",
    "SK_Bonnie_Office_Center_Right": "Bonnie en la oficina", "SM_Office_BonnieAnim_FrontHall_Left": "Bonnie en el pasillo",
    "SM_Office_BonnieAnim_Outside_Left": "Bonnie en la ventana", "Ignited_Bonnie_send_office_cambreak": "Bonnie rompe la cámara",
    "Ignited_Bonnie_send_office_JS": "Susto de Bonnie", "freddy_stun": "Freddy cegado", "Inner_freddy_Flash": "Freddy interior: destello",
    "Inner_freddy_JS": "Susto de Freddy interior", "Foxy_Office_Idle_1": "Foxy espera", "SK_Ignited_Foxy_Office_shake": "Foxy tiembla",
    "foxy_o_running": "Foxy corre", "foxy_o_js_gen": "Susto de Foxy 1", "SK_Ignited_Foxy_JS": "Susto de Foxy 2",
    "chica_o_ceiling_1_start": "Chica sube al techo", "chica_o_ceiling_1_loop": "Chica en el techo 1", "chica_o_ceiling_2_loop": "Chica en el techo 2",
    "chica_o_shake_loop": "Chica tiembla", "chica_o_burst": "Chica revienta el techo", "chica_o_js": "Susto de Chica",
    "SK_TheCreator_phonecall": "Coge el teléfono", "SK_TheCreator_phonecall_loop": "Habla por teléfono", "SK_TheCreator_phonecall_gust": "Se asusta al teléfono",
    "The_Creator_lr_couch_enter": "Se esconde tras el sofá", "The_Creator_lr_couch_enter_right": "Se esconde (derecha)", "The_Creator_lr_couch_leave": "Sale del sofá",
    "SK_IgnitedCupcake_idle1": "Quieta 1", "SK_IgnitedCupcake_idle2": "Quieta 2", "SK_IgnitedCupcake_idle3": "Quieta 3", "SK_IgnitedCupcake_scared": "Asustada",
    "SK_IgnitedCupcake_angry_shake": "Enfadada", "SK_IgnitedCupcake_angry_jump": "Salta enfadada", "SK_IgnitedCupcake_dies": "Muere", "SK_IgnitedCupcake_angry_dies": "Muere enfadada"}


NAMES = {"safe": "Invencible", "freeze": "Congelar a todos", "light": "Luz infinita", "torch": "Linterna infinita", "cams": "Cámaras infinitas",
         "esp": "Ver a través de las paredes"}


class TjocError(AiError):
    pass


ERRORS = (AiError, bp.Gone, OSError, KeyError, IndexError, TypeError, struct.error, RuntimeError, MemoryError)


def srgb(color: str, shine: float = 0.3) -> tuple[float, float, float]:
    part = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(shine * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in part)


class Cheats:

    def step(self, game) -> None:
        pass


class Game:

    def __init__(self, pid: int, start: bool = True):
        self.pid, self.b, self.news, self.busy = pid, None, "", True
        self.powers = {k: False for k in ("light", "torch", "cams", "freeze", "safe", "skip", "talk", "esp")}
        self.status: dict | None = None
        self.lines: list[int] = []
        self.room: list[int] = []
        self.lamps: list[int] = []
        self.walls: list[int] = []
        self.dolls: list[dict] = []
        self.sel = -1
        self.in_room = False
        self._jobs: queue.Queue = queue.Queue()
        self._stop = False
        self._typed: str | None = None
        self._paused: set[int] = set()
        self._mode = 0
        self._cake_scan, self._rescued, self._skipping = 0.0, -99.0, False
        self.targets: tuple = ()
        self.eye = 0
        self._mute()
        self.want_mouse, self._free = False, False
        if start:
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
            atexit.register(self._goodbye)

    def alive(self) -> bool:
        return m.find_pid(PROCESS) == self.pid

    def do(self, call, *args) -> None:
        self._jobs.put((call, args))

    def stop(self) -> None:
        self._stop = True
        self._jobs.put((None, ()))

    def _goodbye(self) -> None:
        self.stop()
        self._thread.join(6)

    def _loop(self) -> None:
        last = 0.0
        while not self._stop:
            try:
                call, args = self._jobs.get(timeout=0.1)
            except queue.Empty:
                call, args = None, ()
            if self._stop:
                break
            try:
                if self.b is None:
                    self.b = bp.attach(self.pid)
                    self.refresh(scan=False)
                if call:
                    self.busy = True
                    self.refresh()
                    call(*args)
                elif self._typed is not None:
                    text, self._typed = self._typed, None
                    self._write_line(text)
                if time.monotonic() - last > 0.25:
                    last = time.monotonic()
                    self.refresh()
                    self._keep()
            except ERRORS as e:
                self.status = None
                if call:
                    self.news = str(e) if isinstance(e, AiError) else "El juego está cambiando de pantalla. Prueba otra vez."
                if self.b is None:
                    time.sleep(2)
            finally:
                self.busy = self.b is None
        try:
            self._release()
        except ERRORS:
            pass
        atexit.unregister(self._goodbye)

    def refresh(self, scan: bool = True) -> None:
        b = self.b
        if self._mode and b.alive(self._mode):
            return
        if scan:
            b.rescan()
        found = [o for o in b.live.get(GAMEMODE, []) if b.alive(o)]
        self._mode = found[0] if found else 0
        self.lines, self.room, self.lamps, self.walls, self.dolls, self.sel, self.in_room = [], [], [], [], [], -1, False
        self._paused, self.fresh, self._free = set(), True, False
        self.targets, self.eye = (), 0
        self._mute()
        if not self._mode:
            self.status = None
            time.sleep(0.5)
        else:
            self._adopt()

    def one(self, cls: str) -> int:
        for o in self.b.live.get(cls, ()):
            if self.b.alive(o):
                return o
        raise TjocError("Entra en la oficina (CONTINUE) para usar esto.")

    def value(self, o: int, name: str, kind: str):
        return struct.unpack(kind, self.b.p.read(self.b.at(o, name), struct.calcsize(kind)))[0]

    def put(self, o: int, name: str, kind: str, value) -> None:
        if self.b.alive(o):
            self.b.p.write(self.b.at(o, name), struct.pack(kind, value))

    def run(self, *steps: bytes, wait: float = 1.5) -> None:
        if not self.b.run(*steps, wait=wait):
            raise TjocError("El juego no ha hecho caso. ¿Está en pausa?")

    def load(self, path: str) -> bytes:
        return self.b.call("KismetSystemLibrary", "LoadAsset_Blocking", bp.soft(path + "." + path.rsplit("/", 1)[-1]))

    def foes(self) -> list[tuple[str, int]]:
        if self.in_room:
            return []
        return [(n, o) for n in FOES for o in self.b.live.get(FOE.format(n), ()) if self.b.alive(o)]

    def _timer(self, o: int, name: str, pause: bool | None) -> bytes:
        prop = self.b.prop(self.b.u.cls(o), name)
        inner = b"\x01" + bp.q(prop)
        handle = b"\x19" + bp.obj(o) + struct.pack("<I", len(inner)) + bp.q(prop) + inner
        order = {True: "K2_PauseTimerHandle", False: "K2_UnPauseTimerHandle", None: "K2_ClearAndInvalidateTimerHandle"}[pause]
        return self.b.call("KismetSystemLibrary", order, bp.SELF, handle)

    def _no_blackout(self) -> list[bytes]:
        return [self.b.call("Actor", "K2_DestroyActor", on=o) for c in BLACKOUT for o in self.b.live.get(c, ()) if self.b.alive(o)]

    def _mouse(self, free: bool) -> None:
        b, pc = self.b, self.one(CONTROL)
        field = b.prop(b.u.cls(pc), "bShowMouseCursor")
        shift, mask = b.p.read(field + 0x71, 2)
        spot = b.at(pc, "bShowMouseCursor") + shift
        now = b.p.read(spot, 1)[0]
        if free and now & mask:
            return
        order = b.call("WidgetBlueprintLibrary", "SetInputMode_GameAndUIEx", bp.obj(pc), bp.NULL, bp.byte(0), bp.FALSE, bp.FALSE) if free else \
            b.call("WidgetBlueprintLibrary", "SetInputMode_GameOnly", bp.obj(pc), bp.FALSE)
        if b.run(order, wait=0.4):
            b.p.write(spot, bytes([now | mask if free else now & ~mask]))
            self._free = free

    def _keep(self) -> None:
        if not self._mode:
            return
        if self.want_mouse != self._free:
            self._mouse(self.want_mouse)
        on, b = self.powers, self.b
        self.status = self._read_status()
        self._aim()
        if on["talk"] or self._sub:
            self._talk()
        if on["skip"] or self._skipping:
            self.put(self.one(INSTANCE), "Skip Source Chat", "<B", int(on["skip"]))
            self._skipping = on["skip"]
        if on["torch"]:
            self.put(self.one(STATE), "Flashlight Charge", "<d", 100.0)
        if on["cams"]:
            for o in b.live.get(SCREEN, ()):
                if b.alive(o) and 0 < self.value(o, "Charge", "<d") < 90:
                    self.put(o, "Charge", "<d", 100.0)
        foes = self.foes()
        if (on["esp"] or on["safe"] and self.status.get("chica")) and time.monotonic() - self._cake_scan > 2:
            self._cake_scan = time.monotonic()
            b.newborn(CUPCAKE, FUSE)
        if (on["safe"] or on["light"]) and self.value(self._mode, "PowerOut", "<B"):
            late = self._no_blackout()
            if late:
                b.run(*late)
            if not self.in_room and time.monotonic() - self._rescued > 10:
                self._rescued = time.monotonic()
                self.leave_room()
                self.news = "Se había ido la luz: empieza la noche otra vez."
        if on["safe"]:
            for name, o in foes:
                if name == "Foxy" and self.value(o, "Meter", "<d") < 49:
                    self.put(o, "Meter", "<d", 50.0)
            for o in b.live.get(CUPCAKE, ()):
                if b.alive(o) and not self.value(o, "Flashed", "<B"):
                    self.put(o, "Flashed", "<B", 1)
        if self.in_room and b.get(self._mode, "Main Power Charge Timer"):
            b.run(self._timer(self._mode, "Main Power Charge Timer", None), wait=0.3)
        want = [(self._mode, "Main Power Charge Timer")] if (on["light"] or on["safe"]) and not self.in_room else []
        want += [(o, "MoveTimer") for _n, o in foes] if on["freeze"] else []
        if want and int(time.monotonic() * 4) % 4 == 0:
            b.run(*[self._timer(o, n, True) for o, n in want], wait=0.3)
            self._paused.update(want)
        loose = [t for t in self._paused if t not in want and b.alive(t[0])]
        if loose:
            b.run(*[self._timer(o, n, False) for o, n in loose], wait=0.3)
        self._paused &= set(want)

    def _release(self) -> None:
        if self.b and self._mode and self.b.alive(self._mode):
            if self._skipping:
                self.put(self.one(INSTANCE), "Skip Source Chat", "<B", 0)
            if self._free:
                self._mouse(False)
            loose = [t for t in self._paused if self.b.alive(t[0])]
            if loose:
                self.b.run(*[self._timer(o, n, False) for o, n in loose], wait=0.3)

    def _read_status(self) -> dict:
        places, foxy, chica, wound = {}, None, False, self.value(self._mode, "Main Power Recharges", "<i")
        for name, o in self.foes():
            if name == "Foxy" and wound >= 2:
                foxy = self.value(o, "Meter", "<d")
            elif name == "Chica":
                chica = self.value(o, "CurrentState", "<B") == 1
            spot = self.b.get(o, "Current Location")
            digit = self.b.u.name(spot)[-1:] if spot else ""
            places[name] = SPOTS.get(int(digit), "Fuera") if digit.isdigit() else "Fuera"
        return {"hour": self.value(self.one(CLOCK), "Hour Count", "<i"), "torch": round(self.value(self.one(STATE), "Flashlight Charge", "<d")),
                "charges": wound, "places": places, "room": self.in_room, "foxy": foxy, "chica": chica,
                "power": None if self.in_room else self.power_left(), "held": self._held()}

    def _held(self) -> bool:
        name = "Main Power Charge Timer"
        return (self._mode, name) in self._paused and bool(self.b.get(self._mode, name))

    def power_left(self) -> float | None:
        b, handle = self.b, self.b.get(self._mode, "Main Power Charge Timer")
        clock = b.p.read(b.u.u64(self.one(INSTANCE) + TIMERS), 0x150)
        if not handle or not clock:
            return None
        data, num = struct.unpack_from("<Qi", clock, 8)
        now, = struct.unpack_from("<d", clock, 0x140)
        rows = b.p.read(data, num * 0x90) if 0 < num < 5000 else None
        for i in range(0, len(rows or b""), 0x90):
            if struct.unpack_from("<Q", rows, i + 0x70)[0] == handle:
                left = struct.unpack_from("<d", rows, i + 8)[0] - now
                return left if rows[i + 1] != 2 and 0 <= left <= 1000 else None
        return None

    def _aim(self) -> None:
        if not self.powers["esp"]:
            self.targets = ()
            return
        b, found = self.b, []
        eyes = [o for o in b.live.get(CAMERA, ()) if b.alive(o)]
        self.eye = b.at(eyes[0], "CameraCachePrivate") + 0x10 if eyes else 0
        skip = b.u.i32(b.prop(b.cl["SceneComponent"], "RelativeLocation") + 0x44) - 0x38
        for name, o in self.foes():
            for part in ("StaticMesh", "SkeletalMesh"):
                try:
                    mesh = b.get(o, part)
                except KeyError:
                    continue
                if mesh and self.box(mesh + skip):
                    spot = self.status["places"].get(name, "") if self.status else ""
                    found.append((name, "" if spot == "Fuera" else spot, mesh + skip))
                    break
        for name, cls in (("Magdalena", CUPCAKE), ("Fusible", FUSE)):
            found += [(name, "", b.get(o, "RootComponent") + skip) for o in b.live.get(cls, ()) if b.alive(o) and not self.in_room
                      and not (cls == CUPCAKE and self.value(o, "Flashed", "<B"))]
        self.targets = tuple(found)

    def box(self, spot: int) -> tuple | None:
        raw = self.b.p.read(spot, 48)
        if not raw or len(raw) < 48:
            return None
        box = struct.unpack("<6d", raw)
        near = all(math.isfinite(v) and abs(v) < 5000 for v in box) and box[2] > -400
        return box if near and min(box[3:]) >= 0 and max(box[3:]) < 1000 and any(box[3:]) else None

    def eyes(self) -> tuple[bytes | None, list]:
        eye, out = self.eye, []
        for name, spot, where in self.targets:
            box = self.box(where)
            if box is None and name in ("Magdalena", "Fusible"):
                raw = self.b.p.read(where, 24)
                point = struct.unpack("<3d", raw) if raw and len(raw) == 24 else (math.inf,)
                box = (*point, 12.0, 12.0, 12.0) if all(abs(v) < 5000 for v in point) else None
            if box:
                out.append((name, spot, box))
        return (self.b.p.read(eye, 52) if eye else None), out

    def _mute(self) -> None:
        self.voice, self._sub, self._greeted = tjoc_talk.Announcer(), None, False

    def _heard(self) -> bytes:
        b, box = self.b, self.one(SUBTITLES)
        data, num = struct.unpack("<Qi", b.p.read(b.at(box, "OldString"), 12))
        return (b.p.read(data, num * 2) or b"") if data and 0 < num < 1000 else b""

    def _fade(self, box: int, back: bool) -> bytes:
        return self.b.call("UserWidget", "PlayAnimation", bp.obj(self.b.get(box, "Fade")), bp.real(0), bp.integer(1), bp.byte(int(back)), bp.real(1.5),
                           bp.FALSE, on=box)

    def subtitle(self, text: str) -> bool:
        b, box = self.b, self.one(SUBTITLES)
        words = b.call("KismetTextLibrary", "Conv_StringToText", bp.text(text))
        done = b.run(b.call("TextBlock", "SetText", words, on=b.get(box, "SubtitleTextBlock_109")),
                     b.call("Widget", "SetVisibility", bp.byte(3), on=b.get(box, "Overlay_0")), self._fade(box, False), wait=0.4)
        if done:
            self._sub = (time.monotonic() + tjoc_talk.SHOW, self._heard())
        return done

    def _talk(self) -> None:
        now, heard = time.monotonic(), self._heard()
        if self._sub and heard != self._sub[1]:
            self._sub = None
            self.voice.free = now + tjoc_talk.SHOW
        elif self._sub and now >= self._sub[0]:
            if self.b.run(self._fade(self.one(SUBTITLES), True), wait=0.4):
                self._sub = None
        if self._sub or not self.powers["talk"]:
            return
        s = self.status
        if not self._greeted and not s["room"] and (s["power"] is not None or s["held"]) and self.fresh:
            self._greeted = True
            self._greet()
        text = self.voice.step(now, s)
        if text:
            self.subtitle(text)

    def _greet(self) -> None:
        color, on = self.color, [tr(NAMES[k]) for k in NAMES if self.powers[k]]
        try:
            self.new_line(NOTE, tr("Trainer: estoy contigo. Mira los subtítulos."))
            self.new_line(NOTE, tr("Encendido: {}").format(", ".join(on)) if on else self.voice.tip())
        finally:
            self.color = color

    def tip(self) -> None:
        if not self.subtitle(tjoc_talk.wrap(self.voice.tip())):
            raise TjocError("El juego no ha hecho caso. ¿Está en pausa?")
        self.voice.free = time.monotonic() + tjoc_talk.SHOW + tjoc_talk.GAP

    def next_hour(self) -> None:
        clock = self.one(CLOCK)
        hour = self.value(clock, "Hour Count", "<i")
        if not 0 <= hour < 11:
            raise TjocError("Ya son las 11: ciega a Freddy una vez y ganas.")
        self.put(clock, "Hour Count", "<i", hour + 1)
        self.news = f"Hora {hour + 1} de 12."

    def almost_win(self) -> None:
        self.put(self.one(CLOCK), "Hour Count", "<i", 11)
        self.news = "Hora 11. Ciega a Freddy una vez y ganas la noche."

    def fuse(self) -> None:
        self.b.newborn(FUSE)
        state, live = self.one(STATE), [o for o in self.b.live.get(FUSE, ()) if self.b.alive(o)]
        if not live:
            raise TjocError("No queda ningún fusible en el nivel para dártelo.")
        self.b.p.write(self.b.at(state, "bHasFuse") + 8, struct.pack("<Q", live[0]))
        self.put(state, "bHasFuse", "<B", 1)
        self.news = "Fusible en la mano."

    def _scroll(self) -> int:
        box = self.one(CHATBOX)
        return self.b.get(box, "ScrollBox")

    def _kids(self) -> list[int]:
        b, a = self.b, self.b.at(self._scroll(), "Slots")
        return [b.get(b.u.u64(b.u.u64(a) + 8 * i), "Content") for i in range(min(500, b.u.i32(a + 8)))]

    def _paint(self, line: int, text: str | None, color: str | None) -> bytes:
        b, box, out = self.b, self.b.get(line, "TextBlock_40"), b""
        if text is not None:
            out += b.call("TextBlock", "SetText", b.call("KismetTextLibrary", "Conv_StringToText", bp.text(text)), on=box)
        if color:
            tone = b.struct("LinearColor", 16, *[bp.real(v) for v in (*srgb(color), 1.0)])
            out += b.call("TextBlock", "SetColorAndOpacity", b.struct("SlateColor", 20, tone, bp.byte(0)), on=box)
        return out

    def new_line(self, color: str = "#ffffff", text: str = "") -> None:
        b, scroll = self.b, self._scroll()
        before = set(self._kids())
        made = b.call("WidgetBlueprintLibrary", "Create", bp.SELF, bp.obj(b.cl[MESSAGE]), bp.NULL)
        self.run(b.call("PanelWidget", "AddChild", made, on=scroll), b.call("ScrollBox", "ScrollToEnd", on=scroll))
        new = [o for o in self._kids() if o not in before]
        if not new:
            raise TjocError("El monitor no ha aceptado el mensaje.")
        table = b.table()
        b.idx.update({o: table[o] for o in new if o in table})
        self.lines.append(new[-1])
        self.color = color
        self.run(self._paint(new[-1], text, color))

    color, fresh = "#ffffff", True

    def typed(self, text: str) -> None:
        self._typed = text

    def _write_line(self, text: str) -> None:
        self.refresh()
        self.lines = [o for o in self.lines if self.b.alive(o)]
        if self.fresh or not self.lines:
            self.fresh = False
            self.new_line(self.color, text)
        else:
            self.b.run(self._paint(self.lines[-1], text, None))

    def end_line(self, text: str) -> None:
        self._typed = None
        if text:
            self._write_line(text)
        self.fresh = True

    def tint(self, color: str) -> None:
        self.color = color
        if not self.fresh and self.lines and self.b.alive(self.lines[-1]):
            self.run(self._paint(self.lines[-1], None, color))

    def erase_last(self) -> None:
        kids = self._kids()
        if not kids:
            raise TjocError("El monitor ya está vacío.")
        self.run(self.b.call("PanelWidget", "RemoveChildAt", bp.integer(len(kids) - 1), on=self._scroll()))
        self.lines, self.fresh = [o for o in self.lines if o != kids[-1]], True

    def erase_all(self) -> None:
        self.run(self.b.call("PanelWidget", "ClearChildren", on=self._scroll()))
        self.lines, self.fresh = [], True

    def where(self, o: int) -> tuple[float, float, float]:
        root = self.b.get(o, "RootComponent")
        return struct.unpack("<3d", self.b.p.read(self.b.at(root, "RelativeLocation"), 24))

    def yaw(self) -> float:
        return struct.unpack("<3d", self.b.p.read(self.b.at(self.one(CONTROL), "ControlRotation"), 24))[1]

    def place(self, o: int, spot, yaw: float) -> bytes:
        return self.b.call("Actor", "K2_SetActorLocationAndRotation", bp.vector(*spot), bp.rotator(0, yaw, 0), bp.FALSE, bp.NOTHING,
                           bp.TRUE, on=o)

    def _mesh(self, path: str, spot, yaw: float = 0, scale=(1, 1, 1)) -> int:
        b = self.b
        actor, = b.create("StaticMeshActor", [spot])
        part = b.get(actor, "StaticMeshComponent")
        self.run(b.call("SceneComponent", "SetMobility", bp.byte(2), on=part),
                 b.call("StaticMeshComponent", "SetStaticMesh", self.load(path), on=part),
                 b.call("Actor", "SetActorScale3D", bp.vector(*scale), on=actor), self.place(actor, spot, yaw), wait=8)
        self.room.append(actor)
        return actor

    def go_room(self) -> None:
        b, (x, y, z) = self.b, ROOM
        me, control = self.one(PLAYER), self.one(CONTROL)
        sitting = b.get(control, "Pawn")
        if sitting != me:
            if b.u.name(b.u.cls(sitting) if sitting else 0) != SEAT:
                raise TjocError("Levántate de la silla (S) y vuelve a pulsar.")
            self.run(b.call("Controller", "Possess", bp.obj(me), on=control))
        if not self.in_room:
            self.run(self._timer(self._mode, "Main Power Charge Timer", None), *self._no_blackout(),
                     *[b.call("Actor", "K2_DestroyActor", on=o) for _n, o in self.foes()])
            self._mesh("/Engine/BasicShapes/Cube", (x, y, z - 50), scale=(60, 60, 1))
            for dx, dy in ((-600, -650), (600, -650), (-900, 500), (900, 500)):
                lamp, = b.create("PointLight", [(x + dx, y + dy, z + 480)])
                part = b.get(lamp, "LightComponent")
                self.room.append(lamp)
                self.lamps.append(part)
                self.run(b.call("SceneComponent", "SetMobility", bp.byte(2), on=part),
                         b.call("LocalLightComponent", "SetAttenuationRadius", bp.real(2600), on=part))
            self.in_room = True
            self.lamp(2)
        self.run(b.call("Actor", "K2_TeleportTo", bp.vector(x, y - 700, z + 110), bp.rotator(0, 90, 0), on=me))
        b.p.write(b.at(control, "ControlRotation"), struct.pack("<2d", 0.0, 90.0))
        self.news = "Estás en la parcela: aquí nadie te molesta y la luz no se acaba."

    def lamp(self, level: int) -> None:
        self._need_room()
        self.level = level
        power = (0, 8000, 40000, 80000)[level]
        self.run(*[self.b.call("LightComponent", "SetIntensity", bp.real(power), on=c) for c in self.lamps])

    level = 2

    def wall(self) -> None:
        self._need_room()
        x, y, z = ROOM
        if self.walls:
            self.run(*[self.b.call("Actor", "K2_DestroyActor", on=o) for o in self.walls])
            self.walls = []
            return
        for dx, dy, sx, sy in ((0, 1500, 30, 0.3), (0, -1500, 30, 0.3), (1500, 0, 0.3, 30), (-1500, 0, 0.3, 30)):
            self.walls.append(self._mesh("/Engine/BasicShapes/Cube", (x + dx, y + dy, z + 300), scale=(sx, sy, 6)))

    def leave_room(self) -> None:
        self.put(self.one(INSTANCE), "Skip Source Chat", "<B", int(self.powers["skip"]))
        name = self.b.call("KismetStringLibrary", "Conv_StringToName", bp.text(LEVEL))
        self.b.run(self.b.call("GameplayStatics", "OpenLevel", bp.SELF, name, bp.TRUE, bp.text("")))
        self.news = "Volviendo a la oficina…"

    def _adopt(self) -> None:
        b, near = self.b, lambda o: abs(self.where(o)[1] - ROOM[1]) < 5000
        me = [o for o in b.live.get(PLAYER, ()) if b.alive(o)]
        if not me or not near(me[0]):
            return
        self.in_room = True
        for o in b.live.get("PointLight", ()):
            if b.alive(o) and near(o):
                self.lamps.append(b.get(o, "LightComponent"))
        for o in b.live.get("SkeletalMeshActor", ()):
            if not b.alive(o) or not near(o) or self.value(o, "bActorIsBeingDestroyed", "<B") & 1:
                continue
            part = b.get(o, "SkeletalMeshComponent")
            mesh = b.u.name(b.get(part, "SkinnedAsset"))
            yaw = struct.unpack("<3d", b.p.read(b.at(b.get(o, "RootComponent"), "RelativeRotation"), 24))[1]
            for _k, name, path, bones, _clip in DOLLS:
                if path.endswith("/" + mesh):
                    self.dolls.append({"o": o, "part": part, "name": name, "bones": bones, "clip": "", "rate": 1.0, "yaw": yaw, "size": 1.0})
        self.sel = len(self.dolls) - 1

    def _need_room(self) -> None:
        if not self.in_room:
            raise TjocError("Primero ve a la parcela.")

    def ahead(self, far: float = 380) -> tuple[tuple[float, float, float], float]:
        x, y, _z = self.where(self.one(PLAYER))
        a = math.radians(self.yaw())
        return (x + far * math.cos(a), y + far * math.sin(a), ROOM[2]), math.degrees(a) + 180

    def add_doll(self, key: str) -> None:
        self._need_room()
        _k, name, mesh, bones, clip = next(d for d in DOLLS if d[0] == key)
        b, (spot, yaw) = self.b, self.ahead()
        actor, = b.create("SkeletalMeshActor", [spot])
        part = b.get(actor, "SkeletalMeshComponent")
        self.run(b.call("SceneComponent", "SetMobility", bp.byte(2), on=part),
                 b.call("SkeletalMeshComponent", "SetSkeletalMeshAsset", self.load(mesh), on=part), self.place(actor, spot, yaw), wait=8)
        self.room.append(actor)
        self.dolls.append({"o": actor, "part": part, "name": name, "bones": bones, "clip": "", "rate": 1.0, "yaw": yaw, "size": 1.0})
        self.sel = len(self.dolls) - 1
        self.play(clip)

    def add_thing(self, name: str) -> None:
        self._need_room()
        path = THINGS[name]
        spot, yaw = self.ahead(260)
        size = SIZES.get(name, 1.0)
        actor = self._mesh(path, spot, yaw, (size,) * 3)
        self.dolls.append({"o": actor, "part": 0, "name": name, "bones": "", "clip": "", "rate": 1.0, "yaw": yaw, "size": size})
        self.sel = len(self.dolls) - 1

    def bring_pc(self) -> None:
        self._need_room()
        (x, y, z), yaw = self.ahead(170)
        pc = self.one(CHATPC)
        glass = self.load("/Game/Game/Levels/StoryMode/Office/Chatbox/M_o_screen_chatbox")
        self.run(self.place(pc, (x, y, z + 145), yaw + PC_TURN),
                 self.b.call("PrimitiveComponent", "SetMaterial", bp.integer(0), glass, on=self.b.get(pc, "Widget")), wait=5)
        self.news = "Ahí tienes el monitor. Escribe en la página Monitor y sale aquí."

    def chosen(self) -> dict:
        if not 0 <= self.sel < len(self.dolls):
            raise TjocError("Trae antes a alguien a la parcela.")
        return self.dolls[self.sel]

    def play(self, clip: str) -> None:
        doll = self.chosen()
        if not doll["part"]:
            raise TjocError("Los muebles no tienen animaciones.")
        path = CLIPS[doll["bones"]][clip]
        self.run(self.b.call("SkeletalMeshComponent", "PlayAnimation", self.load(path), bp.TRUE, on=doll["part"]), wait=8)
        doll["clip"] = clip
        self.rate(doll["rate"])

    def next_clip(self) -> None:
        doll = self.chosen()
        clips = list(CLIPS.get(doll["bones"], ("",)))
        self.play(clips[(clips.index(doll["clip"]) + 1) % len(clips)] if doll["clip"] in clips else clips[0])

    def rate(self, value: float) -> None:
        doll = self.chosen()
        if doll["part"]:
            doll["rate"] = value
            self.run(self.b.call("SkeletalMeshComponent", "SetPlayRate", bp.real(value), on=doll["part"]))

    def move(self, how: str) -> None:
        doll = self.chosen()
        x, y, z = self.where(doll["o"])
        a, step = math.radians(self.yaw()), 50.0
        if how == "here":
            (x, y, _), doll["yaw"] = self.ahead()
        elif how in ("far", "near"):
            sign = 1 if how == "far" else -1
            x, y = x + sign * step * math.cos(a), y + sign * step * math.sin(a)
        elif how in ("left", "right"):
            sign = 1 if how == "right" else -1
            x, y = x - sign * step * math.sin(a), y + sign * step * math.cos(a)
        elif how in ("up", "down"):
            z += step if how == "up" else -step
        elif how in ("turn-", "turn+"):
            doll["yaw"] += 30 if how == "turn+" else -30
        elif how in ("big", "small"):
            doll["size"] = max(0.1, min(10.0, doll["size"] * (1.25 if how == "big" else 0.8)))
            self.run(self.b.call("Actor", "SetActorScale3D", bp.vector(*[doll["size"]] * 3), on=doll["o"]))
        self.run(self.place(doll["o"], (x, y, z), doll["yaw"]))

    def drop(self) -> None:
        doll = self.chosen()
        self.run(self.b.call("Actor", "K2_DestroyActor", on=doll["o"]))
        self.dolls.pop(self.sel)
        self.sel = min(self.sel, len(self.dolls) - 1)

    def drop_all(self) -> None:
        if self.dolls:
            self.run(*[self.b.call("Actor", "K2_DestroyActor", on=d["o"]) for d in self.dolls])
        self.dolls, self.sel = [], -1
