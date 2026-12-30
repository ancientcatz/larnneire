cmake_minimum_required(VERSION 3.22)
project(larnneire LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 20)
add_subdirectory("$ENV{TOOLS}/adreno" adreno)
add_library(probe SHARED probe.cpp)
target_link_libraries(probe PRIVATE adrenotools dl log EGL GLESv3)
add_subdirectory(../native/noise noise)

foreach(stage vert frag)
    set(src "${CMAKE_CURRENT_SOURCE_DIR}/vulkan/grid.${stage}")
    set(header "${CMAKE_CURRENT_BINARY_DIR}/grid.${stage}.inc")
    add_custom_command(OUTPUT "${header}"
        COMMAND "$ENV{NDK}/shader-tools/linux-x86_64/glslc" --target-env=vulkan1.1 -mfmt=c "${src}" -o "${header}"
        DEPENDS "${src}" VERBATIM)
    target_sources(probe PRIVATE "${header}")
endforeach()
target_include_directories(probe PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
