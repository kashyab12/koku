#!/bin/sh
# Use the stock build flags on a scratch-only driver variant.
set -eu
out=$MAKO_THREAD_SCRATCH_DIR
sh local/macos/variant.sh local/macos/batch.patch
mv "$out/variant/libmd_driver.dylib" "$out/batch.dylib"
