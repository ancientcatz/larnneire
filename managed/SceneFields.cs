using Mono.Cecil;
using System.Text.Json;
using System.Xml.Linq;

// Compare declarations before and after linking without loading any game code.
internal static class SceneFields
{
    public static int Run(string original, string linked, string roots)
    {
        var loaded = new Dictionary<string, AssemblyDefinition>();
        TypeDefinition Find(string folder, string module, string fullName)
        {
            if (module != Path.GetFileName(module) || module.Contains('\\'))
                throw new InvalidDataException("Invalid scene module");
            var file = Path.Combine(folder, module + ".dll");
            if (!loaded.TryGetValue(file, out var dll))
            {
                if (new FileInfo(file).LinkTarget != null) throw new InvalidDataException();
                dll = AssemblyDefinition.ReadAssembly(file);
                loaded.Add(file, dll);
            }
            return dll.MainModule.GetType(fullName);
        }

        static bool Tagged(FieldDefinition f) => f.CustomAttributes.Any(a =>
            a.AttributeType.FullName is "UnityEngine.SerializeField" or "UnityEngine.SerializeReference");
        var seen = new HashSet<(string, string)>();
        var missing = new List<string>();
        var lostAttributes = new List<string>();
        int fields = 0;
        void Compare(string module, string name)
        {
            if (!seen.Add((module, name))) return;
            var source = Find(original, module, name);
            var target = Find(linked, module, name);
            if (source == null || target == null) throw new InvalidDataException("Unknown scene type");
            foreach (var field in source.Fields.Where(f => !f.IsStatic && !f.IsInitOnly &&
                         !f.IsNotSerialized && (f.IsPublic || Tagged(f))))
            {
                fields++;
                var match = target.Fields.SingleOrDefault(f => f.FullName == field.FullName &&
                    !f.IsStatic && !f.IsInitOnly && !f.IsNotSerialized);
                if (match == null) missing.Add(field.FullName);
                else if (Tagged(field) && !Tagged(match)) lostAttributes.Add(field.FullName);
            }
            var parent = source.BaseType?.GetElementType();
            if (parent == null || parent.FullName is "System.Object" or "UnityEngine.MonoBehaviour" or "System.ValueType") return;
            var next = parent.Scope is AssemblyNameReference other ? other.Name : module;
            Compare(next, parent.FullName);
        }
        try
        {
            foreach (var module in XDocument.Load(roots).Root.Elements("assembly"))
                foreach (var type in module.Elements("type"))
                    Compare(module.Attribute("fullname").Value, type.Attribute("fullname").Value);
            // Unity events contribute nested fields even on unrelated UI components.
            foreach (var name in new[] { "UnityEventBase", "PersistentCallGroup", "PersistentCall", "ArgumentCache" })
                Compare("UnityEngine.CoreModule", "UnityEngine.Events." + name);
            Console.WriteLine(JsonSerializer.Serialize(new { Types = seen.Count, Fields = fields,
                Missing = missing, RemovedAnnotations = lostAttributes }));
            return missing.Count == 0 ? 0 : 2;
        }
        finally { foreach (var dll in loaded.Values) dll.Dispose(); }
    }
}
