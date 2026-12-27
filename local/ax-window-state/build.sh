#!/bin/sh
set -eu
out=${MAKO_THREAD_SCRATCH_DIR:?}
clang -std=gnu11 -O2 -Wall -Werror -fobjc-arc -mmacosx-version-min=14.2 -Iinclude \
    local/ax-window-state/Reader.m platform/macos/Capture.m platform/macos/Input.m \
    -framework AppKit -framework ApplicationServices -framework ScreenCaptureKit \
    -framework CoreMedia -framework CoreVideo -framework Carbon -o "$out/reader"
