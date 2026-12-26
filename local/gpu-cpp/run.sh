#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
build=$(mktemp -d "${TMPDIR:-/tmp}/tile-diff.XXXXXXXX")
trap 'rm -rf "$build"' EXIT
compile() {
    "${CXX:-c++}" -std=c++20 -Wall -Wextra -Werror -O3 -Igraphics graphics/diff.cpp "$@"
}
case "${1:-cpu}" in
    cpu)
        compile local/gpu-cpp/test.cpp -o "$build/test"
        "$build/test"
        ;;
    metal|bench)
        set -- "$1" -fobjc-arc graphics/metal.mm -framework Foundation -framework Metal
        action=$1
        shift
        compile local/gpu-cpp/test.cpp -DTEST_METAL "$@" -o "$build/test"
        "$build/test" >&2
        if [ "$action" = bench ]; then
            compile local/gpu-cpp/bench.cpp "$@" -o "$build/bench"
            wc -c < "$build/bench" >&2
            echo 'mode,width,height,density,wall_p50_us,wall_p95_us,cpu_p50_us,cpu_p95_us,peak_bytes,buffer_bytes'
            for width in 127 1920 3840; do
                for mode in cpu direct copy; do
                    "$build/bench" "$mode" "$width"
                done
            done
        fi
        ;;
    *) exit 2 ;;
esac
