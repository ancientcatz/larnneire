#include <EGL/egl.h>
#include <GLES3/gl3.h>
#include <adrenotools/driver.h>
#include <android/log.h>
#include <cstring>
#include <dlfcn.h>
#include <jni.h>
#include <sstream>
#include <vector>
#include "vulkan/probe.h"

#include "gles.h"

static std::string vulkan(const char *hooks, const char *dir,
                          const char *name) {
  bool custom = *name;
  void *lib = custom ? adrenotools_open_libvulkan(
                           RTLD_NOW, ADRENOTOOLS_DRIVER_CUSTOM, nullptr, hooks,
                           dir, name, nullptr, nullptr)
                     : dlopen("libvulkan.so", RTLD_NOW);
  if (!lib)
    return "Vulkan loader failed";
  return runVulkan(lib, custom);
}

extern "C" JNIEXPORT jstring JNICALL
Java_io_github_ancientcatz_larnneire_Probe_check(JNIEnv *env, jobject,
                                                 jboolean gl, jstring h,
                                                 jstring d, jstring n) {
  auto hooks = env->GetStringUTFChars(h, nullptr);
  auto dir = env->GetStringUTFChars(d, nullptr);
  auto name = env->GetStringUTFChars(n, nullptr);
  std::string result = gl ? gles() : vulkan(hooks, dir, name);
  env->ReleaseStringUTFChars(h, hooks);
  env->ReleaseStringUTFChars(d, dir);
  env->ReleaseStringUTFChars(n, name);
  return env->NewStringUTF(result.c_str());
}
