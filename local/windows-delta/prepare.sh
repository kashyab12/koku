#!/bin/sh
# Run after windows-query/prepare.sh, in the same scratch folder.
set -eu
root=${1:?absolute root}
win="$root/platform/windows"
source=${2:-$win}/driver.cpp
compile() {
    x86_64-w64-mingw32-g++ -std=c++17 -O2 -Wall -Wextra -Werror -static -I"$root/include" \
        -I"$win" -shared "$win/exports.def" -lole32 -loleaut32 -luser32 -lgdi32 "$@"
}
cp "$source" race.cpp
patch -p0 < "$root/local/windows-cache/race.patch"
set -- -DMD_UIA8 -DMD_UIA_CACHE -DMD_UIA_NO_AUTOFOCUS -DMD_UIA_SUBTREE
compile "$source" "$@" -DMD_UIA_DELTA -o delta.dll
compile race.cpp "$@" -DMD_UIA_DELTA -o race/md_driver.dll
# Count explicit client-side provider requests outside the timed study.
sed '/Element resolve() const {/a\
        fprintf(stderr, "resolve\\n");
 /auto e = send ? s.targets.find/a\
    if (e) fprintf(stderr, "target\\n");
 /std::string snapshot(md_session/a\
    fprintf(stderr, "snapshot\\n");
 /return edit->SetValue/i\
        fprintf(stderr, "edit\\n");
 /return button->Invoke/i\
    fprintf(stderr, "press\\n");
' "$source" > count.cpp
compile count.cpp -o legacy-count.dll
compile count.cpp "$@" -o plan-count.dll
compile count.cpp "$@" -DMD_UIA_DELTA -o delta-count.dll
sed -i.bak 's/"plan",/"plan", "delta",/;s/resolve(folder === "plan" ? "profile.dll" : "trace.dll")/resolve(folder + "-count.dll")/' worker.mjs diagnostic.mjs
sed -i.bak 's/(batch plan)/(delta)/' nested.cmd
zip -q delta.zip delta.dll race/md_driver.dll *-count.dll worker.mjs diagnostic.mjs nested.cmd
mkdir checks
cp delta-count.dll checks/md_driver.dll
cp "$(dirname "$0")/invalidate.mjs" checks/run.mjs
sed '/} else if (!strcmp(cmd, "invalidate")) {/i\
        } else if (!strcmp(cmd, "refresh")) {\
            printf("%d\\n", md_wait(s, 0, 0, \&gen));
' bench.cpp > check.cpp
x86_64-w64-mingw32-g++ -std=c++17 -O2 -Wall -Wextra -Werror -static -I"$root/include" \
    check.cpp md_driver.a -o checks/check.exe -luser32 -lpsapi
zip -q checks.zip checks/*
