#include "vulkan/probe.h"
#include <iostream>

// Use a local Lavapipe ICD. No custom libraries are loaded by this test.
int main() {
  auto lib = dlopen("libvulkan.so.1", RTLD_NOW);
  if (!lib) return 2;
  auto report = runVulkan(lib, false);
  std::cout << report << '\n';
  if (report.find("grid=PASS mismatches=0/4096") == std::string::npos) return 1;
  auto fallback = runVulkan(lib, true);
  std::cout << fallback << '\n';
  if (fallback.find("FAIL Turnip not confirmed") == std::string::npos ||
      fallback.find("grid=PASS") != std::string::npos) return 1;
  return 0;
}
