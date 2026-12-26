# GTK driver costs and X11 stale presses

Manual experiment on Linux ARM64 at 5288d77. All changes live in this folder.
No driver API or normal caller changes. From the repository root with native
ARM64 Docker, curl and Python 3, choose a fresh output directory.

```sh
sh local/linux-efficiency/run.sh /tmp/gtk-cost-new
python3 -B local/linux-efficiency/test.py /tmp/gtk-cost-new
python3 local/linux-efficiency/report.py /tmp/gtk-cost-new
```

To audit the checked-in observations offline, substitute
`local/linux-efficiency/raw` for the output directory in the last two commands.
Keep Python assertions enabled. The Docker run uses a disposable 2 CPU, 2 GiB
Debian container. It installs the same packages as the [prior experiment](../../experiments/linux-latest-benchmark/),
disconnects networking, verifies the Linux ARM64 archive SHA-256 and CLI
version (CUA 0.86.1-nightly.20261225.51723782266), builds the native driver
and runs its [regression suite](../../platform/linux/run.sh). No host desktop,
volumes, credentials, inference or CI. Package revisions, load and timings
can vary. The raw files omit paths to homes, process IDs and desktop contents.
A fixture image is produced locally on X11.

## What changes

A test-only GDBus interposer on the Mako adapter observes the existing signal
callback on the same private context in both arms. The callback runs first.
Every generation advance is retained. The baseline uses the [stable adapter](../linux/)
unchanged in behavior. For paced X11 presses, a TextChanged event since
the last BoundsChanged suggests layout may be pending. Before observing,
drain notifications and, only if pending, wait via md_wait for bounds
or a budget of 17 ms (roughly one 60 Hz interval, rounded up to ms).
A busy callback can overshoot. This is a fixture hypothesis, no guarantee
about frame rate, source widget, actual paint, or which event comes next.
Neither expiry nor an event certifies freshness.

In both arms the adapter then brackets a fresh tree with generation reads.
At most three inconsistent preparations are discarded. The client checks
the value and unique target. The sole send still checks generation, window,
modal state, duplicate names, target path twice, enabled state and action
metadata. There is no replay even on stale or unknown. Event counts cover
the interval after observation through return from md_send as processed by
the driver. Late deliveries can fall outside. The stale negative mutates
GTK and refreshes the tree between observation and press. It and a disabled
button must be refused with no mutation. Native modal and twin-window tests
run separately without the interposer. A separate [build script](build.sh)
splices measurement hooks into the existing adapter and session files
only inside the disconnected container.

## Denominators

Three new private sessions per arm. Xvfb/Openbox or Weston nested in Xvfb
with DISPLAY unset for Wayland clients. X11 arm order reverses in run 2.
Each task has 40 pairs per session with alternating first driver, reversing
the initial driver in run 2. First means pair zero after binding for that
task. Drivers and the app are reused across tasks in capture/read/edit/press
order. No launch, installation or filesystem cold-cache claim. Bind times
measure md_open RPC versus CUA list_windows RPC, distinct responsibilities.
The static 640 × 360 X11 capture must match GDK byte for byte after decoding.
Weston declines are checked explicitly. Read changes the input before the
pair. Each edit uses a distinct value. A press must increment exactly once.
The independent GTK pipe checks both entry and count after each attempt.

Latency includes socket RPCs, fresh lookup for actions, PNG decode for
capture, and GTK audit. The initial audit and reference image comparison
are outside. Nearest-rank p50/p95 include only pairs with two passes.
CPU uses Linux process clocks across threads, averaged per attempt including
declines. The immediate sample brackets the entire operation, including both
audits and image comparison. Client and GTK clocks are separate. Block
deltas span both drivers' turns, include background work, and add reaped
children separately from /proc stat cutime+cstime at USER_HZ resolution.
Direct child counts at checkpoints can miss transient helpers. Detached,
unreaped or still running children can escape attribution. Shared X,
compositor and bus process clocks are sampled by name at block boundaries,
without assigning them to either driver. These are process costs, not
whole-machine power or GPU measurements.

VmHWM is per-process peak resident memory through the last checkpoint.
Mapped bytes sum logical file sizes of distinct regular file paths still
mapped there. Shared libraries can count on both sides, partially mapped
files count in full, and Python packages and other unmapped dependencies
can be absent. Neither measure estimates exclusive installed size.

## Observed 2026-12-26

GTK 3.24.38, Python 3.11.2, Weston 10.0.1, Debian Bookworm ARM64.
Times in µs. First and warm columns are paired-success p50/p95. Each first
column has just three observations so p95 is the maximum. Warm n counts
complete pairs. CPU per attempt spans all 120 attempts including firsts,
using the whole block process delta plus reaped children as separate terms.
[Raw sessions](raw/) include in-call CPU and audit times too.

