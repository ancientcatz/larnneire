// Only call our fixed synthetic entry points. No Unity scene or managed DLL loader.
#include <cstdio>
#include <cstring>
#include <unistd.h>
#include <il2cpp-api.h>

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

static int check(const char *assembly) {
    auto *domain = il2cpp_domain_get();
    auto *loaded = domain ? il2cpp_domain_assembly_open(domain, assembly) : nullptr;
    auto *image = loaded ? il2cpp_assembly_get_image(loaded) : nullptr;
    if (!image) return fail(4, "assembly");
    bool ok;
    invoke(image, "AotSmoke", "Verify", 0, nullptr, ok);
    if (!ok) return fail(5, "reflection");
    puts("PASS reflection");
    if (!strcmp(assembly, "Smoke.dll")) return 0;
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

int main(int argc, char **argv) {
    setbuf(stdout, nullptr);
    if (argc != 2 || (strcmp(argv[1], "Smoke.dll") && strcmp(argv[1], "Android.dll")))
        return fail(2, "expected Smoke.dll or Android.dll");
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
    int status = check(argv[1]);
    puts("SHUTDOWN IL2CPP");
    il2cpp_shutdown();
    if (!status) puts("PASS standalone IL2CPP");
    return status;
}
