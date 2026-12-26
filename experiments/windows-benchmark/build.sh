#!/bin/sh
set -eu
root=${1:?pass driver repository root}
cxx=x86_64-w64-mingw32-g++
set -- -std=c++17 -O2 -Wall -Wextra -Werror -static -I"$root/include"
win="$root/platform/windows"
"$cxx" "$@" -shared "$win/driver.cpp" "$win/exports.def" -o md_driver.dll \
  -Wl,--out-implib,md_driver.a -lole32 -loleaut32 -luser32 -lgdi32
"$cxx" "$@" bench.cpp md_driver.a -o bench.exe -luser32
