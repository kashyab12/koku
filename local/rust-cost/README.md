# Does unchecked Rust speed up snapshot lookup?

**Keep the safe code for this scan.** On macOS arm64 with rustc 1.93.1 at
optimization level 3, the compiler made `unchecked` an alias of
`safe_index`. Both names point to the same instruction in the linked binary
([compiler evidence](compiler.txt)). There was no extra bounds check to
remove. The alternate safe spelling using `get` produced different code
and used less median CPU time on all three inputs. That makes the way we
express the validation worth measuring before considering unsafe code.

## What this says about CUA

The [nightly tag](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266)
points at 6d0ed90. On Windows, [get_window_state](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-windows/src/tools/get_window_state.rs#L266-L294)
can skip the tree. When requested it budgets a walk, handles potentially
blocking provider calls and builds a snapshot. This pays for discovery and
a set of targets that later actions can use. [set_value](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-windows/src/tools/set_value.rs#L18-L58)
requires an admitted UIA target and checks disabled state and delivery
conditions. It already uses [unsafe Rust](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-windows/src/tools/set_value.rs#L89-L143)
to borrow a raw COM interface and call native methods. That places pointer
and lifetime obligations on the caller. It cannot make a provider reply
sooner. A snapshot-bound action can avoid repeating discovery while still
paying for live guards. Benchmark discovery separately and amortized over
verified actions, including invalidation and recovery costs.

This experiment starts **after** discovery. It models the uniqueness check
in [the local macOS driver](../../platform/macos/Driver.m#L140-L190) at
5288d77 with synthetic flat records. A second match or foreign owner late
in the list can invalidate the first hit, so returning immediately would
change the result. The study measures no CUA binary, AX or UIA calls,
tree construction, token resolution, serialization, mutation or verification
of live UI state. It cannot attribute a Windows action result to language,
compare Swift or Blood, or establish what other compilers and CPUs do.

## Results on 2026-12-26

Each cell gives p50 / p95 in ns per verified lookup, nearest ranks over 24
paired blocks per input. First is the first lookup in a fresh process after
fixture setup. Warm is the mean within one timed batch. CPU includes user
and system time. The [raw observations](raw.csv) retain all outliers.

| Rows and labels | Kernel | First wall | Warm wall | Warm CPU |
|---|---|---:|---:|---:|
| 64 fixed | safe_get | 208.0 / 292.0 | 49.6 / 93.9 | 49.4 / 66.5 |
| 64 fixed | safe_index | 208.0 / 291.0 | 57.5 / 201.9 | 57.3 / 79.0 |
| 64 fixed | unchecked | 208.0 / 334.0 | 57.3 / 140.4 | 57.3 / 79.0 |
| 64 fixed | cpp_scan | 209.0 / 333.0 | 50.5 / 99.9 | 50.2 / 70.4 |
| 4096 fixed | safe_get | 3500.0 / 3750.0 | 3425.5 / 10707.7 | 3091.8 / 4502.0 |
| 4096 fixed | safe_index | 4000.0 / 6125.0 | 3736.0 / 13478.3 | 3677.7 / 5127.0 |
| 4096 fixed | unchecked | 4000.0 / 121875.0 | 3769.5 / 14818.7 | 3658.2 / 5070.3 |
| 4096 fixed | cpp_scan | 3666.0 / 3916.0 | 3353.3 / 14388.3 | 3169.9 / 4619.1 |
| 4096 mixed | safe_get | 3500.0 / 4375.0 | 3013.8 / 5506.0 | 2988.3 / 3900.4 |
| 4096 mixed | safe_index | 4208.0 / 4416.0 | 4025.7 / 14015.1 | 3607.4 / 4755.9 |
| 4096 mixed | unchecked | 4208.0 / 6958.0 | 3554.0 / 6487.3 | 3552.7 / 4939.5 |
| 4096 mixed | cpp_scan | 3667.0 / 7625.0 | 3054.7 / 10689.8 | 3044.9 / 4541.0 |

The paired warm wall ratio (safe_index divided by unchecked) had p50 / p95
of 1.000 / 1.456, 0.984 / 1.286 and 1.016 / 2.389 in table order. These are
two measurements of identical code. The spread illustrates how noisy the
shared machine was. Even first-call p95 reached 121,875 ns in one group.
Avoid ranking small differences by wall time. The C++ route includes a
Rust wrapper with a tail branch to the C symbol. All three emitted bodies
inline the eight-byte comparison with a load and compare. No direct calls
remain inside them. Static instruction counts do not measure cycles.

Peak process RSS across all trials was 1,802,240 bytes. The single combined
executable occupied 463,784 bytes by file length. Each row takes 16 bytes
plus its label. A fixed 4096-row input uses 98,304 bytes of payload. The
kernels allocate nothing during lookup. RSS includes runtime, setup, buffers
and output. The shared executable and process high-water marks cannot isolate
language runtime size or explain full driver memory, power or disk use.

## Reproduce manually

Use Python 3.10+ for the archived report. For a fresh run use Apple silicon
macOS with rustc 1.93.1 and Apple clang 21 (see compiler.txt). From the
repository root choose a new output directory. No desktop access, network,
packages or permission changes are required.

```sh
python3 -B local/rust-cost/run.py report
python3 -B local/rust-cost/run.py run "${TMPDIR:-/tmp}/rust-cost-$$"
```

The runner builds release tests and a single benchmark executable, inspects
assembly and linked symbols, then deletes temporary build products. The
report validates the complete order and batch sizes and also prints paired
wall ratios relative to safe_index. The CSV records batch totals. First-call
CPU deltas include timer overhead and have microsecond resolution, so the
report suppresses those estimates.

* Every permutation of the four kernels runs once per case, sequentially.
  Each process measures one first scan, warms up over 32,768 rows and times
  2,097,152 rows. Inputs and function pointers pass through black_box.
  Every call checks its one-based result. All 3,244,320 measured scans
  across 288 processes passed. Cache contents and core selection are
  uncontrolled. Warm p95 describes batches, never individual request tails.
* Fixed labels share a seven-byte prefix. About one quarter of roles qualify.
  Mixed labels use a deterministic sequence of lengths 0–31 and ten roles.
  Each workload has one enabled role 7 matching Continue at the midpoint.
  This deliberately simple distribution omits Unicode conversion and OS objects.
* A missing match returns zero. Malformed ranges, invalid flags, foreign
  owners, ambiguous or disabled matches and violated input budgets return
  minus one. Release tests exercise each kernel against hand-set expected
  results and 1,440 range cases including empty slices and maximum u32
  values. A wide-integer oracle determines validity independently.
* Only the benchmark uses unchecked slicing. It validates both start and
  remaining length before creating the slice. The C++ implementation uses
  the same subtraction guard before reading bytes. Changing either check
  requires revisiting the safety argument in [study.rs](study.rs).
