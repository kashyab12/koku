# Four implementations of desktop driver operations

On one Apple M3 Max, C++, Rust and Anomaly Blood compared two 1440p frames in
about 0.68 ms at the median. Swift took 0.76–0.79 ms. The largest relative gap
was in a loop calling a test backend through the driver ABI. Blood took about
17 ns more per mixed attempt than Rust. With an AppKit element in the loop,
the median spread across all four was 4% (29 ns). These results give little
reason to choose a language on frame scanning or local AppKit latency alone.

## Results

Times are wall time per operation within a warmed batch. Percentiles describe
**48 batch means** using nearest rank (24th and 46th in ascending order).
RSS uses 48 process peaks. [Raw evidence](raw.csv) includes every batch.

| Batch mean, p50 / p95 | C++ | Rust | Swift | Blood |
|---|---:|---:|---:|---:|
| guard (ns) | 31.444 / 39.282 | 28.896 / 42.473 | 31.111 / 38.888 | 45.971 / 60.374 |
| success (ns) | 39.727 / 51.371 | 35.761 / 42.538 | 39.494 / 48.062 | 52.901 / 59.666 |
| appkit (ns) | 730.342 / 858.950 | 731.592 / 897.046 | 732.771 / 1127.550 | 759.529 / 836.325 |
| lookup (ns) | 1756.938 / 2586.467 | 1714.030 / 1941.284 | 1735.494 / 3069.173 | 1789.795 / 2936.635 |
| sparse (ms) | 0.679 / 1.112 | 0.687 / 1.129 | 0.764 / 1.232 | 0.684 / 1.050 |
| dense (ms) | 0.682 / 1.576 | 0.677 / 1.162 | 0.790 / 1.194 | 0.681 / 1.238 |
| RSS (MiB) | 36.625 / 36.656 | 36.672 / 36.688 | 36.609 / 36.625 | 36.656 / 36.688 |

The host ran other work. CPU affinity, frequency, temperature and system
load were uncontrolled. All outliers remain. Blood took longer than Rust in
47 of 48 paired guard rounds, but just 25 of 48 sparse scans and 23 of 48
dense scans. Treat the small differences in scan times among C++, Rust
and Blood as unresolved. A few slow batches can move p95 considerably.
These percentiles say little about single-action tail latency.

## What's timed

[The runner](runner.m) links the same Objective-C object into each executable.
Separate compilation without cross-language LTO keeps repeated kernel calls
opaque to the runner. It checks outputs with assertions enabled. No manual SIMD
or worker threads. All four use trusted fixed-size inputs and permit wrapping
index arithmetic. C++ and Swift use pointers, Rust and Blood use slices over
the same layouts. Timings include remaining bounds checks and runtime wrappers.
These are specific implementations with no claim to be the fastest possible.

CLOCK_UPTIME_RAW excludes compilation, startup, fixture creation, buffer
allocation, warmup and printing. The common runner includes the following
work in each case.

* **guard** cycles 250,000 times through five equally frequent outcomes
  (success, unmet precondition, stale send, wrong postcondition, timeout after
  send). **success** always takes the full path. After 1,000 warmups each,
  the language under test reads a 64-bit generation, probes the old textbox
  value, sends SET with that generation, requires a newer generation and
  probes the new value. It stops on failure and returns unknown for missing
  confirmation. No retries. Common implementations of
  [md_wait, md_probe and md_send](../../include/md_driver.h) check arguments
  and record call order. Timing includes scenario selection, fixture reset
  and checking every trace and result. It cannot isolate one FFI call.
* **appkit** takes the successful path 10,000 times after 1,000 warmups.
  It resets a process-local NSAccessibilityElement, reads role, label and
  value, sets its accessibility value and reads back. The reset is timed.
  Generation is synthetic. AppKit property operations are real. No window,
  activation, input injection, permission request, other app, AX IPC or
  event delivery is involved.
* **lookup** scans a flattened accessibility tree in preorder for the first
  exact pair of interned 32-bit role and name IDs. There are 8,192 nodes
  (64 KiB) and 1,024 deterministic queries, 25% misses and hits spread
  through the tree. After one warmup cycle, four cycles are timed, including
  checking every returned index. This excludes acquisition, JSON parsing,
  string interning and traversal of live objects.
* **sparse** and **dense** compare two tightly packed 2560 × 1440 BGRA8
  buffers. For each 32 × 32 tile, OR all pixel XORs and emit one 32-bit
  changed flag. Sparse changes the last pixel of 36 tiles. Dense changes
  every pixel of 3,240 tiles out of 3,600. Both scan every pixel without
  early exit. Three warmups precede 16 comparisons reusing the same buffers.
  Full masks are checked before and after each timed batch. Capture,
  encoding and transmission are excluded.
* **RSS** is the largest macOS getrusage high-water mark recorded in each
  process, in MiB. It includes AppKit, runner, runtime and two frame buffers
  totaling 28.125 MiB. It does not measure private heap or incremental
  runtime cost. The small differences do not establish a memory winner.

Measure actual target applications before extrapolating. There are no
measurements here of cross-process responsiveness, model inference,
end-to-end task success, Windows, Linux or another CPU.

## Reproduce

From this directory on Apple silicon macOS, put blood, clang, clang++, swiftc,
rustc and python3 on PATH. The runner removes its temporary build folder
under MAKO_THREAD_SCRATCH_DIR (or the system temporary directory) on exit.

```sh
python3 run.py              # validate and summarize checked-in observations
python3 run.py another.csv  # build, measure, validate and summarize a new file
```

[run.py](run.py) shuffles all 24 permutations with seed 8192. Each permutation
is followed by its reverse, with dense first on the second pass. Each language
appears six times in each position for each frame order. Each of 192 serial
processes runs the same cases with only frame order varied. CSV round and
position are zero-based. The check column holds the sum of call traces, sum
of lookup indices or count of changed tiles. Paired comparisons use elapsed_ns
for the same case and round.

Recorded on macOS 26.6.2 (25G83), Darwin arm64, SDK 26.5, Apple M3 Max
(14 CPU cores, 36 GiB), Python 3.15.2. [Build commands](build.sh) use default
CPU targets and dead-strip unused symbols.

| Source | Compiler | Optimization |
|---|---|---|
| [C++](kernels.cpp) and common runner | Apple Clang 21.0.0 (clang-2100.1.1.101) | -O3, C++17 for kernels |
| [Rust](kernels.rs) | rustc 1.93.1 (01f6ddf75), LLVM 21.1.8 | edition 2021, opt-level=3, panic=abort |
| [Swift](kernels.swift) | Apple Swift 6.3.3 (swiftlang-6.3.3.1.3) | -O -whole-module-optimization |
| [Anomaly Blood](kernels.blood) | 0.0.19 (#54f5e63e, store #c0ae8ad1) | --release --opt 3, staticlib |
