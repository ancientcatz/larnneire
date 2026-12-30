using System;
using System.IO;
using System.Security.Cryptography;

namespace Larnneire
{
    // Tiny synthetic input only. Slot values are internal constants, never paths from an archive.
    public static class Profile
    {
        public static string Root(string storage, int slot)
        {
            if (slot != 1 && slot != 2) throw new ArgumentOutOfRangeException(nameof(slot));
            return Path.Combine(storage, "donor-v1", "slot-" + slot);
        }

        public static byte[] ReadPalette(string storage, int slot)
        {
            string dir = Root(storage, slot);
            string data = Path.Combine(dir, "palette.rgb");
            string receipt = data + ".sha256";
            // Both files are user-supplied. This detects transfer errors, not authorship.
            var bytes = new byte[256 * 3];
            using (var stream = File.OpenRead(data))
            {
                if (stream.Length != bytes.Length) throw new InvalidDataException("Palette size");
                int pos = 0;
                while (pos < bytes.Length)
                {
                    int n = stream.Read(bytes, pos, bytes.Length - pos);
                    if (n == 0) throw new EndOfStreamException();
                    pos += n;
                }
            }
            if (new FileInfo(receipt).Length > 66) throw new InvalidDataException("Receipt size");
            using (var hash = SHA256.Create())
            {
                var actual = BitConverter.ToString(hash.ComputeHash(bytes)).Replace("-", "");
                if (!string.Equals(File.ReadAllText(receipt).Trim(), actual, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException("Palette checksum");
            }
            return bytes;
        }
    }
}
