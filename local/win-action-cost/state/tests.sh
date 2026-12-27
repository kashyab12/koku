set -eu
here=$1/local/win-action-cost/state
python3 "$here/test.py"
sh "$here/compile.sh" "$1" race-state.cpp race/md_driver.dll
sh "$here/compile.sh" "$1" trace-state.cpp checks/md_driver.dll
x86_64-w64-mingw32-g++ -std=c++17 -O2 -Wall -Wextra -Werror -static -I"$1/include" \
    test.cpp md_driver.a -o checks/check.exe -luser32 -lpsapi
zip -q tests.zip race/md_driver.dll race.cmd race.mjs checks/*
