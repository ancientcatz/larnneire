using System;
using static Larnneire.NoiseBindings;

namespace Larnneire
{
    internal static class NoiseSmoke
    {
        private static void Require(bool ok, string stage)
        {
            if (!ok) throw new InvalidOperationException("Noise ABI failed at " + stage);
        }

        private static float[] Coordinates(int size, int stride)
        {
            int count = size * size * size;
            var xyz = new float[count * 3];
            for (int i = 0; i < count; ++i)
            {
                xyz[i] = (i / (size * size)) * stride;
                xyz[count + i] = (i / size % size) * stride;
                xyz[2 * count + i] = (i % size) * stride;
            }
            return xyz;
        }

        private static void CheckVectors(IntPtr handle, bool sampled)
        {
            // 3³ points require SIMD padding. For scale 1 they span a 4³ output grid.
            var xyz = Coordinates(3, sampled ? 2 : 1);
            int side = sampled ? 4 : 3;
            int count = side * side * side;
            var vectors = NewVectorSet(xyz, xyz.Length, sampled ? 1 : 0, side, side, side);
            Require(vectors != IntPtr.Zero, "vector allocation");
            try
            {
                var expected = new float[count];
                var actual = new float[count + 1];
                actual[count] = 1001f;
                if (sampled)
                {
                    NativeFillSampledNoiseSet(handle, expected, 0, 0, 0, side, side, side, 1);
                    // FastNoiseSIMD subtracts half a cell from sampled vector offsets.
                    NativeFillSampledNoiseSetVector(handle, actual, vectors, 0.5f, 0.5f, 0.5f);
                }
                else
                {
                    NativeFillNoiseSet(handle, expected, 0, 0, 0, side, side, side, 1);
                    NativeFillNoiseSetVector(handle, actual, vectors, 0, 0, 0);
                }
                Require(actual[count] == 1001f, "output boundary");
                Require(Array.Exists(expected, x => x != expected[0]), "variation");
                for (int i = 0; i < count; i++)
                    Require(Math.Abs(expected[i] - actual[i]) < 0.00001f,
                            sampled ? "sampled vector" : "vector");
            }
            finally { NativeFreeVectorSet(vectors); }
        }

        public static void Verify(string digest)
        {
            SetSIMDLevel(GetSIMDLevel());
            var handle = NewFastNoiseSIMD(12);
            Require(handle != IntPtr.Zero, "allocation");
            try
            {
                Require(NativeGetSeed(handle) == 12, "initial seed");
                NativeSetSeed(handle, 1337);
                Require(NativeGetSeed(handle) == 1337, "seed update");
                NativeSetAxisScales(handle, 1, 1, 1);
                NativeSetFrequency(handle, 0.0625f);
                NativeSetNoiseType(handle, 4);
                var data = new float[Noise.Width * Noise.Width];
                NativeFillNoiseSet(handle, data, 0, 0, 0, Noise.Width, Noise.Width, 1, 1);
                Require(Noise.Digest(data) == digest, "probe comparison");
                CheckVectors(handle, false);
                CheckVectors(handle, true);
                NativeSetFractalType(handle, 0);
                NativeSetFractalOctaves(handle, 3);
                NativeSetFractalGain(handle, 0.5f);
                NativeSetFractalLacunarity(handle, 2);
                NativeSetCellularDistanceFunction(handle, 0);
                NativeSetCellularDistance2Indicies(handle, 0, 1);
                NativeSetCellularJitter(handle, 0.45f);
                NativeSetCellularNoiseLookupFrequency(handle, 0.2f);
                NativeSetCellularNoiseLookupType(handle, 4);
                NativeSetCellularReturnType(handle, 1);
                NativeSetPerturbAmp(handle, 1);
                NativeSetPerturbFrequency(handle, 0.1f);
                NativeSetPerturbFractalGain(handle, 0.5f);
                NativeSetPerturbFractalLacunarity(handle, 2);
                NativeSetPerturbFractalOctaves(handle, 3);
                NativeSetPerturbNormaliseLength(handle, 1);
                NativeSetPerturbType(handle, 2);
                foreach (int type in new[] { 5, 7 })
                {
                    NativeSetNoiseType(handle, type);
                    NativeFillNoiseSet(handle, data, 0, 0, 0, Noise.Width, Noise.Width, 1, 1);
                    Require(Array.TrueForAll(data, x => !float.IsNaN(x) && !float.IsInfinity(x)) &&
                            Noise.Digest(data) != digest, "configured field");
                }
            }
            finally { NativeFree(handle); }
        }
    }
}
