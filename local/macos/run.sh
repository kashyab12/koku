#!/bin/sh
# Run from a trusted checkout with pre-existing AX access.
set -eu
cd "$(dirname "$0")/../.."
[ "$(uname -sm)" = "Darwin arm64" ] || exit 2
: "${MAKO_THREAD_SCRATCH_DIR:?set an absolute private scratch directory}"
: "${BLOOD:=$HOME/.blood/bin/blood}"
v=0.86.1-nightly.20261225.51723782266
digest=d70c5ecccaa7e9a51b8410fba67b3a36842373b70c84b6d6440ebbe73cec14d5
umask 077
mkdir -p "$MAKO_THREAD_SCRATCH_DIR"
out=$(mktemp -d "$MAKO_THREAD_SCRATCH_DIR/m.XXXXXX")
export MAKO_THREAD_SCRATCH_DIR="$out" TMPDIR="$out"
curl -fsSL "https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v$v/cua-driver-rs-$v-darwin-arm64-binary.tar.gz" -o "$out/cua.gz"
echo "$digest  $out/cua.gz" | shasum -a 256 -c -
tar -C "$out" -xzf "$out/cua.gz"
(cd engine && "$BLOOD" build --release -o "$out/worker")
sh platform/macos/build.sh
sh local/macos/batch.sh
for app in FORM LEDGER UNICODE; do
    swiftc -swift-version 6 -O -warnings-as-errors -module-cache-path "$out/modules" -D "$app" bench/Fixture.swift -o "$out/$app"
done
echo "Results in $out"
PYTHONPATH=.:bench python3 -B local/macos/suite.py "$v" "${1:-30}"
PYTHONPATH=.:bench python3 -B local/macos/echo.py
python3 -B local/macos/summary.py "$out/detail.csv"
