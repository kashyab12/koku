# When does GPU tile comparison pay?

Windows targeting sessions finished between 10:07:06 and 10:07:56 UTC.
A roughly ten-second AMD frame test around 10:07 may have overlapped.
The 10:09 and 10:10 frame tests were later. Treat Windows timings as
shared-machine estimates. The affected samples are unknown.

Manual study on 2026-12-26 against 5288d77. No driver changes, capture, UI actions,
inference, or CI. Each implementation returns an exact row-major map of changed
32×32 BGRA tiles, one uint32 per tile (32,640 bytes at 4K). This isolates one
possible visual verification step after authorized pixels become available.
It cannot speed up accessibility traversal or establish that an action succeeded.

**Keep the CPU path available.** Large nearly unchanged frames already on GPU
were the strongest case. Tiny crops, cold starts and changes that permit immediate
exit favored CPU. On the discrete GPU, uploading both inputs every call lost
even at 4K. The Apple upload used a different memory topology.

## Results

Warm wall time in µs, p50 / p95, with one late changed pixel per ten tiles.
Compare within rows. Separate matrices have different CPU samples.

| Device and inputs | Size | CPU | Direct GPU | GPU including extra work |
|---|---:|---:|---:|---:|
| Apple M3 Max, Metal shared buffers | 127×97 | 2 / 4 | 210 / 566 | 208 / 599 |
| | 640×360 | 37 / 69 | 209 / 563 | 217 / 563 |
| | 1280×720 | 374 / 816 | 227 / 630 | 288 / 645 |
| | 1920×1080 | 681 / 2286 | 312 / 694 | 442 / 851 |
| | 3840×2160 | 2039 / 7813 | 503 / 891 | 1330 / 1459 |
| AMD RX 9070 XT, D3D11 buffers | 127×97 | 2 / 3 | 92 / 179 | 102 / 162 |
| | 640×360 | 35 / 40 | 98 / 170 | 238 / 307 |
| | 1280×720 | 129 / 136 | 112 / 183 | 654 / 701 |
| | 1920×1080 | 263 / 292 | 126 / 184 | 1322 / 1399 |
| | 3840×2160 | 1560 / 2589 | 278 / 331 | 4935 / 5130 |
| Same AMD, D3D11 textures | 127×97 | 2 / 2 | 87 / 146 | 185 / 345 |
| | 640×360 | 35 / 38 | 94 / 177 | 197 / 280 |
| | 1280×720 | 130 / 139 | 90 / 139 | 198 / 372 |
| | 1920×1080 | 268 / 282 | 104 / 174 | 208 / 343 |
| | 3840×2160 | 1712 / 2413 | 262 / 345 | 413 / 552 |

* **apple.csv** compares existing shared Metal buffers with two blits to private
  buffers per call on unified memory. The warm result assumes the producer can
  supply those shared buffers. No CVPixelBuffer import was tested.
* **amd.csv** compares resident structured buffers with copying both host
  images into reusable mapped staging buffers and issuing two GPU copies.
* **textures.csv** compares direct BGRA8 UNORM shader reads with one new-frame
  GPU copy into an NT-shareable texture, keyed mutex release/acquire and shader
  reads. The previous texture stays resident. Both sides use the same D3D11 device.
  Handle creation is part of setup. This estimates a possible Windows sharing
  cost. Vulkan import, cross-device synchronization and capture remain unmeasured.
* **amd-driver.csv** is the initial UpdateSubresource variant. Its 4K sparse
  upload took 20.04 ms median. Peak process working set across its matrix was
  1,998,544,896 bytes versus 252,833,792 with reusable staging. CPU and resident
  timings also shifted, so avoid using the initial run to forecast performance.
  Driver internals and shared-machine load were uncontrolled. Avoid repeating
  this higher-memory variant on constrained systems.

Median paired CPU / direct GPU speed at sparse 4K by run was 4.39× and 3.93×
for Metal, 6.05× and 5.43× for D3D buffers, 7.09× and 5.55× for textures.
Including the shared texture copy gave 4.35× and 3.47×. At 1080p the shared
path beat CPU at p50 but lost at p95. At 720p the AMD buffer median advantage
also reversed at p95. There is no fixed pixel threshold here.

