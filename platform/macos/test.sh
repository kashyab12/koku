#!/bin/sh
set -eu
cd "$(dirname "$0")"
./build.sh
out=${MAKO_THREAD_SCRATCH_DIR:?}
export TMPDIR="$out"
clang -fobjc-arc -Wall -Werror -framework AppKit Fixture.m -o "$out/lab"
clang -std=gnu11 -Wall -Werror -fobjc-arc -mmacosx-version-min=14.2 -I../../include \
    Driver.m Capture.m Input.m EventTests.m -framework AppKit -framework ApplicationServices \
    -framework ScreenCaptureKit -framework CoreMedia -framework CoreVideo -framework Carbon \
    -o "$out/event-tests"
"$out/event-tests"
python3 -u ../../local/tests/macos/test.py "$@"
