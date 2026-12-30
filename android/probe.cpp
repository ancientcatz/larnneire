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

static std::string gles() {
  EGLDisplay d = eglGetDisplay(EGL_DEFAULT_DISPLAY);
  if (!eglInitialize(d, nullptr, nullptr))
    return "eglInitialize failed";
  EGLint a[] = {EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RENDERABLE_TYPE,
                EGL_OPENGL_ES3_BIT, EGL_NONE};
  EGLint size[] = {EGL_WIDTH, 1, EGL_HEIGHT, 1, EGL_NONE};
  EGLint opts[] = {EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE};
  EGLConfig cfg;
  EGLint count = 0;
  std::ostringstream out;
  if (eglChooseConfig(d, a, &cfg, 1, &count) && count) {
    auto s = eglCreatePbufferSurface(d, cfg, size);
    auto c = eglCreateContext(d, cfg, EGL_NO_CONTEXT, opts);
    if (s && c && eglMakeCurrent(d, s, s, c)) {
      out << glGetString(GL_RENDERER) << " " << glGetString(GL_VERSION);
      glClearColor(1, 0, 0, 1);
      glClear(GL_COLOR_BUFFER_BIT);
      unsigned char pixel[4] = {};
      glReadPixels(0, 0, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, pixel);
      out << " red readback=" << int(pixel[0]) << " error=" << glGetError();
      eglMakeCurrent(d, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    } else
      out << "EGL context failed " << eglGetError();
    if (c)
      eglDestroyContext(d, c);
    if (s)
      eglDestroySurface(d, s);
  } else
    out << "No GLES 3 pbuffer configuration";
  eglTerminate(d);
  return out.str();
}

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
