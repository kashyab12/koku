#!/bin/bash
# Run inside an empty disposable output folder. Pass the updated repository root.
set -eu
root=${1:?absolute repo root}
study="$root/local/windows-targeting"
for f in bench.cpp build.sh run.mjs measure.cmd; do
    cp "$root/experiments/windows-benchmark/$f" .
done
cp "$study/"*.cmd .
patch -p0 < "$study/fixture.patch"
mkdir -p src/platform/windows
cp -R "$root/include" src/
cp "$root"/platform/windows/{driver.cpp,policy.hpp,exports.def} src/platform/windows/
cp src/platform/windows/driver.cpp driver.cpp
git -C "$root" show 5288d77:platform/windows/driver.cpp > src/platform/windows/driver.cpp
for variant in base fixed snapshot; do
    if [ "$variant" = snapshot ]; then patch -p0 < "$study/snapshot.patch"; fi
    if [ "$variant" != base ]; then cp driver.cpp src/platform/windows/; fi
    sh build.sh "$PWD/src"
    mv md_driver.dll "$variant.dll"
done
