#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
build=$(mktemp -d "${TMPDIR:-/tmp}/resident.XXXXXXXX")
trap 'rm -rf "$build"' EXIT
clang++ "$@" -std=c++20 -Wall -Wextra -Werror -O3 -fobjc-arc -Igraphics \
    graphics/diff.cpp local/metal-routing-validation/test.mm \
    -framework Metal -framework CoreVideo -framework CoreMedia -framework Foundation \
    -o "$build/test"
"$build/test"
