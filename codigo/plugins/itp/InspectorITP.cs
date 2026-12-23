using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using UnityEngine;

internal class Inspector
{
    private class Dato
    {
        internal string Nombre, Tipo;
        internal object Valor;
        internal Type Clase;
        internal Action<object> Poner;
        internal string Editando;
    }

    private class Nivel
    {
        internal object Cosa;
        internal string Titulo;
        internal Vector2 Scroll;
    }

    private const BindingFlags TODO = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic |
                                      BindingFlags.DeclaredOnly;
    private const float FILA = 22f;

    internal Action<AudioClip> Sonar;
    internal Action AntesDeCambiar;
    internal string Mensaje = "";

    private GameObject objeto;
    private Vector2 scrollHijos, scrollPartes;
    private readonly string[] escrito = new string[3];
    private float paso = 0.5f;
    private readonly List<Nivel> pila = new List<Nivel>();
    private readonly List<Dato> datos = new List<Dato>();
    private Rect ventana = new Rect(400, 10, 560, 660);

    internal bool Abierto { get { return objeto != null; } }
    internal bool Tapa(Vector2 punto) { return Abierto && ventana.Contains(punto); }

    internal void Abrir(GameObject go)
    {
        objeto = go;
        scrollHijos = scrollPartes = Vector2.zero;
        escrito[0] = escrito[1] = escrito[2] = null;
        pila.Clear();
        datos.Clear();
    }

    internal void Cerrar()
    {
        objeto = null;
        pila.Clear();
        datos.Clear();
    }

    internal void Pintar(float altoPantalla)
    {
        if (objeto == null) return;
        ventana.height = Mathf.Min(660f, altoPantalla - 20f);
        ventana = GUI.Window(774412, ventana, Dibujar, Idioma.T("Inspector"));
    }

    private void Entrar(object cosa, string titulo)
    {
        Nivel n = new Nivel();
        n.Cosa = cosa;
        n.Titulo = titulo;
        pila.Add(n);
        Leer();
    }

    private void Dibujar(int id)
    {
        float w = ventana.width - 16f, x = 8f, y = 24f;
        if (GUI.Button(new Rect(ventana.width - 28f, 2f, 24f, 18f), "X")) { Cerrar(); return; }
        if (objeto == null) return;
        GUI.Label(new Rect(x, y, w, FILA), Ruta(objeto.transform));
        y += FILA;
        bool activo = GUI.Toggle(new Rect(x, y, 90f, FILA), objeto.activeSelf, Idioma.T(" Encendido"));
        if (activo != objeto.activeSelf) objeto.SetActive(activo);
        if (objeto.transform.parent != null && GUI.Button(new Rect(x + 100f, y, 110f, 20f), Idioma.T("Ir al padre")))
        {
            Abrir(objeto.transform.parent.gameObject);
            return;
        }
        y += FILA + 4f;
        if (pila.Count == 0) PintarPartes(x, y, w, ventana.height - y - 26f);
        else PintarDatos(x, y, w, ventana.height - y - 26f);
        GUI.Label(new Rect(x, ventana.height - 22f, w, 20f), Mensaje);
        GUI.DragWindow(new Rect(0, 0, ventana.width - 32f, 22));
    }

    private static string Ruta(Transform t)
    {
        string s = t.name;
        for (t = t.parent; t != null; t = t.parent) s = t.name + " / " + s;
        return s.Length > 70 ? "..." + s.Substring(s.Length - 67) : s;
    }

