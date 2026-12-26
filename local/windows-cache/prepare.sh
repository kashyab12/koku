#!/bin/sh
# Use a new empty directory and LLVM-MinGW UCRT on PATH.
set -eu
root=${1:?absolute driver root}
here="$root/local/windows-cache"
win="$root/platform/windows"
cc=x86_64-w64-mingw32-gcc
cxx=x86_64-w64-mingw32-g++
"$cc" -O3 -c "$root/engine/bridge.c" -o bridge.o
"$cxx" -std=c++20 -O3 -static -s "$root/engine/worker.cpp" bridge.o -o release.exe
sh "$root/local/windows-cpp/prepare.sh" "$root" "$PWD/release.exe"
cp "$root/local/windows-cpp/summary.py" .
patch -p0 < "$here/checks.patch"
set -- -std=c++17 -O2 -Wall -Wextra -Werror -static -I"$root/include" -I"$win"
"$cxx" "$@" bench.cpp md_driver.a -o bench.exe -luser32 -lpsapi
cp "$here"/*.cmd "$here/Wpf.cs" "$here/race.mjs" .
cp worker.mjs diagnostic.mjs
cp Wpf.cs Proof.cs
sed 's|import("./worker.mjs")|import("./diagnostic.mjs")|' run.mjs > timing.mjs
mkdir race
for name in batch trace race; do
    source="$win/driver.cpp"
    out="$name.dll"
    if [ "$name" != batch ]; then
        cp "$source" "$name.cpp"
        patch -p0 < "$here/$name.patch"
        source="$name.cpp"
    fi
    if [ "$name" = race ]; then out=race/md_driver.dll; fi
    "$cxx" "$@" -DMD_UIA8=1 -DMD_UIA_CACHE=1 -shared "$source" "$win/exports.def" \
        -o md_driver.dll -lole32 -loleaut32 -luser32 -lgdi32
    mv md_driver.dll "$out"
done
zip -q private.zip bench.exe worker.exe *.dll race/md_driver.dll *.mjs *.cs \
    session.cmd measure.cmd exercise.cmd trace.cmd wpf.cmd proof.cmd race.cmd
