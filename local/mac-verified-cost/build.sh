#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
out=${MAKO_THREAD_SCRATCH_DIR:?}
export TMPDIR="$out"
python3 -B local/mac-verified-cost/fixture.py > "$out/Grid.swift"
for app in APPKIT HOSTED; do
    swiftc -swift-version 6 -O -warnings-as-errors -module-cache-path "$out/modules" -D LEDGER -D "$app" "$out/Grid.swift" -o "$out/$app"
done