    private void PintarPartes(float x, float y, float w, float alto)
    {
        float inicio = y;
        Transform t = objeto.transform;
        t.localPosition = Fila3(x, y, w, Idioma.T("Posicion"), 0, t.localPosition, paso);
        y += FILA;
        Vector3 giro = t.localEulerAngles, nuevoGiro = Fila3(x, y, w, Idioma.T("Giro"), 1, giro, paso * 10f);
        if (nuevoGiro != giro) t.localEulerAngles = nuevoGiro;
        y += FILA;
        t.localScale = Fila3(x, y, w, Idioma.T("Escala"), 2, t.localScale, paso * 0.2f);
        y += FILA;
        GUI.Label(new Rect(x, y, 90f, FILA), Idioma.F("Paso: {0}", paso));
        if (GUI.Button(new Rect(x + 90f, y, 26f, 20f), "-")) paso /= 2f;
        if (GUI.Button(new Rect(x + 120f, y, 26f, 20f), "+")) paso *= 2f;
        y += FILA + 6f;

        float medio = w / 2f - 4f, lista = alto - (y - inicio) - FILA;
        GUI.Label(new Rect(x, y, medio, FILA), Idioma.F("Hijos ({0})", t.childCount));
        GUI.Label(new Rect(x + medio + 8f, y, medio, FILA), Idioma.T("Partes (pincha para ver sus datos)"));
        y += FILA;

        GameObject irA = null;
        scrollHijos = GUI.BeginScrollView(new Rect(x, y, medio, lista), scrollHijos, new Rect(0, 0, medio - 18f, t.childCount * FILA));
        int primero = Mathf.Max(0, (int)(scrollHijos.y / FILA));
        for (int i = primero; i < Mathf.Min(t.childCount, primero + (int)(lista / FILA) + 2); i++)
        {
            GameObject hijo = t.GetChild(i).gameObject;
            bool si = GUI.Toggle(new Rect(0, i * FILA, 18f, FILA), hijo.activeSelf, "");
            if (si != hijo.activeSelf) hijo.SetActive(si);
            if (GUI.Button(new Rect(22f, i * FILA, medio - 40f, 20f), hijo.name)) irA = hijo;
        }
        GUI.EndScrollView();

        Component[] partes = objeto.GetComponents<Component>();
        Component ver = null;
        scrollPartes = GUI.BeginScrollView(new Rect(x + medio + 8f, y, medio, lista), scrollPartes,
                                           new Rect(0, 0, medio - 18f, partes.Length * FILA));
        for (int i = 0; i < partes.Length; i++)
        {
            Component c = partes[i];
            if (c == null) continue;
            Behaviour b = c as Behaviour;
            Renderer r = c as Renderer;
            if (b != null)
            {
                bool si = GUI.Toggle(new Rect(0, i * FILA, 18f, FILA), b.enabled, "");
                if (si != b.enabled) b.enabled = si;
            }
            else if (r != null)
            {
                bool si = GUI.Toggle(new Rect(0, i * FILA, 18f, FILA), r.enabled, "");
                if (si != r.enabled) r.enabled = si;
            }
            if (GUI.Button(new Rect(22f, i * FILA, medio - 40f, 20f), c.GetType().Name)) ver = c;
        }
        GUI.EndScrollView();
        if (irA != null) Abrir(irA);
        else if (ver != null) Entrar(ver, ver.GetType().Name);
    }

    private Vector3 Fila3(float x, float y, float w, string nombre, int cual, Vector3 valor, float cuanto)
    {
        GUI.Label(new Rect(x, y, 66f, FILA), nombre);
        string actual = Texto(valor);
        string campo = escrito[cual] ?? actual;
        string nuevo = GUI.TextField(new Rect(x + 68f, y, 190f, 20f), campo);
        if (nuevo != campo) escrito[cual] = nuevo;
        float bx = x + 262f;
        if (escrito[cual] != null && GUI.Button(new Rect(bx, y, 32f, 20f), "OK"))
        {
            try { valor = (Vector3)Convertir(escrito[cual], typeof(Vector3)); }
            catch (Exception) { Mensaje = Idioma.T("Escribe tres numeros separados por comas"); }
            escrito[cual] = null;
            GUIUtility.keyboardControl = 0;
        }
        bx += 38f;
        for (int eje = 0; eje < 3; eje++)
        {
            GUI.Label(new Rect(bx, y, 14f, FILA), "XYZ".Substring(eje, 1));
            if (GUI.Button(new Rect(bx + 14f, y, 22f, 20f), "-")) { valor[eje] -= cuanto; escrito[cual] = null; }
            if (GUI.Button(new Rect(bx + 38f, y, 22f, 20f), "+")) { valor[eje] += cuanto; escrito[cual] = null; }
            bx += 68f;
        }
        return valor;
    }

