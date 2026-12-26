#!/bin/sh
# From repository root. Build in an empty, private scratch directory.
set -eu
umask 077
out=${MAKO_THREAD_SCRATCH_DIR:?}
[ "$(uname -sm)" = "Darwin arm64" ]
mkdir -p "$out"
export TMPDIR="$out" HOME="$out" CLANG_MODULE_CACHE_PATH="$out/modules"
sh engine/build.sh "$out"
sh platform/macos/build.sh
sh local/mac-parity/extra.sh
for f in disabled worker usage.dylib libmd_driver.dylib; do
    codesign --verify --strict "$out/$f"
done
