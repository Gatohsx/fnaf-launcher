using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;

internal static class Arranque
{
    internal static void Iniciar()
    {
        Registro log = new Registro("Explorador ITP");
        Explorador.Aviso = delegate(string texto) { log.LogWarning(texto); };
        Explorador.Arrancar();
        log.LogInfo("Explorador ITP cargado");
    }
}

[DefaultExecutionOrder(32000)]
public class Explorador : MonoBehaviour
{
    internal static Action<string> Aviso = delegate(string t) { Debug.LogWarning(t); };

    [DllImport("user32.dll")]
    private static extern short GetAsyncKeyState(int key);


    private class Fila
    {
        internal GameObject Objeto;
        internal int Nivel;
        internal string Titulo;
    }

    private const float ANCHO = 380f, ALTO = 640f, FILA = 20f;
    private static readonly string[] PESTANAS = { "Objetos", "Sonidos", "Escenas", "Registro" };
    private static readonly float[] TIEMPOS = { 0f, 0.25f, 0.5f, 1f, 2f, 4f };

    private string archivoOrden, carpetaDatos;
    private DateTime ultimaOrden;
    private float proximaOrden, proximoArbol;

    private bool abierto, f7Antes, cursorAntes;
    private CursorLockMode bloqueoAntes;
    private Rect ventana = new Rect(10, 10, ANCHO, ALTO);
    private int pestana;
    private string buscar = "", buscado = "";
    private string mensaje = "";
    private Vector2 scrollArbol, scrollSonidos, scrollEscenas, scrollRegistro;
    private readonly Inspector inspector = new Inspector();
    private readonly List<string> registro = new List<string>();
    private bool porTipo, copiado;
    private float tiempo = -1f;
    private GUISkin oscuro;

    private readonly List<Fila> filas = new List<Fila>();
    private readonly HashSet<int> desplegados = new HashSet<int>();
    private GameObject elegido;
    private readonly List<AudioClip> sonidos = new List<AudioClip>();
    private AudioSource altavoz;
    private string escenaPorConfirmar = "";
    private bool sumar;
    private bool encima;
    private readonly List<BaseRaycaster> tapados = new List<BaseRaycaster>();
    private GameObject testigo;

    internal static void Arrancar()
    {
        GameObject go = new GameObject("FnafLauncherExplorador");
        go.hideFlags = HideFlags.HideAndDontSave;
        UnityEngine.Object.DontDestroyOnLoad(go);
        go.AddComponent<Explorador>();
    }

