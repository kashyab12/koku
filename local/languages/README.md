# Who owns the observation loop?

Changing the caller alone gave no evidence for a 10× gain. On one Apple M3 Max,
all four optimized implementations took **58–61 ns** per immediate observation
(rounded batch medians) when they owned the loop. Entering Blood from C for
every observation added about **22 ns relative to Rust**. The existing
[kernel experiment](../../experiments/languages/) uses a test backend for
dispatch. Here every read goes through the same compiled production
[macOS md_wait](../../platform/macos/Driver.m).

## Run locally

Use Apple silicon macOS, Xcode tools, rustc, Anomaly Blood and Python 3.10+
on PATH. From this directory run

```sh
python3 run.py                         # validate and summarize raw.csv
python3 run.py --measure /tmp/new-observations.csv  # choose a fresh path
python3 run.py --read /tmp/new-observations.csv
```

No CI, model, accessibility permission, live app or input required. Temporary
builds use MAKO_THREAD_SCRATCH_DIR when set. For inspection before cleanup,
run `sh build.sh "$out"` with an existing empty absolute directory and inspect
`otool -tvV "$out/measure"` at `_blood_batch`.

## Results

[Raw data](raw.csv) cover 48 rounds per cell. Each entry below gives median
ns/read and, in parentheses, the median **within-round difference** from
Rust in ns/read. Subtracting the two column medians can give a different
answer. Positive means slower.

| Entry from C | Observation | Rust | C++ | Swift | Blood |
|---|---|---:|---:|---:|---:|
| Once per batch | Current | 57.62 | 60.14 (+0.33) | 58.58 (+0.80) | 58.97 (+1.06) |
| Once per batch | Unchanged | 58.93 | 61.18 (+1.41) | 58.27 (−0.02) | 58.37 (−0.49) |
| Once per batch | Cancelled | 60.67 | 59.04 (+0.37) | 61.28 (+0.02) | 59.07 (+0.74) |
| Once per read | Current | 61.25 | 61.66 (−0.89) | 61.53 (+0.52) | 85.02 (+22.43) |
| Once per read | Unchanged | 59.27 | 60.50 (−0.19) | 61.23 (+0.77) | 83.84 (+22.73) |
| Once per read | Cancelled | 61.02 | 59.39 (−0.68) | 62.47 (−0.17) | 82.27 (+21.76) |

Blood took longer than Rust in 45, 44 and 44 of 48 single-entry-per-read
rounds respectively, versus 29, 22 and 28 with the loop inside Blood.
The linked Blood export calls a trap guard reset, setjmp and export entry
logic. Those run once per exported call. Batching amortizes that work while
preserving a native driver call per read. Loop placement also changes loop
and call overhead, so these numbers cannot price individual runtime functions.

The host was shared. Batch p95s (46th of 48) ranged from 117.68 to 863.53
ns/read. Load, CPU placement and frequency were uncontrolled. Keep all
outliers and treat small differences as unresolved. These are batch means,
with no claim about individual event tails or statistical independence.

## Controls and scope

* [Runner](runner.m) links all callers and a single backend into one process
  with separate compilation and no LTO. It constructs two private MDTarget
  objects with real condition locks and generation 2^34 + 7. One receives
  md_cancel. No md_open, window, event thread, capture or input. This white-box
  fixture depends on internal layout and the fields md_wait reads.
* Each timed block checks 50,000 zero-timeout reads for exact status and
  full-width generation. Current uses after=0, unchanged uses after=generation,
  cancelled uses after=0 on the cancelled object. Expected statuses are
  MD_OK, MD_TIMEOUT and MD_CANCELLED. Negative controls after timing require
  each wrapper to reject a wrong status and a truncated generation.
* CLOCK_UPTIME_RAW brackets either one exported loop or 50,000 calls to
  the same export with count=1. Time includes validation, autorelease pools,
  date creation and locking. No warmups or discarded batches. Each round
  shuffles the six conditions and runs all four languages consecutively
  within each. Each condition sees all 24 caller orders twice (seed 8192).
  The validator checks exact schedule, counts and positive elapsed times.
* Base 75dfbeb, macOS 26.6.2 (25G83), arm64, Python 3.15.2. [Build](build.sh)
  uses Apple Clang 21.0.0 (-O2 backend, -O3 C++), Swift 6.3.3 (-O whole
  module), rustc 1.93.1 (opt-level 3, panic abort), Blood 0.0.19
  (#54f5e63e, release opt 3).

CUA's [post-action wait tests](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-core/src/post_action_wait.rs#L103-L136)
distinguish default observation from skipping a report for one call. An
immediate generation read still performs observation. This experiment holds
that policy constant. It measures neither CUA nor waiting for a UI change.

Keep the native adapters and choose the orchestration language for correctness,
tooling and portability. A Blood worker can own a whole operation through
verification. Avoid calling into it for every poll. Even 1,000 crossings at
22 ns extra each would add only 22 µs. Before considering a whole-driver
rewrite, trace matched actions through transport, target resolution, native
calls, change notification and verified completion. Differences there can
persist with identical languages. This test cannot attribute cross-driver
speedups, compare native backend rewrites or predict Windows or Linux costs.
