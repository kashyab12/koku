#!/bin/sh
# Run from the repository root on an ARM64 Docker host.
set -eu
here=local/duel/linux
out=${1:?new output directory}
mkdir "$out"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/duel.XXXXXXXX")
c=
cleanup() {
    if [ -n "$c" ]; then docker rm -f "$c" >/dev/null; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
curl -fsSL https://ziglang.org/download/0.15.2/zig-aarch64-linux-0.15.2.tar.xz -o "$tmp/zig.tar.xz"
. "$here/setup.sh"
. "$here/upload.sh"
. "$here/measure.sh"
python3 -B "$here/report.py" "$out"
