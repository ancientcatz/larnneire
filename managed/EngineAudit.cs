#nullable enable
using Mono.Cecil;
using System.Text.Json;

// Resolve only against the supplied player. Never fall back to the PC install,
// the host GAC or the process working directory.
internal sealed class EngineAudit : IAssemblyResolver
{
    readonly Dictionary<string, AssemblyDefinition> modules = new(StringComparer.Ordinal);
    readonly SortedSet<string> failures = new(StringComparer.Ordinal);
    int types, members, inputs, arrayIntrinsics;

    static bool Engine(string name) => name == "UnityEngine" ||
        name.StartsWith("UnityEngine.", StringComparison.Ordinal);

    public AssemblyDefinition Resolve(AssemblyNameReference name) =>
        modules.TryGetValue(name.Name, out var dll) ? dll : throw new AssemblyResolutionException(name);
    public AssemblyDefinition Resolve(AssemblyNameReference name, ReaderParameters _) => Resolve(name);
    public void Dispose()
    {
        foreach (var dll in modules.Values) dll.Dispose();
    }

    static IEnumerable<FileInfo> Files(string directory)
    {
        var dir = new DirectoryInfo(directory);
        if (dir.LinkTarget != null) throw new InvalidDataException();
        foreach (var file in dir.EnumerateFiles("*.dll").OrderBy(f => f.Name, StringComparer.Ordinal))
        {
            if (file.LinkTarget != null) throw new InvalidDataException();
            yield return file;
        }
    }

    void Check(string input, MemberReference item, string module)
    {
        var type = item as TypeReference ?? item.DeclaringType;
        if (item is TypeReference) types++; else members++;
        string? issue = null;
        try
        {
            if (!modules.TryGetValue(module, out var target)) issue = "missing module";
            else if (item is TypeDefinition definition)
            {
                var match = target.MainModule.GetType(definition.FullName);
                if (match == null || !(match.IsPublic || match.IsNestedPublic)) issue = "missing public type";
            }
            else if (item is IMemberDefinition)
            {
                var owner = target.MainModule.GetType(type.FullName);
                bool found = item switch
                {
                    MethodDefinition method => owner != null && owner.Methods.Any(m =>
                        m.IsPublic && m.IsStatic == method.IsStatic && m.FullName == method.FullName &&
                        m.GenericParameters.Count == method.GenericParameters.Count),
                    FieldDefinition field => owner != null && owner.Fields.Any(f =>
                        f.IsPublic && f.IsStatic == field.IsStatic && f.FullName == field.FullName),
                    _ => false
                };
                if (!found) issue = "missing public declaration";
            }
            else if (item.Resolve() is not MemberReference resolved) issue = "unresolved reference";
            else if (item is MethodReference call && resolved is MethodDefinition method &&
                     call.HasThis != method.HasThis) issue = "static/instance mismatch";
        }
        catch (AssemblyResolutionException) { issue = "unresolved dependency"; }
        if (issue != null) failures.Add($"{input} | {module} | {issue} | {item.FullName}");
    }

    void Scan(AssemblyDefinition dll, bool surface)
    {
        inputs++;
        string name = dll.Name.Name;
        if (surface)
        {
            foreach (var t in dll.MainModule.GetTypes().Where(t => t.IsPublic || t.IsNestedPublic))
            {
                Check(name, t, name);
                foreach (var m in t.Methods.Where(m => m.IsPublic)) Check(name, m, name);
                foreach (var f in t.Fields.Where(f => f.IsPublic)) Check(name, f, name);
            }
            return;
        }
        foreach (var item in dll.MainModule.GetTypeReferences().Cast<MemberReference>()
                     .Concat(dll.MainModule.GetMemberReferences()))
        {
            var type = item as TypeReference ?? item.DeclaringType;
            // CLR multidimensional array accessors have no declaration in the element module.
            if (type is ArrayType array && item is MethodReference op &&
                type.Scope is AssemblyNameReference element && Engine(element.Name) &&
                op.HasThis && !array.IsVector && op.Name is ".ctor" or "Get" or "Set" or "Address")
            {
                arrayIntrinsics++;
                continue;
            }
            if (type?.Scope is AssemblyNameReference scope && Engine(scope.Name))
                Check(name, item, scope.Name);
        }
    }

    public static int Run(string target, string source, bool surface, bool includeUI = false)
    {
        using var audit = new EngineAudit();
        var reader = new ReaderParameters { AssemblyResolver = audit };
        try
        {
            foreach (var file in Files(target).Where(f => Engine(Path.GetFileNameWithoutExtension(f.Name))))
            {
                var dll = AssemblyDefinition.ReadAssembly(file.FullName, reader);
                if (file.Name != dll.Name.Name + ".dll") throw new InvalidDataException();
                audit.modules.Add(dll.Name.Name, dll);
            }
            if (!audit.modules.ContainsKey("UnityEngine.CoreModule")) throw new InvalidDataException();
            // UnityEngine.UI is a project package. Only use the explicit input
            // package as a candidate, and audit its own engine dependencies too.
            if (includeUI)
            {
                var ui = Files(source).Single(f => f.Name == "UnityEngine.UI.dll");
                var package = AssemblyDefinition.ReadAssembly(ui.FullName, reader);
                if (package.Name.Name != "UnityEngine.UI") throw new InvalidDataException();
                audit.modules.Add(package.Name.Name, package);
                audit.Scan(package, false);
            }
            foreach (var file in Files(source))
            {
                if (Engine(Path.GetFileNameWithoutExtension(file.Name)) != surface) continue;
                using var dll = AssemblyDefinition.ReadAssembly(file.FullName, reader);
                if (file.Name != dll.Name.Name + ".dll") throw new InvalidDataException();
                audit.Scan(dll, surface);
            }
            if (audit.types + audit.members == 0) throw new InvalidDataException();
            Console.WriteLine(JsonSerializer.Serialize(new {
                Mode = surface ? "declarations" : "references", Inputs = audit.inputs,
                TargetModules = audit.modules.Count, Types = audit.types, Members = audit.members,
                CandidateUI = includeUI, ArrayIntrinsicsExcluded = audit.arrayIntrinsics,
                Issues = audit.failures.Count, Findings = audit.failures
            }, new JsonSerializerOptions { WriteIndented = true }));
            return audit.failures.Count == 0 ? 0 : 2;
        }
        catch (Exception e)
        {
            Console.Error.WriteLine($"Cannot audit engine metadata ({e.GetType().Name})");
            return 1;
        }
    }
}
