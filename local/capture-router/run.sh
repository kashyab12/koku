#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
build=$(mktemp -d "${TMPDIR:-/tmp}/router.XXXXXXXX")
trap 'rm -rf "$build"' EXIT
set -- -std=c++20 -O3 -Wall -Wextra -Werror -Igraphics graphics/diff.cpp
"${CXX:-c++}" "$@" local/capture-router/check.cpp -o "$build/check"
"$build/check"
if [ "$(uname -s)" = Darwin ]; then
    clang++ "$@" -fobjc-arc -mmacosx-version-min=14.4 graphics/metal_surface.mm \
        graphics/window_stream.mm local/capture-router/metal.mm -framework Metal \
        -framework CoreVideo -framework CoreMedia -framework ScreenCaptureKit \
        -framework Foundation -framework CoreGraphics -o "$build/metal"
    "$build/metal"
fi
