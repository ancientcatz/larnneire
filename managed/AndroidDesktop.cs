using Mono.Cecil;
using Mono.Cecil.Cil;
using System.Security.Cryptography;

// Android-only staging for the reviewed 0.23.362.1 inputs. Never modify source DLLs.
internal static class AndroidDesktop
{
    static readonly Dictionary<string, string> Inputs = new()
    {
        ["Plugins.BaseCore"] = "694fcc3f905ce7498564c4a68b76716dce167c37d7ea6b651008faac2a9f69a7",
        ["Heathen.Steamworks"] = "4b127f14de1ad7cc3c9b1591fc64b7be976c5d7301564734b254f1e3748e2f69",
        ["Elin"] = "f2b9a5a4315c99e3a62eb54f993fb1768ed8d726094a47582a03154ad4a921f5"
    };

    static MethodDefinition Method(ModuleDefinition module, string type, string name) =>
        module.GetType(type).Methods.Single(m => m.Name == name && m.HasBody &&
            m.ReturnType.FullName == "System.Void");

    static void Empty(MethodDefinition method)
    {
        method.Body = new MethodBody(method);
        method.Body.GetILProcessor().Emit(OpCodes.Ret);
    }

    static void Adapt(ModuleDefinition module)
    {
        switch (module.Assembly.Name.Name)
        {
            case "Plugins.BaseCore":
                // The Android installer owns Content, separate from writable User and Custom.
                var paths = Method(module, "CorePath", "Init").Body.Instructions;
                var persistent = paths.Select(i => i.Operand).OfType<MethodReference>()
                    .First(m => m.FullName == "System.String UnityEngine.Application::get_persistentDataPath()");
                var roots = paths.Where(i => i.Operand is MethodReference m &&
                    m.FullName == "System.String UnityEngine.Application::get_dataPath()").ToArray();
                if (roots.Length != 2 || !Equals(roots[0].Next.Operand, "/../Package/") ||
                    !Equals(roots[1].Next.Operand, "/../"))
                    throw new InvalidDataException("Unexpected desktop content paths");
                roots[0].Operand = roots[1].Operand = persistent;
                roots[0].Next.Operand = "/Content/Package/";
                roots[1].Next.Operand = "/Content/";
                Empty(Method(module, "FileDragAndDrop", "OnEnable"));
                Empty(Method(module, "FileDragAndDrop", "OnDisable"));
                break;
            case "Heathen.Steamworks":
                const string behaviour = "HeathenEngineering.SteamworksIntegration.SteamworksBehaviour";
                Empty(Method(module, behaviour, "OnEnable"));
                Empty(Method(module, behaviour, "OnDestroy"));
                break;
            case "Elin":
                var init = Method(module, "Steam", "Init");
                var offline = (FieldReference)init.Body.Instructions.Single(i => i.OpCode == OpCodes.Stsfld &&
                    i.Operand is FieldReference f && f.Name == "IsOffline" && f.DeclaringType.Name == "BaseCore" &&
                    f.FieldType.FullName == "System.Boolean").Operand;
                init.Body = new MethodBody(init);
                var il = init.Body.GetILProcessor();
                il.Emit(OpCodes.Ldc_I4_1);
                il.Emit(OpCodes.Stsfld, offline);
                il.Emit(OpCodes.Ret);
                var achievement = Method(module, "Steam", "GetAchievement");
                if (achievement.Body.Instructions[0].Operand is not FieldReference guard ||
                    guard.FullName != offline.FullName || achievement.Body.Instructions[2].OpCode != OpCodes.Ret)
                    throw new InvalidDataException("Offline achievement path changed");
                Empty(achievement);

                // Preserve the existing short branch and its target (the language picker).
                // Both replacements keep the stack shape and never call the desktop client.
                var start = Method(module, "Core", "StartCase");
                var running = start.Body.Instructions.Single(i => i.OpCode == OpCodes.Call &&
                    i.Operand is MethodReference m && m.FullName == "System.Boolean Steamworks.SteamAPI::IsSteamRunning()");
                var language = running.Next.Next;
                if (running.Next.OpCode != OpCodes.Brfalse_S || language.OpCode != OpCodes.Call ||
                    language.Operand is not MethodReference getter ||
                    getter.FullName != "System.String Steamworks.SteamApps::GetCurrentGameLanguage()")
                    throw new InvalidDataException("Unexpected language fallback");
                running.OpCode = OpCodes.Ldc_I4_0;
                running.Operand = null;
                language.OpCode = OpCodes.Ldstr;
                language.Operand = "";
                break;
            default: throw new InvalidDataException("Unexpected assembly");
        }
    }

    public static int Run(string input, string output, string engine, string profile)
    {
        try
        {
            if (Directory.Exists(output)) throw new IOException("Use a new directory");
            using var resolver = new DefaultAssemblyResolver();
            foreach (var dir in resolver.GetSearchDirectories()) resolver.RemoveSearchDirectory(dir);
            foreach (var dir in new[] { engine, profile, Path.Combine(profile, "Facades"), input })
                resolver.AddSearchDirectory(dir);
            var files = new Dictionary<string, byte[]>();
            foreach (var (name, digest) in Inputs)
            {
                var path = Path.Combine(input, name + ".dll");
                if (new FileInfo(path).LinkTarget != null) throw new InvalidDataException();
                var data = File.ReadAllBytes(path);
                if (Convert.ToHexStringLower(SHA256.HashData(data)) != digest)
                    throw new InvalidDataException("Unsupported input " + name);
                files[name] = data;
            }
            Directory.CreateDirectory(output);
            foreach (var (name, data) in files)
            {
                using var dll = AssemblyDefinition.ReadAssembly(new MemoryStream(data),
                    new ReaderParameters { AssemblyResolver = resolver });
                if (dll.Name.Name != name || dll.Name.HasPublicKey) throw new InvalidDataException();
                Adapt(dll.MainModule);
                using var stream = new FileStream(Path.Combine(output, name + ".dll"), FileMode.CreateNew);
                dll.Write(stream);
            }
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine($"Android staging failed ({error.GetType().Name}): {error.Message}");
            return 1;
        }
    }
}
