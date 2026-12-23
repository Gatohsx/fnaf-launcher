using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.SceneManagement;

internal static class Arranque
{
    internal static void Iniciar() { TrainerPlugin.Iniciar(); }
}

internal static class TrainerPlugin
{
    internal static readonly Registro Log = new Registro("Trainer ITP");

    internal static void Iniciar()
    {
        Logros.Permitidos = new Ajuste("itp_logros.txt");
        Logros.Enganchar();
        Consola.Enganchar();
        Ranuras.Enganchar();
        GameObject go = new GameObject("FnafLauncherTrainer");
        go.hideFlags = HideFlags.HideAndDontSave;
        UnityEngine.Object.DontDestroyOnLoad(go);
        go.AddComponent<TrainerMenu>();
        Log.LogInfo("Trainer ITP cargado");
    }
}

internal static class Logros
{
    internal static bool TrucosUsados;
    internal static bool Protegidos;
    internal static Ajuste Permitidos;

    internal static void Enganchar()
    {
        general = Proteger("ConsoleManager", "TryUnlockAchievementOnPlatform", "General");
        epic = Proteger("Porting.EpicManager", "TryUnlockAchievement", "Epic");
        Protegidos = general != null || epic != null;
    }

    private static Gancho general, epic;

    private static Gancho Proteger(string clase, string funcion, string nuestra)
    {
        try { return new Gancho(Juego.Metodo(Juego.Tipo(clase), funcion), Juego.Metodo(typeof(Logros), nuestra)); }
        catch (Exception e)
        {
            TrainerPlugin.Log.LogWarning("No pude proteger los logros en " + clase + ": " + e.Message);
            return null;
        }
    }

    private static void General(object quien, string logro, int cuanto, float progreso)
    {
        if (Pasa()) general.Original(quien, logro, cuanto, progreso);
    }

    private static void Epic(object quien, string logro, int cuanto, float progreso)
    {
        if (Pasa()) epic.Original(quien, logro, cuanto, progreso);
    }

    private static bool Pasa()
    {
        if (!TrucosUsados || Permitidos.Value) return true;
        TrainerPlugin.Log.LogInfo("Logro bloqueado porque hay trucos puestos");
        return false;
    }
}

internal static class Consola
{
    internal static string Ultimo = "";

    internal static void Enganchar()
    {
        try
        {
            gancho = new Gancho(Juego.Metodo(Juego.Tipo("NoxConsole"), "Write", typeof(string)),
                                Juego.Metodo(typeof(Consola), "Escribir"));
        }
        catch (Exception e) { TrainerPlugin.Log.LogWarning("Sin mensajes de la consola: " + e.Message); }
    }

    private static Gancho gancho;

    private static void Escribir(string texto)
    {
        Ultimo = texto == null ? "" : texto.Replace('\r', ' ').Replace('\n', ' ');
        gancho.Original(null, texto);
    }
}

internal static class Ranuras
{
    internal static void Enganchar()
    {
        try
        {
            gancho = new Gancho(Juego.Metodo(Juego.Tipo("SaveSlotItem"), "GetLocalizedText"),
                                Juego.Metodo(typeof(Ranuras), "Texto"));
        }
        catch (Exception e) { TrainerPlugin.Log.LogWarning("No pude proteger la lista de partidas: " + e.Message); }
    }

    private static Gancho gancho;

    private static string Texto(object ranura, string clave)
    {
        try { return (string)gancho.Original(ranura, clave); }
        catch (TargetInvocationException) { return ""; }
    }
}

internal static class Juego
{
    private const BindingFlags TODO = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance |
                                      BindingFlags.Static | BindingFlags.FlattenHierarchy;

    internal static Type Tipo(string nombre)
    {
        return Type.GetType(nombre + ", Assembly-CSharp");
    }

    internal static MethodInfo Metodo(Type tipo, string nombre, params Type[] datos)
    {
        for (Type t = tipo; t != null; t = t.BaseType)
        {
            MethodInfo m = datos.Length == 0 ? t.GetMethod(nombre, TODO | BindingFlags.DeclaredOnly)
                                             : t.GetMethod(nombre, TODO | BindingFlags.DeclaredOnly, null, datos, null);
            if (m != null) return m;
        }
        throw new MissingMethodException(tipo == null ? "?" : tipo.Name, nombre);
    }

