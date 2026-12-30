using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Cryptography;

namespace Larnneire
{
    public static class Noise
    {
        public const int Width = 64;

        [DllImport("LarnneireNoise", CallingConvention = CallingConvention.Cdecl)]
        private static extern int LarnneireNoiseGrid(int seed, [Out] float[] output, int count);

        public static float[] Sample(int seed, out int level)
        {
            var values = new float[Width * Width];
            level = LarnneireNoiseGrid(seed, values, values.Length);
            if (level < 0) throw new InvalidOperationException("Native noise error " + level);
            bool varied = false;
            foreach (float value in values)
            {
                if (float.IsNaN(value) || float.IsInfinity(value))
                    throw new InvalidDataException("Non-finite noise");
                varied |= value != values[0];
            }
            if (!varied) throw new InvalidDataException("Flat noise field");
            return values;
        }

        public static string Digest(float[] values)
        {
            if (!BitConverter.IsLittleEndian) throw new PlatformNotSupportedException();
            byte[] bytes = new byte[values.Length * sizeof(float)];
            Buffer.BlockCopy(values, 0, bytes, 0, bytes.Length);
            using (var hash = SHA256.Create())
                return BitConverter.ToString(hash.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
        }
    }
}
