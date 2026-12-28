set -eu
lo=/usr/lib/libreoffice
python3 -c 'import importlib.util, sys; sys.exit(importlib.util.find_spec("uno") is not None)'
"$lo/sdk/bin/cppumaker" -L -Gc -O/work/generated "$lo/program/types.rdb" "$lo/program/types/offapi.rdb"
g++ -std=c++20 -Wall -Wextra -Werror -DLINUX -DCPPU_ENV=gcc3 -DSAL_UNX \
    -isystem /usr/include/libreoffice -isystem /usr/include/aarch64-linux-gnu/libreoffice -isystem generated observer.cc \
    -L"$lo/sdk/lib" -Wl,-rpath,"$lo/program" -luno_cppuhelpergcc3 -luno_cppu -luno_sal -o observer
g++ -std=c++20 -Wall -Wextra -Werror -pedantic check.cc -o check
g++ -std=c++20 -Wall -Wextra -Werror -pedantic view.cc $(pkg-config --cflags --libs atspi-2 gobject-2.0) -o view