| Backend and task | First Mako | First CUA | Warm n | Warm Mako | Warm CUA | CPU Mako | CPU CUA |
|---|---:|---:|---:|---:|---:|---:|---:|
| X11 capture | 11059/30603 | 8461/16163 | 117 | 5506/22398 | 5370/21567 | 5316 | 2686 |
| X11 read | 2585/8587 | 6065/12000 | 117 | 1427/9507 | 4267/26210 | 1396 | 2704 |
| X11 edit | 4792/6959 | 6905/23775 | 117 | 4063/18559 | 9775/37320 | 3697 | 7201 |
| X11 press | 9000/20849 | 24190/29076 | 108 | 5192/16247 | 16905/26556 | 4192 | 6579 |
| X11 paced press | 24368/30047 | 36540/52419 | 117 | 14751/25993 | 17138/37473 | 5561 | 9293 |
| Weston read | 1866/3714 | 17527/20468 | 117 | 2136/6446 | 19288/48236 | 1712 | 4258 + 4083 |
| Weston edit | 10253/17757 | 45180/59165 | 117 | 5387/14742 | 36681/53615 | 4036 | 6957 + 7583 |
| Weston press | 8271/9226 | 94291/109576 | 117 | 8718/23532 | 93003/114084 | 6178 | 10364 + 8083 |

Only Mako's baseline X11 presses saw unexpected refusals (2, 2, 5 across
sessions). All nine were stale without mutation, with three BoundsChanged
and no other generation-changing events observed after lookup. Four
occurred with Mako first, five with Mako second. The paced arm completed
120/120. It skipped waiting 70 times, observed bounds 48 times and exhausted
the budget twice. Discarded preparation trees increased from 12 to 34.
The client never sent twice. Both drivers passed both negative checks in
all nine sessions. Each explicitly declined all 120 Weston captures.
CUA spent 1932 + 3000 µs CPU per Weston capture decline versus 419 for Mako.
No direct children were present at checkpoints, yet reaped CPU on Weston
was substantial. This identifies work outside the server process without
identifying executables or assigning that cost to traversal.

Keep pacing opt-in. It traded a lower observed refusal rate for a much
higher median and higher block CPU. Modes use separate sessions and share
one changing fixture with CUA. The control's CPU also moved substantially.
Forty-nine of fifty waits occurred with Mako first. Alternating order
sometimes puts two presses by the same driver back to back. Three sessions
cannot establish a universal reliability improvement. A useful next test
would overlap layout observation with the previous action's independent
verification, while retaining a fresh generation bracket before the next send.

| Largest final process reading | Mako peak KiB | CUA peak KiB | Mako mapped bytes | CUA mapped bytes |
|---|---:|---:|---:|---:|
| X11 baseline | 24760 | 55776 | 23717684 | 39099560 |
| X11 paced | 24828 | 44116 | 23717684 | 39099560 |
| Weston | 20988 | 36172 | 23378228 | 39099560 |

The C shared library was 77,816 bytes, instrumented Python adapter source
4,130 bytes and diagnostic interposer 70,200 bytes. The released CUA binary
was 34,083,936 bytes. These have different deployment requirements. Mako
here includes Python, Pillow and native dependencies. It offers a compact
bound semantic tree. CUA runs an embedded server with window discovery,
richer state and snapshot-token targeting. See the [upstream call paths](../linux/#where-time-can-go).
Extra checks and helper work can serve real compatibility and safety needs.
The measurements cannot isolate allocator, language safety, GPU, specific
CUA branches or AT-SPI request counts inside that binary.

CUA used roughly half the driver CPU for X11 capture. Its average warm
client cost including reference checks was 10206 µs versus 8047 for Mako.
Profile client decode and pixel checks separately before inferring an
end-to-end CPU win or proposing GPU transfer. Static Xvfb pixels say little
about hardware capture, moving content, permissions, or ordinary desktops.

### Verification notes

The [pilot](raw/native-pilot.txt) stopped in the separate native foreground
suite. After a verified drag the next X11 scroll returned MD_STALE despite
a 25 ms quiet check. No action was repeated. This case uses synthetic
pointer input and a different fixture. It was outside the semantic press
trace, so its signal cause remains unknown. The launcher now runs that
suite last and propagates failures. The nine paired sessions completed
before a host-side percentile calculation failed on an iterator. The
corrected report and its iterator regression test ran on the saved data.
The [independent native run](raw/native.txt) passed all 15 cases in a
fresh disconnected container, including active X11. The pilot failure
remains unresolved. The final launcher stages were checked separately.
