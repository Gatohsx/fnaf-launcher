# Launcher FNaF (no oficial, hecho por fans)

Un launcher para Windows con los juegos de *Five Nights at Freddy's* y varios fan-games en un carrusel, y **trainers
para 17 de ellos**, cada uno dibujado con el estilo de su juego. En español, inglés, portugués y francés.

### [⬇ Descargar FnafLauncher.exe](https://github.com/Gatohsx/fnaf-launcher/releases/latest/download/FnafLauncher.exe)

![El launcher](capturas/launcher.png)

> **English:** unofficial, fan-made FNaF launcher for Windows with themed single-player trainers for 17 games.
> Free. It does **not** include any game: you need your own copies. Available in English from the language button.

**Proyecto de fans, gratis y sin relación con Scott Cawthon, Steel Wool Studios ni los autores de los fan-games.**

## Usarlo

1. Descarga `FnafLauncher.exe` de la sección **Releases** y ábrelo. No hay que instalar nada.
2. Cambia de juego con la rueda del ratón o las flechas.
3. Los juegos de Steam se detectan solos. Para los demás, pulsa **Localizar juego** y elige su `.exe`.
4. Pulsa **Trainer** y abre el juego: el panel aparece encima.

**Windows puede avisar** de que no conoce el programa: el `.exe` no está firmado. Además, un trainer lee y cambia la
memoria de otro programa, y eso a algunos antivirus no les gusta. Tienes todo el código en la carpeta `codigo` para revisarlo o generar
tu propio `.exe`.

## Antes de usar un trainer

- Son para un solo jugador.
- Algunos botones cambian tu progreso (por ejemplo, desbloquear cosas o ganar la noche). Si te importa tu partida,
  guarda una copia antes.
- Dependen de la versión del juego: una actualización puede romperlos.
- En *Into the Pit* y *The Glitched Attraction*, el trainer se instala en la carpeta del juego (te pregunta antes). Es una
  DLL nuestra, apuntada en la lista de arranque de Unity. Para quitarla: `python cargador.py quitar "<carpeta del juego>"`.
- Los juegos con la cinta **Próximamente** todavía no tienen trainer.

## Qué lleva y qué no

- **No incluye ningún juego**, ni su música, ni los retratos de los trainers: todo eso se lee de tu copia instalada.
- Las portadas del carrusel sí van incluidas; el arte es de los autores de cada juego.
- Si no se encuentra la canción de un juego, puedes poner la tuya en una carpeta `music` junto al `.exe`, con el número
  del juego como nombre (están en `codigo/games.json`). Por ejemplo, `319510.mp3`.
- Guarda su configuración en `%APPDATA%\FnafLauncher`.

## Desde el código

Python 3.11 en Windows:

```powershell
cd codigo
py -3.11 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Pruebas: `python -m unittest discover -s tests`

Generar el `.exe`: `pip install pyinstaller` y `pyinstaller --noconfirm FnafLauncher.spec`

## Créditos

- *Five Nights at Freddy's* es de Scott Cawthon; las entregas recientes, de Steel Wool Studios. Cada fan-game es de sus autores.

Si eres autor de algo que aparece aquí y quieres que se quite, abre un *issue* y se quita.
