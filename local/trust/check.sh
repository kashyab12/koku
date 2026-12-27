#!/bin/sh
set -eu
umask 077
here=$(cd "$(dirname "$0")" && pwd -P)
revision=d334dfffa3c7af3ca7ab241e8b064b7808a2372b
base=$(cd "${MAKO_THREAD_SCRATCH_DIR:?use a private scratch directory}" && pwd -P)
out=$(mktemp -d "$base/trust.XXXXXXXX")
trap 'rm -rf "$out"' EXIT
export TMPDIR="$out" CLANG_MODULE_CACHE_PATH="$out/modules"
# The pins describe the original tree even if the caller has newer edits.
git archive --output="$out/source.tar" "$revision" engine include platform/macos
tar -xf "$out/source.tar" -C "$out"
cd "$out"
clang --version | head -1
node --version
for pass in a b; do
  sh engine/build.sh "$out/$pass"
  MAKO_THREAD_SCRATCH_DIR="$out/$pass" sh platform/macos/build.sh
  clang -std=c11 -Wall -Wextra -Werror -O3 -dynamiclib -fPIC \
    -install_name @rpath/adapter.dylib engine/fake.c -o "$out/$pass/fake.dylib"
done
node "$here/test.mjs" "$out" "$revision"
