#!/bin/sh
set -eu
root=${1:?absolute root}
here="$root/local/windows-query"
win="$root/platform/windows"
sh "$root/local/windows-cache/prepare.sh" "$root"
compile() {
    x86_64-w64-mingw32-g++ -std=c++17 -O2 -Wall -Wextra -Werror -static -I"$root/include" \
        -I"$win" -DMD_UIA8 -DMD_UIA_CACHE -shared "$win/exports.def" \
        -lole32 -loleaut32 -luser32 -lgdi32 "$@"
}
compile "$win/driver.cpp" -DMD_UIA_SUBTREE -o subtree.dll
compile "$win/driver.cpp" -DMD_UIA_NO_AUTOFOCUS -o focus.dll
set -- -DMD_UIA_SUBTREE -DMD_UIA_NO_AUTOFOCUS
compile "$win/driver.cpp" "$@" -o plan.dll
compile trace.cpp "$@" -o profile.dll
compile race.cpp "$@" -o race/md_driver.dll
patch -p0 < "$here/session.patch"
x86_64-w64-mingw32-g++ -std=c++17 -O2 -Wall -Wextra -Werror -static -I"$root/include" \
    bench.cpp md_driver.a -o bench.exe -luser32 -lpsapi
cp "$here"/*.cmd "$here/Nested.cs" "$here/nested.mjs" .
zip -q query.zip bench.exe worker.exe *.dll race/md_driver.dll *.mjs *.cs \
    session.cmd measure.cmd exercise.cmd profile.cmd wpf.cmd proof.cmd race.cmd pair.cmd nested.cmd adapters.cmd