    private void PintarDatos(float x, float y, float w, float alto)
    {
        Nivel n = pila[pila.Count - 1];
        if (GUI.Button(new Rect(x, y, 80f, 20f), Idioma.T("< Volver")))
        {
            pila.RemoveAt(pila.Count - 1);
            if (pila.Count > 0) Leer();
            return;
        }
        if (GUI.Button(new Rect(x + 86f, y, 90f, 20f), Idioma.T("Actualizar"))) Leer();
        GUI.Label(new Rect(x + 184f, y, w - 184f, FILA), n.Titulo);
        y += FILA + 2f;
        alto -= FILA + 2f;
        n.Scroll = GUI.BeginScrollView(new Rect(x, y, w, alto), n.Scroll, new Rect(0, 0, w - 18f, datos.Count * FILA));
        int primera = Mathf.Max(0, (int)(n.Scroll.y / FILA));
        int ultima = Mathf.Min(datos.Count, primera + (int)(alto / FILA) + 2);
        Dato entrar = null;
        for (int i = primera; i < ultima; i++)
            if (PintarDato(datos[i], i * FILA, w - 18f)) entrar = datos[i];
        GUI.EndScrollView();
        if (entrar != null) Entrar(entrar.Valor, entrar.Nombre);
    }

    private bool PintarDato(Dato d, float y, float w)
    {
        float mitad = w * 0.42f;
        GUI.Label(new Rect(0, y, mitad - 4f, FILA), new GUIContent(d.Nombre, d.Tipo));
        float x = mitad, ancho = w - mitad;
        if (d.Clase == typeof(bool) && d.Valor is bool)
        {
            bool v = (bool)d.Valor, nuevo = d.Poner == null ? v : GUI.Toggle(new Rect(x, y, 60f, FILA), v, Idioma.T(v ? " si" : " no"));
            if (d.Poner == null) GUI.Label(new Rect(x, y, ancho, FILA), Idioma.T(v ? "si" : "no"));
            else if (nuevo != v) Cambiar(d, nuevo);
            return false;
        }
        if (Editable(d.Clase))
        {
            if (d.Poner == null) { GUI.Label(new Rect(x, y, ancho, FILA), Texto(d.Valor)); return false; }
            if (d.Editando == null) d.Editando = Texto(d.Valor);
            d.Editando = GUI.TextField(new Rect(x, y, ancho - 34f, 20f), d.Editando);
            if (d.Editando != Texto(d.Valor) && GUI.Button(new Rect(x + ancho - 32f, y, 32f, 20f), "OK"))
            {
                try { Cambiar(d, Convertir(d.Editando, d.Clase)); }
                catch (Exception) { Mensaje = Idioma.F("Ese valor no vale para {0}", d.Tipo); }
            }
            return false;
        }
        if (d.Valor == null || d.Valor.Equals(null)) { GUI.Label(new Rect(x, y, ancho, FILA), Idioma.T("(vacio)")); return false; }
        GameObject go = d.Valor as GameObject;
        Component comp = d.Valor as Component;
        if (comp != null) go = comp.gameObject;
        if (go != null)
        {
            if (GUI.Button(new Rect(x, y, ancho, 20f), "-> " + go.name)) Abrir(go);
            return false;
        }
        AudioClip clip = d.Valor as AudioClip;
        if (clip != null)
        {
            if (GUI.Button(new Rect(x, y, ancho, 20f), Idioma.F("Oir: {0}", clip.name)) && Sonar != null) Sonar(clip);
            return false;
        }
        ICollection lista = d.Valor as ICollection;
        string rotulo = lista != null ? Idioma.F("Lista ({0}) >", lista.Count) : Texto(d.Valor) + " >";
        return GUI.Button(new Rect(x, y, ancho, 20f), rotulo);
    }

    private void Cambiar(Dato d, object valor)
    {
        try
        {
            if (AntesDeCambiar != null) AntesDeCambiar();
            d.Poner(valor);
            d.Valor = valor;
            d.Editando = null;
            Mensaje = d.Nombre + " = " + Texto(valor);
        }
        catch (Exception e) { Mensaje = Idioma.F("No se pudo: {0}", e.Message); }
    }

