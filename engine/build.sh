#!/bin/sh
set -eu
out=${1:?usage: sh engine/build.sh OUT_DIR [release|sanitize] [--with-fake]}
mode=${2:-release}
fake=${3:-}
mkdir -p "$out"
out=$(cd "$out" && pwd)
cd "$(dirname "$0")"
cc=${CC:-clang}
cxx=${CXX:-clang++}
case "$mode" in
    release) set -- -O3 ;;
    sanitize) set -- -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all ;;
    *) echo 'Expected release or sanitize' >&2; exit 2 ;;
esac
set -- "$@" -Wall -Wextra -Werror
worker="$out/worker"
"$cc" -std=gnu11 "$@" -c bridge.c -o "$out/bridge.o"
build_fake() {
    if [ "$fake" = --with-fake ]; then
        "$cc" -std=c11 "$@" fake.c -o "$out/md_fake.so"
        "$cc" -std=c11 "$@" -DMD_FAKE_EXACT fake.c -o "$out/md_fake_exact.so"
    fi
}
case "$(uname -s)" in
    Darwin) build_fake "$@" -dynamiclib -fPIC ;;
    Linux) build_fake "$@" -shared -fPIC
           set -- "$@" -pthread -ldl ;;
    MINGW*|MSYS*)
        worker="$out/worker.exe"
        build_fake "$@" -shared -Wl,--export-all-symbols ;;
    *) echo 'Expected macOS, Linux or MSYS2 CLANG64.' >&2; exit 2 ;;
esac
"$cxx" -std=c++20 "$@" worker.cpp "$out/bridge.o" -o "$worker"
