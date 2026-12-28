#!/bin/bash
# Run only in a disposable headless Linux tree. Requires the pinned public files.
set -euo pipefail
sha256sum -c --quiet local/nvidia-linux-gpu/files.sha256
unset DISPLAY XAUTHORITY WAYLAND_DISPLAY WAYLAND_SOCKET
export XDG_RUNTIME_DIR=$(mktemp -d)
trap 'rm -rf "$XDG_RUNTIME_DIR"' EXIT
b=$XDG_RUNTIME_DIR
grep -m1 'model name' /proc/cpuinfo
g++ --version | head -1
nvidia-smi --query-gpu=name,driver_version --format=csv,noheader || echo 'management utility unavailable'
build() {
    cmake -S "local/$1" -B "$b/$1" -DCMAKE_BUILD_TYPE=Release >&2
    cmake --build "$b/$1" -j2 >&2
}
build gpu-devices
build vulkan-cpp
gpu=0
if "$b/gpu-devices/gpu_check" nvidia; then
    gpu=1
    "$b/vulkan-cpp/tile_check"
else
    echo "NVIDIA CHECK FAILED rc=$?"
fi
if "$b/gpu-devices/gpu_check" intel; then
    echo "unexpected Intel GPU"
    exit 1
else
    test "$?" = 77 || echo 'Intel enumeration failed'
fi
echo 'mode,density,first_us,p50_us,p95_us,cpu_us,cycles,peak_bytes,buffer_bytes'
measure() {
    echo "$1"
    for d in 0 10 100; do
        "$2" cpu "$d"
        if ((gpu)); then
            "$2" resident "$d"
            "$2" upload "$d"
        fi
    done
}
measure 3840x2160 "$b/vulkan-cpp/tile_check"
# Same benchmark at a smaller, tile-aligned width so tile indexing stays valid.
mkdir "$b/small"
sed 's/constexpr Size size{3840, 2160}/constexpr Size size{320, 192}/' local/vulkan-cpp/check.cpp >"$b/small/check.cpp"
grep -q 'constexpr Size size{320, 192}' "$b/small/check.cpp"
g++ -std=c++20 -O3 -DNDEBUG -Ilocal/vulkan-cpp -I"$b/vulkan-cpp" "$b/small/check.cpp" graphics/{diff,vulkan/diff}.cpp -ldl -o "$b/small/check"
measure 320x192 "$b/small/check"
bash local/linux-gpu/run.sh nvidia
test "$gpu" = 1