For dense 4K (every pixel changed), CPU exited after the first row comparison
per tile. CPU / direct GPU medians in µs were 59 / 249 on Apple and 16 / 116
for AMD textures. For unchanged frames the full scan matters again. See
[all densities and timings](results.txt). Cold 1080p sparse first calls in
two fresh processes each took 33–65 ms on Metal, 45–53 ms on D3D staged and
texture variants and under 1 ms on CPU. Cold includes device, shader, buffer
setup and first execution, excluding process launch and fixture construction.
OS and compiler caches may persist. Two samples show a range only.

## How to reproduce

From this directory with Python 3 and a disposable writable build directory.
Collect only on an idle test machine. The scripts have a fixed matrix. Keep
new evidence separate from the archived runs.

```sh
python3 -B test_report.py
python3 -B report.py apple.csv amd.csv textures.csv amd-driver.csv
# macOS arm64 with command line tools
out=$(mktemp -d)
clang++ -std=c++17 -O3 -Wall -Wextra -Werror -fobjc-arc metal.mm -framework Foundation -framework Metal -o "$out/bench"
"$out/bench" test
python3 -B collect.py "$out/bench" 0 > "$out/run.csv"
python3 -B report.py "$out/run.csv"
```

Windows x64 developer command prompt with MSVC and Windows SDK. Use a fresh
temporary directory. Index 0 is the first DXGI adapter. Change it to select
another hardware adapter and verify stderr. The batch file can also be
generated on a separate machine using Python and copied alongside the executable.

```bat
set "src=%CD%"
set "out=%TEMP%\frame-%RANDOM%-%RANDOM%"
mkdir "%out%" && cd /d "%out%"
cl /O2 /EHsc /W4 /std:c++17 "%src%\d3d.cpp" d3d11.lib d3dcompiler.lib dxgi.lib psapi.lib
.\d3d.exe test
python -B "%src%\collect.py" --batch 0 > collect.cmd
call collect.cmd > staged.csv
cl /O2 /EHsc /W4 /std:c++17 /DTEXTURES "%src%\d3d.cpp" d3d11.lib d3dcompiler.lib dxgi.lib psapi.lib
call collect.cmd > textures.csv
python -B "%src%\report.py" staged.csv textures.csv
cl /O2 /EHsc /W4 /std:c++17 "%src%\probe.cpp"
.\probe.exe
```

