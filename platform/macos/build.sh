#!/bin/sh
set -eu
cd "$(dirname "$0")"
out=${MAKO_THREAD_SCRATCH_DIR:?set a private scratch directory}
mkdir -p "$out"
export TMPDIR="$out"
clang -std=gnu11 -O2 -Wall -Werror -fobjc-arc -mmacosx-version-min=14.2 -I../../include \
    -dynamiclib Driver.m Capture.m Input.m -framework AppKit -framework ApplicationServices \
    -framework ScreenCaptureKit -framework CoreMedia -framework CoreVideo -framework Carbon \
    -Wl,-exported_symbol,'_md_*' -install_name @rpath/libmd_driver.dylib -o "$out/libmd_driver.dylib"
