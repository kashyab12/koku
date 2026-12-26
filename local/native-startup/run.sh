#!/bin/sh
# Run from the repository root.
set -eu
[ "${PRIVATE_AX_BENCH:-}" = 1 ] || exit 2
umask 077
p=local/native-startup
out=$(mktemp -d "${MAKO_THREAD_SCRATCH_DIR:?}/b.XXXXXX")
export MAKO_THREAD_SCRATCH_DIR="$out" TMPDIR="$out"
: "${PIN_APP:?supply the pinned, signed CuaDriverLocal.app}"
: "${PIN_SHA256:?supply its trusted binary digest from the installation receipt}"
cp -R "$PIN_APP" "$out/CuaDriverLocal.app"
v=0.86.1-nightly.20261225.51723782266
curl -qfsSL "https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v$v/cua-driver-rs-$v-darwin-arm64-binary.tar.gz" -o "$out/n.gz"
echo "d70c5ecccaa7e9a51b8410fba67b3a36842373b70c84b6d6440ebbe73cec14d5  $out/n.gz" | shasum -a 256 -c -
tar -C "$out" -xzf "$out/n.gz" cua-driver
sh "$p/build.sh"
PYTHONPATH=.:bench:local/mac-parity:local/macos python3 -B "$p/measure.py"
python3 -B "$p/report.py" "$out/startup.csv"
