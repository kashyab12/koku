# Private Windows capture and Vulkan regression

This opt-in C++20 executable creates its own desktop and launches a child on
it. The child checks the desktop name before creating a nonactivating borderless
fixture. It accepts no target HWND, never switches desktops and never requests
permissions, starts a picker or captures the display. Only the generated
window is a pixel source. No changes to the worker, pipe or platform adapters.

## What failed

On Windows build 26300, AMD Radeon RX 9070 XT, WGC reported support and
CreateForWindow succeeded, but the item was 0×0 at both 256×192 and
1920×1080. A two-frame free-threaded pool using actual bounds succeeded.
CreateCaptureSession then returned 0x8007139F (ERROR_INVALID_STATE).
No StartCapture call or WGC frame. The same failure occurred with a dedicated
thread on the private desktop before launching the entire process there.

The window was visible and uncloaked. DwmFlush succeeded, composition was
enabled, and extended frame bounds and DWM thumbnail source dimensions
matched GetWindowRect. These metadata checks cannot establish whether DWM
produced pixels. The confirmed failure is WGC session creation for this
private target. This does not establish a general ban on private desktops
or isolate a driver, policy or compositor cause. Do not force a pool size
as a fix. Treat a zero item as unavailable outside the diagnostic.

## What worked

[check.cpp](check.cpp) tests two explicit window-only alternatives. Both
paint the same complete fixture using the same drawing function. PrintWindow
uses PW_CLIENTONLY. The cooperative path sends WM_PRINTCLIENT to the fixture
on its own thread. It relies on synchronous full painting, a trusted handler
and a fixture-owned sequence stamp. It cannot stand in for arbitrary apps.

Capture::next flushes GDI and checks the expected monotonic stamp before
publishing anything. The GPU mode maps one reusable D3D11 upload texture
and copies into alternating VulkanSurface slots. The first frame fills both.
CPU mode compares two top-down DIBs. Each returns the same changed-tile map.
A changed bit pair affects one of the first eight 32-pixel tiles. A separate
stamp changes the last tile. The test checks every map against this independent
rule, including edge tiles and a guard word, and verifies the entire RGB image
on the first and last frame of each series. It checks stale requests, old
pixels, short output, cancellation before and during paint, resize, recreation
and closure. Failed observations leave output untouched. Discard a capture
after resize or closure. A stop cannot interrupt an outstanding synchronous
call or GPU wait. A late stop retires the GPU pair. Device loss, handle reuse
and post-submit cancellation were not induced.

## Reproduce

From the driver root in PowerShell with x64 VS 2022 Build Tools, Windows SDK
10.0.26100, CMake and a Vulkan SDK providing glslangValidator. Use a fresh
external build directory. The executable writes fixture.bmp in its working
directory. Run only in a disposable directory.

```powershell
cmake -S local/wgc -B $env:BUILD -A x64
cmake --build $env:BUILD --config Release
Push-Location $env:BUILD
try {
    & .\Release\window_check.exe
    if ($LASTEXITCODE) { throw 'capture regression failed' }
} finally { Pop-Location }
```

The measured CMake Release build used -DVK_INCLUDE pointing at Vulkan-Headers
1.3.296 and -DPRECOMPILED_HEADER_PATH pointing at a header defining
`const uint32_t surface_spv[]` from @webgpu/glslang 0.0.15 compileGLSL on
graphics/vulkan/surface.comp in compute mode. The SDK compiler branch was
not exercised. PASS refers to the alternative producer tests. WGC diagnostics
are informational so the test can run on systems with different capabilities.

## Results on 2026-12-26

[Run log](windows.txt). Median of four per-round nearest-rank p50 / p95
times in microseconds. Each series measures 100 fresh transitions after six
warm transitions. Round order alternates CPU/GPU and capture method. The
timer covers capture through output publication, including the stamp check,
uploads, mutex handoff and GPU wait where applicable. Setup, fixture state
assignment and independent verification are outside. One process, 4,000
timed successes, no fallback. Each transition changes sparse pixels.

| Client size | Capture | CPU µs | Vulkan µs |
| --- | --- | ---: | ---: |
| 256×192 | PrintWindow | 336.65 / 478.65 | 547.00 / 767.65 |
| 256×192 | WM_PRINTCLIENT | 18.20 / 18.35 | 202.20 / 288.95 |
| 1920×1080 | PrintWindow | 2077.00 / 2258.35 | 2038.10 / 2258.30 |
| 1920×1080 | WM_PRINTCLIENT | 290.10 / 311.90 | 923.25 / 1040.60 |
| 3840×2160 | WM_PRINTCLIENT | 1348.10 / 1517.60 | 3131.90 / 3478.90 |

The separate 4K PrintWindow probe immediately after resize missed the corner
stamp despite a DWM flush. No 4K PrintWindow timing or retry. Private bytes
after each 4K round ranged from 133.25 to 134.21 MB, process handles 820–821.
These are snapshots after workspace teardown, excluding dedicated GPU memory.
They do not prove long-term leak freedom. Two DIBs, one staging texture and
two shared textures at 4K contain about 166 MB of pixel payload while live,
before pitch, driver allocations and maps.

For this cooperative fixture, keeping host pixels on CPU and changing
the paint path cut median latency by 18.5× at 256×192 and 7.2× at 1080p
against PrintWindow with CPU comparison. GPU upload provided little benefit
on PrintWindow at 1080p and made cooperative captures slower throughout.
No CUA nightly run, end-to-end application comparison or universal speedup.
Keep this benchmark isolated. A real streaming integration still needs a
supported private WGC target with independently verified fresh frames.
