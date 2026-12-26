#!/bin/sh
# Opt in on an isolated Apple silicon Mac with existing Accessibility access.
set -eu
cd "$(dirname "$0")/../.."
[ "$(uname -sm)" = "Darwin arm64" ] || exit 2
: "${MAKO_THREAD_SCRATCH_DIR:?set an absolute private scratch directory}"
umask 077
out=$(mktemp -d "$MAKO_THREAD_SCRATCH_DIR/m.XXXXXX")
export MAKO_THREAD_SCRATCH_DIR="$out" TMPDIR="$out"
v=0.86.1-nightly.20261225.51723782266
digest=d70c5ecccaa7e9a51b8410fba67b3a36842373b70c84b6d6440ebbe73cec14d5
base=f803dcee07f77670885789136c55a82be4f05cb3
echo "Results in $out"
git archive "$base" platform/macos include/md_driver.h bench/Fixture.swift bench/adapters.py bench/run.py > "$out/base.tar"
mkdir "$out/base"
tar -C "$out/base" -xf "$out/base.tar"
MAKO_THREAD_SCRATCH_DIR="$out/base" sh "$out/base/platform/macos/build.sh"
sh engine/build.sh "$out"
sh platform/macos/build.sh
clang -Wall -Werror -O2 -dynamiclib local/mac-parity/usage.c -o "$out/usage.dylib"
clang -fobjc-arc -Wall -Werror -framework AppKit platform/macos/Fixture.m -o "$out/lab"
sed '/field.setAccessibilityLabel("Line/a\
    field.isEnabled = i != 0
' "$out/base/bench/Fixture.swift" > "$out/Fixture.swift"
swiftc -swift-version 6 -O -warnings-as-errors -module-cache-path "$out/modules" -D LEDGER "$out/Fixture.swift" -o "$out/disabled"
curl -fsSL "https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v$v/cua-driver-rs-$v-darwin-arm64-binary.tar.gz" -o "$out/cua.gz"
echo "$digest  $out/cua.gz" | shasum -a 256 -c -
tar -C "$out" -xzf "$out/cua.gz"
PYTHONPATH=".:$out/base/bench" python3 -B local/mac-cpp/parity.py "$v"
python3 -B local/mac-cpp/report.py "$out"
