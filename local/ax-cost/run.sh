#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
[ "$(uname -sm)" = "Darwin arm64" ] || exit 2
umask 077
out=$(mktemp -d "${MAKO_THREAD_SCRATCH_DIR:?set private absolute scratch path}/a.XXXXXX")
export MAKO_THREAD_SCRATCH_DIR="$out" TMPDIR="$out"
echo "Results in $out"
base=bbc4f63da9436ee5bcc4afcead56aa49c8d2fb52
v=0.86.1-nightly.20261225.51723782266
digest=d70c5ecccaa7e9a51b8410fba67b3a36842373b70c84b6d6440ebbe73cec14d5
git archive "$base" platform/macos include/md_driver.h > "$out/base.tar"
mkdir "$out/base"
tar -C "$out/base" -xf "$out/base.tar"
MAKO_THREAD_SCRATCH_DIR="$out/base" sh "$out/base/platform/macos/build.sh"
sh engine/build.sh "$out"
unset MD_AX_TREE_ACTIONS
sh platform/macos/test.sh --ax-only
export PYTHONPATH=.:bench:local/mac-cpp
python3 -B local/ax-cost/test.py
clang -Wall -Werror -O2 -dynamiclib local/mac-parity/usage.c -o "$out/usage.dylib"
python3 -B local/ax-cost/fixture.py > "$out/Ledger.swift"
swiftc -swift-version 6 -O -warnings-as-errors -module-cache-path "$out/modules" -D LEDGER "$out/Ledger.swift" -o "$out/ledger"
curl -fsSL "https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v$v/cua-driver-rs-$v-darwin-arm64-binary.tar.gz" -o "$out/cua.gz"
echo "$digest  $out/cua.gz" | shasum -a 256 -c -
tar -C "$out" -xzf "$out/cua.gz"
python3 -B local/ax-cost/compare.py "$v"
python3 -B local/ax-cost/report.py "$out/reads.csv"
