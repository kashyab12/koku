#!/bin/sh
set -eu
p=$(dirname "$0")
out=$MAKO_THREAD_SCRATCH_DIR
clang -Wall -Werror -O2 -dynamiclib "$p/usage.c" -o "$out/usage.dylib"
sh local/macos/variant.sh local/mac-parity/actions.patch
sed '/field.setAccessibilityLabel("Line/a\
    field.isEnabled = i != 0
' bench/Fixture.swift > "$out/Fixture.swift"
swiftc -swift-version 6 -O -warnings-as-errors -module-cache-path "$out/modules" -D LEDGER "$out/Fixture.swift" -o "$out/disabled"
