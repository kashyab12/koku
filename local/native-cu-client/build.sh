#!/bin/sh
set -eu
out=${1:?private output directory}
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out"
out=$(cd "$out" && pwd)
cd "$here"
case $(uname -s) in
    Darwin) shared=-dynamiclib ;;
    Linux) shared=-shared ;;
    *) exit 2 ;;
esac
mode=${2:-release}
case "$mode" in
    release) set -- -O3 ;;
    sanitize) set -- -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all ;;
    *) exit 2 ;;
esac
set -- "$@" -Wall -Wextra -Werror
sh ../../engine/build.sh "$out" "$mode"
"${CC:-clang}" -std=c11 "$@" "$shared" -fPIC ../../engine/fake.c -o "$out/md_fake.so"
"${CXX:-clang++}" -std=c++20 "$@" demo.cpp -o "$out/demo"
"${CXX:-clang++}" -std=c++20 "$@" tests.cpp -o "$out/tests"
