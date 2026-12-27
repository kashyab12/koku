set -eu
sh build.sh
./check
export PIPEWIRE_CONFIG_DIR="$PWD"
XDG_RUNTIME_DIR=$(mktemp -d)
export XDG_RUNTIME_DIR
trap 'rmdir "$XDG_RUNTIME_DIR"' EXIT
result=$(timeout 10 ./stream)
echo "$result"
echo "$result" | grep -q 'verified=16 Vulkan=16 CPU=0'
result=$(VK_DRIVER_FILES="$XDG_RUNTIME_DIR/missing.json" timeout 10 ./stream)
echo "$result"
echo "$result" | grep -q 'verified=16 Vulkan=0 CPU=16'
timeout 10 ./stream --dma || test "$?" = 77
