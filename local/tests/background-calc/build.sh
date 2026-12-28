test -f /.dockerenv && test "$(ls /sys/class/net)" = lo && test "$PWD" = /work || exit 1
set -eu
lo=/usr/lib/libreoffice
test -d generated || "$lo/sdk/bin/cppumaker" -L -O/work/generated "$lo/program/types.rdb" "$lo/program/types/offapi.rdb"
g++ -std=c++20 -O2 -Wall -Wextra -Werror -DLINUX -DCPPU_ENV=gcc3 -DSAL_UNX -isystem /usr/include/libreoffice -isystem /usr/include/aarch64-linux-gnu/libreoffice -isystem generated -Ilocal/tests/background-calc/fixture local/tests/background-calc/fixture/*.cpp local/tests/background-calc/test.cpp -L"$lo/sdk/lib" -Wl,-rpath,"$lo/program" -luno_cppuhelpergcc3 -luno_cppu -luno_sal -o test
g++ -std=c++20 -O2 -Wall -Wextra -Werror local/tests/background-calc/editor.cpp -lX11 -lXtst -lXfixes -o editor
