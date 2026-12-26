#!/bin/sh
set -eu
p=$(dirname "$0")
out=$MAKO_THREAD_SCRATCH_DIR
clang -Wall -Werror -O2 -dynamiclib "$p/usage.c" -o "$out/usage.dylib"
src=$out/variant/platform/macos
mkdir -p "$src"
ln -s "$PWD/include" "$out/variant/include"
for file in build.sh Capture.m Input.m Native.h; do
    ln -s "$PWD/platform/macos/$file" "$src/$file"
done
patch -s -o "$src/Driver.m" platform/macos/Driver.m < "$p/actions.patch"
MAKO_THREAD_SCRATCH_DIR="$out/variant" sh "$src/build.sh"
sed '/field.setAccessibilityLabel("Line/a\
    field.isEnabled = i != 0
' bench/Fixture.swift > "$out/Fixture.swift"
swiftc -swift-version 6 -O -warnings-as-errors -module-cache-path "$out/modules" -D LEDGER "$out/Fixture.swift" -o "$out/disabled"
