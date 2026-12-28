#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
mode=${1:-release}
case "$mode" in
    release) set -- -O3 ;;
    sanitize) set -- -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all ;;
    *) exit 2 ;;
esac
case $(uname -s) in
    Darwin) shared=-dynamiclib ;;
    Linux) shared=-shared ;;
    *) exit 2 ;;
esac
sh engine/build.sh "$out" "$mode"
set -- "$@" -Wall -Wextra -Werror
"${CC:-clang}" -std=c11 "$@" "$shared" -fPIC engine/fake.c -o "$out/md_fake.so"
"${CXX:-clang++}" -std=c++20 -pthread "$@" -Iclient local/tests/session/tests.cpp -o "$out/tests"
"$out/tests" "$out"
