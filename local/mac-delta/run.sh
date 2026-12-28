#!/bin/sh
# Run from a trusted checkout with existing Accessibility access.
set -eu
cd "$(dirname "$0")/../.."
umask 077
: "${MAKO_THREAD_SCRATCH_DIR:?use an absolute private scratch directory}"
mkdir -p "$MAKO_THREAD_SCRATCH_DIR"
out=$(mktemp -d "$MAKO_THREAD_SCRATCH_DIR/delta.XXXXXX")
export MAKO_THREAD_SCRATCH_DIR="$out" TMPDIR="$out" PYTHONPATH="$PWD/bench"
unset MD_AX_TREE_ACTIONS MD_AX_INCREMENTAL
sh platform/macos/test.sh --ax-only
MD_AX_INCREMENTAL=1 python3 -B local/tests/macos/test.py --ax-only
python3 -B local/mac-delta/negative.py
if [ "${1:-}" = --test ]; then exit 0; fi
[ "$(uname -sm)" = "Darwin arm64" ] || exit 2
v=0.86.1-nightly.20261225.51723782266
digest=d70c5ecccaa7e9a51b8410fba67b3a36842373b70c84b6d6440ebbe73cec14d5
curl -qfsSL "https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v$v/cua-driver-rs-$v-darwin-arm64-binary.tar.gz" -o "$out/cua.gz"
echo "$digest  $out/cua.gz" | shasum -a 256 -c -
tar -C "$out" -xzf "$out/cua.gz" cua-driver
sh local/mac-delta/build.sh
echo "Results in $out/pairs.csv"
python3 -B local/mac-delta/study.py "$v" "${1:-40}"