    private void Awake()
    {
        carpetaDatos = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "FnafLauncher");
        try { Directory.CreateDirectory(carpetaDatos); }
        catch (Exception e) { Aviso(e.Message); }
        archivoOrden = Path.Combine(carpetaDatos, "itpx_orden.txt");
        ultimaOrden = File.Exists(archivoOrden) ? File.GetLastWriteTimeUtc(archivoOrden) : DateTime.MinValue;
        altavoz = gameObject.AddComponent<AudioSource>();
        altavoz.ignoreListenerPause = true;
        SceneManager.sceneLoaded += AlCargar;
        Application.logMessageReceived += Anotar;
        inspector.Sonar = Sonar;
        inspector.AntesDeCambiar = delegate()
        {
            if (copiado) return;
            CopiarPartida();
            copiado = true;
        };
    }

    private void AlCargar(Scene escena, LoadSceneMode modo)
    {
        inspector.Cerrar();
        proximoArbol = 0f;
    }

    private void Anotar(string texto, string pila, LogType tipo)
    {
        if (texto == null) return;
        texto = texto.Replace('\n', ' ').Replace('\r', ' ');
        if (texto.Length > 160) texto = texto.Substring(0, 160) + "...";
        registro.Add((tipo == LogType.Log ? "" : "[" + tipo + "] ") + texto);
        if (registro.Count > 200) registro.RemoveAt(0);
    }

    private static bool Tecla(int codigo)
    {
        return Application.isFocused && (GetAsyncKeyState(codigo) & 0x8000) != 0;
    }

    private void Update()
    {
        bool f7 = Tecla(0x76);
        if (f7 && !f7Antes) Abrir(!abierto);
        f7Antes = f7;
        LeerOrden();
        TaparClics();
        if (abierto && Time.unscaledTime >= proximoArbol)
        {
            proximoArbol = Time.unscaledTime + 0.5f;
            ArmarArbol();
        }
    }

    private void TaparClics()
    {
        if (abierto && encima)
        {
            foreach (BaseRaycaster r in FindObjectsOfType<BaseRaycaster>())
                if (r.enabled) { r.enabled = false; tapados.Add(r); }
        }
        else if (tapados.Count > 0 && !Tecla(0x01) && !Tecla(0x02))
        {
            foreach (BaseRaycaster r in tapados) if (r != null) r.enabled = true;
            tapados.Clear();
        }
    }

    private void LeerOrden()
    {
        if (Time.unscaledTime < proximaOrden) return;
        proximaOrden = Time.unscaledTime + 0.3f;
        try
        {
            if (!File.Exists(archivoOrden) || File.GetLastWriteTimeUtc(archivoOrden) == ultimaOrden) return;
            ultimaOrden = File.GetLastWriteTimeUtc(archivoOrden);
            if (File.ReadAllText(archivoOrden).Trim().EndsWith("|menu")) Abrir(!abierto);
        }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
    }

    private void Abrir(bool abrir)
    {
        if (abrir == abierto) return;
        abierto = abrir;
        if (abrir)
        {
            cursorAntes = Cursor.visible;
            bloqueoAntes = Cursor.lockState;
            proximoArbol = 0f;
        }
        else
        {
            Cursor.visible = cursorAntes;
            Cursor.lockState = bloqueoAntes;
        }
    }

    private void LateUpdate()
    {
        if (abierto)
        {
            Cursor.visible = true;
            Cursor.lockState = CursorLockMode.None;
        }
        if (tiempo >= 0f) Time.timeScale = tiempo;
    }

    private void ArmarArbol()
    {
        filas.Clear();
        List<Scene> escenas = new List<Scene>();
        for (int i = 0; i < SceneManager.sceneCount; i++)
        {
            Scene s = SceneManager.GetSceneAt(i);
            if (s.isLoaded) escenas.Add(s);
        }
        if (testigo == null)
        {
            testigo = new GameObject("FnafLauncherTestigo");
            UnityEngine.Object.DontDestroyOnLoad(testigo);
        }
        escenas.Add(testigo.scene);
        string filtro = buscar.Trim();
        for (int i = 0; i < escenas.Count; i++)
        {
            GameObject[] raices = escenas[i].GetRootGameObjects();
            if (filtro == "")
            {
                Fila titulo = new Fila();
                titulo.Titulo = i == escenas.Count - 1 ? Idioma.T("Siempre cargados") : escenas[i].name;
                filas.Add(titulo);
            }
            foreach (GameObject go in raices)
            {
                if (go == testigo) continue;
                if (filtro == "") Agregar(go, 0);
                else Encontrar(go, filtro);
            }
        }
    }

    private void Agregar(GameObject go, int nivel)
    {
        Fila f = new Fila();
        f.Objeto = go;
        f.Nivel = nivel;
        filas.Add(f);
        if (!desplegados.Contains(go.GetInstanceID())) return;
        foreach (Transform t in go.transform) Agregar(t.gameObject, nivel + 1);
    }

    private void Encontrar(GameObject go, string filtro)
    {
        if (filas.Count >= 500) return;
        bool coincide = !porTipo && go.name.IndexOf(filtro, StringComparison.OrdinalIgnoreCase) >= 0;
        if (porTipo)
            foreach (Component c in go.GetComponents<Component>())
                if (c != null && c.GetType().Name.IndexOf(filtro, StringComparison.OrdinalIgnoreCase) >= 0) coincide = true;
        if (coincide)
        {
            Fila f = new Fila();
            f.Objeto = go;
            filas.Add(f);
        }
        foreach (Transform t in go.transform) Encontrar(t.gameObject, filtro);
    }

    private void OnGUI()
    {
        float escala = Mathf.Max(1f, Screen.height / 800f);
        GUI.matrix = Matrix4x4.Scale(new Vector3(escala, escala, 1f));
        GUI.depth = -1000;
        if (oscuro == null) oscuro = CrearEstilo();
        GUISkin antes = GUI.skin;
        GUI.skin = oscuro;
        Dibujar(escala);
        GUI.skin = antes;
    }

    private static GUIStyleState Color_(GUIStyleState estado, Texture2D fondo, Color letra)
    {
        estado.background = fondo;
        estado.textColor = letra;
        return estado;
    }

    private static Texture2D Liso(byte r, byte g, byte b)
    {
        Texture2D t = new Texture2D(1, 1, TextureFormat.RGBA32, false);
        t.SetPixel(0, 0, new Color32(r, g, b, 255));
        t.Apply();
        t.hideFlags = HideFlags.HideAndDontSave;
        return t;
    }

    private static GUISkin CrearEstilo()
    {
        GUISkin k = UnityEngine.Object.Instantiate(GUI.skin);
        k.hideFlags = HideFlags.HideAndDontSave;
        Texture2D fondo = Liso(22, 22, 24), boton = Liso(52, 52, 56), encima = Liso(72, 72, 78),
                  marcado = Liso(46, 92, 60), campo = Liso(10, 10, 12);
        Color blanco = new Color(0.92f, 0.92f, 0.92f);
        Color_(k.window.normal, fondo, blanco);
        Color_(k.window.onNormal, fondo, blanco);
        Color_(k.button.normal, boton, blanco);
        Color_(k.button.hover, encima, Color.white);
        Color_(k.button.active, marcado, Color.white);
        Color_(k.button.onNormal, marcado, Color.white);
        Color_(k.textField.normal, campo, blanco);
        Color_(k.textField.hover, campo, blanco);
        Color_(k.textField.focused, campo, Color.white);
        Color_(k.box.normal, campo, blanco);
        k.label.normal.textColor = blanco;
        k.toggle.normal.textColor = k.toggle.onNormal.textColor = blanco;
        k.label.wordWrap = false;
        k.label.clipping = k.button.clipping = TextClipping.Clip;
        k.window.padding.top = 20;
        k.window.border = k.button.border = k.textField.border = k.box.border = new RectOffset(1, 1, 1, 1);
        return k;
    }

    private void Dibujar(float escala)
    {
        if (!abierto) return;
        bool aviso = !File.Exists(ArchivoAviso());
        Vector2 puntero = Event.current.mousePosition;
        encima = aviso ? new Rect(10f, 10f, ANCHO, 190f).Contains(puntero)
            : ventana.Contains(puntero) || inspector.Tapa(puntero);
        if (aviso)
        {
            GUI.Window(774412, new Rect(10f, 10f, ANCHO, 190f), PintarAviso, Idioma.T("Explorador"));
            return;
        }
        ventana.height = Mathf.Min(ALTO, Screen.height / escala - 20f);
        ventana = GUI.Window(774411, ventana, Pintar, Idioma.T("Explorador"));
        inspector.Pintar(Screen.height / escala);
    }

    private string ArchivoAviso()
    {
        return Path.Combine(carpetaDatos, "itp_explorador_aviso.txt");
    }

    private void PintarAviso(int id)
    {
        string[] lineas = {
            "Esto es para curiosear dentro del juego y puede romper cosas:",
            "apagar objetos o cargar escenas sueltas puede dejarlo en",
            "gris o raro hasta que lo cierres y lo abras.",
            "Antes de cargar una escena se guarda una copia de tu partida." };
        float y = 28f;
        foreach (string linea in lineas) { GUI.Label(new Rect(10f, y, ANCHO - 20f, 20f), Idioma.T(linea)); y += 22f; }
        if (GUI.Button(new Rect(10f, y + 16f, 170f, 30f), Idioma.T("Entendido")))
        {
            try { File.WriteAllText(ArchivoAviso(), "visto"); }
            catch (Exception e) { Aviso(e.Message); }
        }
        if (GUI.Button(new Rect(ANCHO - 180f, y + 16f, 170f, 30f), Idioma.T("Cerrar"))) Abrir(false);
    }

    private void Pintar(int id)
    {
        GUI.backgroundColor = Color.white;
        float w = ventana.width - 16f, x = 8f, y = 24f;
        for (int i = 0; i < PESTANAS.Length; i++)
        {
            float ancho = w / PESTANAS.Length;
            GUI.backgroundColor = pestana == i ? Color.green : Color.white;
            if (GUI.Button(new Rect(x + i * ancho, y, ancho - 2f, 22f), (pestana == i ? "• " : "") + Idioma.T(PESTANAS[i]))) Cambiar(i);
        }
        GUI.backgroundColor = Color.white;
        y += 28f;
        GUI.Label(new Rect(x, y, w, 20f), Idioma.T("Escena: ") + SceneManager.GetActiveScene().name);
        GUI.backgroundColor = Color.white;
        y += 24f;
        GUI.Label(new Rect(x, y, 55f, 20f), Idioma.T("Tiempo:"));
        for (int i = 0; i < TIEMPOS.Length; i++)
        {
            bool puesto = Mathf.Approximately(Time.timeScale, TIEMPOS[i]);
            string rotulo = TIEMPOS[i] == 0f ? Idioma.T("pausa") : "x" + TIEMPOS[i].ToString(System.Globalization.CultureInfo.InvariantCulture);
            if (GUI.Button(new Rect(x + 55f + i * 50f, y, 48f, 20f), puesto ? "[" + rotulo + "]" : rotulo))
            {
                Time.timeScale = TIEMPOS[i];
                tiempo = TIEMPOS[i] == 1f ? -1f : TIEMPOS[i];
            }
        }
        y += 24f;
        float pie = ventana.height - 22f;
        if (pestana == 0) PintarArbol(x, y, w, pie - y);
        else if (pestana == 1) PintarSonidos(x, y, w, pie - y);
        else if (pestana == 2) PintarEscenas(x, y, w, pie - y);
        else PintarRegistro(x, y, w, pie - y);
        GUI.Label(new Rect(x, pie, w, 20f), mensaje);
        if (GUI.Button(new Rect(ventana.width - 28f, 2f, 24f, 18f), "X")) Abrir(false);
        GUI.DragWindow(new Rect(0, 0, ventana.width - 32f, 22));
    }

    private void Cambiar(int nueva)
    {
        pestana = nueva;
        escenaPorConfirmar = "";
        if (nueva != 1) return;
        sonidos.Clear();
        foreach (UnityEngine.Object o in Resources.FindObjectsOfTypeAll(typeof(AudioClip))) sonidos.Add((AudioClip)o);
        sonidos.Sort(delegate(AudioClip a, AudioClip b) { return string.Compare(a.name, b.name, StringComparison.OrdinalIgnoreCase); });
        mensaje = Idioma.F("{0} sonidos cargados ahora mismo", sonidos.Count);
    }

    private string Buscador(float x, float y, float w)
    {
        GUI.Label(new Rect(x, y, 55f, 20f), Idioma.T("Buscar:"));
        buscar = GUI.TextField(new Rect(x + 55f, y, w - 85f, 20f), buscar);
        if (GUI.Button(new Rect(x + w - 26f, y, 26f, 20f), "X")) { buscar = ""; GUIUtility.keyboardControl = 0; }
        if (buscar != buscado) { buscado = buscar; proximoArbol = 0f; scrollArbol = scrollSonidos = scrollEscenas = Vector2.zero; }
        return buscar.Trim();
    }

    private void PintarArbol(float x, float y, float w, float alto)
    {
        Buscador(x, y, w);
        bool tipo = GUI.Toggle(new Rect(x, y + 22f, w, 20f), porTipo, Idioma.T(" Buscar por tipo de parte (ej: AudioSource, Animator)"));
        if (tipo != porTipo) { porTipo = tipo; proximoArbol = 0f; }
        y += 44f;
        float altoArbol = alto - 44f;
        Rect vista = new Rect(x, y, w, altoArbol);
        scrollArbol = GUI.BeginScrollView(vista, scrollArbol, new Rect(0, 0, w - 18f, filas.Count * FILA));
        int primera = Mathf.Max(0, (int)(scrollArbol.y / FILA));
        int ultima = Mathf.Min(filas.Count, primera + (int)(altoArbol / FILA) + 2);
        for (int i = primera; i < ultima; i++) PintarFila(filas[i], i * FILA, w - 18f);
        GUI.EndScrollView();
    }

    private void PintarFila(Fila f, float y, float w)
    {
        if (f.Objeto == null)
        {
            if (f.Titulo != null) GUI.Label(new Rect(2, y, w, FILA), "— " + f.Titulo + " —");
            return;
        }
        GameObject go = f.Objeto;
        float x = f.Nivel * 14f;
        int hijos = go.transform.childCount, id = go.GetInstanceID();
        if (hijos > 0 && buscar.Trim() == "")
        {
            if (GUI.Button(new Rect(x, y + 1, 18f, FILA - 2), desplegados.Contains(id) ? "v" : ">"))
            {
                if (!desplegados.Remove(id)) desplegados.Add(id);
                proximoArbol = 0f;
            }
        }
        bool activo = GUI.Toggle(new Rect(x + 22f, y, 18f, FILA), go.activeSelf, "");
        if (activo != go.activeSelf) Alternar(go);
        GUI.color = go.activeInHierarchy ? Color.white : Color.gray;
        GUI.backgroundColor = go == elegido ? Color.green : Color.white;
        if (GUI.Button(new Rect(x + 42f, y, w - x - 78f, FILA), (hijos > 0 ? "[" + hijos + "] " : "") + go.name, GUI.skin.label))
            { elegido = go; inspector.Abrir(go); }
        GUI.Label(new Rect(w - 32f, y, 32f, FILA), go.transform.GetSiblingIndex().ToString());
        GUI.color = GUI.backgroundColor = Color.white;
    }

    private void Alternar(GameObject go)
    {
        go.SetActive(!go.activeSelf);
        mensaje = go.name + (go.activeSelf ? ": encendido" : ": apagado");
    }

    private void Sonar(AudioClip clip)
    {
        altavoz.Stop();
        altavoz.clip = clip;
        altavoz.Play();
        mensaje = Idioma.F("Sonando {0}", clip.name);
    }

    private void PintarRegistro(float x, float y, float w, float alto)
    {
        if (GUI.Button(new Rect(x, y, 90f, 20f), Idioma.T("Limpiar"))) registro.Clear();
        y += 24f;
        alto -= 24f;
        scrollRegistro = GUI.BeginScrollView(new Rect(x, y, w, alto), scrollRegistro, new Rect(0, 0, 1100f, registro.Count * FILA));
        int primera = Mathf.Max(0, (int)(scrollRegistro.y / FILA));
        for (int i = primera; i < Mathf.Min(registro.Count, primera + (int)(alto / FILA) + 2); i++)
            GUI.Label(new Rect(0, i * FILA, 1100f, FILA), registro[registro.Count - 1 - i]);
        GUI.EndScrollView();
    }

    private void PintarSonidos(float x, float y, float w, float alto)
    {
        string filtro = Buscador(x, y, w);
        if (GUI.Button(new Rect(x, y + 24f, 100f, 20f), Idioma.T("Callar"))) altavoz.Stop();
        y += 48f;
        alto -= 48f;
        List<AudioClip> ver = sonidos.FindAll(delegate(AudioClip c)
        {
            return c != null && (filtro == "" || c.name.IndexOf(filtro, StringComparison.OrdinalIgnoreCase) >= 0);
        });
        scrollSonidos = GUI.BeginScrollView(new Rect(x, y, w, alto), scrollSonidos, new Rect(0, 0, w - 18f, ver.Count * FILA));
        int primera = Mathf.Max(0, (int)(scrollSonidos.y / FILA));
        for (int i = primera; i < Mathf.Min(ver.Count, primera + (int)(alto / FILA) + 2); i++)
        {
            if (GUI.Button(new Rect(0, i * FILA, 26f, FILA - 1), ">")) Sonar(ver[i]);
            GUI.Label(new Rect(32f, i * FILA, w - 50f, FILA), ver[i].name);
        }
        GUI.EndScrollView();
    }

    private void PintarEscenas(float x, float y, float w, float alto)
    {
        string filtro = Buscador(x, y, w);
        sumar = GUI.Toggle(new Rect(x, y + 24f, w, 20f), sumar, Idioma.T(" Sumar a la escena actual (sin quitar la que hay)"));
        y += 48f;
        alto -= 48f;
        if (escenaPorConfirmar != "")
        {
            GUI.Label(new Rect(x, y, w, 40f), Idioma.F("Cargar \"{0}\" suelta puede cambiar tu partida.\nAntes guardo una copia.", escenaPorConfirmar));
            if (GUI.Button(new Rect(x, y + 44f, w / 2f - 4f, 24f), Idioma.T("Si, cargar"))) Cargar(escenaPorConfirmar);
            if (GUI.Button(new Rect(x + w / 2f, y + 44f, w / 2f - 4f, 24f), Idioma.T("No"))) escenaPorConfirmar = "";
            return;
        }
        List<string> ver = new List<string>();
        for (int i = 0; i < SceneManager.sceneCountInBuildSettings; i++)
        {
            string n = Path.GetFileNameWithoutExtension(SceneUtility.GetScenePathByBuildIndex(i));
            if (filtro == "" || n.IndexOf(filtro, StringComparison.OrdinalIgnoreCase) >= 0) ver.Add(n);
        }
        scrollEscenas = GUI.BeginScrollView(new Rect(x, y, w, alto), scrollEscenas, new Rect(0, 0, w - 18f, ver.Count * 24f));
        for (int i = 0; i < ver.Count; i++)
            if (GUI.Button(new Rect(0, i * 24f, w - 18f, 22f), ver[i])) escenaPorConfirmar = ver[i];
        GUI.EndScrollView();
    }

    private void Cargar(string nombre)
    {
        escenaPorConfirmar = "";
        try
        {
            CopiarPartida();
        }
        catch (Exception e)
        {
            mensaje = Idioma.T("No pude copiar tu partida, asi que no cargo nada");
            Aviso(e.ToString());
            return;
        }
        Time.timeScale = 1f;
        SceneManager.LoadScene(nombre, sumar ? LoadSceneMode.Additive : LoadSceneMode.Single);
        mensaje = Idioma.F("Cargando {0}", nombre);
    }

    private void CopiarPartida()
    {
        string origen = Path.Combine(Application.persistentDataPath, "datastorage");
        string destino = Path.Combine(carpetaDatos, "copias_itp\\" + DateTime.Now.ToString("yyyy-MM-dd_HH-mm-ss"));
        Directory.CreateDirectory(destino);
        foreach (string archivo in Directory.GetFiles(origen, "*", SearchOption.AllDirectories))
        {
            string copia = Path.Combine(destino, archivo.Substring(origen.Length + 1));
            Directory.CreateDirectory(Path.GetDirectoryName(copia));
            File.Copy(archivo, copia, true);
        }
    }
}
