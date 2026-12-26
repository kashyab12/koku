#!/bin/sh
# Run in an empty directory. Supply the driver root and cross-built worker.
set -eu
root=${1:?absolute driver root}
worker=${2:?absolute worker.exe path}
tests="$root/local/windows-cpp"
bench="$root/experiments/windows-benchmark"
prior="$root/local/windows-targeting"
win="$root/platform/windows"
for f in bench.cpp build.sh run.mjs measure.cmd; do cp "$bench/$f" .; done
cp "$prior/session.cmd" "$tests/worker.mjs" "$tests/check.cmd" .
cp "$worker" worker.exe
patch -p0 < "$prior/fixture.patch"
patch -p0 < "$tests/cases.patch"
sh build.sh "$root"
mv md_driver.dll legacy.dll
x86_64-w64-mingw32-g++ -std=c++17 -O2 -Wall -Wextra -Werror -static -I"$root/include" \
    -DMD_UIA8=1 -shared "$win/driver.cpp" "$win/exports.def" -o md_driver.dll \
    -lole32 -loleaut32 -luser32 -lgdi32
mv md_driver.dll modern.dll
