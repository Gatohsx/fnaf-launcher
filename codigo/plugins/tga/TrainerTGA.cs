using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using UnityEngine;
using UnityEngine.AI;
using UnityEngine.SceneManagement;

internal static class Arranque
{
    internal static void Iniciar() { TrainerPlugin.Iniciar(); }
}

internal static class TrainerPlugin
{
    internal static readonly Registro Log = new Registro("Trainer TGA");

    internal static void Iniciar()
    {
        GameObject go = new GameObject("FnafLauncherTrainer");
        go.hideFlags = HideFlags.HideAndDontSave;
        UnityEngine.Object.DontDestroyOnLoad(go);
        go.AddComponent<TrainerMenu>();
        Log.LogInfo("Trainer TGA cargado");
    }
}

public class TrainerMenu : MonoBehaviour
{
    private const BindingFlags TODO = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance |
                                      BindingFlags.Static;

    private static readonly string[] NOMBRES =
        { "cordura", "resistencia", "velocidad", "congelar", "reloj", "paredes", "info", "brillo" };
    private const int CORDURA = 0, RESISTENCIA = 1, VELOCIDAD = 2, CONGELAR = 3, RELOJ = 4, PAREDES = 5, INFO = 6, BRILLO = 7;

    private static readonly string[] ANIMATRONICOS =
    {
        "Afton_AI", "Ballora_AI1", "Cupcake_AI1", "Dreadbear_AI1", "Ennard_AI", "Freddles_AI1", "FuntimeFoxy_AI1",
        "FuntimeFreddy_AI1", "Mangle_AI1", "Mangle_AI2", "MoltenFreddy_AI", "MusicMan_AI", "nBB_AI1", "nFredbear_AI1",
        "nightmarionne_AI1", "PhantomBalloonBoy_AI1", "PhantomChica_AI1", "PhantomFoxy_AI1", "ScrapBaby_AI",
        "ShadowBonnie_AI", "Springtrap_AI1", "ToyChica_AI1", "WitheredFreddy_AI1"
    };

    private static readonly string[] ESCENAS = { "Intro Cutscene", "Credits", "Extras", "Main Menu" };

    private static readonly string[] CINEMATICAS =
    {
        "BackAlley_CinematicEnd", "Basement_Cinematic_CameraEvents", "ElevatorCrashCinematic_SetPlayer",
        "End_Cinematic", "Ennard_CinematicAnimationEvents", "FNAF3_EndCinematic", "Mind_FinalCutsceneManager",
        "Mind_IntroCinematic_Events", "Mind_StartCinematic_CameraEvents", "Warehouse_FinalCinematicManager",
        "Warehouse_LadderCinematicEvents"
    };

    [DllImport("user32.dll")]
    private static extern short GetAsyncKeyState(int key);

    private const int F6 = 0x75;

    private readonly bool[] poder = new bool[8];
    private readonly bool[] teclaAntes = new bool[5];

    private Component jugador, cordura, reloj, consola;
    private readonly List<Behaviour> animatronicos = new List<Behaviour>();
    private readonly List<Behaviour> congelados = new List<Behaviour>();
    private readonly List<NavMeshAgent> parados = new List<NavMeshAgent>();
    private static readonly string[] PERSEGUIDORES = { "nBonnie_followPlayer", "nBB_FollowPlayer" };
    private readonly List<Behaviour> perseguidores = new List<Behaviour>();
    private readonly List<Behaviour> apagados = new List<Behaviour>();
    private readonly Dictionary<Animator, float> pausados = new Dictionary<Animator, float>();
    private readonly Dictionary<string, Transform> modelos = new Dictionary<string, Transform>();
    private readonly Dictionary<string, Component> cinematicas = new Dictionary<string, Component>();

    private Component jugadorRapido, relojParado, jugadorFantasma;
    private float andar, correr, agachado;
    private int minutos, segundos;

    private string archivoOrden, archivoEstado, ultimaAccion = "", mensaje = "", escenaVista = "";
    private DateTime ultimaOrden;
    private float proximoAviso, proximaBusqueda, proximaLista, fps;
    private bool errorAvisado;
    private GUIStyle letra;

    private Camera volando;
    private Vector3 sitio;
    private float girarX, girarY;
    private readonly List<Canvas> ocultos = new List<Canvas>();

    private static readonly string[] OCULTOS = { "Muted Glitchtrap", "Fredbear Bad plushie" };
    private readonly Dictionary<string, GameObject> guardados = new Dictionary<string, GameObject>();
    private readonly List<GameObject> puestos = new List<GameObject>();
    private GameObject almacen;


