# D3D11 to Vulkan tile comparison

Windows-only C++20 experiment. Opt in by building this target and explicitly
calling [make_vulkan_surface](../../graphics/vulkan/surface.hpp). No worker,
capture, pipe, ABI or default backend changes. No desktop or user input.

## Integration

Create one workspace per fixed size and D3D11 device on the immediate context's
owner thread. Use a single-node Vulkan 1.1 GPU with external Win32 memory and
Win32 keyed mutex support. The factory checks the DXGI adapter LUID and format
import support, creates two BGRA8 UNORM keyed shareable textures, imports each
NT handle once into dedicated Vulkan memory and closes the handle. Both APIs'
resources live until workspace destruction. Vulkan samples the images directly
with integer texel coordinates and compares all four channels, including alpha.
Only one uint32 per clipped 32×32 tile comes back to the CPU.

* For a producer that can write those textures, call `produce` and enqueue
  writes on the same immediate context inside the callback. Initialize both
  completely. Later calls may replace just one and alternate slots, since
  comparison is symmetric. The caller tracks freshness, identity and resize.
  Do not retain borrowed pointers or call back into the workspace.
* For two already-produced same-device ordinary textures, hold both stable
  through `copy_pair`. It issues two CopyResource operations. Both sources must
  be complete, unmapped, default-usage BGRA8 UNORM with one mip, slice and
  sample, quality zero and no misc flags. Synchronize producers before use.
  A frame pool may impose different flags or lifetime rules. Validate those
  before adapting a producer. This API does not import arbitrary pool handles.
* Key 0 grants D3D ownership. D3D releases key 1 and flushes. Vulkan takes key
  1 at submit, acquires the images from the external queue family in GENERAL,
  dispatches, releases ownership back in GENERAL and returns key 0. A host
  barrier plus a fence precede the coherent map copy. No queue overlap is
  assumed. Vulkan waits synchronously without a deadline. Keep this experiment
  off input threads. A hung driver can stall it.
* A null factory result or false comparison means no usable map. Preserve
  independent originals, discard the workspace on a failed handoff, and use
  the free CPU compare on stable bytes (stage and map GPU originals if needed).
  Drop the observation if originals are unavailable. Never rerun a producer
  or infer unchanged pixels from a failure. Bad arguments leave a healthy
  workspace usable. A producer failure, mutex failure or dispatch failure
  retires it. Device loss can also invalidate the source frames.

## Reproduce

Use x64 Visual Studio 2022 C++ tools, CMake 3.20+ and Vulkan SDK headers and
glslangValidator. From the driver root in PowerShell with an empty external
build directory in $env:BUILD:

```powershell
cmake -S local/vulkan-surface -B $env:BUILD -A x64
cmake --build $env:BUILD --config Release
$exe = Join-Path $env:BUILD 'Release/surface_check.exe'
& $exe
if ($LASTEXITCODE) { throw 'surface test failed' }
foreach ($density in 10,0,100,100,10,0,0,100,10) {
    & $exe $density
    if ($LASTEXITCODE) { throw 'benchmark failed' }
}
```

The no-argument test checks invalid sizes, device mismatch, releasing the
caller's device reference, small maps, edge tiles, changes in each byte,
alternating unchanged and changed inputs across 768 direct and copy calls,
output bounds, producer failure, retirement and explicit CPU fallback. Real
device removal and driver hangs were not induced. Hardware comparisons must
succeed with no fallback. Exit 77 indicates D3D hardware creation failed.
The upload comparison needs the existing Vulkan buffer path and packed 4K
staging rows. Each invocation prints eight CSV rows without the run column.

## Synthetic 3840×2160 measurements

[Raw results](windows.csv), Windows x64, Radeon RX 9070 XT, MSVC /O2.
Three fresh processes per density, 200 warm calls per mode in fixed order,
one warm-up each. Table entries are medians of three per-process p50 wall
times in microseconds. Every map was checked against the CPU oracle outside
the wall timer. The pair stays fixed within each run. Sparse flips the last
pixel's alpha in every tenth tile. Dense flips alpha in every pixel.

| Source and operation | Equal | Sparse | Dense |
|---|---:|---:|---:|
| Shared pair, no new pixels, full mutex round trip | 207 | 169 | 176 |
| One cached slot, one GPU copy | 406 | 380 | 363 |
| Two GPU copies and Vulkan | 564 | 525 | 523 |
| Stage both GPU textures and compare on CPU | 9670 | 9484 | 2534 |
| Stage both and upload to Vulkan buffers | 5708 | 5730 | 5718 |
| Host bytes, CPU | 1480 | 1308 | 15 |
| Host bytes, Vulkan buffers | 3309 | 3238 | 3242 |
| Host bytes, D3D UpdateSubresource twice and Vulkan | 8638 | 8653 | 8650 |

First factory plus two copies and comparison took 33.1–41.7 ms, excluding
D3D device and source creation. This number repeats per process in the CSV.
Reuse the workspace. Each ordinary pair moves 66,355,200 payload bytes on
GPU before comparison and returns 32,640 map bytes. The sparse median rose
from 169 to 525 µs with both copies, including D3D submission and waits.
Sparse two-copy p95 was 625 µs (median across runs). These wall measurements
do not isolate kernel execution. No capture, encoding or input cost is included.

GetProcessTimes CPU and QueryProcessCycleTime cycles are per-call averages
over the loop, including verification, driver threads and timing overhead.
CPU accounting is coarse enough to report zero. Sparse two-copy medians
were 156 µs CPU and 0.54 million cycles per call versus 6641 µs and 30.9
million for staging and CPU, or 2969 µs and 14.4 million for staging and
upload. CPU staging must wait for readback and scan mapped rows. Dense CPU
comparisons can exit each tile on its first row. Keep CPU-owned frames on
CPU when appropriate. No universal speedup follows from these results.

The measured build used Vulkan-Headers 1.3.296 and @webgpu/glslang 0.0.15
to compile the two shaders to header arrays. Release CMake was also tested
with those pregenerated arrays supplied by a local build shim. The SDK CLI
and validation layers were not available for that run.

A separate window-only Graphics Capture probe on an isolated, noninteractive
desktop returned a 0×0 item for a 256×192 fixture. A fixed-size pool reached
session setup but returned 0x8007139F. No desktop fallback or picker was used.
No captured frame, end-to-end capture timing or CUA comparison is claimed.
