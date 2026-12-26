# Headless Vulkan tile experiment

The optional C++20 adapter uses the [CPU map contract](../../graphics/README.md).
It never starts with the worker. No window, desktop capture or input is involved.
One 128-lane workgroup compares a clipped 32×32 tile, including alpha. A reusable
command buffer submits the grid and makes the output visible to the host. A
fence precedes the CPU copy of the map. There is no frame readback.

## Use

Include `graphics/vulkan/diff.hpp`. Call `md::graphics::make_vulkan(size)` once
per fixed size on a single owner. It dynamically loads Vulkan 1.0, tries the
first discrete GPU with compute, or integrated if none, and requires coherent
host-visible device-local storage for both frames and coherent cached output.
Setup failure returns null. In that case use the free CPU `compare` function.
The factory does not try another adapter after a device or allocation failure.

Use `pair->compare(a, b, out)` for two exact packed BGRA8 byte spans. Hold both
stable and disjoint from the output through completion. This uploads both and
falls back to the original CPU bytes after dispatch failure. A failed dispatch
retires the GPU path. For explicit reuse, call `upload(a,b)` once, check success,
then `resident(out)` for that pair. If either returns false, discard the map and
compare the originals on CPU. Never infer freshness from a resident pair.
The adapter neither imports capture textures nor tracks frame identity.
It waits synchronously for completion. Keep it off latency-sensitive input paths.

## Reproduce

Use CMake 3.20+, C++20, Vulkan headers and glslangValidator on Windows or Linux.
Only the test executable needs to be built. From the repository root, with
a single-config generator and an empty build directory outside the checkout:

```sh
cmake -S local/vulkan-cpp -B "$BUILD" -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build "$BUILD"
"$BUILD/tile_check"
for repeat in 1 2 3; do
  for density in 10 0 100; do
    for mode in cpu resident upload; do
      "$BUILD/tile_check" "$mode" "$density" || exit 1
    done
  done
done
```

On Windows use tile_check.exe. Exit 77 means no compatible accelerator.
The no-argument test checks invalid sizes, simulated dispatch failure, clipped
edges, alpha-only changes, repeated resident reuse and output bounds against
CPU maps. Any fallback in a hardware comparison fails the test.

## Windows x64 measurements

[Raw rows](windows.csv) on AMD Radeon RX 9070 XT. Each row is a fresh process,
one first call and 200 warm calls on a fixed synthetic 3840×2160 pair.
Every output was compared to CPU outside the wall timer. Sparse flips the
last pixel's alpha in every tenth tile. Dense flips every pixel's alpha.
First call includes device creation and both uploads for either GPU mode.
Warm resident includes submission, synchronization and 32,640 bytes of map
readback. Warm upload adds 66,355,200 bytes of input writes each time.

| Sparse case | p50 range µs | p95 range µs | Mean process cycles per call | Peak working set MB |
| --- | ---: | ---: | ---: | ---: |
| CPU | 4148–4771 | 4933–5347 | 19.30–21.69 M | 70.3 |
| Resident | 88–102 | 119–157 | 43–64 k | 103.5 |
| Two uploads | 3385–3401 | 3480–3543 | 14.87–14.91 M | 103.5 |

Ranges cover three runs. Process counters include output validation and reset.
Windows process time is coarse enough to report zero for short batches. Use
cycles for those rows. Working set includes both fixtures and does not measure
VRAM. The three Vulkan allocations total 66,387,840 bytes separately. The
static test executable was 628,224 bytes. GPU first calls took 62–71 ms.
Dense CPU p50 was 15–17 µs because it exits early on every tile. Reusing an
unchanged allocation pair isolates dispatch cost. It does not establish live
capture performance or a speedup over CUA.

The measured build used LLVM-MinGW 20261215 UCRT targeting x86_64-w64-mingw32,
Khronos Vulkan-Headers v1.3.290 and @webgpu/glslang 0.0.15 on the build host.
For that cross-build, generate tiles_spv.h in a scratch include directory
using the package's Node entry point and the shader source from the repo:

```js
const fs = require("fs");
const compiler = require("@webgpu/glslang")();
const words = compiler.compileGLSL(fs.readFileSync("graphics/vulkan/diff.comp", "utf8"), "compute");
fs.writeFileSync(process.argv[2], "const uint32_t tiles_spv[]={" + words.join(",") + "};");
```

```sh
x86_64-w64-mingw32-clang++ -std=c++20 -O3 -static -I"$BUILD" -I"$VK_INCLUDE" \
  graphics/diff.cpp graphics/vulkan/diff.cpp local/vulkan-cpp/check.cpp \
  -lpsapi -o "$BUILD/tile_check.exe"
```

The cross-built executable passed 480 hardware checks and 5,400 timed checks.
The unavailable-loader path returned 77 under ASan and UBSan on macOS.
Native CMake builds, Linux dispatch, validation layers and actual device loss
remain untested.
