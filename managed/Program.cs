using Mono.Cecil;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

if (args.Length == 5 && args[0] == "--android-desktop-362")
    return AndroidDesktop.Run(args[1], args[2], args[3], args[4]);

if (args.Length is 2 or 3 && args[0] == "--startup-imports")
    return StartupImports.Run(args[1], args.Length == 3 ? args[2] : null);

if (args.Length == 4 && args[0] == "--scene-fields")
    return SceneFields.Run(args[1], args[2], args[3]);

if (args.Length == 4 && args[0] == "--engine-refs" && args[3] == "--with-ugui")
    return EngineAudit.Run(args[1], args[2], false, true);

if (args.Length == 3 && args[0] is "--engine-api" or "--engine-refs")
    return EngineAudit.Run(args[1], args[2], args[0] == "--engine-api");

if (args.Length == 2 && args[0] is "--startup" or "--startup-inventory")
{
    try { return StartupAudit.Run(args[1], args[0] == "--startup-inventory"); }
    catch (Exception error) when (error is IOException or InvalidDataException or BadImageFormatException)
    {
        Console.Error.WriteLine(error.Message);
        return 1;
    }
}

if (args.Length >= 2 && args[0] == "--aot")
    return AotAudit.Run(args[1], args[2..]);

bool noiseOnly = args.Length == 2 && args[0] == "--noise";
if (!noiseOnly && args.Length != 1)
{
    Console.Error.WriteLine("Usage: Metadata [--noise] ASSEMBLY.dll");
    Console.Error.WriteLine("       Metadata --aot MANAGED_DIRECTORY [ROOT_ASSEMBLY ...]");
    return 2;
}

try
{
    using var stream = File.OpenRead(args[^1]);
    var sha = Convert.ToHexStringLower(SHA256.HashData(stream));
    stream.Position = 0;
    using var assembly = AssemblyDefinition.ReadAssembly(stream);
    var module = assembly.MainModule;
    var methods = module.GetTypes().SelectMany(t => t.Methods).ToArray();
    // Report only the native boundary. Do not load, invoke or resolve the DLLs.
    var imports = methods.Where(m => m.IsPInvokeImpl && m.PInvokeInfo != null)
        .Where(m => m.PInvokeInfo.Module.Name.Contains("FastNoise", StringComparison.OrdinalIgnoreCase))
        .Select(m => new
        {
            Library = Path.GetFileName(m.PInvokeInfo.Module.Name.Replace('\\', '/')),
            m.PInvokeInfo.EntryPoint,
            Flags = (int)m.PInvokeInfo.Attributes,
            Result = m.ReturnType.FullName,
            Parameters = m.Parameters.Select(p => new
            {
                Type = p.ParameterType.FullName,
                Flags = (int)p.Attributes,
                MarshalAs = p.MarshalInfo?.NativeType.ToString()
            })
        })
        .OrderBy(m => m.Library, StringComparer.Ordinal)
        .ThenBy(m => m.EntryPoint, StringComparer.Ordinal).ToArray();
    if (noiseOnly)
    {
        Console.WriteLine(JsonSerializer.Serialize(imports));
        return 0;
    }
    // Match names across builds without publishing game IL. A hit is only a candidate.
    var anchors = new HashSet<string>(StringComparer.Ordinal)
    {
        "CorePath.Init", "CorePath.get_RootSave", "CorePath.get_RootData",
        "AndroidContent.Install", "ElinAndroidJson.ConfigureAndroidPlayer",
        "AndroidDiagnostics.Initialize", "Core.OnApplicationFocus",
        "InputModuleEX.Process", "InputModuleEX.ReadAndroidPointer",
        "Window.ApplyAndroidViewport", "Scene.OnUpdate", "AndroidActionWheel.Update",
        "AndroidInventoryDrag.OnBeginDrag", "UITouchGestures.Update",
        "AM_Adv.QueueAndroidMapTap", "AM_Adv.ExecuteAndroidMapTap", "Game.Save",
    };
    var matches = methods
        .Where(m => anchors.Contains(m.DeclaringType.Name + "." + m.Name))
        .Select(m => new
        {
            Member = m.DeclaringType.Name + "." + m.Name,
            Parameters = m.Parameters.Count,
            SignatureSha256 = Convert.ToHexStringLower(
                SHA256.HashData(Encoding.UTF8.GetBytes(m.FullName)))
        })
        .OrderBy(m => m.Member, StringComparer.Ordinal)
        .ThenBy(m => m.SignatureSha256, StringComparer.Ordinal);
    var signatures = methods.Select(m => m.FullName).Order(StringComparer.Ordinal);
    var digest = SHA256.HashData(Encoding.UTF8.GetBytes(string.Join("\n", signatures)));
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        Sha256 = sha,
        Assembly = assembly.Name.Name,
        AssemblyVersion = assembly.Name.Version.ToString(),
        module.RuntimeVersion,
        References = module.AssemblyReferences.Select(a => a.Name).Order(StringComparer.Ordinal),
        NativeModules = module.ModuleReferences.Select(m => m.Name).Order(StringComparer.Ordinal),
        Methods = methods.Length,
        CandidateMethods = matches,
        NoiseImports = imports,
        PInvoke = methods.Count(m => m.IsPInvokeImpl),
        SignatureSha256 = Convert.ToHexStringLower(digest)
    }, new JsonSerializerOptions { WriteIndented = true }));
    return 0;
}
catch (Exception e)
{
    Console.Error.WriteLine($"Cannot read assembly ({e.GetType().Name})");
    return 1;
}