    internal static UnityEngine.Object Buscar(string clase)
    {
        Type t = Tipo(clase);
        return t == null ? null : UnityEngine.Object.FindObjectOfType(t);
    }

    internal static object Leer(object objeto, string propiedad)
    {
        for (Type t = objeto.GetType(); t != null; t = t.BaseType)
        {
            PropertyInfo p = t.GetProperty(propiedad, TODO | BindingFlags.DeclaredOnly);
            if (p != null) return p.GetValue(objeto, null);
        }
        throw new MissingMemberException(objeto.GetType().Name, propiedad);
    }

    internal static void Escribir(object objeto, string propiedad, object valor)
    {
        for (Type t = objeto.GetType(); t != null; t = t.BaseType)
        {
            PropertyInfo p = t.GetProperty(propiedad, TODO | BindingFlags.DeclaredOnly);
            if (p != null) { p.SetValue(objeto, valor, null); return; }
        }
        throw new MissingMemberException(objeto.GetType().Name, propiedad);
    }

    internal static void Estatico(string clase, string campo, object valor)
    {
        Tipo(clase).GetField(campo, TODO).SetValue(null, valor);
    }

    private static MethodInfo MetodoSinDatos(Type tipo, string nombre)
    {
        for (Type t = tipo; t != null; t = t.BaseType)
        {
            MethodInfo m = t.GetMethod(nombre, TODO | BindingFlags.DeclaredOnly, null, Type.EmptyTypes, null);
            if (m != null) return m;
        }
        throw new MissingMethodException(tipo.Name, nombre);
    }

    internal static void Llamar(object objeto, string metodo)
    {
        MetodoSinDatos(objeto.GetType(), metodo).Invoke(objeto, null);
    }

    internal static void Comando(string nombre, params string[] datos)
    {
        Type lista = Tipo("NoxCommandList");
        Metodo(lista, "DevModeEnable").Invoke(null, null);
        MethodInfo metodo = Metodo(lista, nombre);
        ParameterInfo[] pide = metodo.GetParameters();
        object[] valores = new object[pide.Length];
        for (int i = 0; i < pide.Length; i++)
            valores[i] = Convert.ChangeType(i < datos.Length ? datos[i] : "", pide[i].ParameterType,
                                            System.Globalization.CultureInfo.InvariantCulture);
        metodo.Invoke(null, valores);
    }

    internal static bool Alternar(string clase, string campo)
    {
        FieldInfo f = Tipo(clase).GetField(campo, TODO);
        object objeto = null;
        if (!f.IsStatic)
        {
            objeto = Buscar(clase);
            if (objeto == null) throw new InvalidOperationException(Idioma.T("no está en esta escena"));
        }
        bool nuevo = !(bool)f.GetValue(objeto);
        f.SetValue(objeto, nuevo);
        return nuevo;
    }
}

public class TrainerMenu : MonoBehaviour
{
    [DllImport("user32.dll")]
    private static extern short GetAsyncKeyState(int key);

    private const int F1 = 0x70;
    private static readonly string[] NOMBRES = { "linterna", "dios", "velocidad", "congelar" };
    private static readonly string[] ETIQUETAS = { "Linterna infinita", "Modo dios", "Super velocidad", "Animatronicos quietos" };
    private static readonly string[] ANIMATRONICOS = { "BonnieController", "ChicaController", "PurpleBonnieController" };

    private readonly bool[] poder = new bool[4];
    private readonly bool[] teclaAntes = new bool[5];
    private bool diosPuesto, velocidadPuesta;
    private readonly List<UnityEngine.Object> congelados = new List<UnityEngine.Object>();
    private readonly List<UnityEngine.Object> animatronicos = new List<UnityEngine.Object>();

    private bool visible, errorAvisado, guardandoImagenes;
    private string archivoOrden, archivoEstado, carpetaImagenes;
    private DateTime ultimaOrden;
    private string ultimaAccion = "";
    private string mensaje = "";
    private string salas = "";
    private string objetos = "", escenas = "", usados = "";
    private float proximoAviso, proximaBusqueda;
    private UnityEngine.Object bateria;
    private int valorBateria = -1;
    private GUIStyle estilo;

