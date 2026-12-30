using System;
using System.IO;
using Larnneire;

AotSmoke.Verify();
Console.WriteLine("Managed reflection and expression checks passed");
var a = Noise.Digest(Noise.Sample(1337, out int level));
if (a != Noise.Digest(Noise.Sample(1337, out _)) || a == Noise.Digest(Noise.Sample(1338, out _)))
    throw new Exception("Inconsistent seed behavior");
Console.WriteLine($"SIMD level {level}, seed 1337, sha256 {a}");
NoiseSmoke.Verify(a);
if (NoiseBindings.NewVectorSet(new float[6], 6, 1, 4, 4, 4) != IntPtr.Zero ||
    NoiseBindings.NewVectorSet(new float[8], 8, 0, 0, 0, 0) != IntPtr.Zero)
    throw new Exception("Invalid vector dimensions accepted");
var noise = NoiseBindings.NewFastNoiseSIMD(14);
try
{
    var sentinel = new float[] { 101f };
    NoiseBindings.NativeFillNoiseSet(noise, sentinel, 0, 0, 0, int.MaxValue, 2, 1, 1);
    NoiseBindings.NativeFillSampledNoiseSet(noise, sentinel, 0, 0, 0, 1, 1, 1, 11);
    if (sentinel[0] != 101f) throw new Exception("Invalid dimensions modified output");
}
finally { NoiseBindings.NativeFree(noise); }
Console.WriteLine("Managed noise ABI checks passed");
var root = args[0];
var first = Profile.ReadPalette(root, 1);
var second = Profile.ReadPalette(root, 2);
if (first[0] == second[0]) throw new Exception("Slot collision");
var file = Path.Combine(Profile.Root(root, 2), "palette.rgb");
foreach (var corrupt in new[] {new byte[768], new byte[769], new byte[0]})
{
    File.WriteAllBytes(file, corrupt);
    try { Profile.ReadPalette(root, 2); throw new Exception("Bad palette accepted"); }
    catch (InvalidDataException) {}
}
try { Profile.Root(root, 3); throw new Exception("Unknown slot accepted"); }
catch (ArgumentOutOfRangeException) {}
Profile.ReadPalette(root, 1);
Console.WriteLine("External palette validation and slot isolation passed");
