# A single-window stream for direct Metal comparison

Opt-in experiment against f9ba8a7. No ABI, pipe, build or adapter edits.
The macOS md_frame adapter already streams, but copies packed pixels. This
experiment compares the one-shot path from local/metal-surface with
persistent capture for the same change-map task. It does not measure md_frame.

On a unified-memory Mac with existing capture permission, macOS 14.4+ and
Command Line Tools, run from the driver root.

```sh
local/metal-stream/run.sh --pairs > /tmp/pairs.csv
python3 local/metal-stream/report.py < /tmp/pairs.csv
```

Use --stream for the live regression tests alone, --shot for the baseline.
No flag runs only invalid-input smoke checks without capture or GPU work.
Exit 77 means no pre-existing access. The fixture uses prohibited activation,
orders a click-through borderless window at the back and asserts inactivity.
It requests only current-process shareable content, matches PID and window
number and captures that desktop-independent window without cursor, children
or shadows. No input events, images on disk, desktop capture or other apps.
The test needs a graphical session. It fails on a CPU substitution for
fresh transitions.

## Integration

Compile graphics/window_stream.mm alongside graphics/metal_surface.mm and
graphics/diff.cpp with the flags and frameworks in run.sh. On a serial
worker outside the UI and callback queues call WindowStream::open only
after binding an authorized SCWindow. Supply an immutable generation guard
that checks current authorization, identity, geometry, scale, crop and
color interpretation against the original target. Do not capture the
session strongly in the guard. The fixture checks its own live window and
frame. It cannot stand in for an adapter's AX validation. Never silently
switch to a replacement window. Retire the entire session on invalidation.

Take mach_absolute_time() before a change and pass it as the exclusive
display fence to read with a finite wait, disjoint tile map and synchronous
pixel predicate. Rejecting a candidate waits for a newer complete sample
within the original budget. The predicate must independently verify the
desired state. Display time alone cannot prove an action took effect.
Only compared makes the map usable. Initial seeds the baseline. A zero
fence explicitly permits the latest sample, possibly old. An identical
retained sample produces a zero map on CPU. Idle events never advance
display time. Timeout leaves the baseline intact and conveys no success.
Never repeat an action on this evidence.

The wait budget covers waiting for frames, excluding uninterruptible
guard, predicate and GPU work. Cancel wakes the waiter, detaches the
output and requests asynchronous stop. Join the consumer before destroying
the session. Destroy promptly on terminal errors or loss of demand.
Late callbacks hold only their own sink. Capture uses a serial callback,
queue depth five, one replaceable complete sample, one consumer candidate
and one accepted baseline. Retaining samples through synchronous command
completion avoids reusing producer memory early. No per-frame jobs or
pixel copies are queued. The existing graphics size ceiling applies
(32 MiB packed per image, excluding row alignment and framework overhead).
The existing Metal factory requires unified memory and can fall back to CPU.

## Results on macOS 26.6.2, Apple silicon, 2026-12-26

[Raw data](apple.csv) contains three fresh processes per path in the order
stream, shot, shot, stream, stream, shot. Each creates a 640×360 point
window and requests 1280×720 BGRA. All 240 transition and 240 static
comparisons passed. Numbers below are pooled across runs. Times are
microseconds and p95 uses nearest rank.

| Operation | n | Wall median | Wall p95 | CPU median | Max sampled RSS KiB |
|---|---:|---:|---:|---:|---:|
| Stream first frame | 3 | 129531 | 138337 | 32707 | 41488 |
| Shot first frame | 3 | 101809 | 122977 | 25677 | 39616 |
| Stream transition | 120 | 8936 | 19419 | 868 | 51840 |
| Shot transition | 120 | 24924 | 40926 | 1764 | 182032 |
| Stream latest, static | 120 | 39 | 184 | 36 | 51312 |
| Shot request, static | 120 | 22378 | 33412 | 1494 | 211216 |

First starts after initial drawing and own-window discovery. It includes
filter, Metal setup and receipt of verified pixels, with no previous map.
Transition starts before committing each unique eight-bit sequence.
It includes UI dispatch, drawing, capture, target checks, sequence pixel
verification, comparison and GPU completion. Shots repeat observations
until the code matches, never repeating the draw. Each process took 40
transitions and 40 static observations, without warmups. Outside timing,
the CPU oracle compares every tile against actual BGRA bytes and checks
each toggled bit's tile. Earlier pilots assuming only toggled tiles ever
differed failed on both paths. The exact cause of extra differences was
not isolated. The recorded runs require full CPU map equality and the
independent sequence check on both paths.

The stream improved median transition latency 2.79× and used about half
the process CPU per transition. Per-process transition medians ranged
from 8.67 to 8.99 ms for streams and 21.42 to 26.08 ms for screenshots.
First use cost more. These timings depend on compositor cadence, load
and scene. They do not establish 10×. No CUA timing because the pinned
nightly parity fixture covers AX reads and no equivalent capture path
was verified to stay exclusively inside the private window.

Static latest and shot request have different freshness guarantees.
All three separate 100 ms fresh requests on static stream content timed
out. No timeout counts as a successful read. A one-second blocked read
with an impossible fence measured median 6201 µs process CPU across three
runs, about 0.62% of a core including AppKit. CPU is process user plus
system, excluding GPU and compositor. RSS samples include fixture, oracle,
mapped surfaces and framework caches. The high shot RSS after repeated
CPU locks does not establish a leak or predict production memory.
No energy, long soak, other display scales, denied-access, GPU fault or
live adapter tests.

Each stream process also checks invalid arguments, timeout, predicate
rejection without baseline advancement, a slow consumer holding its
sample across twenty draws, cancellation from another thread, teardown
and reopen, resize during acceptance, stale rejection after restoration
and closure. Stream shutdown is asynchronous. No assertion about the
exact moment the OS releases its own resources.

The recorded timing series predates one additional guard check after the
frame wait and before the pixel predicate. A separate stream regression
revokes authorization at that point and verifies that no pixels reach the
predicate. Include the cost of the caller's guard when retiming this path.
