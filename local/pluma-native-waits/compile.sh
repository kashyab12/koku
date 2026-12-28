set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
g++ -std=c++20 -O2 -Wall -Wextra -Werror local/pluma-native-waits/run.cpp -o out/pair $(pkg-config --cflags --libs atspi-2 json-glib-1.0)
