#!/bin/sh
# Pass the installed capabilities, e.g. METAL OFF, VULKAN ON or CPU OFF.
set -eu
cd "$(dirname "$0")"
out=$(mktemp -d "${MAKO_THREAD_SCRATCH_DIR:?}/auto-build.XXXXXX")
trap 'rm -r "$out"' EXIT
build() {
    backend=$1 stream=$2
    shift 2
    cmake -S . -B "$out" -DEXPECT="$backend" -DEXPECT_STREAM="$stream" \
        -DMAKO_CU_WORKER=OFF -DMAKO_CU_ADAPTER=OFF "$@"
    # Reuse the cache but avoid stale objects on make with second-resolution timestamps.
    cmake --build "$out" --clean-first --config Release
    if test -f "$out/Release/consumer.exe"; then
        "$out/Release/consumer.exe"
    elif test -f "$out/Release/consumer"; then
        "$out/Release/consumer"
    else
        "$out/consumer"
    fi
}
build "${1:?Expected backend}" "${2:?Expected X11 or WGC stream}"
build CPU OFF -DMAKO_CU_METAL=OFF -DMAKO_CU_VULKAN=OFF -DMAKO_CU_STREAM=OFF
build "$1" "$2" -DMAKO_CU_METAL=AUTO -DMAKO_CU_VULKAN=AUTO -DMAKO_CU_STREAM=AUTO
if cmake -S . -B "$out" -DMAKO_CU_STREAM=ON -DMAKO_CU_VULKAN=OFF > "$out/error" 2>&1; then
    exit 1
fi
grep 'MAKO_CU_STREAM requires' "$out/error"
