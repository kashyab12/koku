#!/bin/sh
# Build the documented example against only the published SDK files.
set -eu
cd "$(dirname "$0")/../.."
d=$(mktemp -d "${MAKO_THREAD_SCRATCH_DIR:?}/sdk-consumer.XXXXXX")
trap 'rm -r "$d"' EXIT
sh packaging/native.sh > "$d/source.tar"
cd "$d"
tar xf source.tar
awk '/^```cmake/{p=1;next}/^```/{p=0}p' mako-cu/docs/sdk.md > CMakeLists.txt
awk '/^```cpp/{p=1;next}/^```/{p=0}p' mako-cu/docs/sdk.md > main.cpp
cmake -S . -B out -DCMAKE_BUILD_TYPE=Release "$@"
cmake --build out --config Release --parallel 4
if test -f out/Release/example.exe; then
    out/Release/example.exe
elif test -f out/Release/example; then
    out/Release/example
else
    out/example
fi
