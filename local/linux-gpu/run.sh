#!/bin/sh
# In a disposable Linux environment. Do not inherit a desktop or mount its sockets.
set -eu
unset DISPLAY WAYLAND_DISPLAY WAYLAND_SOCKET XAUTHORITY
export XDG_SESSION_TYPE=x11
export XDG_RUNTIME_DIR=$(mktemp -d)
trap 'rm -rf "$XDG_RUNTIME_DIR"' EXIT
case "${1:-software}" in software|nvidia|intel) ;; *) exit 2;; esac
build=$(mktemp -d)
trap 'rm -rf "$XDG_RUNTIME_DIR" "$build"' EXIT
cmake -S local/linux-gpu -B "$build" -DCMAKE_BUILD_TYPE=Release >&2
cmake --build "$build" -j2 >&2
exe=$build/window_check
xvfb-run -a -s "-noreset -nolisten tcp -screen 0 320x240x24" "$build/fault_check" fault
xvfb-run -a -s '-noreset -nolisten tcp -screen 0 1920x1080x16' "$exe" reject16
echo mode,width,height,rounds,vulkan_bytes,peak_kib,setup_us,idle100k_us,idle100k_cpu_us,draw_p50_us,draw_p95_us,force_p50_us,force_p95_us,poll20_us,event20_us
run() {
    xvfb-run -a -s '-noreset -nolisten tcp -screen 0 1920x1080x24' "$exe" "$1"
}
run cpu
VK_ICD_FILENAMES=/dev/null VK_DRIVER_FILES=/dev/null run fallback
run "${1:-software}"
