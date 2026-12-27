#!/bin/sh
set -eu
out=${1:?usage: sh engine/build_linux_exact.sh OUT_DIR [--fixture]}
mkdir -p "$out"
out=$(cd "$out" && pwd)
cd "$(dirname "$0")/.."
build() {
    cc -std=c11 -Wall -Wextra -Werror -O2 -Iinclude -Iplatform/linux -fPIC -shared "$@" \
       $(pkg-config --cflags atspi-2) \
       $(pkg-config --cflags --libs gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms) \
       -Wl,-z,defs
}
# Without independent mapping the general adapter must lack command 8.
build platform/linux/driver.c platform/linux/x11.c -o "$out/md_linux_exact.so"
case "${2:-}" in
    '') exit 0 ;;
    --fixture) ;;
    *) exit 2 ;;
esac
patch --batch --fuzz=0 -o "$out/fixture-driver.c" platform/linux/driver.c <engine/linux_fixture.patch
build -DMD_COOPERATING_FIXTURE "$out/fixture-driver.c" engine/linux_exact.c -o "$out/md_fixture_only.so"
cc -Wall -Wextra -Werror engine/exact_fixture.c $(pkg-config --cflags --libs gtk+-3.0 x11) -o "$out/fixture"
