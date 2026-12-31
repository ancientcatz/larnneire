#pragma once
#include <EGL/egl.h>
#include <GLES3/gl3.h>
#include <sstream>
#include <string>

// Two ETC2 RGBA8 blocks from donor-texture.py, checked by the host test.
static constexpr unsigned char blocks[] = {
    255,0,0,0,0,0,0,0,248,0,0,2,0,0,0,0,
    255,0,0,0,0,0,0,0,0,0,248,2,0,0,0,0
};

// Runs in a dedicated pbuffer context destroyed immediately after the test.
static std::string checkTexture(const char *quadVertex, const char *quadFragment) {
  const char *vertex = R"(#version 300 es
out highp vec2 uv;
void main() {
  uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
  gl_Position = vec4(uv * 2.0 - 1.0, 0.0, 1.0);
})";
  const char *fragment = R"(#version 300 es
precision highp float;
in highp vec2 uv;
uniform sampler2D source;
out vec4 color;
void main() { color = texture(source, uv).bgra; }
)";
  if (quadVertex) {
    vertex = quadVertex;
    fragment = quadFragment;
  }
  GLuint program = glCreateProgram();
  GLint ok = 0;
  char log[512] = {};
  for (GLenum stage : {GL_VERTEX_SHADER, GL_FRAGMENT_SHADER}) {
    GLuint shader = glCreateShader(stage);
    const char *src = stage == GL_VERTEX_SHADER ? vertex : fragment;
    glShaderSource(shader, 1, &src, nullptr);
    glCompileShader(shader);
    glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
    if (!ok) {
      glGetShaderInfoLog(shader, sizeof(log), nullptr, log);
      return std::string("compile failed ") + log;
    }
    glAttachShader(program, shader);
    glDeleteShader(shader);
  }
  glLinkProgram(program);
  glGetProgramiv(program, GL_LINK_STATUS, &ok);
  if (!ok) {
    glGetProgramInfoLog(program, sizeof(log), nullptr, log);
    return std::string("link failed ") + log;
  }
  glUseProgram(program);
  GLint sampler = glGetUniformLocation(program, quadVertex ? "_MainTex" : "source");
  if (sampler < 0) return "sampler missing";
  glUniform1i(sampler, 0);
  if (quadVertex) {
    // The synthetic blit uses identical unit-square positions and texture coordinates.
    const GLfloat quad[] = {0,0, 1,0, 0,1, 1,1};
    GLuint buffer;
    glGenBuffers(1, &buffer);
    glBindBuffer(GL_ARRAY_BUFFER, buffer);
    glBufferData(GL_ARRAY_BUFFER, sizeof(quad), quad, GL_STATIC_DRAW);
    for (GLuint location : {0u, 4u}) {
      glEnableVertexAttribArray(location);
      glVertexAttribPointer(location, 2, GL_FLOAT, GL_FALSE, 0, nullptr);
    }
  }
  GLuint texture;
  glGenTextures(1, &texture);
  glBindTexture(GL_TEXTURE_2D, texture);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
  glCompressedTexImage2D(GL_TEXTURE_2D, 0, GL_COMPRESSED_RGBA8_ETC2_EAC,
                         8, 4, 0, sizeof(blocks), blocks);
  if (auto error = glGetError())
    return "upload error " + std::to_string(error);
  glViewport(0, 0, 8, 4);
  glDrawArrays(quadVertex ? GL_TRIANGLE_STRIP : GL_TRIANGLES, 0, quadVertex ? 4 : 3);
  unsigned char pixels[32][4] = {};
  glReadPixels(0, 0, 8, 4, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
  if (auto error = glGetError())
    return "render error " + std::to_string(error);
  for (int i = 0; i < 32; ++i) {
    auto &c = pixels[i];
    bool blue = i % 8 < 4;
    if (c[3] < 240 || c[1] > 24 || c[blue ? 2 : 0] < 230 || c[blue ? 0 : 2] > 24)
      return "mismatch at pixel " + std::to_string(i);
  }
  return "32/32 passed";
}

static std::string gles(const char *vs = nullptr, const char *fs = nullptr) {
  EGLDisplay d = eglGetDisplay(EGL_DEFAULT_DISPLAY);
  if (!eglInitialize(d, nullptr, nullptr))
    return "eglInitialize failed";
  EGLint a[] = {EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RENDERABLE_TYPE,
                EGL_OPENGL_ES3_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8,
                EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_NONE};
  EGLint size[] = {EGL_WIDTH, 8, EGL_HEIGHT, 4, EGL_NONE};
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
      out << " ETC2 BGRA=" << checkTexture(vs, fs);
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