    private void Awake()
    {
        string carpeta = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "FnafLauncher");
        try { Directory.CreateDirectory(carpeta); }
        catch (Exception e) { TrainerPlugin.Log.LogWarning(e.Message); }
        archivoOrden = Path.Combine(carpeta, "itp_orden.txt");
        archivoEstado = Path.Combine(carpeta, "itp_estado.txt");
        carpetaImagenes = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyPictures), "FnafLauncher\\IntoThePit");
        ultimaOrden = File.Exists(archivoOrden) ? File.GetLastWriteTimeUtc(archivoOrden) : DateTime.MinValue;
    }

    private void Update()
    {
        HablarConElLauncher();
        for (int i = 0; i < 5; i++)
        {
            bool ahora = Application.isFocused && (GetAsyncKeyState(F1 + i) & 0x8000) != 0;
            if (ahora && !teclaAntes[i])
            {
                if (i == 0) visible = !visible;
                else poder[i - 1] = !poder[i - 1];
            }
            teclaAntes[i] = ahora;
        }
    }

    private void LateUpdate()
    {
        if (Time.unscaledTime >= proximaBusqueda)
        {
            proximaBusqueda = Time.unscaledTime + 1f;
            Buscar();
        }
        if (poder[0] || poder[1] || poder[2] || poder[3]) Logros.TrucosUsados = true;
        Intentar(Linterna);
        Intentar(ModoDios);
        Intentar(Velocidad);
        Intentar(Congelar);
    }

    private void Intentar(Action truco)
    {
        try { truco(); }
        catch (Exception e)
        {
            if (!errorAvisado)
            {
                errorAvisado = true;
                TrainerPlugin.Log.LogWarning("Un truco fallo: " + e);
            }
        }
    }

    private void Buscar()
    {
        if (bateria == null) bateria = Juego.Buscar("BatterySystem");
        animatronicos.Clear();
        foreach (string clase in ANIMATRONICOS)
        {
            UnityEngine.Object a = Juego.Buscar(clase);
            if (a != null) animatronicos.Add(a);
        }
        BuscarListas();
        ExportarArte();
        salas = "";
        try
        {
            UnityEngine.Object lugares = Juego.Buscar("LocationManager");
            if (lugares != null)
            {
                object mapa = Juego.Leer(lugares, "CurrentPathfindingData");
                if (mapa != null) salas = string.Join(";", (string[])Juego.Leer(mapa, "GetRoomNames"));
            }
        }
        catch (Exception) { }
        Intentar(FotoAlEntrar);
    }

    private static readonly string[,] ARTE = {
        { "cover", "Border_UI_Cover_0" }, { "page", "SketchpadPaper_UI(1200,800)_0" },
        { "tab_on", "TabButtonActive_Default_TabButtonActive_S_0" },
        { "tab_off", "TabButtonInactive_Default_TabButtonInactive_S_0" },
        { "on", "Button_Default_Active_S_0" }, { "ring", "Selector_Default_Panel_S_0" },
        { "note", "StickyNoteBig_Default_Panel_S_1" }, { "bunny", "BonnieSpringtrap_Icons_1(256,256)" }, { "title", "6_Logo_0" } };
    private readonly List<string> arteListo = new List<string>();
    private float proximoArte;

    private void ExportarArte()
    {
        if (arteListo.Count >= ARTE.GetLength(0) || Time.unscaledTime < proximoArte) return;
        proximoArte = Time.unscaledTime + 5f;
        try
        {
            string carpeta = Path.Combine(Path.GetDirectoryName(archivoEstado), "itp_arte");
            Directory.CreateDirectory(carpeta);
            Dictionary<string, string> faltan = new Dictionary<string, string>();
            for (int i = 0; i < ARTE.GetLength(0); i++)
            {
                if (arteListo.Contains(ARTE[i, 0])) continue;
                if (File.Exists(Path.Combine(carpeta, ARTE[i, 0] + ".png"))) arteListo.Add(ARTE[i, 0]);
                else faltan[ARTE[i, 1]] = ARTE[i, 0];
            }
            if (faltan.Count == 0) return;
            foreach (UnityEngine.Object o in Resources.FindObjectsOfTypeAll(typeof(Sprite)))
            {
                Sprite dibujo = o as Sprite;
                string clave;
                if (dibujo == null || !faltan.TryGetValue(dibujo.name, out clave)) continue;
                if (GuardarDibujo(dibujo, Path.Combine(carpeta, clave + ".png"))) arteListo.Add(clave);
                faltan.Remove(dibujo.name);
                if (faltan.Count == 0) break;
            }
        }
        catch (Exception e) { TrainerPlugin.Log.LogWarning("Sin arte: " + e.Message); }
    }

    private static bool GuardarDibujo(Sprite dibujo, string ruta)
    {
        Texture2D textura = dibujo.texture, copia = null;
        RenderTexture antes = RenderTexture.active;
        RenderTexture rt = RenderTexture.GetTemporary(textura.width, textura.height, 0, RenderTextureFormat.ARGB32,
                                                      RenderTextureReadWrite.sRGB);
        try
        {
            Rect r = dibujo.textureRect;
            Graphics.Blit(textura, rt);
            RenderTexture.active = rt;
            Texture2D entera = new Texture2D(textura.width, textura.height, TextureFormat.RGBA32, false);
            entera.ReadPixels(new Rect(0, 0, textura.width, textura.height), 0, 0);
            entera.Apply();
            copia = new Texture2D((int)r.width, (int)r.height, TextureFormat.RGBA32, false);
            copia.SetPixels(entera.GetPixels((int)r.x, (int)r.y, (int)r.width, (int)r.height));
            copia.Apply();
            Destroy(entera);
            File.WriteAllBytes(ruta, ImageConversion.EncodeToPNG(copia));
            return true;
        }
        catch (Exception) { return false; }
        finally
        {
            RenderTexture.active = antes;
            RenderTexture.ReleaseTemporary(rt);
            if (copia != null) Destroy(copia);
        }
    }

    private void BuscarListas()
    {
        try
        {
            if (objetos == "")
            {
                UnityEngine.Object[] bases = Resources.FindObjectsOfTypeAll(Juego.Tipo("ItemIconDatabase"));
                if (bases.Length > 0) objetos = Unir((IEnumerable)Juego.Leer(bases[0], "GetSpriteNames"));
            }
        }
        catch (Exception) { }
        try
        {
            if (escenas == "")
            {
                List<string> nombres = new List<string>();
                for (int i = 0; i < SceneManager.sceneCountInBuildSettings; i++)
                    nombres.Add(Path.GetFileNameWithoutExtension(SceneUtility.GetScenePathByBuildIndex(i)));
                escenas = Unir(nombres);
            }
        }
        catch (Exception) { }
        usados = "";
        try
        {
            object partida = Juego.Tipo("GameSave").GetProperty("Current").GetValue(null, null);
            if (partida != null) usados = Unir((IEnumerable)Juego.Leer(partida, "InteractedObjects"));
        }
        catch (Exception) { }
    }

    private static string Unir(IEnumerable cosas)
    {
        List<string> textos = new List<string>();
        foreach (object c in cosas)
        {
            string s = Convert.ToString(c);
            if (!string.IsNullOrEmpty(s) && s.IndexOfAny(new char[] { ';', '|', '\n', '\r' }) < 0) textos.Add(s);
        }
        textos.Sort();
        return string.Join(";", textos.ToArray());
    }

    private void Linterna()
    {
        valorBateria = -1;
        if (bateria == null) return;
        try
        {
            if (poder[0]) Juego.Escribir(bateria, "currentBattery", 100f);
            valorBateria = Mathf.RoundToInt((float)Juego.Leer(bateria, "currentBattery"));
        }
        catch (TargetInvocationException) { }
    }

    private void ModoDios()
    {
        if (!poder[1] && !diosPuesto) return;
        Juego.Estatico("GameManager", "IsGodeMode", poder[1]);
        diosPuesto = poder[1];
    }

    private void Velocidad()
    {
        if (!poder[2] && !velocidadPuesta) return;
        Juego.Estatico("GameManager", "DevPlayerSpeed", poder[2] ? 2f : 1f);
        velocidadPuesta = poder[2];
    }

    private void Congelar()
    {
        if (poder[3])
        {
            foreach (UnityEngine.Object a in animatronicos)
            {
                if (a == null || !(bool)Juego.Leer(a, "AIEnabled")) continue;
                Juego.Llamar(a, "DisableAI");
                if (!congelados.Contains(a)) congelados.Add(a);
            }
        }
        else if (congelados.Count > 0)
        {
            foreach (UnityEngine.Object a in congelados)
                if (a != null) Juego.Llamar(a, "EnableAI");
            congelados.Clear();
        }
    }

    private void HablarConElLauncher()
    {
        if (Time.unscaledTime < proximoAviso) return;
        proximoAviso = Time.unscaledTime + 0.3f;
        try
        {
            if (File.Exists(archivoOrden) && File.GetLastWriteTimeUtc(archivoOrden) != ultimaOrden)
            {
                string[] lineas = File.ReadAllLines(archivoOrden);
                ultimaOrden = File.GetLastWriteTimeUtc(archivoOrden);
                Obedecer(lineas);
            }
            List<string> estado = new List<string>();
            for (int i = 0; i < 4; i++) estado.Add(NOMBRES[i] + "=" + (poder[i] ? "1" : "0"));
            estado.Add("bateria=" + valorBateria);
            estado.Add("logros=" + (Logros.Protegidos ? "1" : "0"));
            estado.Add("logros_on=" + (Logros.Permitidos.Value ? "1" : "0"));
            estado.Add("salas=" + salas);
            estado.Add("mapa=" + Mapa());
            estado.Add("objetos=" + objetos);
            estado.Add("escenas=" + escenas);
            estado.Add("usados=" + usados);
            estado.Add("mensaje=" + mensaje);
            File.WriteAllLines(archivoEstado, estado.ToArray());
        }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
    }

    private void Obedecer(string[] lineas)
    {
        string accion = "";
        foreach (string linea in lineas)
        {
            int igual = linea.IndexOf('=');
            if (igual < 0) continue;
            string clave = linea.Substring(0, igual), valor = linea.Substring(igual + 1);
            int i = Array.IndexOf(NOMBRES, clave);
            if (i >= 0) poder[i] = valor == "1";
            if (clave == "accion") accion = valor;
            if (clave == "logros_on") Logros.Permitidos.Value = valor == "1";
        }
        if (accion == "" || accion == ultimaAccion) return;
        ultimaAccion = accion;
        string[] partes = accion.Split('|');
        if (partes.Length < 2) return;
        try
        {
            if (partes[1] == "sala" && partes.Length > 2)
            {
                Logros.TrucosUsados = true;
                if (!recorriendo) StartCoroutine(Viajar(partes[2]));
            }
            else if (partes[1] == "fotos" && !recorriendo)
            {
                StartCoroutine(Recorrido());
            }
            else if (partes[1] == "cmd" && partes.Length > 2)
            {
                if (partes[2] != "DebugOverlay") Logros.TrucosUsados = true;
                string[] datos = new string[partes.Length - 3];
                Array.Copy(partes, 3, datos, 0, datos.Length);
                Consola.Ultimo = "";
                Juego.Comando(partes[2], datos);
                mensaje = Consola.Ultimo != "" ? Consola.Ultimo : Idioma.F("Hecho: {0}", partes[2]);
            }
            else if (partes[1] == "ver" && partes.Length > 2)
            {
                string campo = partes[2] == "PurpleBonnieController" ? "showDebugOverlay" : "showDebug";
                mensaje = Juego.Alternar(partes[2], campo) ? Idioma.T("Datos en pantalla: si") : Idioma.T("Datos en pantalla: no");
            }
            else if (partes[1] == "estrellas")
            {
                Logros.TrucosUsados = true;
                Juego.Tipo("StarSystem").GetProperty("Stars", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static | BindingFlags.FlattenHierarchy).SetValue(null, 3, null);
                mensaje = Idioma.T("Ya tienes las 3 estrellas. Se ven al volver al titulo");
            }
            else if (partes[1] == "puertas")
            {
                Logros.TrucosUsados = true;
                Juego.Metodo(Juego.Tipo("InteractableDoor"), "UnlockAll").Invoke(null, null);
                mensaje = Idioma.T("Puertas abiertas");
            }
            else if (partes[1] == "logros_todos")
            {
                UnityEngine.Object gestor = Juego.Buscar("AchievementManager");
                if (!Logros.Permitidos.Value) mensaje = Idioma.T("Primero pon Logros: activados");
                else if (gestor == null) mensaje = Idioma.T("Entra a la partida primero");
                else
                {
                    Juego.Llamar(gestor, "UnlockAllAchievements");
                    mensaje = Idioma.T("Todos los logros desbloqueados");
                }
            }
            else if (partes[1] == "imagenes" && !guardandoImagenes)
            {
                StartCoroutine(GuardarImagenes());
            }
        }
        catch (Exception e)
        {
            mensaje = Idioma.T("No se pudo (prueba dentro de la partida)");
            TrainerPlugin.Log.LogWarning("Fallo la accion " + accion + ": " + e);
        }
    }

    private bool recorriendo;

    private static string Mapa()
    {
        return SceneManager.GetActiveScene().name.Split('_')[0];
    }

    private static string RutaFoto(string carpetaBase, string sala)
    {
        string nombre = Mapa() + "__" + sala;
        foreach (char c in Path.GetInvalidFileNameChars()) nombre = nombre.Replace(c, '_');
        return Path.Combine(Path.Combine(carpetaBase, "itp_salas2"), nombre + ".png");
    }

    private static bool EsLaSala(string sala, string escena)
    {
        string trozo = escena.Substring(escena.LastIndexOf('_') + 1).Replace("(", "").Replace(")", "");
        return sala == trozo || sala.StartsWith(trozo + " ");
    }

    private readonly List<string> sinViaje = new List<string>();

    private IEnumerator Viajar(string sala)
    {
        string antes = SceneManager.GetActiveScene().name;
        mensaje = Idioma.F("Yendo a {0}...", sala);
        try { Juego.Comando("GoToRoom", sala); }
        catch (Exception e) { TrainerPlugin.Log.LogWarning("No pude ir a " + sala + ": " + e.Message); }
        float limite = Time.unscaledTime + 10f;
        while (Time.unscaledTime < limite && !EsLaSala(sala, SceneManager.GetActiveScene().name))
            yield return new WaitForSecondsRealtime(0.25f);
        string ahora = SceneManager.GetActiveScene().name;
        if (!EsLaSala(sala, ahora) && ahora == antes)
        {
            sinViaje.Add(sala);
            mensaje = Idioma.F("El juego no deja ir a {0} ahora", sala);
            yield break;
        }
        mensaje = Idioma.F("Te mande a {0}", sala);
        yield return new WaitForSecondsRealtime(1f);
        yield return new WaitForEndOfFrame();
        Foto(sala);
    }

    private void Foto(string sala)
    {
        Camera camara = Camera.main;
        if (camara == null) return;
        Texture2D chica = null;
        RenderTexture antes = RenderTexture.active, destino = camara.targetTexture;
        RenderTexture rt = RenderTexture.GetTemporary(384, 216, 24, RenderTextureFormat.ARGB32);
        try
        {
            camara.targetTexture = rt;
            camara.Render();
            RenderTexture.active = rt;
            chica = new Texture2D(384, 216, TextureFormat.RGB24, false);
            chica.ReadPixels(new Rect(0, 0, 384, 216), 0, 0);
            chica.Apply();
            string ruta = RutaFoto(Path.GetDirectoryName(archivoEstado), sala);
            Directory.CreateDirectory(Path.GetDirectoryName(ruta));
            File.WriteAllBytes(ruta, ImageConversion.EncodeToPNG(chica));
        }
        catch (Exception e) { TrainerPlugin.Log.LogWarning("Sin foto de " + sala + ": " + e.Message); }
        finally
        {
            camara.targetTexture = destino;
            RenderTexture.active = antes;
            RenderTexture.ReleaseTemporary(rt);
            if (chica != null) Destroy(chica);
        }
    }

    private string escenaVista = "";

    private void FotoAlEntrar()
    {
        string escena = SceneManager.GetActiveScene().name;
        if (escena == escenaVista || salas == "" || recorriendo) return;
        escenaVista = escena;
        foreach (string sala in salas.Split(';'))
        {
            if (!EsLaSala(sala, escena)) continue;
            if (!File.Exists(RutaFoto(Path.GetDirectoryName(archivoEstado), sala)))
                StartCoroutine(FotoPronto(sala, escena));
            break;
        }
    }

    private IEnumerator FotoPronto(string sala, string escena)
    {
        yield return new WaitForSecondsRealtime(2f);
        yield return new WaitForEndOfFrame();
        if (escena == SceneManager.GetActiveScene().name) Foto(sala);
    }

    private IEnumerator Recorrido()
    {
        if (salas == "")
        {
            mensaje = Idioma.T("Entra a la partida primero");
            yield break;
        }
        recorriendo = true;
        Logros.TrucosUsados = true;
        bool diosAntes = poder[1], quietosAntes = poder[3];
        poder[1] = poder[3] = true;
        string[] lista = salas.Split(';');
        string mapa = Mapa();
        sinViaje.Clear();
        string origen = "", aqui = SceneManager.GetActiveScene().name;
        foreach (string sala in lista)
            if (EsLaSala(sala, aqui)) origen = sala;
        for (int i = 0; i < lista.Length && mapa == Mapa(); i++)
            yield return StartCoroutine(Viajar(lista[i]));
        if (origen != "" && mapa == Mapa())
        {
            yield return StartCoroutine(Viajar(origen));
            yield return new WaitForSecondsRealtime(5f);
        }
        poder[1] = diosAntes;
        poder[3] = quietosAntes;
        recorriendo = false;
        mensaje = sinViaje.Count == 0 ? Idioma.T("Fotos listas")
            : Idioma.F("Fotos listas. El juego no deja ir a: {0}", string.Join(", ", sinViaje.ToArray()));
    }

    private IEnumerator GuardarImagenes()
    {
        guardandoImagenes = true;
        Directory.CreateDirectory(carpetaImagenes);
        UnityEngine.Object[] todas = Resources.FindObjectsOfTypeAll(typeof(Texture2D));
        int nuevas = 0;
        for (int i = 0; i < todas.Length; i++)
        {
            if (Guardar(todas[i] as Texture2D)) nuevas++;
            if (i % 4 == 0)
            {
                mensaje = Idioma.F("Guardando imagenes: {0}%", i * 100 / todas.Length);
                yield return null;
            }
        }
        mensaje = Idioma.F("{0} imagenes nuevas en Imagenes\\FnafLauncher", nuevas);
        guardandoImagenes = false;
    }

    private bool Guardar(Texture2D t)
    {
        if (t == null || t.width < 64 || t.height < 64) return false;
        string nombre = t.name;
        foreach (char c in Path.GetInvalidFileNameChars()) nombre = nombre.Replace(c, '_');
        if (nombre.Length > 80) nombre = nombre.Substring(0, 80);
        string ruta = Path.Combine(carpetaImagenes, nombre + "_" + t.width + "x" + t.height + ".png");
        if (File.Exists(ruta)) return false;
        RenderTexture antes = RenderTexture.active;
        RenderTexture rt = RenderTexture.GetTemporary(t.width, t.height, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        Texture2D copia = null;
        try
        {
            Graphics.Blit(t, rt);
            RenderTexture.active = rt;
            copia = new Texture2D(t.width, t.height, TextureFormat.RGBA32, false);
            copia.ReadPixels(new Rect(0, 0, t.width, t.height), 0, 0);
            copia.Apply();
            File.WriteAllBytes(ruta, ImageConversion.EncodeToPNG(copia));
            return true;
        }
        catch (Exception) { return false; }
        finally
        {
            RenderTexture.active = antes;
            RenderTexture.ReleaseTemporary(rt);
            if (copia != null) Destroy(copia);
        }
    }

    private void OnGUI()
    {
        if (!visible) return;
        if (estilo == null)
        {
            estilo = new GUIStyle(GUI.skin.box);
            estilo.alignment = TextAnchor.UpperLeft;
            estilo.padding = new RectOffset(12, 12, 8, 8);
            estilo.normal.textColor = Color.white;
        }
        float escala = Mathf.Max(1f, Screen.height / 720f);
        GUI.matrix = Matrix4x4.Scale(new Vector3(escala, escala, 1f));
        string texto = Idioma.T("TRAINER  (F1 oculta)");
        for (int i = 0; i < 4; i++) texto += "\nF" + (i + 2) + "  " + Idioma.T(ETIQUETAS[i]) + ": " + Idioma.T(poder[i] ? "SI" : "NO");
        GUI.Box(new Rect(10, 10, 270, 100), texto, estilo);
    }
}
