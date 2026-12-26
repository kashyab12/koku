# Direct ScreenCaptureKit tile comparison

From the driver root on a unified-memory Mac with macOS 14.4+ and the
Command Line Tools, run

```sh
local/metal-surface/run.sh > synthetic.csv
local/metal-surface/run.sh --window > measurements.csv
```

Only the second command creates a window. It skips the window case without
existing screen capture access. It enumerates only this process, matches PID
and window number, then uses a desktop-independent single-window filter.
The borderless fixture goes behind other windows, ignores clicks, stays
inactive and draws a red patch over blue. No cursor, desktop or image file.
An initial frame can arrive before the background or patch is visible.
The test checks for blue and discards unchanged observations before timing.
The fixture expects a Metal device and fails on silent CPU substitution.

## Integration

Compile graphics/diff.cpp and graphics/metal_surface.mm as C++20 with ARC
for Objective-C++. Link CoreMedia, CoreVideo, Foundation and Metal. The
fixture additionally links the old staged Metal path and capture UI.
Nothing changes in the platform adapter, pipe, ABI or default build.
No device or shader work happens until the explicit factory call.

```cpp
#include "metal_surface.hpp"
#include <vector>
namespace g = md::graphics;

// Construct only on the opted-in worker, once per valid size.
struct Worker {
    g::Size size;
    std::unique_ptr<g::SurfaceMetal> gpu = g::make_surface_metal(size);
    std::vector<uint32_t> map = std::vector<uint32_t>(size.tiles());

    g::Result diff(CMSampleBufferRef previous, CMSampleBufferRef current) {
        return g::compare_samples(size, gpu.get(), previous, current, map);
    }
};
```

Keep these variables local to the worker, never in startup initialization.
Use a serial worker and retain samples before leaving a capture callback.
Release the old baseline promptly after comparison. Bound queued frames to
avoid starving the producer. For streams accept only complete screen frames.
Check authorization, target, generation, geometry, crop and freshness at the
caller. Reset the baseline on changes and destroy the comparator on resize.
A map alone cannot validate a target or justify replaying an action.

Pixels must be immutable packed-format BGRA8 (row padding allowed), with
the same color interpretation and visible origin. The existing size and
output rules in graphics/README.md apply. No conversion from YUV or HDR.
For pixel buffers call gpu->compare_pixels(a,b,map) or the free
compare_pixels(size,a,b,map). A null factory result selects the locked CPU
path in compare_samples. Missing IOSurface backing or texture import failure
falls back per pair. A failed command retires the queue. Successful CPU,
fallback and accelerated results fill the same map. Ignore invalid results.

The accelerator retains each pixel buffer and CVMetalTexture wrapper
through synchronous command completion. BGRA8Unorm reads preserve distinct
byte values, including alpha, without filtering or sRGB decoding. Only
one shared word per tile is explicitly allocated for output, plus framework
and cache costs. No CPU base-address locks or packed frame copies in the
accelerated path. Wait for return before reuse, cancellation disposal or
destruction. Do not mutate a surface from another producer during the call.

## Measurements

Apple M3 Max, macOS 26.6.2, SDK 26.5, optimized build. Raw microseconds in
[apple.csv](apple.csv). Each cell is median wall / p95 wall / median process
CPU in microseconds, rounded. P95 uses nearest rank. CPU is process user
plus system time, including other threads but excluding GPU and compositor
work. Each fixed pair has four warmups then 40 rounds in rotating order.
All modes include sample access or pixel buffer access. Staged locks and
packs both frames, then submits the existing buffer kernel. Surface creates
two texture views through a reused cache. Both GPU timings include submission,
completion wait and output copy. Pack-only isolates staging costs. Excludes
factory initialization, oracle checks, printing and fixture drawing.

| Pair | CPU | Staged | Surface | Pack only |
|---|---:|---:|---:|---:|
| Window 1280×720, 25 dirty tiles |367/586/367|373/649/199|279/563/80|135/159/136|
| Synthetic 127×95, 2 dirty |4/10/4|207/389/59|228/387/66|7/11/7|
| Synthetic 1920×1080, 204 dirty |748/1292/733|670/1450/400|360/620/106|296/633/293|
| Synthetic 3840×2160, 816 dirty |2332/4713/2328|2309/2586/1527|653/1042/147|1405/1570/1403|
| Synthetic 3840×2160, all dirty |77/94/78|1947/2567/1567|291/641/111|1434/1555/1436|
| Fresh window request, 25 dirty |25919/36831/1692|26758/42219/1483|25503/30722/1204| |

The last row starts before configuring a new screenshot and ends inside
the completion callback with the map ready. It reuses the retained blue
baseline and filter for 21 fresh requests per mode in rotating order.
The patch stays fixed. Capture dominates. The wall-time distributions
overlap and do not establish an end-to-end speedup. The first untimed
screenshot took 59.5 ms. The test covers screenshots, not stream throughput,
energy, driver fault injection, other machines or a CUA workflow.

For sparse synthetic changes the last visible pixel of every tenth tile
changes by one bit with rotating channels. Padding differs even on equal
frames. Expected maps are generated independently. The window oracle uses
CPU comparison and checks the changed area. At 4K sparse, staging alone
costs about 1.4 ms of CPU per pair. Direct access avoids that work and
cuts median comparison wall time about 3.6× versus CPU. GPU dispatch and
synchronization still cost hundreds of microseconds. CPU wins on tiny
frames and on dense changes where memcmp exits in the first row per tile.
Keep this opt-in and measure actual frame distributions before routing.
