#!/bin/sh
set -eu
cd "$(dirname "$0")"
out=${MAKO_THREAD_SCRATCH_DIR:?set a private scratch directory}
export TMPDIR="$out"
for app in FORM BOARD PDF LEDGER; do
    swiftc -swift-version 6 -O -warnings-as-errors -module-cache-path "$out/modules" -D "$app" Fixture.swift -o "$out/$app"
done
