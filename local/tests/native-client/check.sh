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
for name in parity tests; do
    "${CXX:-clang++}" -std=c++20 -pthread "$@" -Iclient "local/tests/native-client/$name.cpp" -o "$out/$name"
done
cd "$out"
./parity
./tests
# Golden v1 bytes from local/native-cu-client/release.txt
shasum -a 256 -c <<'HASH'
9addf718fd49fad20ee16e900df44690f6b436bc62a5377bd24563ae93ccaa90  cpp.in
0d58961186aac29e22c83a920d0232055a60e6303228db9d324987f987277a74  cpp.out
HASH
