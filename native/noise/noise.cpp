#include "FastNoiseSIMD.h"
#include <cmath>
#include <cstring>
#include <memory>
#include <mutex>

#ifdef __ANDROID__
#include <jni.h>
#endif

// Probe ABI only. FastNoiseSIMD owns its aligned scratch buffer. Never ask it
// to write into a potentially unaligned managed array.
extern "C" __attribute__((visibility("default"))) int
LarnneireNoiseGrid(int seed, float *output, int count) {
    if (!output || count != 64 * 64)
        return -1;
    try {
        static std::mutex lock;
        const std::lock_guard<std::mutex> guard(lock);
        std::unique_ptr<FastNoiseSIMD> noise(FastNoiseSIMD::NewFastNoiseSIMD(seed));
        if (!noise)
            return -2;
        noise->SetNoiseType(FastNoiseSIMD::Simplex);
        noise->SetFrequency(0.0625f);
        std::unique_ptr<float, decltype(&FastNoiseSIMD::FreeNoiseSet)> samples(
            noise->GetNoiseSet(0, 0, 0, 64, 64, 1), FastNoiseSIMD::FreeNoiseSet);
        if (!samples)
            return -3;
        for (int i = 0; i < count; ++i)
            if (!std::isfinite(samples.get()[i]))
                return -4;
        std::memcpy(output, samples.get(), count * sizeof(float));
        return FastNoiseSIMD::GetSIMDLevel();
    } catch (...) {
        return -5;
    }
}

#ifdef __ANDROID__
extern "C" JNIEXPORT jint JNICALL
Java_io_github_ancientcatz_larnneire_Probe_noiseGrid(JNIEnv *env, jobject,
                                                     jint seed, jfloatArray grid) {
    if (!grid || env->GetArrayLength(grid) != 4096)
        return -1;
    float values[4096];
    int level = LarnneireNoiseGrid(seed, values, 4096);
    if (level >= 0)
        env->SetFloatArrayRegion(grid, 0, 4096, values);
    return level;
}
#endif
