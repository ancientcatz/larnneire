using System;
using System.Linq.Expressions;
using System.Reflection;

namespace Larnneire
{
    // Exercise the reflection patterns seen in the PC assemblies without loading them.
    public static class AotSmoke
    {
        public sealed class Sample
        {
            public int Value { get; set; }
        }

        public static T Identity<T>(T value) => value;

        public static void Verify()
        {
            // Keep this closed generic and the reflected members reachable after stripping.
            var sample = new Sample { Value = Identity(41) };
            Type type = sample.GetType();
            var other = (Sample)Activator.CreateInstance(type);
            var method = typeof(AotSmoke).GetMethod(nameof(Identity),
                BindingFlags.Static | BindingFlags.Public).MakeGenericMethod(typeof(int));
            int result = (int)method.Invoke(null, new object[] { sample.Value + 1 });
            var target = Expression.Parameter(type);
            var value = Expression.Parameter(typeof(int));
            var property = Expression.Property(target, nameof(Sample.Value));
            var setter = Expression.Lambda<Action<Sample, int>>(
                Expression.Call(target, ((PropertyInfo)property.Member).SetMethod, value), target, value).Compile();
            var getter = Expression.Lambda<Func<Sample, int>>(property, target).Compile();
            setter(other, result);
            if (getter(other) != 42 || sample.Value != 41)
                throw new InvalidOperationException("Reflected property mismatch");
        }
    }
}
