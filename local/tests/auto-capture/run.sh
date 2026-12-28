#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
tests=local/tests/auto-capture
build=$(mktemp -d "${TMPDIR:-/tmp}/auto-capture.XXXXXXXX")
trap 'rm -rf "$build"' EXIT
set -- -std=c++20 -Wall -Wextra -Werror -Igraphics
"${CXX:-c++}" "$@" -fsyntax-only "$tests/windows.cpp"
"${CXX:-c++}" "$@" graphics/diff.cpp local/capture-router/check.cpp -o "$build/router"
"$build/router"
case "$(uname -s)" in
Darwin)
    clang++ "$@" -fobjc-arc -mmacosx-version-min=14.4 graphics/diff.cpp graphics/metal_surface.mm \
        graphics/window_stream.mm "$tests/metal.mm" -framework Metal -framework CoreVideo \
        -framework CoreMedia -framework ScreenCaptureKit -framework Foundation -framework CoreGraphics \
        -o "$build/metal"
    "$build/metal"
    ;;
Linux)
    unset DISPLAY WAYLAND_DISPLAY WAYLAND_SOCKET XAUTHORITY
    export XDG_SESSION_TYPE=x11 XDG_RUNTIME_DIR="$build"
    set -- "$@" graphics/linux/window.cpp graphics/diff.cpp "$tests/x11.cpp" \
        -lxcb -lxcb-composite -lxcb-damage
    "${CXX:-c++}" "$@" -o "$build/fake"
    xvfb-run -a -s '-nolisten tcp -screen 0 320x240x24' "$build/fake"
    glslangValidator -V --target-env vulkan1.0 --vn tiles_spv -o "$build/tiles_spv.h" graphics/vulkan/diff.comp
    "${CXX:-c++}" "$@" -DREAL_VULKAN -I"$build" graphics/vulkan/diff.cpp \
        -Wno-missing-field-initializers -ldl -o "$build/real"
    VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null \
        xvfb-run -a -s '-nolisten tcp -screen 0 320x240x24' "$build/real"
    ;;
esac
