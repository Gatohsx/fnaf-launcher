using System;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using UnityEngine;

internal class Registro
{
    private readonly string nombre;
    internal Registro(string nombre) { this.nombre = "[" + nombre + "] "; }
    internal void LogInfo(object texto) { Debug.Log(nombre + texto); }
    internal void LogWarning(object texto) { Debug.LogWarning(nombre + texto); }
}

internal class Ajuste
{
    private readonly string archivo;
    private bool valor;

    internal Ajuste(string nombre)
    {
        archivo = Path.Combine(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
                                            "FnafLauncher"), nombre);
        try { valor = File.Exists(archivo) && File.ReadAllText(archivo).Trim() == "1"; }
        catch (IOException) { }
    }

    internal bool Value
    {
        get { return valor; }
        set
        {
            if (value == valor) return;
            valor = value;
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(archivo));
                File.WriteAllText(archivo, value ? "1" : "0");
            }
            catch (IOException) { }
        }
    }
}

internal class Gancho
{
    [DllImport("kernel32.dll")]
    private static extern bool VirtualProtect(IntPtr donde, UIntPtr cuanto, uint permiso, out uint antes);
    [DllImport("kernel32.dll")]
    private static extern bool FlushInstructionCache(IntPtr proceso, IntPtr donde, UIntPtr cuanto);
    [DllImport("kernel32.dll")]
    private static extern IntPtr GetCurrentProcess();

    private const int LARGO = 12;
    private const uint LEER_ESCRIBIR_EJECUTAR = 0x40;
    private static int probado;

    private readonly MethodInfo original;
    private readonly IntPtr codigo;
    private readonly byte[] antes = new byte[LARGO], salto = new byte[LARGO];

    internal Gancho(MethodInfo original, MethodInfo nuestra) : this(original, nuestra, true) { }

    private Gancho(MethodInfo original, MethodInfo nuestra, bool probar)
    {
        if (original == null || nuestra == null) throw new MissingMethodException("el juego ya no tiene esa función");
        if (probar && !Funciona()) throw new NotSupportedException("los ganchos no funcionan en este juego");
        Comparar(original, nuestra);
        this.original = original;
        NoCopiar(original);
        RuntimeHelpers.PrepareMethod(original.MethodHandle);
        RuntimeHelpers.PrepareMethod(nuestra.MethodHandle);
        codigo = original.MethodHandle.GetFunctionPointer();
        Marshal.Copy(codigo, antes, 0, LARGO);
        salto[0] = 0x48; salto[1] = 0xB8;
        BitConverter.GetBytes(nuestra.MethodHandle.GetFunctionPointer().ToInt64()).CopyTo(salto, 2);
        salto[10] = 0xFF; salto[11] = 0xE0;
        Escribir(salto);
    }

    internal object Original(object objeto, params object[] datos)
    {
        Escribir(antes);
        try { return original.Invoke(objeto, datos); }
        finally { Escribir(salto); }
    }

    private void Escribir(byte[] bytes)
    {
        uint permiso, nada;
        if (!VirtualProtect(codigo, (UIntPtr)LARGO, LEER_ESCRIBIR_EJECUTAR, out permiso))
            throw new InvalidOperationException("Windows no dejó cambiar la función");
        Marshal.Copy(bytes, 0, codigo, LARGO);
        VirtualProtect(codigo, (UIntPtr)LARGO, permiso, out nada);
        FlushInstructionCache(GetCurrentProcess(), codigo, (UIntPtr)LARGO);
    }

    private static void Comparar(MethodInfo original, MethodInfo nuestra)
    {
        ParameterInfo[] a = original.GetParameters(), b = nuestra.GetParameters();
        int extra = original.IsStatic ? 0 : 1;
        bool igual = nuestra.IsStatic && nuestra.ReturnType == original.ReturnType && b.Length == a.Length + extra;
        for (int i = 0; igual && i < a.Length; i++) igual = a[i].ParameterType == b[i + extra].ParameterType;
        if (!igual) throw new MissingMethodException("la función " + original.Name + " ha cambiado");
    }

    private static void NoCopiar(MethodInfo metodo)
    {
        IntPtr datos = metodo.MethodHandle.Value;
        Marshal.WriteInt16(datos, 2, (short)(Marshal.ReadInt16(datos, 2) | (short)MethodImplAttributes.NoInlining));
    }

    private static bool Funciona()
    {
        if (probado != 0) return probado == 1;
        probado = -1;
        try
        {
            if (IntPtr.Size != 8) return false;
            const BindingFlags AQUI = BindingFlags.NonPublic | BindingFlags.Static;
            Gancho g = new Gancho(typeof(Gancho).GetMethod("PruebaA", AQUI), typeof(Gancho).GetMethod("PruebaB", AQUI), false);
            bool cambiada = PruebaA("x", 1.5f) == "Bx1.5", intacta = (string)g.Original(null, "x", 1.5f) == "Ax1.5";
            bool sigue = PruebaA("y", 2f) == "By2";
            g.Escribir(g.antes);
            if (cambiada && intacta && sigue && PruebaA("z", 3f) == "Az3") probado = 1;
        }
        catch (Exception e) { Debug.LogWarning("[Cargador] prueba de ganchos: " + e.Message); }
        return probado == 1;
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    private static string PruebaA(string texto, float numero)
    {
        return "A" + texto + numero.ToString(System.Globalization.CultureInfo.InvariantCulture);
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    private static string PruebaB(string texto, float numero)
    {
        return "B" + texto + numero.ToString(System.Globalization.CultureInfo.InvariantCulture);
    }
}
