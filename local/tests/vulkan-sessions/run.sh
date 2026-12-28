#!/bin/sh
set -eu
cd "$(dirname "$0")"
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
graphics=../../../graphics
glslangValidator -V --target-env vulkan1.0 --vn tiles_spv -o "$build/tiles_spv.h" "$graphics/vulkan/diff.comp"
compile() {
    "${CXX:-c++}" -std=c++20 -O2 -pthread -I"$build" -I"$graphics" "$@"
}
compile -c "$graphics/diff.cpp" -o "$build/cpu.o"
compile -c "$graphics/vulkan/diff.cpp" -o "$build/vk.o"
compile check.cpp "$build/cpu.o" "$build/vk.o" -ldl -o "$build/check"
compile faults.cpp "$build/cpu.o" "$build/vk.o" -Wl,--wrap=dlsym -ldl -o "$build/faults"
"$build/check"
"$build/faults"
