#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
mode=${1:-release}
case "$mode" in
    release) set -- -O3 ;;
    thread) set -- -O3 ;;
    sanitize) set -- -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all ;;
    *) exit 2 ;;
esac
case $(uname -s) in
    Darwin) shared=-dynamiclib ;;
    Linux) shared=-shared ;;
    *) exit 2 ;;
esac
worker_mode=$mode
if [ "$mode" = thread ]; then worker_mode=release; fi
sh engine/build.sh "$out" "$worker_mode"
set -- "$@" -Wall -Wextra -Werror
"${CC:-clang}" -std=c11 "$@" "$shared" -fPIC engine/fake.c -o "$out/md_fake.so"
if [ "$mode" = thread ]; then set -- -O1 -g -fno-omit-frame-pointer -fsanitize=thread -Wall -Wextra -Werror; fi
"${CXX:-clang++}" -std=c++20 -pthread "$@" -Iclient local/tests/session-pool/tests.cpp -o "$out/tests"
"$out/tests" "$out"
