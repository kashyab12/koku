#!/bin/sh
set -eu
out=$1
root=$2
mkdir "$out/home" "$out/include" "$out/tmp"
export HOME="$out/home" TMPDIR="$out/tmp/" CLANG_MODULE_CACHE_PATH="$out/modules"
export ZIG_GLOBAL_CACHE_DIR="$out/cache" ZIG_LOCAL_CACHE_DIR="$out/local"
cp "$root/include/md_driver.h" "$out/include"
case $(uname -s) in
  Darwin) lib=-dynamiclib; set -- ;;
  Linux) lib=-shared; set -- -ldl -lpthread ;;
  *) exit 2 ;;
esac
clang -O3 -std=gnu11 -fPIC "$lib" "$root/engine/fake.c" -o "$out/fake.so"
clang -O3 -std=gnu11 -c "$root/engine/bridge.c" -o "$out/bridge.o"
clang++ -std=c++17 -O3 mini.cpp "$out/bridge.o" "$@" -o "$out/cpp"
"$RUSTC" --edition=2021 -C opt-level=3 -C panic=abort -C link-arg="$out/bridge.o" mini.rs -o "$out/rust"
"$ZIG" build-obj -O ReleaseFast -j1 -lc mini.zig -femit-bin="$out/zig.o"
clang "$out/zig.o" "$out/bridge.o" "$@" -o "$out/zig"
for name in blood full; do
    src="$out/src-$name"
    mkdir "$src"
    cp "$root/engine/bridge.c" "$root/engine/package.blood" "$src"
    if [ "$name" = full ]; then
        cp "$root/engine/worker.blood" "$src"
    else
        cp mini.blood "$src/worker.blood"
    fi
    (cd "$src" && "$BLOOD" build --release --opt 3 -o "$out/$name")
done
