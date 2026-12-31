#include "gles.h"
#include <fstream>
#include <iostream>
#include <cstring>

int main(int argc, char **argv) {
  if (argc != 2 && argc != 4) return 2;
  std::ifstream input(argv[1], std::ios::binary);
  char data[sizeof(blocks)];
  if (!input.read(data, sizeof(data)) || input.peek() != EOF ||
      std::memcmp(data, blocks, sizeof(data))) {
    std::cerr << "ETC2 fixture differs from the Android probe\n";
    return 1;
  }
  std::string vertex, fragment;
  if (argc == 4) {
    std::ifstream vs(argv[2]), fs(argv[3]);
    if (!vs || !fs) return 2;
    vertex.assign(std::istreambuf_iterator<char>(vs), {});
    fragment.assign(std::istreambuf_iterator<char>(fs), {});
  }
  auto result = argc == 4 ? gles(vertex.c_str(), fragment.c_str()) : gles();
  std::cout << result << '\n';
  return result.ends_with("red readback=255 error=0 ETC2 BGRA=32/32 passed") ? 0 : 1;
}
