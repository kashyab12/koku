#!/bin/sh
# Use the stock build flags on a scratch-only driver variant.
set -eu
out=$MAKO_THREAD_SCRATCH_DIR
src=$out/variant/platform/macos
mkdir -p "$src"
ln -s "$PWD/include" "$out/variant/include"
for file in build.sh Capture.m Input.m Native.h; do
    ln -s "$PWD/platform/macos/$file" "$src/$file"
done
patch -s -o "$src/Driver.m" platform/macos/Driver.m < local/macos/batch.patch
MAKO_THREAD_SCRATCH_DIR="$out/variant" sh "$src/build.sh"
mv "$out/variant/libmd_driver.dylib" "$out/batch.dylib"
