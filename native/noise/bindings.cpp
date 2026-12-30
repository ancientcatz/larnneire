// Experimental C ABI for the declarations in profiles/noise-imports.json.
// The caller owns managed arrays and must provide the full logical length.
// SIMD padding and allocation never cross that boundary.
#include "FastNoiseSIMD.h"
#include <algorithm>
#include <climits>
#include <cstring>
#include <memory>
#include <mutex>

using Noise = FastNoiseSIMD;
using Vectors = FastNoiseVectorSet;
static_assert(sizeof(int) == 4 && sizeof(float) == 4);
#define API extern "C" __attribute__((visibility("default")))
namespace {
// The upstream implementation has a process-wide SIMD level and initializes
// constants during construction. No changes while either kind of handle exists.
std::mutex gate;
unsigned live = 0;
const int detected = Noise::GetSIMDLevel();

int volume(int x, int y, int z) {
  constexpr int limit = INT_MAX - 16;
  if (x <= 0 || y <= 0 || z <= 0 || x > limit / y || x * y > limit / z)
    return 0;
  return x * y * z;
}

int samples(int x, int y, int z, int scale, int sx = 0, int sy = 0,
            int sz = 0) {
  // FastNoiseSIMD shifts 1 by 3*scale when interpolating cells.
  if (scale <= 0 || scale > 10 || !volume(x, y, z))
    return 0;
  auto dim = [scale](int n, int start) {
    int step = 1 << scale;
    int offset = (step - (start & (step - 1))) & (step - 1);
    if (n > INT_MAX - offset - step)
      return 0;
    return ((n + offset + step - 1) >> scale) + 1;
  };
  return volume(dim(x, sx), dim(y, sy), dim(z, sz));
}

template <typename F> void fill(float *dest, int count, F run) {
  if (!dest || !count)
    return;
  std::unique_ptr<float, decltype(&Noise::FreeNoiseSet)> scratch(
      Noise::GetEmptySet(count), Noise::FreeNoiseSet);
  if (!scratch)
    return;
  run(scratch.get());
  std::memcpy(dest, scratch.get(), sizeof(float) * count);
}
} // namespace

API int GetSIMDLevel() {
  std::lock_guard lock(gate);
  return Noise::GetSIMDLevel();
}
API void SetSIMDLevel(int level) {
  std::lock_guard lock(gate);
  if (live)
    return;
#ifdef __aarch64__
  // Only NEON is compiled on ARM64.
  Noise::SetSIMDLevel(FN_NEON);
#else
  Noise::SetSIMDLevel(level >= FN_SSE2 && level <= detected ? level : detected);
#endif
}
API Noise *NewFastNoiseSIMD(int seed) {
  std::lock_guard lock(gate);
  try {
    auto p = Noise::NewFastNoiseSIMD(seed);
    if (p)
      ++live;
    return p;
  } catch (...) {
    return nullptr;
  }
}
API void NativeFree(Noise *p) {
  std::lock_guard lock(gate);
  if (p) {
    delete p;
    --live;
  }
}
API int NativeGetSeed(Noise *p) {
  std::lock_guard lock(gate);
  return p ? p->GetSeed() : 0;
}

#define SET(name, T)                                                           \
  API void NativeSet##name(Noise *p, T value) {                                \
    std::lock_guard lock(gate);                                                \
    if (p)                                                                     \
      p->Set##name(value);                                                     \
  }
#define ENUM(name, T, maxValue)                                                \
  API void NativeSet##name(Noise *p, int value) {                              \
    std::lock_guard lock(gate);                                                \
    if (p && value >= 0 && value <= Noise::maxValue)                           \
      p->Set##name(static_cast<Noise::T>(value));                              \
  }
SET(Seed, int)
SET(Frequency, float)
SET(FractalOctaves, int)
SET(FractalLacunarity, float)
SET(FractalGain, float)
SET(CellularNoiseLookupFrequency, float)
SET(CellularJitter, float)
SET(PerturbAmp, float)
SET(PerturbFrequency, float)
SET(PerturbFractalOctaves, int)
SET(PerturbFractalLacunarity, float)
SET(PerturbFractalGain, float)
SET(PerturbNormaliseLength, float)
ENUM(NoiseType, NoiseType, CubicFractal)
ENUM(FractalType, FractalType, RigidMulti)
ENUM(CellularDistanceFunction, CellularDistanceFunction, Natural)
ENUM(CellularReturnType, CellularReturnType, Distance2Cave)
ENUM(CellularNoiseLookupType, NoiseType, CubicFractal)
ENUM(PerturbType, PerturbType, GradientFractal_Normalise)
#undef SET
#undef ENUM
API void NativeSetAxisScales(Noise *p, float x, float y, float z) {
  std::lock_guard lock(gate);
  if (p)
    p->SetAxisScales(x, y, z);
}
API void NativeSetCellularDistance2Indicies(Noise *p, int a, int b) {
  std::lock_guard lock(gate);
  if (p)
    p->SetCellularDistance2Indicies(a, b);
}
API void NativeFillNoiseSet(Noise *p, float *out, int sx, int sy, int sz, int x,
                            int y, int z, float multiplier) {
  std::lock_guard lock(gate);
  if (p)
    fill(out, volume(x, y, z), [&](float *data) {
      p->FillNoiseSet(data, sx, sy, sz, x, y, z, multiplier);
    });
}
API void NativeFillSampledNoiseSet(Noise *p, float *out, int sx, int sy, int sz,
                                   int x, int y, int z, int scale) {
  std::lock_guard lock(gate);
  if (!p || (scale > 0 && !samples(x, y, z, scale, sx, sy, sz)))
    return;
  fill(out, volume(x, y, z), [&](float *data) {
    p->FillSampledNoiseSet(data, sx, sy, sz, x, y, z, scale);
  });
}

API Vectors *NewVectorSet(const float *xyz, int length, int scale, int x, int y,
                          int z) {
  std::lock_guard lock(gate);
  if (!xyz || length <= 0 || length % 3 || length > INT_MAX - 48)
    return nullptr;
  int n = length / 3;
  if (scale > 0 && samples(x, y, z, scale) != n)
    return nullptr;
  try {
    auto v = std::make_unique<Vectors>(n);
    int stride = Noise::AlignedSize(n);
    float *axes[] = {v->xSet, v->ySet, v->zSet};
    for (int i = 0; i < 3; i++) {
      std::copy_n(xyz + i * n, n, axes[i]);
      std::fill(axes[i] + n, axes[i] + stride, 0.f);
    }
    v->sampleScale = scale;
    v->sampleSizeX = x;
    v->sampleSizeY = y;
    v->sampleSizeZ = z;
    ++live;
    return v.release();
  } catch (...) {
    return nullptr;
  }
}
API void NativeFreeVectorSet(Vectors *v) {
  std::lock_guard lock(gate);
  if (v) {
    delete v;
    --live;
  }
}
API void NativeFillNoiseSetVector(Noise *p, float *out, Vectors *v, float x,
                                  float y, float z) {
  std::lock_guard lock(gate);
  if (p && v)
    fill(out, v->size, [&](float *data) { p->FillNoiseSet(data, v, x, y, z); });
}
API void NativeFillSampledNoiseSetVector(Noise *p, float *out, Vectors *v,
                                         float x, float y, float z) {
  std::lock_guard lock(gate);
  if (!p || !v)
    return;
  int count = v->sampleScale > 0
                  ? volume(v->sampleSizeX, v->sampleSizeY, v->sampleSizeZ)
                  : v->size;
  fill(out, count,
       [&](float *data) { p->FillSampledNoiseSet(data, v, x, y, z); });
}
