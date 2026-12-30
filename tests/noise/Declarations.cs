using System;
using System.Runtime.InteropServices;

// Static metadata fixture. Never call these functions.
internal static class Declarations
{
    internal static object Create(Type t) => Activator.CreateInstance(t);
    internal static int NeverInvoke() => IgnoreMe();

    [DllImport("FastNoiseSIMD_CLib", EntryPoint = "FixtureGrid", CallingConvention = CallingConvention.Cdecl)]
    internal static extern IntPtr Grid(int seed, [Out] float[] grid);

    [DllImport("Unrelated")]
    internal static extern int IgnoreMe();
}
