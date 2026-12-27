#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
[ "$(uname -sm)" = "Darwin arm64" ] || exit 2
umask 077
: "${MAKO_THREAD_SCRATCH_DIR:?set a private scratch directory}"
mkdir -p "$MAKO_THREAD_SCRATCH_DIR"
out=$(mktemp -d "$MAKO_THREAD_SCRATCH_DIR/window.XXXXXX")
export MAKO_THREAD_SCRATCH_DIR="$out" TMPDIR="$out"
unset MD_AX_TREE_ACTIONS MD_AX_INCREMENTAL
sh engine/build.sh "$out"
sh platform/macos/build.sh
sh local/ax-window-state/build.sh
sh local/mac-verified-cost/lab.sh
export PYTHONPATH=.:bench:local/mac-cpp:local/mac-verified-cost
python3 -B local/ax-window-state/test.py
if [ "${1:-}" = --test ]; then exit 0; fi
v=0.86.1-nightly.20261225.51723782266
digest=d70c5ecccaa7e9a51b8410fba67b3a36842373b70c84b6d6440ebbe73cec14d5
curl -qfsSL "https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v$v/cua-driver-rs-$v-darwin-arm64-binary.tar.gz" -o "$out/cua.gz"
echo "$digest  $out/cua.gz" | shasum -a 256 -c -
tar -C "$out" -xzf "$out/cua.gz" cua-driver
clang -Wall -Werror -O2 -dynamiclib local/mac-parity/usage.c -o "$out/usage.dylib"
sh local/mac-verified-cost/build.sh
python3 -B local/ax-window-state/pilot.py "$v" 8 immediate.csv immediate
python3 -B local/ax-window-state/pilot.py "$v" 20 settled.csv settled
python3 -B local/ax-window-state/report.py "$out"
echo "Results in $out"
