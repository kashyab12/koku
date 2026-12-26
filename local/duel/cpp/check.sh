#!/bin/sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=${DRIVER_ROOT:-"$here/../../.."}
out=${1:?usage: sh check.sh OUTPUT_DIRECTORY [release|sanitize]}
mkdir -p "$out"
out=$(cd "$out" && pwd)
cd "$root"
cc=${CC:-clang}
cxx=${CXX:-clang++}
mode=${2:-release}
case "$mode" in
    release) set -- -O3 ;;
    sanitize) set -- -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all ;;
    *) echo 'Expected release or sanitize' >&2; exit 2 ;;
esac
set -- "$@" -Wall -Wextra -Werror
"$cc" -std=gnu11 "$@" -c engine/bridge.c -o "$out/bridge.o"
case "$(uname -s)" in
    Darwin) "$cc" -std=c11 "$@" -dynamiclib engine/fake.c -o "$out/fake.so" ;;
    Linux) "$cc" -std=c11 "$@" -shared -fPIC engine/fake.c -o "$out/fake.so"
           set -- "$@" -pthread -ldl ;;
    *) echo 'See README.md for Windows.' >&2; exit 2 ;;
esac
"$cxx" -std=c++20 "$here/worker.cpp" "$out/bridge.o" "$@" -o "$out/worker"
python3 -B engine/test_worker.py "$out/worker" "$out/fake.so"
python3 -B "$here/test_bounds.py" "$out/worker" "$out/fake.so"