For the original driver upload, replace /DTEXTURES with /DDRIVER_UPLOAD and
use a separate output file. The optional probe loads the system Vulkan loader.
Its narrow x64 ABI declarations follow the [Khronos header](https://github.com/KhronosGroup/Vulkan-Headers/blob/main/include/vulkan/vulkan_core.h).
It requires one physical device to avoid ambiguous selection. Verify the adapter
separately with vulkaninfo. No GPU code runs in the probe. See [inventory](devices.txt).

One case takes width, height, density (0, 10 or 100), run, adapter index,
mode (cpu, resident, upload or warm) and rounds (1–60). For example
`bench 127 97 10 1 0 warm 6`. Texture builds label resident and upload as
texture and shared in output. An absent adapter such as index 31 on the
measured systems triggers verified CPU fallback and exit 3, with no timing
row for that attempt. A failed check exits 2. The test mode injects partial
writes and a device failure, checks CPU recovery, alpha and edge pixels.
The matrix also tests odd dimensions, poisoned padding and identical frames.
Stop on failure. Never combine partial runs.

## Measurement boundaries

* Fixed seeded input pairs allow controlled reuse. Density 10 changes the
  last valid pixel of every tenth tile, starting at tile zero. Density 100
  flips one bit per pixel. Alpha counts. The CPU uses optimized system memcmp
  on bounded tile rows and short-circuits. It is single-threaded. Metal uses
  one 32-lane SIMD group per tile, D3D one 32-thread group. Every returned
  word is checked against an independent full pixel scan outside timing.
  Static inputs favor caches and cannot detect all stale-frame bugs.
* Two runs, reversed size order, one unmeasured triple then 24 triples per
  case per run, all six method orders balanced. Each case has its own process.
  2,166 checked rows per file including six cold calls. Nearest ranks on
  pooled paired observations. Speed columns use within-triple CPU wall time
  divided by method wall time. Tiny dense CPU samples below Windows clock
  resolution remain zero. No comparisons across devices or unrelated runs.
* Wall includes submission, completion and copying compact results back.
  transfer_submit_us includes host copies if any and transfer calls.
  sync_us covers commit through readback on Metal and Map through query
  retrieval on D3D. These overlap GPU execution. GPU time uses
  [Metal command timestamps](https://developer.apple.com/documentation/metal/mtlcommandbuffer/gpuendtime)
  or D3D timestamp queries with disjoint rejection. These intervals can
  include copies and queue gaps. CPU rows use -1 for absent GPU timestamps.
* cpu_us is process user plus kernel time via getrusage or GetProcessTimes,
  including counter overhead. Sparse 4K Apple means were 3160 µs CPU, 96 µs
  shared and 129 µs with blits. Windows time steps were 15,625 µs, too coarse
  for reliable per-call attribution. Zero does not imply free work. Prefer
  QueryProcessCycleTime deltas there (median 8.08M CPU, 0.254M direct
  texture, 0.776M shared at sparse 4K). They include process instrumentation
  and cannot be converted reliably to elapsed time. Apple cycle fields are zero.
* peak_bytes is lifetime process peak RSS or working set shared by all paths
  in a warm process. Apple peaked at 214,908,928 bytes and AMD textures at
  253,968,384. buffer_bytes is per-path Metal allocated buffer size or logical
  D3D resources, excluding driver extras, texture padding and fixture vectors.
  Neither counter measures total VRAM. Executable sizes are in devices.txt.
  No frames are stored on disk. Shader caches and power were not measured.
  Buffer matrices preceded the texture build option. Final builds were
  smoke-tested again with the same buffer algorithms.

## Dispatch strategy to test next

Keep existing consent, target identity, geometry, generation, cancellation,
freshness and post-action verification checks. A map can narrow a visual
search. An unchanged tile cannot authorize skipping a required result check.
Prefer trusted damage metadata and small CPU crops. Calibrate full-path p95,
CPU, memory and cold amortization per adapter and producer, including realistic
frame turnover. Bound in-flight buffers, retire on completion and discard stale
results. Fall back on unsupported capabilities or failed device work only with
a still-valid source. Never replay an input action.

* **Apple** measured Metal on unified memory. Probe the producer's actual
  pixel format, buffer/texture compatibility, synchronization and pipeline
  limits. The current driver copies rows. Budget that or measure a direct
  import before adopting these numbers.
* **AMD, NVIDIA and Intel on Windows** can run this D3D11 feature level 11
  test. Only the discrete AMD above was exercised. The test excludes software
  and remote DXGI adapters. For [Desktop Duplication](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/desktop-dup-api),
  handle moves and dirties, check shader binding support, and benchmark direct
  D3D against a copy into a [shareable texture](https://learn.microsoft.com/en-us/windows/win32/api/dxgi1_2/nf-dxgi1_2-idxgiresource1-createsharedhandle).
  Match the [Vulkan LUID](https://docs.vulkan.org/refpages/latest/refpages/source/VkPhysicalDeviceIDProperties.html)
  to the producing DXGI adapter. Query exact format, usage, NT handle,
  [memory](https://docs.vulkan.org/refpages/latest/refpages/source/VkExternalMemoryHandleTypeFlagBits.html)
  and [synchronization](https://docs.vulkan.org/refpages/latest/refpages/source/VkExternalSemaphoreHandleTypeFlagBits.html)
  support. AMD advertised importable dedicated BGRA8 sampled transfer-destination
  images and binary fence import. Test actual import, ownership transfer,
  matching signal/wait semantics and release before choosing Vulkan.
* **Linux, untested**. Vulkan is a candidate common compute path across those
  vendors. With authorized [PipeWire DMA-BUF](https://docs.pipewire.org/devel/page_dma_buf.html)
  negotiate format, plane offsets, pitch and DRM modifiers. Check external
  memory compatibility, device match and [sync support](https://docs.vulkan.org/guide/latest/extensions/external.html)
  before import. Respect producer lifetime and release fences. Use negotiated
  CPU-accessible frames when import fails.
* On integrated GPUs inspect actual coherent and cached [memory types](https://docs.vulkan.org/refpages/latest/refpages/source/VkMemoryPropertyFlagBits.html)
  and mapping costs. On discrete GPUs keep history local and transfer only
  new inputs and compact results. Hybrid systems can pay a cross-adapter copy.
  Vendor name alone cannot decide this. Vulkan shader execution, NVIDIA,
  Intel, Linux and real capture-to-action latency remain open measurements.
