#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
base=${DRIVER:-.}
build=$(mktemp -d "${TMPDIR:-/tmp}/stream.XXXXXXXX")
trap 'rm -rf "$build"' EXIT
clang++ -std=c++20 -O3 -Wall -Wextra -Werror -fobjc-arc -mmacosx-version-min=14.4 \
  -Igraphics -I"$base/graphics" "$base/graphics/diff.cpp" "$base/graphics/metal_surface.mm" \
  graphics/window_stream.mm local/metal-stream/test.mm \
  -framework QuartzCore -framework Metal -framework AppKit -framework CoreVideo -framework CoreMedia \
  -framework ScreenCaptureKit -framework CoreGraphics -o "$build/test"
if [ "$#" -eq 1 ] && [ "$1" = --pairs ]; then
  for mode in stream shot shot stream stream shot; do
    "$build/test" "--$mode"
  done
else
  "$build/test" "$@"
fi
