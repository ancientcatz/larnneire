using Mono.Cecil;
using Mono.Cecil.Cil;
using System.Text.Json;
using System.Xml.Linq;

// Metadata only. Traverse explicit IL calls inside the project's linked DLLs.
// A path may include a false branch or an inactive component.
internal sealed class StartupImports : IAssemblyResolver
{
    readonly Dictionary<string, AssemblyDefinition> modules = new(StringComparer.Ordinal);
    readonly HashSet<string> project = new(StringComparer.Ordinal);

    public AssemblyDefinition Resolve(AssemblyNameReference name) =>
        modules.TryGetValue(name.Name, out var dll) ? dll : throw new AssemblyResolutionException(name);
    public AssemblyDefinition Resolve(AssemblyNameReference name, ReaderParameters _) => Resolve(name);
    public void Dispose()
    {
        foreach (var dll in modules.Values) dll.Dispose();
    }

    static string Label(MethodDefinition method) => method.Module.Assembly.Name.Name + "/" + method.FullName;

    IEnumerable<MethodDefinition> Callbacks(string path)
    {
        using var json = JsonDocument.Parse(File.ReadAllBytes(path));
        foreach (var item in json.RootElement.GetProperty("root").EnumerateArray())
        {
            string Field(string key) => item.GetProperty(key).GetString();
            var type = modules[Field("assemblyName")].MainModule.GetType(
                Field("nameSpace").Length == 0 ? Field("className") : Field("nameSpace") + "." + Field("className"));
            yield return type.Methods.Single(m => m.Name == Field("methodName") && m.IsStatic &&
                !m.HasParameters && m.ReturnType.FullName == "System.Void");
        }
    }

    IEnumerable<MethodDefinition> Scene(string path, string state)
    {
        var active = new Dictionary<(string, string), bool>();
        if (state != null)
        {
            using var doc = JsonDocument.Parse(File.ReadAllBytes(state));
            foreach (var row in doc.RootElement.EnumerateArray())
            {
                if (!row.GetProperty("active").GetBoolean()) continue;
                var key = (row.GetProperty("assembly").GetString(), row.GetProperty("type").GetString());
                active[key] = active.GetValueOrDefault(key) || row.GetProperty("enabled").GetBoolean();
            }
            if (active.Count == 0) throw new InvalidDataException();
        }
        foreach (var assembly in XDocument.Load(path).Root.Elements("assembly"))
        foreach (var entry in assembly.Elements("type"))
        {
            var module = modules[assembly.Attribute("fullname").Value].MainModule;
            var type = module.GetType(entry.Attribute("fullname").Value)
                ?? throw new InvalidDataException("missing level0 type");
            var identity = (module.Name, type.FullName);
            if (state != null && !active.ContainsKey(identity)) continue;
            var seen = new HashSet<TypeDefinition>();
            var messages = new HashSet<string> { "Awake", "OnEnable", "Start" };
            // Awake can run on a disabled component if its hierarchy is active.
            if (state != null && !active[identity]) messages = new HashSet<string> { "Awake" };
            while (type != null && project.Contains(type.Module.Assembly.Name.Name))
            {
                if (!seen.Add(type)) throw new InvalidDataException("cyclic inheritance");
                foreach (var method in type.Methods)
                    if (!method.IsStatic && !method.HasParameters && messages.Remove(method.Name))
                        yield return method;
                type = type.BaseType?.Resolve();
            }
        }
    }

    object Trace(IEnumerable<MethodDefinition> candidates)
    {
        var roots = candidates.Distinct().OrderBy(Label, StringComparer.Ordinal).ToArray();
        var pending = new Queue<MethodDefinition>(roots);
        var parent = roots.ToDictionary(m => m, m => (MethodDefinition)null);
        var hits = new List<object>();
        var unresolved = new SortedSet<string>(StringComparer.Ordinal);
        var boundaries = new SortedDictionary<string, int>(StringComparer.Ordinal);
        while (pending.TryDequeue(out var method))
        {
            if (method.IsPInvokeImpl)
            {
                var path = new Stack<string>();
                for (var m = method; m != null; m = parent[m]) path.Push(Label(m));
                hits.Add(new { Library = method.PInvokeInfo.Module.Name,
                               Entry = method.PInvokeInfo.EntryPoint, Path = path.ToArray() });
                continue;
            }
            if (!method.HasBody) continue;
            foreach (var instruction in method.Body.Instructions)
            {
                if (instruction.OpCode.Code is not (Code.Call or Code.Callvirt or Code.Newobj)
                    || instruction.Operand is not MethodReference call || call.DeclaringType is ArrayType)
                    continue;
                if (call.DeclaringType.Scope is AssemblyNameReference scope && !project.Contains(scope.Name))
                {
                    boundaries[scope.Name] = boundaries.GetValueOrDefault(scope.Name) + 1;
                    continue;
                }
                MethodDefinition target;
                try { target = call.Resolve(); }
                catch (AssemblyResolutionException) { target = null; }
                if (target == null) unresolved.Add(call.FullName);
                else if (project.Contains(target.Module.Assembly.Name.Name) && parent.TryAdd(target, method))
                    pending.Enqueue(target);
            }
        }
        return new { Roots = roots.Length, Methods = parent.Count, Imports = hits,
                     Unresolved = unresolved, ExternalCallSites = boundaries };
    }

    public static int Run(string run, string state)
    {
        using var graph = new StartupImports();
        try
        {
            foreach (var file in new DirectoryInfo(Path.Combine(run, "trim")).EnumerateFiles("*.dll"))
            {
                if (file.LinkTarget != null) throw new InvalidDataException();
                var dll = AssemblyDefinition.ReadAssembly(file.FullName, new ReaderParameters { AssemblyResolver = graph });
                graph.modules.Add(dll.Name.Name, dll);
                if (File.Exists(Path.Combine(run, "input", file.Name))) graph.project.Add(dll.Name.Name);
            }
            var callbacks = graph.Trace(graph.Callbacks(Path.Combine(run, "callbacks.json")));
            var scene = graph.Trace(graph.Scene(Path.Combine(run, "scene.xml"), state));
            Console.WriteLine(JsonSerializer.Serialize(new { Filtered = state != null, Callbacks = callbacks, Scene = scene },
                new JsonSerializerOptions { WriteIndented = true }));
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine($"Startup import audit failed ({error.GetType().Name})");
            return 1;
        }
    }
}
