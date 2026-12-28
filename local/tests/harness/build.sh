#!/bin/sh
set -eu
out=${1:?private absolute output directory}
case "$out" in /*) ;; *) exit 2;; esac
mode=${2:-release}
sh engine/build.sh "$out" "$mode"
case $(uname) in Darwin) shared=-dynamiclib;; Linux) shared=-shared;; *) exit 2;; esac
set -- -O3
if [ "$mode" = sanitize ]; then
    set -- -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all
fi
clang -std=c11 "$@" "$shared" -fPIC engine/fake.c -o "$out/md_fake.so"
set -- "$@" -std=c++20 -pthread -Wall -Wextra -Werror -Iclient \
    "-DKOKU_WORKER=\"$out/worker\"" "-DKOKU_FIXTURE=\"$out/md_fake.so\"" -Iharness
pkg-config --atleast-version=4.6.4 simdjson
clang++ "$@" local/tests/harness/fixture.cpp $(pkg-config --cflags --libs simdjson) -o "$out/koku"
clang++ "$@" local/tests/harness/unit.cpp $(pkg-config --cflags --libs simdjson) -o "$out/unit"
