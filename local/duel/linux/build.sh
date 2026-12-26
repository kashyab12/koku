set -eu
test "$(uname -m)" = aarch64
echo "958ed7d1e00d0ea76590d27666efbf7a932281b3d7ba0c6b01b0ff26498f667f  zig.tar.xz" | sha256sum -c -
tar xf zig.tar.xz
zig=./zig-aarch64-linux-0.15.2/zig
test "$("$zig" version)" = 0.15.2
sh platform/linux/build.sh
cc -O2 experiments/linux-latest-benchmark/fixture.c $(pkg-config --cflags --libs gtk+-3.0) -o fixture
clang -std=gnu11 -O3 -pthread -c engine/bridge.c -o bridge.o
clang++ -std=c++20 -O3 -c local/duel/cpp/worker.cpp -o cpp.o
"$zig" build-obj -O ReleaseFast -mcpu=baseline -j1 -lc local/duel/zig/worker.zig -femit-bin=zig.o
clang -O2 -std=c11 -shared -fPIC engine/fake.c -o fake.so
{
    uname -m
    clang --version | head -1
    "$zig" version
    ld --version | head -1
    dpkg-query -W libc6 libgtk-3-0 at-spi2-core weston xvfb openbox gcc
    sha256sum engine/bridge.c local/duel/cpp/worker.cpp local/duel/zig/worker.zig bridge.o platform/linux/libmd_linux.so fixture
    for lang in cpp zig; do
        clang -pie -s "$lang.o" bridge.o -pthread -ldl -o "$lang"
        stat -c '%n %s bytes' "$lang"
        size "$lang"
        readelf -d "$lang" | grep NEEDED
        sha256sum "$lang"
        python3 -B engine/test_worker.py "./$lang" fake.so
    done
} > build.txt