    private GameObject focos;
    private bool nieblaAntes;
    private UnityEngine.Rendering.AmbientMode modoAntes;
    private Color ambienteAntes;
    private float fuerzaAntes;
    private readonly List<Behaviour> filtros = new List<Behaviour>();

    private void Awake()
    {
        string carpeta = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "FnafLauncher");
        try { Directory.CreateDirectory(carpeta); }
        catch (Exception e) { TrainerPlugin.Log.LogWarning(e.Message); }
        archivoOrden = Path.Combine(carpeta, "tga_orden.txt");
        archivoEstado = Path.Combine(carpeta, "tga_estado.txt");
        ultimaOrden = File.Exists(archivoOrden) ? File.GetLastWriteTimeUtc(archivoOrden) : DateTime.MinValue;
    }

    private void Update()
    {
        if (Time.unscaledDeltaTime > 0f) fps = Mathf.Lerp(fps, 1f / Time.unscaledDeltaTime, 0.05f);
        for (int i = 0; i < 5; i++)
        {
            bool ahora = Application.isFocused && (GetAsyncKeyState(F6 + i) & 0x8000) != 0;
            if (ahora && !teclaAntes[i])
            {
                if (i == 0) Camara();
                else if (i == 1) poder[PAREDES] = !poder[PAREDES];
                else if (i == 2) Teletransporte();
                else if (i == 3) poder[INFO] = !poder[INFO];
                else poder[BRILLO] = !poder[BRILLO];
            }
            teclaAntes[i] = ahora;
        }
        HablarConElLauncher();
        Intentar(GuardarFotos);
    }

    private float fotosEn = 3f;
    private string fotosEscena = "";

    private void GuardarFotos()
    {
        string escena = SceneManager.GetActiveScene().name;
        if (escena != fotosEscena) { fotosEscena = escena; fotosEn = Time.unscaledTime + 3f; }
        if (Time.unscaledTime < fotosEn) return;
        fotosEn = float.MaxValue;
        string carpeta = Path.Combine(Path.GetDirectoryName(archivoEstado), "tga_fases");
        if (Directory.Exists(carpeta) && Directory.GetFiles(carpeta, "*.png").Length >= 10) return;
        foreach (Texture2D foto in Resources.FindObjectsOfTypeAll<Texture2D>())
        {
            if (!foto.name.StartsWith("BackgroundButton_")) continue;
            string destino = Path.Combine(carpeta, foto.name + ".png");
            if (File.Exists(destino)) continue;
            Directory.CreateDirectory(carpeta);
            RenderTexture lienzo = RenderTexture.GetTemporary(300, 300, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            RenderTexture antes = RenderTexture.active;
            Graphics.Blit(foto, lienzo);
            RenderTexture.active = lienzo;
            Texture2D copia = new Texture2D(300, 300, TextureFormat.RGB24, false);
            copia.ReadPixels(new Rect(0, 0, 300, 300), 0, 0);
            copia.Apply();
            RenderTexture.active = antes;
            RenderTexture.ReleaseTemporary(lienzo);
            File.WriteAllBytes(destino, ImageConversion.EncodeToPNG(copia));
            UnityEngine.Object.Destroy(copia);
        }
    }

    private void LateUpdate()
    {
        string escena = SceneManager.GetActiveScene().name;
        if (escena != escenaVista)
        {
            escenaVista = escena;
            modelos.Clear();
            cinematicas.Clear();
            congelados.Clear();
            parados.Clear();
            apagados.Clear();
            pausados.Clear();
            proximaLista = Time.unscaledTime + 2f;
            SoltarCamara();
            if (focos != null) UnityEngine.Object.Destroy(focos);
            focos = null;
            filtros.Clear();
        }
        Intentar(Volar);
        if (Time.unscaledTime >= proximaBusqueda)
        {
            proximaBusqueda = Time.unscaledTime + 1f;
            Intentar(Buscar);
        }
        if (Time.unscaledTime >= proximaLista)
        {
            proximaLista = Time.unscaledTime + 15f;
            Intentar(BuscarModelos);
            Intentar(GuardarOcultos);
            Intentar(BuscarCinematicas);
        }
        Intentar(Cordura);
        Intentar(Resistencia);
        Intentar(Velocidad);
        Intentar(Congelar);
        Intentar(Reloj);
        Intentar(Paredes);
        Intentar(Brillo);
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

    private static Type Tipo(string nombre)
    {
        return Type.GetType(nombre + ", Assembly-CSharp");
    }

    private static Component Buscar(string clase)
    {
        Type t = Tipo(clase);
        return t == null ? null : UnityEngine.Object.FindObjectOfType(t) as Component;
    }

    private static object Leer(object objeto, string campo)
    {
        return objeto.GetType().GetField(campo, TODO).GetValue(objeto);
    }

    private static object LeerSiHay(object objeto, string campo)
    {
        FieldInfo f = objeto.GetType().GetField(campo, TODO);
        return f == null ? null : f.GetValue(objeto);
    }

    private static void Escribir(object objeto, string campo, object valor)
    {
        objeto.GetType().GetField(campo, TODO).SetValue(objeto, valor);
    }

    private void Buscar()
    {
        if (jugador == null) jugador = Buscar("Player_Move");
        if (cordura == null) cordura = Buscar("Player_Insanity");
        if (reloj == null) reloj = Buscar("Clock_Timer");
        if (consola == null) consola = Buscar("Player_DevConsole");
        perseguidores.Clear();
        foreach (string clase in PERSEGUIDORES)
        {
            Type t = Tipo(clase);
            if (t == null) continue;
            foreach (UnityEngine.Object o in UnityEngine.Object.FindObjectsOfType(t))
                if (o is Behaviour) perseguidores.Add((Behaviour)o);
        }
        animatronicos.Clear();
        foreach (string clase in ANIMATRONICOS)
        {
            Type t = Tipo(clase);
            if (t == null) continue;
            foreach (UnityEngine.Object o in UnityEngine.Object.FindObjectsOfType(t))
            {
                Behaviour b = o as Behaviour;
                if (b != null) animatronicos.Add(b);
            }
        }
    }

    private void BuscarModelos()
    {
        modelos.Clear();
        foreach (SkinnedMeshRenderer malla in Resources.FindObjectsOfTypeAll<SkinnedMeshRenderer>())
        {
            if (!malla.gameObject.scene.IsValid()) continue;
            Transform raiz = malla.transform;
            while (raiz.parent != null && raiz.GetComponent<Animator>() == null) raiz = raiz.parent;
            string nombre = Limpio(raiz.name);
            if (nombre == "" || modelos.ContainsValue(raiz)) continue;
            string libre = nombre;
            for (int n = 2; modelos.ContainsKey(libre); n++) libre = nombre + " " + n;
            if (modelos.Count < 80) modelos[libre] = raiz;
        }
    }

    private void BuscarCinematicas()
    {
        cinematicas.Clear();
        foreach (string clase in CINEMATICAS)
        {
            Type t = Tipo(clase);
            if (t == null) continue;
            foreach (UnityEngine.Object o in Resources.FindObjectsOfTypeAll(t))
            {
                Component c = o as Component;
                if (c != null && c.gameObject.scene.IsValid()) { cinematicas[clase] = c; break; }
            }
        }
    }

    private static string Limpio(string texto)
    {
        return texto.Replace(";", " ").Replace("=", " ").Replace("|", " ").Replace("\n", " ").Replace("\r", " ").Trim();
    }

    private static string NombreDe(Behaviour a)
    {
        string n = a.GetType().Name;
        int corte = n.IndexOf("_AI", StringComparison.Ordinal);
        return corte > 0 ? n.Substring(0, corte) : n;
    }

    private static Transform CuerpoDe(Behaviour a)
    {
        NavMeshAgent nav = LeerSiHay(a, "nav") as NavMeshAgent;
        return nav != null ? nav.transform : a.transform;
    }

    private float Distancia(Behaviour a)
    {
        return jugador == null ? -1f : Vector3.Distance(jugador.transform.position, CuerpoDe(a).position);
    }

    private string Cercanos()
    {
        List<string> nombres = new List<string>();
        List<Behaviour> todos = new List<Behaviour>(animatronicos);
        foreach (Behaviour a in congelados)
            if (a != null && !todos.Contains(a)) todos.Add(a);
        todos.RemoveAll(a => a == null);
        todos.Sort((a, b) => Distancia(a).CompareTo(Distancia(b)));
        foreach (Behaviour a in todos)
        {
            float d = Distancia(a);
            nombres.Add(NombreDe(a) + (d < 0 ? "" : " (" + Mathf.RoundToInt(d) + " m)"));
        }
        return string.Join(";", nombres.ToArray());
    }

    private void Cordura()
    {
        if (poder[CORDURA] && cordura != null) Escribir(cordura, "insanityLevel", -0.1f);
    }

    private void Resistencia()
    {
        if (poder[RESISTENCIA] && jugador != null) Escribir(jugador, "stamina", 4f);
    }

    private void Velocidad()
    {
        if (poder[VELOCIDAD] && jugador != null && jugadorRapido != jugador)
        {
            andar = (float)Leer(jugador, "speed_walk");
            correr = (float)Leer(jugador, "speed_run");
            agachado = (float)Leer(jugador, "speed_crawling");
            Escribir(jugador, "speed_walk", andar * 1.8f);
            Escribir(jugador, "speed_run", correr * 1.8f);
            Escribir(jugador, "speed_crawling", agachado * 1.8f);
            jugadorRapido = jugador;
        }
        else if (!poder[VELOCIDAD] && jugadorRapido != null)
        {
            Escribir(jugadorRapido, "speed_walk", andar);
            Escribir(jugadorRapido, "speed_run", correr);
            Escribir(jugadorRapido, "speed_crawling", agachado);
            jugadorRapido = null;
        }
    }

    private void Congelar()
    {
        if (poder[CONGELAR])
        {
            foreach (Behaviour a in animatronicos)
            {
                if (a == null || !a.enabled) continue;
                a.enabled = false;
                congelados.Add(a);
                Parar(LeerSiHay(a, "nav") as NavMeshAgent);
                Behaviour riel = LeerSiHay(a, "pathFollower") as Behaviour;
                if (riel != null && riel.enabled)
                {
                    riel.enabled = false;
                    apagados.Add(riel);
                }
                Pausar(LeerSiHay(a, "animator") as Animator);
            }
            foreach (Behaviour p in perseguidores)
            {
                if (p == null || !p.enabled) continue;
                p.enabled = false;
                apagados.Add(p);
                NavMeshAgent nav = LeerSiHay(p, "Nav") as NavMeshAgent;
                Parar(nav);
                if (nav != null)
                    foreach (Animator anim in nav.GetComponentsInChildren<Animator>()) Pausar(anim);
            }
        }
        else if (congelados.Count > 0 || apagados.Count > 0)
        {
            foreach (Behaviour a in congelados)
                if (a != null) a.enabled = true;
            foreach (Behaviour b in apagados)
                if (b != null) b.enabled = true;
            foreach (NavMeshAgent nav in parados)
                if (nav != null && nav.isActiveAndEnabled && nav.isOnNavMesh) nav.isStopped = false;
            foreach (KeyValuePair<Animator, float> par in pausados)
                if (par.Key != null) par.Key.speed = par.Value;
            congelados.Clear();
            apagados.Clear();
            parados.Clear();
            pausados.Clear();
        }
    }

    private void Parar(NavMeshAgent nav)
    {
        if (nav == null || !nav.isActiveAndEnabled || !nav.isOnNavMesh || nav.isStopped) return;
        nav.isStopped = true;
        nav.velocity = Vector3.zero;
        parados.Add(nav);
    }

    private void Pausar(Animator anim)
    {
        if (anim == null || pausados.ContainsKey(anim)) return;
        pausados[anim] = anim.speed;
        anim.speed = 0f;
    }

    private void Reloj()
    {
        if (!poder[RELOJ]) { relojParado = null; return; }
        if (reloj == null) return;
        if (relojParado != reloj)
        {
            minutos = (int)Leer(reloj, "minutes");
            segundos = (int)Leer(reloj, "seconds");
            relojParado = reloj;
        }
        Escribir(reloj, "minutes", minutos);
        Escribir(reloj, "seconds", segundos);
        Escribir(reloj, "timeSinceSubtract", 0f);
    }

    private void Paredes()
    {
        if (!poder[PAREDES])
        {
            if (jugadorFantasma != null)
            {
                Solido(jugadorFantasma, true);
                jugadorFantasma = null;
            }
            return;
        }
        if (jugador == null || !jugador.gameObject.activeInHierarchy) return;
        if (jugadorFantasma != jugador)
        {
            jugadorFantasma = jugador;
            Solido(jugador, false);
        }
        if (!Application.isFocused) return;
        GameObject ojos = LeerSiHay(jugador, "camera") as GameObject;
        Transform mira = ojos != null ? ojos.transform : jugador.transform;
        Vector3 paso = Vector3.zero;
        if (Pulsada(0x57)) paso += mira.forward;
        if (Pulsada(0x53)) paso -= mira.forward;
        if (Pulsada(0x44)) paso += mira.right;
        if (Pulsada(0x41)) paso -= mira.right;
        if (Pulsada(0x20)) paso += Vector3.up;
        if (Pulsada(0x11)) paso -= Vector3.up;
        float rapidez = Pulsada(0x10) ? 14f : 5f;
        jugador.transform.position += paso.normalized * rapidez * Time.unscaledDeltaTime;
    }

    private void Brillo()
    {
        if (!poder[BRILLO])
        {
            if (focos == null) return;
            UnityEngine.Object.Destroy(focos);
            focos = null;
            RenderSettings.fog = nieblaAntes;
            RenderSettings.ambientMode = modoAntes;
            RenderSettings.ambientLight = ambienteAntes;
            RenderSettings.ambientIntensity = fuerzaAntes;
            foreach (Behaviour f in filtros)
                if (f != null) f.enabled = true;
            filtros.Clear();
            return;
        }
        if (focos == null)
        {
            nieblaAntes = RenderSettings.fog;
            modoAntes = RenderSettings.ambientMode;
            ambienteAntes = RenderSettings.ambientLight;
            fuerzaAntes = RenderSettings.ambientIntensity;
            focos = new GameObject("FnafLauncherLuz");
            Foco(new Vector3(50f, 30f, 0f), 0.9f);
            Foco(new Vector3(-50f, 210f, 0f), 0.7f);
            Type filtro = Type.GetType("UnityEngine.Rendering.PostProcessing.PostProcessLayer, Unity.Postprocessing.Runtime");
            if (filtro != null)
                foreach (UnityEngine.Object o in UnityEngine.Object.FindObjectsOfType(filtro))
                {
                    Behaviour f = o as Behaviour;
                    if (f == null || !f.enabled) continue;
                    f.enabled = false;
                    filtros.Add(f);
                }
        }
        RenderSettings.fog = false;
        RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
        RenderSettings.ambientLight = new Color(0.75f, 0.75f, 0.75f);
        RenderSettings.ambientIntensity = 1f;
    }

    private void Foco(Vector3 angulos, float fuerza)
    {
        GameObject go = new GameObject("foco");
        go.transform.parent = focos.transform;
        go.transform.rotation = Quaternion.Euler(angulos);
        Light luz = go.AddComponent<Light>();
        luz.type = LightType.Directional;
        luz.intensity = fuerza;
        luz.shadows = LightShadows.None;
        luz.renderMode = LightRenderMode.ForcePixel;
        luz.cullingMask = -1;
    }

    private static bool Pulsada(int tecla)
    {
        return (GetAsyncKeyState(tecla) & 0x8000) != 0;
    }

    private static void Solido(Component quien, bool solido)
    {
        CharacterController c = quien.GetComponent<CharacterController>();
        if (c != null) c.enabled = solido;
        ((Behaviour)quien).enabled = solido;
    }

    private void Camara()
    {
        try
        {
            Component libre = Buscar("Player_FreeCamera");
            if (libre != null)
            {
                object todo = Leer(libre, "global");
                foreach (GameObject o in (GameObject[])Leer(todo, "playerObjects"))
                    if (o != null) o.SetActive(true);
                ((GameObject)Leer(todo, "bodyObj")).SetActive(false);
                mensaje = "Camara libre apagada";
                return;
            }
            if (volando != null) { SoltarCamara(); mensaje = "Camara libre apagada"; return; }
            if (consola == null || jugador == null) { TomarCamara(); return; }
            consola.GetType().GetMethod("Action_Command_Freecam", TODO).Invoke(consola, null);
            mensaje = "Camara libre. F6 vuelve, F8 te lleva ahi";
        }
        catch (Exception e)
        {
            mensaje = "Aqui no se pudo usar la camara";
            TrainerPlugin.Log.LogWarning("Camara libre: " + e);
        }
    }

    private void TomarCamara()
    {
        Camera base_ = Camera.main;
        foreach (Camera otra in Camera.allCameras)
        {
            TrainerPlugin.Log.LogInfo("Camara del juego: " + otra.name + "  orden " + otra.depth +
                                      (otra.targetTexture != null ? "  (a textura)" : ""));
            if (otra.targetTexture == null && (base_ == null || base_.targetTexture != null || otra.depth > base_.depth))
                base_ = otra;
        }
        if (base_ == null) { mensaje = "Aqui no hay ninguna camara"; return; }
        volando = new GameObject("FnafLauncherCamara").AddComponent<Camera>();
        volando.CopyFrom(Camera.main != null ? Camera.main : base_);
        volando.depth = 100f;
        volando.targetTexture = null;
        volando.rect = new Rect(0f, 0f, 1f, 1f);
        volando.cullingMask = -1;
        volando.clearFlags = CameraClearFlags.SolidColor;
        volando.backgroundColor = Color.black;
        sitio = base_.transform.position;
        Vector3 angulos = base_.transform.rotation.eulerAngles;
        girarX = angulos.y;
        girarY = angulos.x > 180f ? angulos.x - 360f : angulos.x;
        volando.transform.position = sitio;
        volando.transform.rotation = base_.transform.rotation;
        foreach (Canvas lienzo in UnityEngine.Object.FindObjectsOfType<Canvas>())
        {
            if (!lienzo.enabled) continue;
            lienzo.enabled = false;
            ocultos.Add(lienzo);
        }
        mensaje = "Camara libre: WASD, Espacio, Ctrl. Clic derecho para mirar. F6 sale";
    }

    private void SoltarCamara()
    {
        if (volando != null) UnityEngine.Object.Destroy(volando.gameObject);
        volando = null;
        foreach (Canvas lienzo in ocultos)
            if (lienzo != null) lienzo.enabled = true;
        ocultos.Clear();
    }

    private void Volar()
    {
        if (volando == null) return;
        Quaternion giro = Quaternion.Euler(girarY, girarX, 0f);
        if (Application.isFocused)
        {
            if (Pulsada(0x02))
            {
                girarX += Input.GetAxisRaw("Mouse X") * 2f;
                girarY = Mathf.Clamp(girarY - Input.GetAxisRaw("Mouse Y") * 2f, -89f, 89f);
                giro = Quaternion.Euler(girarY, girarX, 0f);
            }
            Vector3 paso = Vector3.zero;
            if (Pulsada(0x57)) paso += giro * Vector3.forward;
            if (Pulsada(0x53)) paso -= giro * Vector3.forward;
            if (Pulsada(0x44)) paso += giro * Vector3.right;
            if (Pulsada(0x41)) paso -= giro * Vector3.right;
            if (Pulsada(0x20)) paso += Vector3.up;
            if (Pulsada(0x11)) paso -= Vector3.up;
            float rapidez = Pulsada(0x10) ? 10f : 3f;
            sitio += paso.normalized * rapidez * Time.unscaledDeltaTime;
        }
        volando.transform.position = sitio;
        volando.transform.rotation = giro;
    }

    private void Teletransporte()
    {
        try
        {
            Component libre = Buscar("Player_FreeCamera");
            if (libre == null) { mensaje = "Primero pon la camara libre (F6) y vuela a donde quieras ir"; return; }
            Vector3 destino = libre.transform.position - Vector3.up * 0.7f;
            Camara();
            if (jugador == null) return;
            CharacterController c = jugador.GetComponent<CharacterController>();
            bool antes = c != null && c.enabled;
            if (c != null) c.enabled = false;
            jugador.transform.position = destino;
            if (c != null) c.enabled = antes;
            mensaje = "Te lleve a donde estaba la camara";
        }
        catch (Exception e)
        {
            mensaje = "No se pudo llevarte ahi";
            TrainerPlugin.Log.LogWarning("Teletransporte: " + e);
        }
    }

    private void IrAVer(string nombre)
    {
        Transform modelo;
        if (!modelos.TryGetValue(nombre, out modelo) || modelo == null) { mensaje = "Ya no esta: " + nombre; return; }
        for (Transform t = modelo; t != null; t = t.parent) t.gameObject.SetActive(true);
        if (volando == null && Buscar("Player_FreeCamera") == null) Camara();
        if (volando != null)
        {
            sitio = modelo.position + modelo.forward * 2.5f + Vector3.up * 1.5f;
            Vector3 hacia = Quaternion.LookRotation(modelo.position + Vector3.up - sitio).eulerAngles;
            girarX = hacia.y;
            girarY = hacia.x > 180f ? hacia.x - 360f : hacia.x;
            mensaje = "Camara junto a " + nombre + ". F6 para volver";
            return;
        }
        Component libre = Buscar("Player_FreeCamera");
        if (libre == null) return;
        CharacterController c = libre.GetComponentInParent<CharacterController>();
        if (c == null) c = libre.GetComponentInChildren<CharacterController>();
        Transform camara = c != null ? c.transform : libre.transform;
        if (c != null) c.enabled = false;
        camara.position = modelo.position + modelo.forward * 2.5f + Vector3.up * 1.5f;
        camara.LookAt(modelo.position + Vector3.up);
        if (c != null) c.enabled = true;
        mensaje = "Camara junto a " + nombre + ". F6 para volver";
    }

    private void AbrirCaja()
    {
        Component caja = Buscar("BackAlley_CriptexBoxManager");
        if (caja == null) { mensaje = "Aqui no esta la caja de las caras"; return; }
        Escribir(caja, "iconLeftId", Leer(caja, "paperText1Id"));
        Escribir(caja, "iconCenterId", Leer(caja, "paperText2Id"));
        Escribir(caja, "iconRightId", Leer(caja, "paperText3Id"));
        mensaje = "Caja abierta";
    }

    private void GuardarOcultos()
    {
        if (guardados.Count == OCULTOS.Length) return;
        foreach (Transform t in Resources.FindObjectsOfTypeAll<Transform>())
        {
            if (!t.gameObject.scene.IsValid() || Array.IndexOf(OCULTOS, t.name) < 0 || guardados.ContainsKey(t.name))
                continue;
            if (almacen == null)
            {
                almacen = new GameObject("FnafLauncherAlmacen");
                almacen.SetActive(false);
                UnityEngine.Object.DontDestroyOnLoad(almacen);
            }
            GameObject copia = (GameObject)UnityEngine.Object.Instantiate(t.gameObject, almacen.transform);
            copia.name = t.name;
            copia.transform.localScale = t.lossyScale;
            foreach (MonoBehaviour guion in copia.GetComponentsInChildren<MonoBehaviour>(true))
                if (guion != null) UnityEngine.Object.DestroyImmediate(guion);
            foreach (Collider choque in copia.GetComponentsInChildren<Collider>(true))
                choque.enabled = false;
            copia.SetActive(true);
            guardados[t.name] = copia;
            TrainerPlugin.Log.LogInfo("Guardado un oculto: " + t.name);
        }
    }

    private void SacarOcultos()
    {
        GuardarOcultos();
        if (guardados.Count == 0)
        {
            mensaje = "Primero entra una vez al nivel 2 (Fases > 10) y vuelve";
            return;
        }
        Camera ojo = volando != null ? volando : Camera.main;
        if (ojo == null) { mensaje = "Aqui no se pueden sacar"; return; }
        foreach (GameObject viejo in puestos)
            if (viejo != null) UnityEngine.Object.Destroy(viejo);
        puestos.Clear();
        Vector3 frente = ojo.transform.forward;
        frente.y = 0f;
        frente = frente.sqrMagnitude < 0.01f ? Vector3.forward : frente.normalized;
        Vector3 lado = Vector3.Cross(Vector3.up, frente);
        float suelo = jugador != null ? jugador.transform.position.y : ojo.transform.position.y - 1.6f;
        int n = 0;
        foreach (KeyValuePair<string, GameObject> par in guardados)
        {
            GameObject muneco = (GameObject)UnityEngine.Object.Instantiate(par.Value);
            Vector3 aqui = ojo.transform.position + frente * 2.5f + lado * (n == 0 ? -0.8f : 0.8f);
            aqui.y = suelo;
            muneco.transform.position = aqui;
            muneco.transform.rotation = Quaternion.LookRotation(-frente);
            Renderer[] partes = muneco.GetComponentsInChildren<Renderer>();
            if (partes.Length > 0)
            {
                Bounds caja = partes[0].bounds;
                foreach (Renderer r in partes) caja.Encapsulate(r.bounds);
                if (caja.size.y > 4.5f)
                {
                    float f = 3.5f / caja.size.y;
                    muneco.transform.position = aqui + (muneco.transform.position - aqui) * 1f;
                    muneco.transform.localScale *= f;
                    caja = partes[0].bounds;
                    foreach (Renderer r in partes) caja.Encapsulate(r.bounds);
                }
                muneco.transform.position += Vector3.up * (suelo - caja.min.y);
            }
            puestos.Add(muneco);
            n++;
        }
        mensaje = "Aqui estan: " + puestos.Count + " ocultos, delante de ti";
    }


    private void Cinematica(string clase)
    {
        Component c;
        if (!cinematicas.TryGetValue(clase, out c) || c == null) { mensaje = "Esa escena no esta en este nivel"; return; }
        for (Transform t = c.transform; t != null; t = t.parent) t.gameObject.SetActive(true);
        Behaviour b = c as Behaviour;
        if (b != null) b.enabled = true;
        mensaje = "Escena activada. Si sale rara, vuelve a cargar la fase";
    }

    private void Fase(int numero)
    {
        if (numero < 0 || numero > 9) return;
        PlayerPrefs.SetFloat("spawn", numero);
        PlayerPrefs.Save();
        poder[PAREDES] = false;
        SceneManager.LoadScene(numero < 5 ? "testRoom_1" : "testRoom_2");
        mensaje = "Cargando la fase " + (numero + 1);
    }

    private void OnGUI()
    {
        if (!poder[INFO]) return;
        try
        {
            if (letra == null)
            {
                letra = new GUIStyle(GUI.skin.label);
                letra.fontSize = 14;
                letra.normal.textColor = Color.white;
            }
            string texto = Informacion();
            Vector2 mide = letra.CalcSize(new GUIContent(texto));
            Rect caja = new Rect(10, 60, mide.x + 20, mide.y + 14);
            GUI.color = new Color(0f, 0f, 0f, 0.7f);
            GUI.DrawTexture(caja, Texture2D.whiteTexture);
            GUI.color = Color.white;
            GUI.Label(new Rect(20, 66, mide.x + 4, mide.y + 4), texto, letra);
        }
        catch (Exception e)
        {
            poder[INFO] = false;
            TrainerPlugin.Log.LogWarning("Informacion: " + e);
        }
    }

    private string Informacion()
    {
        StringBuilder s = new StringBuilder();
        s.AppendLine("FPS " + Mathf.RoundToInt(fps) + "   Escena: " + escenaVista +
                     "   Fase: " + (Mathf.RoundToInt(PlayerPrefs.GetFloat("spawn")) + 1));
        if (jugador != null)
        {
            Vector3 p = jugador.transform.position;
            s.AppendLine("Tu: x " + p.x.ToString("0.0") + "  y " + p.y.ToString("0.0") + "  z " + p.z.ToString("0.0") +
                         "   resistencia " + ((float)Leer(jugador, "stamina")).ToString("0.0"));
        }
        if (cordura != null) s.AppendLine("Locura: " + ((float)Leer(cordura, "insanityLevel")).ToString("0.00"));
        foreach (Behaviour a in animatronicos)
        {
            if (a == null) continue;
            s.AppendLine();
            s.AppendLine(NombreDe(a) + "  a " + Mathf.RoundToInt(Distancia(a)) + " m" + (a.enabled ? "" : "  (quieto)"));
            int puestos = 0;
            StringBuilder fila = new StringBuilder("  ");
            foreach (FieldInfo f in a.GetType().GetFields(TODO))
            {
                string n = f.Name.ToLowerInvariant();
                if (!(n.StartsWith("stade") || n.Contains("random") || n.StartsWith("what") || n.StartsWith("time") ||
                      n.Contains("found") || n.Contains("jumpscar"))) continue;
                object v = f.GetValue(a);
                if (!(v is float || v is int || v is bool)) continue;
                fila.Append(f.Name + " " + (v is float ? ((float)v).ToString("0.0") : v.ToString()) + "   ");
                if (++puestos % 3 == 0) { s.AppendLine(fila.ToString()); fila = new StringBuilder("  "); }
                if (puestos >= 12) break;
            }
            if (fila.Length > 2) s.AppendLine(fila.ToString());
        }
        return s.ToString().TrimEnd();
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
            for (int i = 0; i < NOMBRES.Length; i++) estado.Add(NOMBRES[i] + "=" + (poder[i] ? "1" : "0"));
            estado.Add("jugando=" + (jugador != null ? "1" : "0"));
            estado.Add("cerca=" + Cercanos());
            List<string> nombres = new List<string>(modelos.Keys);
            nombres.Sort();
            estado.Add("modelos=" + string.Join(";", nombres.ToArray()));
            estado.Add("cinematicas=" + string.Join(";", new List<string>(cinematicas.Keys).ToArray()));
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
        }
        if (accion == "" || accion == ultimaAccion) return;
        ultimaAccion = accion;
        string[] partes = accion.Split('|');
        if (partes.Length < 2) return;
        string que = partes[1], dato = partes.Length > 2 ? partes[2] : "";
        try
        {
            int numero;
            if (que == "camara") Camara();
            else if (que == "tp") Teletransporte();
            else if (que == "caja") AbrirCaja();
            else if (que == "ocultos") SacarOcultos();
            else if (que == "modelo") IrAVer(dato);
            else if (que == "cine") Cinematica(dato);
            else if (que == "fase" && int.TryParse(dato, out numero)) Fase(numero);
            else if (que == "escena" && Array.IndexOf(ESCENAS, dato) >= 0)
            {
                poder[PAREDES] = false;
                Time.timeScale = 1f;
                SceneManager.LoadScene(dato);
                mensaje = "Abriendo " + dato;
            }
        }
        catch (Exception e)
        {
            mensaje = "No se pudo";
            TrainerPlugin.Log.LogWarning("Fallo la accion " + accion + ": " + e);
        }
    }
}
