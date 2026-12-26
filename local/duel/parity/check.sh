#!/bin/sh
set -eu
# Run from the driver root. Keep compiler outputs outside the checkout.
here=$(cd "$(dirname "$0")" && pwd)
out=$(mktemp -d "${TMPDIR:-/tmp}/parity.XXXXXXXX")
trap 'rm -rf "$out"' EXIT
out=$(cd "$out" && pwd)
export ZIG_GLOBAL_CACHE_DIR="$out/global" ZIG_LOCAL_CACHE_DIR="$out/cache"
export MACOSX_DEPLOYMENT_TARGET=15.0
blood=${BLOOD:-blood}
zig=${ZIG:-zig}
test "$(uname -sm)" = "Darwin arm64"
test "$("$zig" version)" = 0.15.2
sw_vers -productVersion
uname -m
clang --version | head -1
ld -v 2>&1 | head -1
python3 --version
"$blood" --version
"$zig" version
shasum -a 256 engine/bridge.c engine/fake.c engine/worker.blood engine/package.blood include/md_driver.h local/duel/cpp/worker.cpp local/duel/zig/worker.zig
clang -std=gnu11 -O3 -c engine/bridge.c -o "$out/bridge.o"
clang -std=c11 -O3 -dynamiclib engine/fake.c -o "$out/fake.dylib"
cp engine/worker.blood "$out/"
sed 's/c_sources: \["bridge.c"\]/libs: ["mwbridge"]/' engine/package.blood > "$out/package.blood"
(
    cd "$out"
    ar rcs libmwbridge.a bridge.o
    LIBRARY_PATH="$out" "$blood" build --release -o "$out/reference" >&2
)
clang++ -std=c++20 -O3 -c local/duel/cpp/worker.cpp -o "$out/cpp.o"
clang "$out/cpp.o" "$out/bridge.o" -o "$out/cpp"
for mode in ReleaseFast ReleaseSafe; do
    "$zig" build-obj -j1 -lc -target aarch64-macos.15.0 -O "$mode" local/duel/zig/worker.zig -femit-bin="$out/$mode.o"
    clang "$out/$mode.o" "$out/bridge.o" -o "$out/$mode"
done
cd "$out"
wc -c bridge.o fake.dylib reference cpp ReleaseFast ReleaseSafe
python3 -B "$here/parity.py"
