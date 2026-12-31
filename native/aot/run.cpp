// Only call our fixed synthetic entry points. No Unity scene or managed DLL loader.
#include <cstdio>
#include <cstring>
#include <unistd.h>
#include <il2cpp-api.h>

#ifdef AOT_APK
#include <dlfcn.h>

// Each app subprocess loads one packaged build. Both builds have the same SONAME.
namespace packaged {
#define RUNTIME_API(X) X(il2cpp_assembly_get_image) \
    X(il2cpp_class_from_name) \
    X(il2cpp_class_get_method_from_name) \
    X(il2cpp_domain_assembly_open) \
    X(il2cpp_domain_get) \
    X(il2cpp_format_exception) \
    X(il2cpp_init) \
    X(il2cpp_method_get_flags) \
    X(il2cpp_runtime_invoke) \
    X(il2cpp_set_config_dir) \
    X(il2cpp_set_data_dir) \
    X(il2cpp_shutdown) \
    X(il2cpp_string_chars) \
    X(il2cpp_string_length)
#define DECLARE(name) static decltype(&::name) name;
RUNTIME_API(DECLARE)
#undef DECLARE

static bool load(const char *assembly) {
    const char *lib = !strcmp(assembly, "Smoke.dll") ? "libsmoke.so" : "libdonor.so";
    void *runtime = dlopen(lib, RTLD_NOW | RTLD_GLOBAL);
    if (!runtime) {
        fprintf(stderr, "Load failed: %s\n", dlerror());
        return false;
    }
#define RESOLVE(name) if (!(name = reinterpret_cast<decltype(name)>(dlsym(runtime, #name)))) { \
    fprintf(stderr, "Missing API %s\n", #name); return false; }
    RUNTIME_API(RESOLVE)
#undef RESOLVE
#undef RUNTIME_API
    return true;
}
#endif

static int fail(int code, const char *stage) {
    fprintf(stderr, "FAIL %s (%d)\n", stage, code);
    return code;
}

static Il2CppObject *invoke(const Il2CppImage *image, const char *type, const char *name,
                            int count, void **args, bool &ok) {
    ok = false;
    printf("CALL %s.%s\n", type, name);
    auto *klass = il2cpp_class_from_name(image, "Larnneire", type);
    auto *method = klass ? il2cpp_class_get_method_from_name(klass, name, count) : nullptr;
    uint32_t flags = 0;
    if (!method || !(il2cpp_method_get_flags(method, &flags) & 0x10)) return nullptr;
    Il2CppException *exception = nullptr;
    auto *result = il2cpp_runtime_invoke(method, nullptr, args, &exception);
    if (exception) {
        char message[512] = {};
        il2cpp_format_exception(exception, message, sizeof message);
        fprintf(stderr, "Managed exception: %.511s\n", message);
        return nullptr;
    }
    ok = true;
    return result;
}

static int check(const char *assembly, const char *test) {
    auto *domain = il2cpp_domain_get();
    auto *loaded = domain ? il2cpp_domain_assembly_open(domain, assembly) : nullptr;
    auto *image = loaded ? il2cpp_assembly_get_image(loaded) : nullptr;
    if (!image) return fail(4, "assembly");
    bool ok;
    if (strcmp(test, "noise")) {
        invoke(image, "AotSmoke", "Verify", 0, nullptr, ok);
        if (!ok) return fail(5, "reflection and expressions");
        puts("PASS reflection and expressions");
        if (!strcmp(assembly, "Smoke.dll") || !strcmp(test, "reflection")) return 0;
    }
    int seed = 1337, level = -1;
    void *sample_args[] = {&seed, &level};
    auto *grid = invoke(image, "Noise", "Sample", 2, sample_args, ok);
    if (!ok || !grid || level != 5) return fail(6, "NEON");
    void *digest_args[] = {grid};
    auto *digest = invoke(image, "Noise", "Digest", 1, digest_args, ok);
    if (!ok || !digest) return fail(7, "digest");
    auto *value = reinterpret_cast<Il2CppString *>(digest);
    if (il2cpp_string_length(value) != 64) return fail(7, "digest length");
    const auto *chars = il2cpp_string_chars(value);
    char hex[65] = {};
    for (int n = 0; n < 64; ++n) {
        if (!((chars[n] >= '0' && chars[n] <= '9') || (chars[n] >= 'a' && chars[n] <= 'f')))
            return fail(7, "digest format");
        hex[n] = static_cast<char>(chars[n]);
    }
    printf("NEON seed=1337 sha256=%s\n", hex);
    void *verify_args[] = {digest};
    invoke(image, "NoiseSmoke", "Verify", 1, verify_args, ok);
    if (!ok) return fail(8, "noise bindings");
    puts("PASS noise bindings");
    return 0;
}

static int run(int argc, char **argv) {
    setbuf(stdout, nullptr);
    const char *test = argc == 3 ? argv[2] : "all";
    if ((argc != 2 && argc != 3) || (strcmp(argv[1], "Smoke.dll") && strcmp(argv[1], "Android.dll")))
        return fail(2, "expected Smoke.dll or Android.dll");
    if (argc == 3 && strcmp(test, "reflection") &&
        (strcmp(test, "noise") || strcmp(argv[1], "Android.dll")))
        return fail(2, "invalid test mode");
#ifdef AOT_APK
    puts("LOAD IL2CPP");
    if (!load(argv[1])) return fail(9, "library");
#endif
    char data[4096];
    if (!getcwd(data, sizeof data) || strlen(data) + 6 > sizeof data ||
        access("Data/Metadata/global-metadata.dat", R_OK) ||
        access("Data/Resources/mscorlib.dll-resources.dat", R_OK))
        return fail(2, "missing runtime data");
    strcat(data, "/Data");
    il2cpp_set_data_dir(data);
    il2cpp_set_config_dir(data);
    puts("INIT IL2CPP");
    if (!il2cpp_init("Larnneire")) return fail(3, "runtime initialization");
    puts("PASS initialization");
    int status = check(argv[1], test);
    puts("SHUTDOWN IL2CPP");
    il2cpp_shutdown();
    puts("PASS shutdown");
    if (!status) puts("PASS standalone IL2CPP");
    return status;
}

#ifdef AOT_APK
} // namespace packaged
#endif

int main(int argc, char **argv) {
#ifdef AOT_APK
    return packaged::run(argc, argv);
#else
    return run(argc, argv);
#endif
}
