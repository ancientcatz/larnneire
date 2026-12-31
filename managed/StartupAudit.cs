using Mono.Cecil;
using System.Buffers.Binary;
using System.Text.Json;

// Inventory can describe nested classes. Only the strict mode feeds the synthetic player.
static class StartupAudit
{
    public static int Run(string directory, bool inventory)
    {
        var rows = new List<object>();
        foreach (var path in Directory.GetFiles(directory, "*.dll").Order(StringComparer.Ordinal))
        {
            using var assembly = AssemblyDefinition.ReadAssembly(path);
            var name = assembly.Name.Name;
            foreach (var type in assembly.MainModule.GetTypes())
            foreach (var method in type.Methods)
            foreach (var attr in method.CustomAttributes)
            {
                if (attr.AttributeType.FullName != "UnityEngine.RuntimeInitializeOnLoadMethodAttribute")
                    continue;
                if (!method.IsStatic || (!method.HasBody && !method.IsInternalCall) || method.HasParameters || (type.IsNested && !inventory) ||
                    method.HasGenericParameters || type.HasGenericParameters ||
                    method.ReturnType.FullName != "System.Void")
                    throw new InvalidDataException("Unsupported startup method " + method.FullName);

                // ECMA-335 prolog, optional Int32 enum, zero named arguments.
                var blob = attr.GetBlob();
                var parameters = attr.Constructor.Parameters;
                if (parameters.Count > 1 || (parameters.Count == 1 &&
                    parameters[0].ParameterType.FullName != "UnityEngine.RuntimeInitializeLoadType") ||
                    blob.Length != 4 + 4 * parameters.Count ||
                    BinaryPrimitives.ReadUInt16LittleEndian(blob) != 1 ||
                    BinaryPrimitives.ReadUInt16LittleEndian(blob.AsSpan(blob.Length - 2)) != 0)
                    throw new InvalidDataException("Unsupported startup attribute");
                int phase = parameters.Count == 0 ? 0 : BinaryPrimitives.ReadInt32LittleEndian(blob.AsSpan(2));
                if (phase < 0 || phase > 4) throw new InvalidDataException("Invalid startup phase");
                var owner = type;
                while (owner.IsNested) owner = owner.DeclaringType;
                var pathName = owner.Namespace.Length == 0 ? type.FullName :
                    type.FullName[(owner.Namespace.Length + 1)..];
                rows.Add(new { assemblyName = name, nameSpace = owner.Namespace, className = pathName,
                    methodName = method.Name, loadTypes = phase,
                    isUnityClass = name.StartsWith("UnityEngine.", StringComparison.Ordinal) });
            }
        }
        Console.WriteLine(JsonSerializer.Serialize(new { root = rows }));
        return 0;
    }
}
