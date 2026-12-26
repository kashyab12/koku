#!/bin/sh
# Usage: sh check.sh OUT [DRIVER_ROOT] [ReleaseFast|ReleaseSafe]
set -eu
out=${1:?provide a separate output directory}
here=$(cd "$(dirname "$0")" && pwd)
root=${2:-"$here/../../.."}
mode=${3:-ReleaseFast}
cc=${CC:-clang}
zig=${ZIG:-zig}
mkdir -p "$out"
out=$(cd "$out" && pwd)
export ZIG_GLOBAL_CACHE_DIR="$out/global-cache" ZIG_LOCAL_CACHE_DIR="$out/local-cache"
test "$("$zig" version)" = 0.15.2 || { echo "Expected Zig 0.15.2" >&2; exit 1; }
case $(uname -s) in
    Darwin) lib=-dynamiclib ;;
    Linux) lib=-shared ;;
    *) echo "Use the Windows instructions in README.md" >&2; exit 1 ;;
esac
case $mode in
    ReleaseFast) set -- ;;
    ReleaseSafe) set -- -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer ;;
    *) exit 2 ;;
esac
"$zig" fmt --check "$here/worker.zig"
build_object() {
    "$zig" build-obj -O "$mode" -j1 -lc "$@" "$here/worker.zig" -femit-bin="$out/worker.o"
}
if [ -n "${ZIG_TARGET:-}" ]; then
    build_object -target "$ZIG_TARGET"
else
    build_object
fi
"$cc" -std=gnu11 -O3 -Wall -Wextra -Werror -c "$root/engine/bridge.c" -o "$out/bridge.o" "$@"
if [ "$lib" = -shared ]; then set -- "$@" -ldl -pthread; fi
"$cc" "$out/worker.o" "$out/bridge.o" "$@" -o "$out/worker"
"$cc" -std=gnu11 -O3 -Wall -Wextra -Werror -fPIC "$lib" "$root/engine/fake.c" "$@" -o "$out/fake.so"
python3 -B "$root/engine/test_worker.py" "$out/worker" "$out/fake.so"
PYTHONPATH="$root/engine" python3 -B "$here/test_bounds.py" "$out/worker" "$out/fake.so"
