# Resident Metal comparison pilot

Disposable C++20 / Objective-C++ fixture for mako-driver
b038dd5578b8f5040fc75c8861192c26738db012. Extract at the driver root.
Only this directory is new. No production registration, ABI or default changes.

```sh
cd local/metal-routing-validation
sh run.sh > fresh.csv
python3 report.py fresh.csv
sh run.sh -fsanitize=address,undefined -fno-sanitize-recover=all > checked.csv
python3 report.py checked.csv
```

Requires macOS, Apple Clang, unified memory Metal and Python 3. Run with
assertions enabled. The fixture includes graphics/metal_surface.mm once to
share private format and lock helpers. Do not link a second copy. Each
session borrows a live fixed-size SurfaceMetal workspace. The synchronous
caller keeps all inputs immutable while retained and supplies a nonthrowing
authority guard and monotonic stamps. One retained IOSurface becomes the
next left input without copying pixels. The stock kernel still creates
Core Video texture views per pair. A failed pure diff may recover on CPU
after the GPU is safe, then disables acceleration. Cancellation cannot stop
a driver wait. It fences publication at the final check. Pre-cancellation
and short output consume nothing.

## Why the schedule changes

The archived capture-router 100% case measured 5.75 µs CPU and 6.58 µs
routed median, with one Metal comparison in 64. Its CPU comparator stops
on the first changed row per tile. The router still traverses the map to
estimate changed area and samples the other backend. A tile with its only
change on row 32 counts just as much as one changed on row 1 despite
different CPU cost. That history also lags transitions by one frame.

The candidate probes the first visible row of a 4 by 3 grid of tiles on
the current pair while locked. Nine hits select immediate CPU diff under
those locks, without rescanning the map. Other shared pairs at or above
262144 pixels train two rolling five-sample medians, alternating initially.
Metal must beat CPU by 5%, with an alternate probe every 24 visits after
training. Timings include sampling, locking and synchronous comparison.
CPU handles smaller or nonresident pairs. Thresholds are heuristics.
Sampling affects scheduling only. Spatial aliasing, intermediate change
depths and cold or contended hardware can defeat prediction.

## Measurements

Apple M3 Max, macOS 26.6.2, Apple Clang 21.0.0, shared machine. Two
optimized final processes. Each line below covers all 420 calls per
variant including probes. Wall times in µs, nearest-rank p95. Setup is
one shared Metal workspace in ms, separate from comparisons. CPU uses
no Metal setup. The smaller size always runs first in each process.

| run / width | setup | CPU median / p95 | legacy median / p95 | adaptive median / p95 | mean CPU / legacy / adaptive |
|---|---:|---:|---:|---:|---:|
| 1 / 1919 | 45.42 | 711 / 1871 | 371 / 1603 | 351 / 1679 | 687 / 528 / 523 |
| 2 / 1919 | 45.40 | 709 / 1879 | 308 / 856 | 305 / 944 | 640 / 340 / 331 |
| 1 / 3839 | 1.47 | 2974 / 7184 | 582 / 1410 | 551 / 1544 | 2621 / 734 / 625 |
| 2 / 3839 | 0.85 | 3493 / 11619 | 774 / 4000 | 634 / 3809 | 4095 / 1194 / 1062 |

At 3839×2159 going from late changes to full changes (dense2), legacy
used Metal 58/60 and 52/60 times. Adaptive used CPU 60/60 both times.
Medians were 408 and 863 µs legacy, 93 and 95 adaptive, 95 and 105 CPU.
Mean mixed-workload speed relative to CPU was 4.19× and 3.85× at that
size, 1.31× and 1.94× at 1919×1079. Adaptive p95 lost to legacy in
three of four groups. First sparse phase mean also lost in all four.
At 1919 the first dense phase adaptive mean exceeded CPU by about 5%.
Keep experimental. These results do not establish a universal win.

## Scope and evidence

Three rotating private BGRA8 IOSurfaces are freshly written from seeded
data with changing padding. Seven consecutive 60-frame phases per size
keep history across boundaries. Sparse changes flip one bit at the last
pixel of approximately one tile in 13. Dense changes flip every pixel.
Late changes flip one bit at the last visible pixel of every tile.
Then dense repeats, followed by unchanged, sparse and alternating
sparse/dense. All six orders of CPU, existing routing::Router and
adaptive occur equally often per phase. Each shares the same publication
wrapper and pair. The measured push includes checks, retention, scratch
publication and completion. Painting, initial baseline and assertions
are excluded. Shared caches and order effects remain possible.

Every timed call checks its path, stamp, clipped tile map against the
generated change schedule and trailing canary. Separate assertions cover
stale stamps, resize, wrong format, short output, cancellation before and
during comparison, post-guard refusal and forced partial-write failure
with CPU recovery and retirement. Failure injection uses a fake comparator.
No real GPU failure was induced. No desktop, live stream, user input,
application, agent, energy or CUA comparison was tested.

Two initial compile failures involved the SDK Size name and mismatched
integer types in min. Both were corrected. pilot.csv records the first
successful exploratory run using 12 linearly spaced tile indices
floor((2i+1)*tileCount/24), which can collapse onto one column. Its
first setup was 441.5 ms and its smaller-size adaptive mean lost to legacy
441 vs 436 µs. Final runs use the spatial grid, skip residency queries
for CPU-only and add mixed storage assertions. run1.csv and run2.csv
are final optimized measurements. sanitized.csv is a separate successful
ASan/UBSan correctness run, excluded from speed claims. All four runs
passed 2520 timed assertions each for map equivalence. summary.txt contains
all phase results from python3 report.py pilot.csv run1.csv run2.csv sanitized.csv.
