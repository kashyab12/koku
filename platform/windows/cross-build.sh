#!/bin/sh
# LLVM-MinGW UCRT on PATH. Keep both architectures outside the source tree.
set -eu
out=${1:?Pass an absolute output directory}
case "$out" in /*) ;; *) exit 2;; esac
cd "$(dirname "$0")"
for arch in x86_64 aarch64; do
 dir="$out/$arch"
 mkdir -p "$dir"
 cxx="$arch-w64-mingw32-g++"
 set -- -std=c++17 -O2 -Wall -Wextra -Werror -static -I../../include
 "$cxx" "$@" -shared driver.cpp exports.def -o "$dir/md_driver.dll" \
   -Wl,--out-implib,"$dir/md_driver.a" -lole32 -loleaut32 -luser32 -lgdi32
 "$cxx" "$@" fixture.cpp "$dir/md_driver.a" -o "$dir/fixture.exe" -luser32
 "$cxx" "$@" policy_test.cpp -o "$dir/policy_test.exe"
 file "$dir/md_driver.dll" "$dir/fixture.exe" "$dir/policy_test.exe"
 llvm-objdump -p "$dir/md_driver.dll" | grep -E 'DLL Name:| md_'
done
