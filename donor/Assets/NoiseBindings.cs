using System;
using System.Runtime.InteropServices;

namespace Larnneire
{
    // Experimental managed boundary. Keep arrays pinned for the duration of each call.
    internal static class NoiseBindings
    {
        private const string Library = "FastNoiseSIMD_CLib";

        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern int GetSIMDLevel();
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeFillNoiseSet(IntPtr noise, [In, Out] float[] output, int x, int y, int z, int width, int height, int depth, float scale);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeFillNoiseSetVector(IntPtr noise, [In, Out] float[] output, IntPtr vectors, float dx, float dy, float dz);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeFillSampledNoiseSet(IntPtr noise, [In, Out] float[] output, int x, int y, int z, int width, int height, int depth, int sampleScale);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeFillSampledNoiseSetVector(IntPtr noise, [In, Out] float[] output, IntPtr vectors, float dx, float dy, float dz);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeFree(IntPtr noise);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeFreeVectorSet(IntPtr vectors);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern int NativeGetSeed(IntPtr noise);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetAxisScales(IntPtr noise, float x, float y, float z);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetCellularDistance2Indicies(IntPtr noise, int first, int second);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetCellularDistanceFunction(IntPtr noise, int value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetCellularJitter(IntPtr noise, float value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetCellularNoiseLookupFrequency(IntPtr noise, float value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetCellularNoiseLookupType(IntPtr noise, int value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetCellularReturnType(IntPtr noise, int value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetFractalGain(IntPtr noise, float value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetFractalLacunarity(IntPtr noise, float value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetFractalOctaves(IntPtr noise, int value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetFractalType(IntPtr noise, int value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetFrequency(IntPtr noise, float value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetNoiseType(IntPtr noise, int value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetPerturbAmp(IntPtr noise, float value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetPerturbFractalGain(IntPtr noise, float value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetPerturbFractalLacunarity(IntPtr noise, float value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetPerturbFractalOctaves(IntPtr noise, int value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetPerturbFrequency(IntPtr noise, float value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetPerturbNormaliseLength(IntPtr noise, float value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetPerturbType(IntPtr noise, int value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void NativeSetSeed(IntPtr noise, int value);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern IntPtr NewFastNoiseSIMD(int seed);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern IntPtr NewVectorSet(float[] axes, int length, int sampleScale, int width, int height, int depth);
        [DllImport(Library, CallingConvention = CallingConvention.Cdecl)]
        internal static extern void SetSIMDLevel(int level);
    }
}
