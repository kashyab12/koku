# Comparing two BGRA8 frames

For packed frames, use [automatic comparison](automatic.md) to select a
backend per stream without a user setting. For a CPU reference or padded
frames, use the free function below.

Build `diff.cpp` as C++20. It needs no platform libraries and allocates no
memory. For each 32×32 tile in row-major order it writes a uint32_t equal to
1 if any channel changed, including alpha, or 0 otherwise. It stops at the
first differing row in each tile. Edges are clipped. Strides are positive
byte counts and can differ. Only visible bytes must exist in the last row.

```cpp
#include "diff.hpp"
#include <vector>

bool build_map(md::graphics::Size size, md::graphics::Frame a,
             md::graphics::Frame b, std::vector<std::uint32_t>& map) {
    map.resize(size.tiles());
    return md::graphics::compare(size, a, b, map) == md::graphics::Result::cpu;
}
```

Here the return value means a valid map was produced. An empty dimension,
a side over 8192, more than 8,388,608 pixels, truncated storage, short stride
or short output returns `invalid`. Ignore the map on error. Extra output
words stay untouched. Supply readable stable input spans and separate
writable output storage. The two inputs may overlap.

## Automatic window comparison

When the platform stream is built, omit the backend. These calls use
`md::graphics` names and each applies to its own platform.

| Header | Routed stream | Native stream |
| --- | --- | --- |
| `capture_metal.hpp` | `routing::open_metal(window, size, guard, accept)` | `WindowStream::open(window, size, guard)` |
| `capture_windows.hpp` | `routing::open_windows(chain, source, x, y, size)` | `windows::open(chain, source, x, y, size)` |
| `capture_x11.hpp` | `routing::open_x11(grant)` | `x11::open_window(grant)` |

Building a stream makes its code available. At runtime, macOS probes
unified-memory Metal for eligible surfaces, Windows tries Vulkan on the
swap chain's adapter and X11 tries hardware Vulkan. The stream chooses
between CPU and GPU for each comparison. If setup fails it uses CPU.
If dispatch fails it compares the same originals on CPU and retires
the accelerator. A missing or revoked capture grant never selects
another source. Keep the same native identity, authorization checks,
frame fences, cancellation and owner-thread rules.

Existing callers can still pass a final Windows bool or X11 target.
`false` and `std::nullopt` select CPU. Native calls with `true` or
a named target keep their fixed preference. Routed calls with those
arguments still adapt. Recompile one-argument native X11 callers to
pick up the new default.

## Low-level accelerator interfaces

On Windows, the [D3D11 surface experiment](vulkan/surface.hpp)
imports a pair of shared textures once on the same GPU. Ordinary D3D11
sources still require GPU copies. Keep independent originals for fallback.
Run outside the input thread because GPU completion can block indefinitely.
Testing used generated textures. Windows Graphics Capture returned no frames.

On unified-memory Macs, compile `metal.mm` with ARC and link Metal and
Foundation. See [build and tests](../local/gpu-cpp/run.sh). Only call
`make_metal(size)` when a producer explicitly wants a GPU workspace.
No device is created by loading this code or comparing CPU frames.

* On null, keep using CPU frames and the free function. The factory checks
  device, shader, SIMD width, queue and allocations before returning.
* Fill `before()` and `after()` with packed top-down BGRA8. Each span holds
  exactly width × height × 4 bytes. A producer can write straight into these
  spans. For padded frames copy only the visible row bytes or use the CPU.
  Check both writes completed at the expected dimensions before comparing.
* Call `workspace->compare(map)` synchronously. Both `accelerated` and
  `fallback` produce a complete map. On a dispatch failure the workspace
  recomputes from the two stable spans on CPU and retires acceleration for
  the rest of its lifetime. Release it when convenient. No action is retried.
* Keep one workspace per active pair. Serialize access, including filling
  the buffers and destroying the workspace. One command can run at a time.
  Waits include GPU completion and result copying. No timeout or cancellation
  inside a dispatch. Use a worker thread, check cancellation on both sides,
  and discard late results. Destroy the workspace to release the queue,
  pipeline and three buffers. Destroy before resizing to bound peak storage.
  Each input uses at most 32 MiB plus allocator rounding. The output is one
  word per tile. Driver and pipeline memory are additional.

The [optional Vulkan adapter](vulkan/diff.hpp) loads the GPU library
only when requested. Use its packed input path for CPU-owned frames. For
a previously uploaded pair, check that both frames are still current before
using the resident map. Keep the original bytes for CPU fallback. The
resident benchmark excludes uploads and repeats a fixed pair. The Vulkan adapter does
not import live capture textures.

On Windows, the [D3D11 surface experiment](vulkan/surface.hpp)
imports a pair of shared textures once on the same GPU. Ordinary D3D11
sources still require GPU copies. Keep independent originals for fallback.
Run outside the input thread because GPU completion can block indefinitely.
Testing used generated textures. Windows Graphics Capture returned no frames.

On unified-memory Macs, [direct Metal comparison](metal_surface.hpp)
can read two complete ScreenCaptureKit samples through Core Video texture
views. Retain both immutable samples until the comparison finishes. Check
the capture status, target and dimensions before comparing. Run the
synchronous comparison off the input thread. Pass a null workspace to
select CPU comparison.

The [optional window stream](window_stream.hpp) captures a single
authorized window and compares successive accepted frames. Use a nonzero
display fence for fresh observations. A static window may time out.

No graphics path sends input. Keep each pair within one
authorized target, coordinate system and generation. Discard on changes in
ownership, identity, modality, geometry or freshness. A map can narrow a
search. It cannot prove an action succeeded or authorize a replay.

For adaptive comparison, use `routing::open_metal`. On a unified-memory
device it retains the last accepted Metal view for adjacent GPU pairs.
Small frames (under 262144 pixels), host buffers and pairs with changes
on at least nine of twelve sampled tile first rows run on CPU. Other
pairs alternate during calibration and compare rolling medians, probing
the alternative every 24 visits. Samples only select a comparator. Both
paths produce the full map. A failed GPU comparison retires acceleration
for that stream. Reopen after resize or target changes.

The stream publishes the map only after the final guard and cancellation
checks. Standalone `make_surface_metal` comparisons still borrow both inputs
only until return. The separate `routing::metal` helper uses its caller's
generic router and does not cache input views across calls.
