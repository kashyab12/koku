set -eu
root=$1
win=$root/platform/windows
cc=x86_64-w64-mingw32-gcc
cxx=x86_64-w64-mingw32-g++
for build in paired stock; do
    "$cc" -O3 -c "$build/bridge.c" -o "$build.o"
    "$cxx" -std=c++20 -O3 -static -s "$build/timed.cpp" "$build.o" -o "$build-timed.exe"
done
compile() {
    "$cxx" -std=c++17 -O2 -Wall -Wextra -Werror -static -I"$root/include" -I"$win" \
        -DMD_UIA8 -DMD_UIA_NO_AUTOFOCUS -DMD_UIA_CACHE -DMD_UIA_SUBTREE -DMD_UIA_DELTA -DMD_UIA_ACTION \
        -shared "$1" "$win/exports.def" -lole32 -loleaut32 -luser32 -lgdi32 -o "$2"
}
compile race.cpp race/md_driver.dll
compile action-count.cpp action-count.dll
cp action-count.dll checks/md_driver.dll
zip -q diagnostics.zip race/md_driver.dll race.cmd race.mjs action-count.dll *-timed.exe diagnostic.mjs checks/*
