set -eu
win="$1/platform/windows"
x86_64-w64-mingw32-g++ -std=c++17 -O2 -Wall -Wextra -Werror -static -I"$1/include" -I"$win" \
    -DMD_UIA8 -DMD_UIA_NO_AUTOFOCUS -DMD_UIA_CACHE -DMD_UIA_SUBTREE -DMD_UIA_DELTA -DMD_UIA_ACTION \
    -shared "$2" "$win/exports.def" -lole32 -loleaut32 -luser32 -lgdi32 -o "$3"
