set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
uname -m
test "$(uname -m)" = aarch64
dpkg-query -W pluma python3 g++ xvfb at-spi2-core
sha256sum -c local/pluma-native-paired/evidence/preregister
tar xzf cua.gz
./cua-driver --version
test "$(./cua-driver --version)" = "cua-driver 0.86.1-nightly.20261225.51723782266"
sh platform/linux/build.sh
CC=gcc CXX=g++ sh engine/build.sh /work/out
p=local/pluma-native-paired
awk -f "$p/instrument.awk" local/native-client-pluma/run.cpp > "$p/run.cpp"
g++ -std=c++20 -O2 -Wall -Wextra -Werror "$p/run.cpp" -o out/pair $(pkg-config --cflags --libs atspi-2 json-glib-1.0)
sha256sum "$p/run.cpp" local/native-cu-client/client.hpp
