#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
build=$(mktemp -d "${TMPDIR:-/tmp}/surface.XXXXXXXX")
trap 'rm -rf "$build"' EXIT
clang++ -std=c++20 -O3 -Wall -Wextra -Werror -fobjc-arc -mmacosx-version-min=14.4 \
  -Igraphics graphics/diff.cpp graphics/metal.mm graphics/metal_surface.mm local/metal-surface/test.mm \
  -framework QuartzCore -framework Metal -framework AppKit -framework CoreVideo -framework CoreMedia \
  -framework ScreenCaptureKit -framework CoreGraphics -o "$build/test"
"$build/test" "$@"
