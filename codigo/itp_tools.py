from __future__ import annotations


def _e(text, target, warning=None):
    return (text, target, warning)


def _numbers(label, command, values, warning=None):
    return [_e(f"{label} {v}", f"cmd|{command}|{v}", warning) for v in values]


STARS = "Te da las 3 estrellas de la pantalla de título y se quedan guardadas en tu partida."
SAVE = "Empieza una partida desde ahí y PISA tu progreso actual."

GROUPS = [
    ("👁  Ver datos en pantalla", [
        _e("Animatrónicos (info general)", "cmd|DebugOverlay"),
        _e("Batería", "ver|BatterySystem"),
        _e("Locura", "ver|BaseInsanitySystem"),
        _e("Respiración", "ver|BreathingSystem"),
        _e("Ruido", "ver|NoiseSystem"),
        _e("Generador", "ver|GeneratorSystem"),
        _e("Condiciones de final", "ver|EndGameCheckerOverlay"),
        _e("Logros", "ver|AchievementManager"),
        _e("Bonnie morado", "ver|PurpleBonnieController"),
    ]),
    ("🐰  Bonnie y Chica", [
        _e("Dormir a Bonnie", "cmd|SetBonnieInactive"),
        _e("Despertar a Bonnie", "cmd|SetBonnieActive"),
        _e("Encender a Bonnie", "cmd|SetBonnieEnabled"),
        _e("Que Bonnie me persiga", "cmd|TriggerChase"),
        _e("Hacer ruido (atraerlo)", "cmd|TriggerLure"),
        _e("Que Chica me busque", "cmd|DoChicaSearchSelf"),
        _e("Preparar un susto", "cmd|ReadyScareOnce"),
    ]),
    ("🏠  Mundo", [
        _e("Encender todas las luces", "cmd|ToggleLight|on"),
        _e("Apagar todas las luces", "cmd|ToggleLight|off"),
        _e("Encender luz de esta sala", "cmd|ToggleLightCurrent|on"),
        _e("Apagar luz de esta sala", "cmd|ToggleLightCurrent|off"),
        _e("Abrir todas las puertas", "puertas"),
        _e("Desatascarme", "cmd|Unstuck"),
    ]),
    ("🎒  Jugador y objetos", [
        _e("Rellenar batería", "cmd|AddBattery|100"),
        _e("Ganar el minijuego actual", "cmd|EditMinigame|"),
        _e("Su modo dios (sí / no)", "cmd|OswaldGodMode"),
        _e("Velocidad normal de dev", "cmd|DoExtraSpeed"),
        _e("Darme un objeto...", "@give"),
        _e("Usar un objeto...", "@use"),
    ]),
    ("⚙  Pantalla", [
        _e("Brillo...", _numbers("Brillo", "SetBrightness", (25, 50, 75, 100))),
        _e("Límite de FPS...", _numbers("FPS", "SetFPS", (30, 60, 120, 144))),
    ]),
    ("⚠  Peligrosas (tocan la partida)", [
        _e("Conseguir las 3 estrellas", "estrellas", STARS),
        _e("Ganar la noche", "cmd|GameEnd|", "Termina la noche como ganada y el juego puede guardarlo."),
        _e("Perder la noche", "cmd|GameEnd|-l", "Te atrapan ahora mismo."),
        _e("Cargar noche en la casa...", _numbers("Casa, noche", "LoadOSH", range(1, 6), SAVE)),
        _e("Cargar noche en la pizzería...", _numbers("Pizzería, noche", "LoadPIZ", range(1, 6), SAVE)),
        _e("Cargar episodio...", _numbers("Episodio", "LoadEpisode", (1, 2, 3), SAVE)),
        _e("Cargar una escena...", "@scene"),
        _e("Cambiar dificultad...", _numbers("Dificultad", "SetDifficulty", (0, 1, 2),
                                              "Cambia la dificultad de tu partida y la guarda.")),
        _e("Guardar en ranura...", _numbers("Guardar en ranura", "DebugSave", (1, 2, 3),
                                             "Sobrescribe lo que haya en esa ranura.")),
        _e("Cargar ranura...", _numbers("Cargar ranura", "DebugLoad", (1, 2, 3),
                                         "Cambia a la partida de esa ranura.")),
        _e("Olvidar un objeto usado...", "@forget"),
        _e("Borrar mis logros", "cmd|MutateAchievements|clear", "Borra los logros del juego. No se puede deshacer."),
    ]),
]

ALL_ACHIEVEMENTS = "logros_todos"
ALL_ACHIEVEMENTS_STEPS = (
    ("Esto te da TODOS los logros en tu cuenta (Steam, Epic o donde tengas el juego). ¿Quieres seguir?",
     "Sí, quiero seguir"),
    ("NO se puede deshacer. Se quedan en tu cuenta para siempre y ya no podrás ganarlos jugando. ¿Seguro?",
     "Sí, estoy seguro"),
    ("Último aviso: es tu cuenta y lo haces bajo tu responsabilidad. ¿Lo hago?",
     "SÍ, DAME TODOS LOS LOGROS"),
)


def dynamic(kind: str, state: dict | None) -> list:
    state = state or {}
    if kind == "@give":
        return [_e(name, f"cmd|GiveItem|{name}|1|{name}") for name in state.get("items", [])]
    if kind == "@use":
        return [_e(name, f"cmd|UseItem|{name}") for name in state.get("items", [])]
    if kind == "@scene":
        return [_e(name, f"cmd|LoadScene|{name}", "Salta a esa escena suelta: el juego puede quedarse en gris o romperse hasta que lo cierres. Puedes perder lo que no esté guardado.")
                for name in state.get("scenes", [])]
    if kind == "@forget":
        return [_e(name, f"cmd|SetInteract|{name}|false", "El juego olvida que ya usaste ese objeto.")
                for name in state.get("used", [])]
    return []
