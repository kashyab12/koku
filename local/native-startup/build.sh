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
clang -Wall -Werror -O2 -dynamiclib local/mac-parity/usage.c -o "$out/usage.dylib"
sed '/field.setAccessibilityLabel("Line/a\
    field.isEnabled = i != 0
' bench/Fixture.swift > "$out/Fixture.swift"
swiftc -swift-version 6 -O -warnings-as-errors -module-cache-path "$out/modules" -D LEDGER "$out/Fixture.swift" -o "$out/disabled"
for f in disabled worker usage.dylib libmd_driver.dylib; do
    codesign --verify --strict "$out/$f"
done
