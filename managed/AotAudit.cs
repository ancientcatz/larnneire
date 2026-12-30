#nullable enable
using Mono.Cecil;
using Mono.Cecil.Cil;
using System.Text.Json;

// Static preflight. Assembly references are an upper bound on statically linked
// dependencies. Neither an IL call site nor a declaration proves runtime use.
internal static class AotAudit
{
    private static readonly StringComparer Names = StringComparer.OrdinalIgnoreCase;

    private static string? Risk(MethodReference member)
    {
        var type = member.DeclaringType;
        return (type.FullName, member.Name) switch
        {
            ("System.Reflection.Assembly" or "System.AppDomain", var name)
                when name.StartsWith("Load", StringComparison.Ordinal) => "assembly-load",
            ("System.Type", "MakeGenericType") or
                ("System.Reflection.MethodInfo", "MakeGenericMethod") => "generic-construction",
            ("System.Activator", "CreateInstance") => "activation",
            (_, "Compile") when type.Namespace == "System.Linq.Expressions" => "expression-compile",
            _ when type.Namespace == "System.Reflection.Emit" => "emit",
            _ when type.Namespace == "System.Windows.Forms" => "winforms",
            _ when type.Namespace == "System.Diagnostics" && type.Name == "Process" => "process",
            _ => null
        };
    }

    private static object Inspect(AssemblyDefinition dll)
    {
        var module = dll.MainModule;
        var methods = module.GetTypes().SelectMany(t => t.Methods).ToArray();
        var sites = new SortedDictionary<string, int>(StringComparer.Ordinal);
        var callers = new SortedSet<string>(StringComparer.Ordinal);
        var imports = methods.Where(m => m.IsPInvokeImpl).ToDictionary(m => m.FullName);
        foreach (var method in methods.Where(m => m.HasBody))
        {
            foreach (var instruction in method.Body.Instructions)
            {
                if (instruction.OpCode.Code is not (Code.Call or Code.Callvirt or Code.Newobj)
                    || instruction.Operand is not MethodReference callee)
                    continue;
                var risk = Risk(callee);
                if (callee.DeclaringType.Scope == module && imports.ContainsKey(callee.FullName))
                    risk = "local-native";
                if (risk == null)
                    continue;
                callers.Add($"{risk} {method.DeclaringType.FullName}.{method.Name} -> {callee.DeclaringType.Name}.{callee.Name}");
                sites[risk] = sites.GetValueOrDefault(risk) + 1;
            }
        }
        var native = methods.Where(m => m.IsPInvokeImpl)
            .GroupBy(m => Path.GetFileName(m.PInvokeInfo.Module.Name.Replace('\\', '/')))
            .OrderBy(g => g.Key, StringComparer.Ordinal)
            .ToDictionary(g => g.Key, g => g.Count());
        return new
        {
            Name = dll.Name.Name,
            References = module.AssemblyReferences.Select(a => a.Name).Order(Names),
            NativeDeclarations = native,
            CandidateCallSites = sites,
            CandidateCallers = callers
        };
    }

    public static int Run(string directory, string[] roots)
    {
        try
        {
            if (roots.Length == 0) roots = ["Elin", "Assembly-CSharp"];
            var dir = new DirectoryInfo(directory);
            if (dir.LinkTarget != null) throw new InvalidDataException();
            var paths = new Dictionary<string, string>(Names);
            foreach (var f in dir.EnumerateFiles().Where(p => Names.Equals(p.Extension, ".dll")))
            {
                if (f.LinkTarget != null) throw new InvalidDataException();
                paths.Add(Path.GetFileNameWithoutExtension(f.Name), f.FullName);
            }
            var visited = new HashSet<string>(Names);
            var pending = new Queue<string>(roots.Order(Names));
            var missing = new SortedSet<string>(Names);
            var modules = new SortedDictionary<string, object>(Names);
            while (pending.TryDequeue(out var name))
            {
                if (!visited.Add(name)) continue;
                if (!paths.TryGetValue(name, out var path))
                {
                    missing.Add(name);
                    continue;
                }
                using var dll = AssemblyDefinition.ReadAssembly(path);
                if (!Names.Equals(dll.Name.Name, name)) throw new InvalidDataException();
                foreach (var reference in dll.MainModule.AssemblyReferences)
                    pending.Enqueue(reference.Name);
                modules.Add(name, Inspect(dll));
            }
            Console.WriteLine(JsonSerializer.Serialize(new
            {
                Roots = roots, Resolved = modules.Count, Missing = missing, Modules = modules.Values
            }, new JsonSerializerOptions { WriteIndented = true }));
            return roots.Any(missing.Contains) ? 1 : 0;
        }
        catch (Exception e)
        {
            Console.Error.WriteLine($"Cannot audit managed directory ({e.GetType().Name})");
            return 1;
        }
    }
}
