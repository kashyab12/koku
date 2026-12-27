#!/bin/sh
# Run only inside a disposable Linux container with Mesa software Vulkan.
set -eu
cd "$(dirname "$0")/../.."
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
export XDG_RUNTIME_DIR="$build"
glslangValidator -V --target-env vulkan1.0 --vn tiles_spv -o "$build/tiles_spv.h" graphics/vulkan/diff.comp
c++ -O2 -std=c++20 -Igraphics -I"$build" -isystem /usr/include/spa-0.2 -isystem /usr/include/libdrm \
    local/capture-router/pipewire.cpp graphics/diff.cpp graphics/vulkan/diff.cpp -ldl -o "$build/test"
"$build/test"
