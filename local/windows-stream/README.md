# Private D3D11 window stream

[Stream](../../graphics/windows-stream/stream.hpp) is opt-in for a cooperating
renderer. Supply its own windowed BGRA8 D3D11 swap chain on the HWND owner
thread with a WinRT apartment and exclusive immediate context access. Keep
the unscaled borderless window visible. Destroy the stream on that thread
before changing the target. One stream per HWND. No pipe or adapter changes.

The renderer must finish drawing a stable buffer, stamping RGB at (0,0)
with a strictly increasing number from 1 through 0xffffff and the last
pixel with its 24-bit complement. Start a new stream before wrapping. The
stamps are a producer contract, not authentication or proof of presentation.
The caller must already have authority over the exact window and chain.
Do not pass untrusted handles. The private test takes no target argument.

* For backBuffer call next before Present. This observes rendered content
  even if occluded. For compositor explicitly open WGC and sample after
  presentation. The latter validates item size before session creation,
  disables cursor capture and dequeues at most one frame per call. No
  source switching on failure. Pending means no frame was available.
* x,y are client pixels. A nonempty request clips at right and bottom.
  Both stamps are read even for a subregion. Only the region is compared.
  Output uses the [32 pixel tile layout](../../graphics/README.md) relative
  to that origin. First success compares to itself. Only cpu or vulkan
  publishes a map and advances the baseline. A lost stream must be reopened.
* Vulkan compares two retained GPU snapshots via the existing shared
  texture pair. If initialization or dispatch fails, CPU staging reads
  use those same snapshots. A lost D3D device still requires reopening.
  Four 4K surfaces contain 132,710,400 bytes before pitch, stamps, driver
  resources, source buffers and maps. Allocation and waits are synchronous.
  A stop discards unpublished work at checkpoints. It cannot preempt a
  blocked driver. Use a dedicated fixture process for isolation.

## Reproduce

Use a disposable directory, x64 Visual Studio 2022, Windows SDK 26100 and
a Vulkan SDK with glslangValidator. From the driver root in PowerShell:

~~~powershell
cmake -S local/windows-stream -B $env:BUILD -A x64
cmake --build $env:BUILD --config Release
Push-Location $env:BUILD
try {
    & .\Release\window_faults.exe
    if ($LASTEXITCODE) { throw 'fault test failed' }
    & .\Release\window_stream.exe
    if ($LASTEXITCODE) { throw 'stream test failed' }
} finally { Pop-Location }
~~~

The measured build used Vulkan-Headers v1.3.296 include via -DVK_INCLUDE
and -DPRECOMPILED_HEADER_PATH with the same @webgpu/glslang 0.0.15
surface_spv recipe as [wgc](../wgc/README.md). The SDK compiler branch
was untested. The launcher creates a GUID desktop and checks the child
desktop name before creating its own chart. No switch, picker, display
capture or permission change. fixture.bmp is the chart verified byte for
byte by reading back the entire back buffer once. The separate fault
executable substitutes a deterministic VulkanSurface to cancel during
comparison, then fail on the next call. It checks CPU continuity against
the last committed image. Other checks cover invalid crops, a missing
corner, old pixels, repeated sequences, a short map, cancellation before
work, duplicate streams, resize, destruction and guard words.

## Windows build 26300, 2026-12-26

[Raw results](run.txt) on a single machine. Present reported
DXGI_STATUS_OCCLUDED. WGC returned a 0×0 item and the stream declined
to open. No compositor frame, workflow or WGC timing. No interactive VM
used. Only the pre-Present producer succeeded. No general application
coverage, device loss, Intel or NVIDIA validation. No CUA comparison.
Use 0.86.1-nightly.20261225.51723782266 for a future comparable CUA study.

| Region | CPU p50 / p95 µs | Vulkan p50 / p95 µs |
| --- | ---: | ---: |
| 3840×2160 | 5231.05 / 5683.35 | 827.15 / 1113.60 |
| 257×129 at (3583,2031) | 308.75 / 415.35 | 417.20 / 549.80 |

Median of four round-level nearest-rank percentiles, reversing order each
round. Each series warmed six frames then measured 100. All 1,600 timed
maps matched an independent changed-bit and tile-boundary oracle, including
an update immediately outside the crop. All 800 requested Vulkan samples
used Vulkan. Timing covers next through publication including stamp readback,
copies, comparison and waits. Setup, drawing, the upload fence, oracle and
Present are excluded. The chart changes sparse pixels. Full-map median
speedup was 6.32×. CPU won on the small region. Restricting coverage cannot
establish a 10× improvement for the same full-frame task.