    private static bool Editable(Type t)
    {
        return t == typeof(string) || t == typeof(int) || t == typeof(float) || t == typeof(double) || t == typeof(long) ||
               t == typeof(Vector2) || t == typeof(Vector3) || (t != null && t.IsEnum);
    }

    private static string Texto(object v)
    {
        if (v == null) return "";
        CultureInfo c = CultureInfo.InvariantCulture;
        if (v is float) return ((float)v).ToString("0.###", c);
        if (v is double) return ((double)v).ToString("0.###", c);
        if (v is Vector2) { Vector2 a = (Vector2)v; return a.x.ToString("0.##", c) + ", " + a.y.ToString("0.##", c); }
        if (v is Vector3)
        {
            Vector3 a = (Vector3)v;
            return a.x.ToString("0.##", c) + ", " + a.y.ToString("0.##", c) + ", " + a.z.ToString("0.##", c);
        }
        string s = Convert.ToString(v, c).Replace('\n', ' ').Replace('\r', ' ');
        return s.Length > 200 ? s.Substring(0, 200) + "..." : s;
    }

    private static object Convertir(string texto, Type t)
    {
        CultureInfo c = CultureInfo.InvariantCulture;
        if (t == typeof(string)) return texto;
        if (t.IsEnum) return Enum.Parse(t, texto.Trim(), true);
        if (t == typeof(Vector2) || t == typeof(Vector3))
        {
            string[] p = texto.Split(',');
            float a = float.Parse(p[0], c), b = float.Parse(p[1], c);
            if (t == typeof(Vector2)) return new Vector2(a, b);
            return new Vector3(a, b, float.Parse(p[2], c));
        }
        return Convert.ChangeType(texto.Trim(), t, c);
    }

    private void Nuevo(string nombre, Type clase, object valor, Action<object> poner)
    {
        Dato d = new Dato();
        d.Nombre = nombre;
        d.Clase = clase;
        d.Tipo = clase == null ? "" : clase.Name;
        d.Valor = valor;
        d.Poner = poner;
        datos.Add(d);
    }

    private void Leer()
    {
        datos.Clear();
        object cosa = pila[pila.Count - 1].Cosa;
        if (cosa == null || cosa.Equals(null)) return;
        IDictionary dic = cosa as IDictionary;
        if (dic != null)
        {
            foreach (DictionaryEntry par in dic)
            {
                if (datos.Count >= 300) break;
                Nuevo(Texto(par.Key), par.Value == null ? null : par.Value.GetType(), par.Value, null);
            }
            return;
        }
        IEnumerable lista = cosa as IEnumerable;
        if (lista != null && !(cosa is Component))
        {
            int i = 0;
            foreach (object o in lista)
            {
                if (i >= 300) break;
                Nuevo("[" + i++ + "]", o == null ? null : o.GetType(), o, null);
            }
            return;
        }
        HashSet<string> vistos = new HashSet<string>();
        object dueno = cosa;
        for (Type t = cosa.GetType(); t != null && t != typeof(object) && t != typeof(UnityEngine.Object) &&
             t != typeof(Component); t = t.BaseType)
        {
            foreach (FieldInfo campo in t.GetFields(TODO))
            {
                if (campo.Name.StartsWith("<") || !vistos.Add(campo.Name)) continue;
                FieldInfo f = campo;
                try
                {
                    Nuevo(f.Name, f.FieldType, f.GetValue(dueno), f.IsInitOnly ? null :
                          (Action<object>)delegate(object v) { f.SetValue(dueno, v); });
                }
                catch (Exception) { }
            }
            foreach (PropertyInfo propiedad in t.GetProperties(TODO))
            {
                PropertyInfo p = propiedad;
                if (!p.CanRead || p.GetIndexParameters().Length > 0 || p.Name == "material" || p.Name == "materials" ||
                    p.Name == "mesh" || p.IsDefined(typeof(ObsoleteAttribute), true) || !vistos.Add(p.Name)) continue;
                try
                {
                    Nuevo(p.Name, p.PropertyType, p.GetValue(dueno, null), p.GetSetMethod() == null ? null :
                          (Action<object>)delegate(object v) { p.SetValue(dueno, v, null); });
                }
                catch (Exception) { }
            }
        }
    }
}
