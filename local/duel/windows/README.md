# Full workers on Windows x64

2026-12-26 • Windows 10.0.26300 • Node v24.22.3 • real UI Automation on a
controlled Win32 fixture. Neither worker showed a consistent latency lead.
The C++ executable was 2 KiB smaller. One earlier C++ press had an unknown
outcome. Treat reliability as unresolved.

| Metric | Pairs | C++ p50/p95 | Zig p50/p95 | Median Zig/C++ [95%] |
|---|---:|---:|---:|---:|
| Spawn through verified tree, ms | 28 | 38.40/44.42 | 38.33/40.21 | 1.001 [0.982,1.014] |
| Warm tree, ms | 168 | 9.20/9.94 | 9.22/9.96 | 0.998 [0.984,1.008] |
| Verified edit, ms | 84 | 54.92/58.89 | 55.07/60.55 | 1.002 [0.995,1.006] |
| Verified press, ms | 84 | 63.73/73.19 | 64.09/72.85 | 1.003 [0.997,1.009] |
| Worker CPU, ms | 28 | 156.25/187.50 | 148.44/218.75 | 1.045 [0.894,1.236] |
| Idle working set, MiB | 28 | 14.74/14.79 | 14.74/14.76 | 1.000 [0.999,1.000] |
| Peak working set, MiB | 28 | 16.01/16.11 | 16.01/16.11 | 1.000 [0.997,1.001] |

[Generated summary](summary.txt) includes OPEN, CPU phases and per-batch
ratios. The [records](raw/) retain the pilot and aborted attempt separately.

## What ran

The two full worker sources match the [C++](../cpp/worker.cpp) and
[Zig](../zig/worker.zig) ports. The base was 38d957f. The build used the
official Zig 0.15.2 aarch64-macos archive verified against the published
SHA-256. Zig's Clang 20.1.2 compiled C++20 at -O3 and a single unchanged
engine/bridge.c object at -O3. Zig used ReleaseFast. Both linked with
the same zig cc command targeting x86_64-windows-gnu and imported the
same UCRT DLL names. The stripped files were 27648 and 29696 bytes.
Both loaded the same unchanged Windows driver (294912 bytes, C++17 -O2).
Clang warned that the driver defines _WIN32_WINNT as 0x0A00 over the
equivalent 0x0a00. The [measured hashes](measured.sha256) matched the
destination and a second clean cross-build. No fake adapter or synthetic
throughput numbers enter this comparison.

The [private desktop launcher](../../windows-targeting/) confines each
batch to a 90-second kill-on-close job. No desktop switch or global input.
Each worker gets a fresh standard three-control window and a separate
native observer, both checked against the private desktop name. The
observer checks HWND ownership and never opens a driver session. OPEN
uses the fixture PID, exact title and flags zero. TREE must return one
Add button and one Entry textbox with the expected value. A button click
changes the edit to clicked and increments a native counter, giving RUN
a visible postcondition. Each edit and press includes a fresh validated
TREE, a single-step RUN with that generation and exact prior and desired
values, a verified count of one, and independent WM_GETTEXT and counter
readback. The final audit follows worker exit. A very late side effect
could escape detection.

Per worker all 28 measured launches, 168 warm reads, 84 edits, 84 presses,
28 generation mismatches (-3) and 28 already-met postconditions (-1)
passed. Negative cases also checked unchanged native state. The generation
test supplies a different token. It does not exercise an external mutation.
This covers one window shape and a subset of commands. No frames, large
trees, other providers, cancellation, ReleaseSafe or foreground tests here.

### Earlier failure

Batch 0 was a one-pair smoke test. Batch 1 stopped during the first C++
process on a press receipt of MD_UNKNOWN, cause MD_REFUSED, zero verified.
The exact repetition and resulting native state were not captured. There
was no paired Zig result. No replay or attribution to a language. The
[pilot patch](pilot.patch) reconstructs that earlier runner from run.mjs.
The final runner records immediate and final native state on negative
action receipts, retires the fixture without another send, and fails
analysis on any failed row. Both final batches used fresh jobs with 14
pairs each, chosen before collection. No executable changed.

## Interpreting the numbers

Each batch alternates process order, seven pairs each way, reversing the
starting order in the next batch. Only one worker runs at once. Fresh
process timings include spawn through OPEN or through the first parsed
and validated tree. Fixture setup is excluded. OS caches can be warm.
That first tree warms the six consecutive reads. Three edit/press cycles
follow, including first use. Node measures elapsed time with hrtime.bigint.
The records pair equal repetition indices within a process pair. Ratios
are medians of individual Zig/C++ times, so they can differ from ratios
of the displayed medians. P95 uses nearest rank. Descriptive percentile
intervals resample whole process pairs within each batch 4000 times with
seed 26300. The two batches share one machine. Background load, ordering
effects and UIA scheduling may correlate pairs. These intervals do not
establish equivalence.

Resource triples are cumulative GetProcessTimes kernel plus user ticks
(100 ns), peak and current working set bytes, sampled after the first
tree with no request pending, after warm reads, and after positive actions.
Peak and CPU end before negative tests and shutdown. Shared pages count.
Node, observer, fixture and out-of-process UIA work are excluded. The
15.625 ms CPU increments are coarse. Total measured CPU was 4078 ms for
C++ and 4438 ms for Zig. The paired median CPU ratio reversed direction
between batches, from 0.955 to 1.108.

## Manual reproduction

From the repository root with Zig 0.15.2 on PATH, Bash and patch, use a
fresh directory. The build script records the exact flags.

```sh
root=$PWD
out=$(mktemp -d)
(cd "$out" && bash "$root/local/duel/windows/build.sh" "$root")
```

Transfer only the contents of the resulting bin folder to an empty
temporary folder on x64 Windows with Node 24 on PATH. In cmd.exe there,
run each batch once. Inspect any failure before proceeding. Never retry
an uncertain action. The launcher starts Node on its own desktop.

```bat
set "BENCH_POPUP="
set "BATCH=2"
.\bench.exe
set "BATCH=3"
.\bench.exe
```

Collect batch2.jsonl and batch3.jsonl, then remove the disposable folders.
From local/duel/windows use Python 3 to regenerate the published report
or substitute the new logs directory for raw. The regression tests check
the frozen summary and rejection of incomplete, unsafe or mispaired data.

```sh
python3 report.py raw
python3 -B test_report.py
```
