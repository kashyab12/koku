# One X11 window to a tile map

This C++20 experiment is separate from the driver ABI and pipes. A trusted
caller supplies an already authorized window and a mandatory live check
for its identity, authorization and cancellation. Use a private X server
or a trusted session. An XID alone is insufficient. For integration, have
the Linux adapter supply its durable session check and verify server and
owner on the supplied connection. The test owns its window for its entire
lifetime on a disposable display. Never pass unchecked external IDs.

Build the sources in [CMakeLists.txt](CMakeLists.txt). Call
[open_window](../../graphics/linux/window.hpp) on a worker thread, retain
the returned stream, and call read(false) on observation opportunities.
Idle returns no pixels and does not check authorization. It means no
queued damage, which can lag the application. Use read(true) for a fresh
postcondition and verify the actual sequence or expected pixels. The
first image marks every tile. Later maps compare against the last delivered
image. Consume spans before the next call. On stale, destroy the stream.
Rebind only with renewed authorization. Connection and driver waits are
synchronous and can hang. There is no deadline or mid-wait cancellation.

The private XCB connection selects structure events before validation,
redirects only that window and names its pixmap once. It never reads the
root or a replacement window. Structure changes including moves, protocol
errors and overflow of the 256-event drain budget retire the binding.
Damage is acknowledged before GetImage to preserve subsequent changes.
There is no background timer. Wayland sessions are refused. No scoped
portal stream was available to test. No monitor fallback.

Supported inputs are viewable, non-override, borderless TrueColor windows
with little-endian packed 32-bit storage and RGB masks 0xff0000, 0xff00,
0xff. Depth 24 gets opaque alpha in place. Depth 32 preserves byte four.
Maximum side 8192 and maximum area 8,388,608 pixels. At most two XCB image
payloads are retained during comparison (32 MiB each) plus the tile map.
GetImage transfers a complete frame. CPU comparison consumes the replies
directly. This does not implement DMA-BUF or zero-copy GPU import.

Default CPU. With explicit Vulkan, the first pair uploads both frames,
then each comparison rewrites only the older coherent mapped buffer.
The symmetric shader needs no descriptor swap. Host reads follow the
compute-to-host barrier and fence. On unavailable Vulkan or failed
dispatch, CPU compares the same two original replies and the stream
stays on CPU. Never repeat a capture to recover a comparison.

## Manual checks

From the driver root, create a Linux dependency image, then run the
fixture with networking disabled. Only the listed sources enter the
container. No desktop sockets, real input, host home or other apps.

```sh
docker build -t window-check - < local/linux-gpu/Dockerfile
COPYFILE_DISABLE=1 tar cf - graphics/diff.* graphics/linux graphics/vulkan/diff.* local/linux-gpu |
  docker run --rm -i --network none --cpus 4 --memory 2g -w /work window-check \
    sh -ec 'tar xf - && sh local/linux-gpu/run.sh software'
```

On an authorized disposable Linux machine with the same dependencies,
use its existing vendor ICD and render access. For NVIDIA use the first
command and for Intel use the second. No permission changes needed or
attempted by the runner. Exit 77 means no compatible requested adapter.
Only the selected integrated/discrete vendor can pass. Software explicitly
requires a Vulkan CPU device. Check validation output for errors. Repeat
without the layer for measurements.

```sh
VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation sh local/linux-gpu/run.sh nvidia
VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation sh local/linux-gpu/run.sh intel
```

The runner launches private Xvfb instances and writes window.ppm in its
working directory. It checks rejected depth 16, oversized geometry, missing
grant, root, Wayland, resize, unmap, XID reuse and revocation. Each mode
checks a fully occluded custom-drawn target, sequence pixels, clipped
tiles, burst updates, every map word and stable Vulkan allocation size.
A separate 256-step rotation test compares maps and output bounds to the
CPU oracle, changing individual channels including alpha. The fallback
arm disables ICD discovery for its subprocess. Real device loss and hangs
are untested.

Timing columns use microseconds. Setup includes binding and first capture.
Draw includes the synchronized draw, damage read and verification. Force
rereads unchanged pixels with verification. Idle is 100,000 tight probes,
including checks. CPU time is process-wide. Peak RSS is cumulative per
process, excluding the X server. Vulkan bytes are allocation requirements
for three buffers, excluding driver overhead. Each workflow arm draws 20
sequence values. It verifies fresh pixels after each draw and again after
30 quiet observation opportunities. Poll forces all 30 reads, event checks
for damage instead. No pacing or inference. These workloads test driver
cost only. No CUA comparison. Use 0.86.1-nightly.20261225.51723782266
for separate comparable studies.

## Results and limits

[Raw timings](results.csv) from three runs on Linux ARM64 Docker, four
CPU quota, 2 GiB limit, Debian bookworm, GCC 12.2 Release, Xvfb 21.1.7,
Mesa 22.3.6 lavapipe **software Vulkan**. No render or NVIDIA device node
was present in the container. No physical GPU, Wayland capture, real
application, model or end-to-end agent task was measured. The fixture's
grant callback is local and cheap. Real authorization can cost more.

Medians across runs, in microseconds except the two workflow columns
in milliseconds. The last column is the median of paired poll/event
ratios. Run two sets EVENT_FIRST=1. Each arm verifies the same 20 changes
and 20 fresh postconditions. Skipping 600 unnecessary reads accounts for
the improvement. The ratio does not predict a speedup with continuous
animation. The small CPU case ranged from 5.38× to 13.44×.

| Mode | Size | Draw p50 | Draw p95 | Idle per probe | Poll ms | Event ms | Paired |
|---|---|---:|---:|---:|---:|---:|---:|
| CPU | 321×193 | 64 | 79 | 0.141 | 41.5 | 3.84 | 11.44× |
| CPU | 1920×1080 | 4764 | 5618 | 0.145 | 3451 | 202 | 16.92× |
| CPU fallback | 321×193 | 82 | 117 | 0.153 | 52.1 | 3.48 | 14.60× |
| CPU fallback | 1920×1080 | 4859 | 6103 | 0.155 | 3242 | 228 | 14.23× |
| Software Vulkan | 321×193 | 279 | 593 | 0.162 | 270 | 13.4 | 20.12× |
| Software Vulkan | 1920×1080 | 6437 | 17116 | 0.155 | 4310 | 273 | 16.21× |

Keep CPU as default. At 1080p the software Vulkan workspace used
16,596,960 buffer bytes and its process peaked at a median 103,616 KiB
versus 19,040 KiB CPU. Software Vulkan increased fresh draw time at both
sizes. These timings exclude validation layers. After the timing runs
the Linux symbols moved into md::graphics::x11 and a separately linked
fault test was added. It poisons the map during a failed second dispatch
and checks that CPU comparison repairs every word and handles the next
frame with the workspace retired.

The final runner passed on the same disconnected Xvfb setup with
VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation and
VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
requested (layers 1.3.239). No validation diagnostics appeared. Both
vendor modes separately exited 77 on this software-only system. The
original local/vulkan-cpp check built and skipped hardware with exit 77.
