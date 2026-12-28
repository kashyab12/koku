#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
build=$(mktemp -d "${TMPDIR:-/tmp}/metal-sessions.XXXXXXXX")
trap 'rm -rf "$build"' EXIT
"${CXX:-c++}" -std=c++20 -Wall -Wextra -Werror -O3 -Igraphics -fobjc-arc \
    graphics/diff.cpp graphics/metal.mm local/tests/metal-sessions/check.cpp \
    -framework Foundation -framework Metal -o "$build/check"
"$build/check"
