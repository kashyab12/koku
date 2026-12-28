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
awk '/^```cpp/{p=1;next}/^```/{p=0}p' client/workflow.md > "$out/example.cpp"
cat >> "$out/example.cpp" <<'CPP'
#include "pipes.hpp"
using Pool = native_cu::SessionPool<native_cu::workflow::Bounded<native_cu::Pipes>, 1>;
auto example(Pool& pool, const Pool::Handle& h, const std::atomic_bool& stop) {
    return save_draft(pool, 7, h, 42, 43, stop);
}
CPP
"${CXX:-clang++}" -std=c++20 "$@" -Iclient -fsyntax-only "$out/example.cpp"
for name in tests bench; do
    "${CXX:-clang++}" -std=c++20 -pthread "$@" -Iclient local/tests/workflow/$name.cpp -o "$out/$name"
    "$out/$name" "$out"
done
