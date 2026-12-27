#!/bin/sh
# Run once from an empty scratch directory, with LLVM-MinGW on PATH.
set -eu
root=${1:?absolute driver root}
here="$root/local/win-action-cost"
win="$root/platform/windows"
sh "$root/local/windows-query/prepare.sh" "$root"
sh "$root/local/windows-delta/prepare.sh" "$root"
mkdir stock engine
ln -s "$root/include" include
cp "$root/engine/bridge.c" "$root/engine/bridge.h" "$root/engine/worker.cpp" engine/
cp engine/* stock/
patch -p0 < "$here/worker.patch"
mv engine paired
cp "$win/driver.cpp" .
patch -p0 < "$here/action.patch"
cc=x86_64-w64-mingw32-gcc
cxx=x86_64-w64-mingw32-g++
"$cc" -O3 -c paired/bridge.c -o pair.o
"$cxx" -std=c++20 -O3 -static -s paired/worker.cpp pair.o -o paired.exe
set -- -std=c++17 -O2 -Wall -Wextra -Werror -static -I"$root/include"
"$cxx" "$@" -I"$win" -DMD_UIA8 -DMD_UIA_NO_AUTOFOCUS -DMD_UIA_CACHE -DMD_UIA_SUBTREE \
    -DMD_UIA_DELTA -DMD_UIA_ACTION -shared driver.cpp "$win/exports.def" \
    -lole32 -loleaut32 -luser32 -lgdi32 -o action.dll
python3 "$here/prepare.py"
"$cxx" "$@" bench.cpp md_driver.a -o bench.exe -luser32 -lpsapi
zip -q act.zip bench.exe worker.exe paired.exe legacy.dll delta.dll action.dll legacy-count.dll \
    delta-count.dll *.mjs *.cs *.cmd
python3 "$here/instrument.py"
python3 "$here/focus.py"
sh "$here/diagnostics.sh" "$root"
