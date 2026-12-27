# Opt-in capture and diff pilot

Use C++20 and include one of `graphics/capture_{metal,x11,windows}.hpp`.
The factories in `md::graphics::routing` return the same owning
`std::unique_ptr<Stream>`. Link the same platform files as the existing
metal-stream, linux-gpu or windows-stream fixture. The old factories keep
their explicit policies. No command, wire format or public C ABI changes.

```cpp
auto stream = md::graphics::routing::open_x11(grant, target);
if (!stream) return;
std::vector<uint32_t> tiles(stream->size().tiles());
auto first = stream->read({}, tiles, stop);
if (first.state != md::graphics::routing::State::initial) return;
auto next = stream->read({first.stamp}, tiles, stop);
if (next.state == md::graphics::routing::State::compared)
    consume(tiles, next.path, next.stamp);
```

Keep one owner and one pinned grant, generation, format and size. Do not
reenter. Join the reader before destruction. Validate authority, unique
identity, geometry and postconditions independently. A map is visual evidence
only. A zero map cannot prove a dispatch, freshness or authority.

* `open_metal(window, size, guard, accept)` keeps the native preflight and
  guard. Use a mach absolute display fence in `after`, a bounded millisecond
  `wait` and a pure accept predicate. The stream retains samples. Never
  retain borrowed pixel pointers. Cancellation interrupts a waiting read.
* `open_x11(grant, target)` forces a new XComposite read even without damage.
  Null target disables Vulkan. The stamp is a local read ordinal only.
  The adapter rejects future fences. It cannot certify compositor presentation.
* `open_windows(chain, source, x, y, requested, tryVulkan)` requires the
  private producer's strictly increasing opaque 24-bit sequence in
  `Request.sequence` and its complementary pixel. Pass the last accepted
  stamp in `after`. Use the owning thread. Never switch capture sources
  after rejection.

Only `compared` publishes the clipped 32×32 BGRA8 tile map. `pending` and
`invalid` leave the prior baseline intact. Stale input, failed acquisition,
resize or in-flight cancellation retire the adapter. Destroy it before
opening a freshly validated session. A pre-cancelled call consumes nothing.
X11 replies and GPU fences can block. Cancellation fences publication, it
cannot abort arbitrary driver calls. Run on a dedicated worker where allowed.

## Scheduling

`Router::compare` borrows stable originals and a disjoint output. Its
callbacks must both cover the same fixed extent and entire map. The CPU
callback returns cpu or invalid. The accelerator returns accelerated,
fallback after an internal CPU recovery, or invalid once originals are safe
to read again. Only the pure comparison can fall back. A recovered failure
retires acceleration. An unavailable accelerator selects CPU.

Cold estimates assume 150 µs device launch, 12 GB/s transfer, 100 GB/s
device scan and 18 or 120 GB/s effective CPU throughput. These are priors.
IOSurfaces need no explicit staging. X11 estimates two uploads after CPU,
one on consecutive GPU frames. Windows accounts for full readback of
both textures when the previous staging copy is stale. GPU-to-GPU copy
and synchronization costs enter the measured time.

The previous changed tile area, clipped at edges, selects a history below
or above 25% for each residency. The first three timings per path seed
the minimum to limit setup bias. Later observations use a 25% exponential
update including actual transfers. GPU needs a 5% predicted benefit.
Sample the alternate every 32 visits or every 128 for a gap over 4×.
Every comparison still reads complete images. Sudden content changes,
contention, initialization and probes can make routing slower.

## Reproduction

From the driver root on macOS with unified memory and Metal, run

```sh
sh local/capture-router/run.sh > pilot.csv
python3 local/capture-router/report.py < pilot.csv
```

This runs portable validation and, on Darwin, a synthetic CoreMedia
fixture. No live display, permissions, apps or models are required. Each
1919×1079 pair has 16,564,808 visible input bytes and an 8,160-byte map.
The same immutable pair is compared repeatedly per condition. The middle
condition flips one channel near the end of roughly one tile in ten.
An independent per-pixel scan checks all tiles and the CPU oracle before
timing. Every timed output must match, including the trailing canary.
The measured region is synchronous sample comparison, including routing,
locks, texture binding and completion. It excludes painting, audit and
capture. Six warm-up pairs precede 64 alternating-order pairs per condition.
Process CPU and lifetime peak RSS are shared-process metrics. Setup covers
one Metal workspace creation. No device memory or bus traffic was measured.

In an isolated Linux container built with the dependencies in
`local/linux-gpu/Dockerfile`, run `sh local/capture-router/run.sh` and
`sh local/linux-gpu/run.sh software`. The latter checks 132 routed reads
per backend with alternating duplicates and changes, grant revocation and
resize. Its CSV timings still measure the original explicit paths.
On a disposable Windows desktop use the existing local/windows-stream
fixture. The regular executable now also checks the opt-in crop, stamps,
tile continuity and stale input.

Verified locally with Apple Clang 21, generated Metal surfaces and the
portable checks under ASan/UBSan. Also verified GCC 12, Xvfb and software
Vulkan. Windows, live ScreenCaptureKit, hardware Vulkan and PipeWire were
not exercised. This is a shared-host kernel pilot with no comparable agent
task or CUA measurement. It cannot establish end-to-end speedup.

## PipeWire frame example

Run `sh local/capture-router/pipewire.sh` in disposable Debian Linux with
g++, libspa-0.2-dev, libdrm-dev, libvulkan-dev, glslang-tools and
mesa-vulkan-drivers. The example passes generated, host-resident
[PipeWire frames](../pipewire-capture/) through the router and checks
sequence, dimensions, truncation, edge tiles and output bounds. It assumes
the caller already verified both frames belong to the same authorized
window generation. Live callbacks and direct DMA-BUF import remain untested.

A [later hardware run](../gpu-devices/) tested the private Windows DXGI
producer on a Radeon RX 9070 XT. The median of four 4K round medians fell
from 9.820 ms on CPU to 0.979 ms with routing. The corresponding p95
figures were 12.069 and 1.475 ms. Setup cost about 45 ms with routing.
Windows Graphics Capture returned no frame. No NVIDIA or Intel device was
available. These measurements cover generated frames before presentation.
