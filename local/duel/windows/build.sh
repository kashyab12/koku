#!/bin/bash
# Run from a fresh output directory with an absolute path to the driver root.
set -eu
r=${1:?driver root}
w=$r/local/duel/windows
test "$(zig version)" = 0.15.2
target=x86_64-windows-gnu
mkdir bin
zig cc -target "$target" -O3 -c "$r/engine/bridge.c" -o bridge.obj
zig c++ -target "$target" -std=c++20 -O3 -c "$r/local/duel/cpp/worker.cpp" -o cpp.obj
zig build-obj -target "$target" -j1 -O ReleaseFast -lc "$r/local/duel/zig/worker.zig" -femit-bin=zig.obj
for lang in cpp zig; do
    zig cc -target "$target" -O3 -s "$lang.obj" bridge.obj -o "bin/$lang.exe"
done
win=$r/platform/windows
zig c++ -target "$target" -std=c++17 -O2 -I"$r/include" -c "$win/driver.cpp" -o driver.obj
zig c++ -target "$target" -O2 -s -shared driver.obj "$win/exports.def" -o bin/md_driver.dll -lole32 -loleaut32 -luser32 -lgdi32
rm bin/driver.lib
cp "$r/experiments/windows-benchmark/bench.cpp" .
sed '/^--- run.mjs/,$d' "$r/local/windows-targeting/fixture.patch" | patch -p0
patch -p0 < "$w/audit.patch"
zig c++ -target "$target" -std=c++17 -I"$r/include" -O2 -s bench.cpp -o bin/bench.exe -luser32 -lpsapi
cp "$w/run.mjs" bin/
