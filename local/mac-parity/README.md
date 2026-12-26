# What does a Mac accessibility read buy?

Both native variants use the pinned f803dce Mac adapter. Fetch that commit before running. For the current adapter use [the C++ comparison](../mac-cpp/).

The checked-in measurements describe the historical Blood worker. New runs build the C++20 worker with `sh engine/build.sh "$out"`. Measure it separately before drawing performance conclusions.

On this 40-field AppKit ledger the historical worker answered “which row is largest?” but its tree could not answer “is Line0 disabled?” Both CUA modes did both. All 240 reads matched all 40 exact values and the winning index. This compares a common task, **not** interchangeable snapshots. There is no language, unsafe-code or GPU experiment here.

## Where the work goes

The [release](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266) tag resolves to 6d0ed90e7ed372a47125dd87e5144eb5b814a46c. These are source observations at that revision. The binary was hash and version checked, without rebuilding it.

* CUA’s [workflow](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/Skills/cua-driver/SKILL.md#L52-L56) expects a targeted read and subsequent action by snapshot and row. Finding the maximum here requires every field. A query would change the task if it excluded rows. [Full and compact](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-core/src/window_state_view.rs#L4-L23) shape an already constructed result. Compact omits the structured array here. [Walk and handle preparation](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-macos/src/tools/get_window_state.rs#L530-L571) precede [publication](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-macos/src/tools/get_window_state.rs#L845-L874). Full reported 42 visited nodes for 41 indexed elements, including the window. No count of visits from compact. A long walk timer does not establish repeat traversal. It includes scheduling, OS waits and snapshot work.
* [Scope](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-macos/src/ax/tree.rs#L679-L742) combines application children with windows for background discovery. The [walker](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-macos/src/ax/tree.rs#L895-L999) gates native menu descent. [The menu fix](https://github.com/trycua/cua/commit/041195c4ff9c9b193e5b356d111bb417018d3b36) documents why even reading children can run app code and hang. The [batch](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-macos/src/ax/batch.rs#L5-L137) normally asks for 18 attributes together, including position, size, value, hint, linked title, enabled, selected, range, URL and children. Deferred children, failed batches and timeouts change that path. Attribute count is not IPC count.
* [Action discovery](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-macos/src/ax/tree.rs#L1036-L1098) uses another API, sometimes followed by a writability or linked-label check. [The custom action fix](https://github.com/trycua/cua/commit/5d732ef5a681277b53a40c64ff95eaff57b34b12) and [regression test](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-macos/src/ax/tree.rs#L1295-L1337) explain why skipping unnamed groups loses real commands. [Retained native handles](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-macos/src/ax/snapshot.rs#L110-L151) support later operations. [Replacement tests](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-core/tests/snapshot_invariants.rs#L80-L94) cover stale members. These tests were inspected, not run.
* The [Mako adapter](../../platform/macos/Driver.m) at 5288d77 validated process birth, owner, unique title, window identity, modality and minimized state. It walked from that window, batched role, subrole, children, description and title, then fetched value separately for nonsecure nodes. Preserve that secure-field boundary. Its flat role/name/value rows omitted geometry, hierarchy, enabled state, custom actions and per-element identity. Equal names can be ambiguous. It refused duplicates on lookup and checked enabled state, window and capability before dispatch. Missing information at planning time does not demonstrate an unsafe dispatch. Window-only scanning can miss app-level menus, and the scan has no equivalent closed-menu child gating within its subtree. These last risks are source findings, untested here.

In the actual full response each text field had role, label, description, value, depth, parent index, frame, actions, enabled, element index and token. We required 40 distinct nonempty field tokens, frames, actions and parent keys. Compact had indexed Markdown, actions, a disabled annotation and snapshot ID. Its token column counts explicit structured field tokens only. The worker returned 40 textbox triples and a response generation. Line0 was disabled by construction in every case. The extra state is checked separately from the common answer. This does not test state transitions.

Both CUA modes reported elements_complete=false even with truncated=false and 41/41 returned. A preliminary assertion requiring true stopped the pilot. The measured run records that bit and requires an untruncated 41/41 response plus exact fixture coverage. No claim of general completeness. No stale answers, images, refusals or retries occurred in that run.

## Measurements

[Raw rows](reads.csv), macOS 26.6.2 arm64, baseline 5288d77, Blood 0.0.19, Python 3.15.2. Two fresh runs, 30 shuffled four-way pairs each. First means first read after launch, binding and MCP initialization, with shared OS caches and fixture. Each arm has its own live driver processes. No startup or cold disk claim. Pair 1 first-read totals in ms, in run order, then warm nearest-rank p50/p95 across the remaining 58 pairs. CPU columns are ms per operation.

| Arm | First two runs | Warm total ms | Driver CPU | Fixture CPU | Reply bytes | AX walk ms |
|---|---|---|---|---|---|---|
| Worker | 12.81, 114.09 | 7.16/108.58 | 1.09/2.11 | 3.96/8.91 | 2154/2159 | — |
| Worker + actions | 121.60, 14.20 | 9.09/87.44 | 1.49/2.68 | 5.41/9.29 | 2154/2159 | — |
| Compact | 103.27, 90.91 | 20.26/177.94 | 2.97/4.53 | 8.08/14.78 | 5939/5947 | 12/165 |
| Full | 167.31, 346.82 | 19.33/146.38 | 3.72/5.65 | 8.47/16.75 | 17916/17931 | 10/124 |

| Difference within each warm pair | Total ms p50/p95 | Positive totals | Driver CPU ms p50/p95 | Fixture CPU ms p50/p95 |
|---|---|---|---|---|
| Actions − worker | 1.51/51.58 | 36/58 | 0.345/1.110 | 1.131/5.266 |
| Compact − worker | 10.18/174.42 | 49/58 | 1.787/3.370 | 4.136/10.459 |
| Full − worker | 10.32/110.43 | 47/58 | 2.503/4.620 | 4.156/12.496 |
| Full − compact | 0.53/130.13 | 31/58 | 0.846/2.613 | 0.401/6.981 |

[Actions patch](actions.patch) adds one action-name copy and release per nonsecure tree node. No returned bytes changed in any warm pair. This estimates the marginal cost on Mako only. It neither implements action semantics nor apportions CUA latency. Full added 11,978 median paired bytes over compact. Wall-time tails were large on a shared machine. Avoid ranking these modes from the small paired wall difference. CPU and elapsed time differ substantially. No tracing of Mach calls, allocator behavior, scheduling or individual AX getters. No evidence that Rust safety checks explain the gap. A useful next test would expose enabled state in the existing metadata batch and verify changes, stale identity and secure fields before considering any action shortcut.

| Arm | Max sampled RSS B | Max sampled footprint B | Sum of process peak footprints B | Executable files logical / allocated B | Idle CPU µs in two ~1 s windows |
|---|---:|---:|---:|---|---|
| Worker | 20660224 | 3834456 | 3834456 | 238483 / 241664 | 0, 0 |
| Worker + actions | 20611072 | 3768920 | 3768920 | 238547 / 241664 | 0, 0 |
| Compact | 57589760 | 22987832 | 23004216 | 26301696 / 26304512 | 33.416, 0 |
| Full | 56311808 | 21611552 | 21627936 | 26301696 / 26304512 | 0, 0 |

[Sampler](usage.c) reads Darwin rusage v4 user + system ticks with Mach timebase conversion. Worker includes the loaded adapter. CUA sums embedded server and MCP bridge, counting the binary once on disk. RSS can double count shared pages. Peak sums are maxima of summed lifetime peaks, potentially at different instants, including setup. File counts exclude SDK, themes, OS libraries, caches, compiler, archives and harness. Recorded disk read/write counter deltas summed over measured windows were 0/0 B for both workers, 2072576/0 compact and 253952/8192 full. These exclude launch and inter-read I/O and depend on caching. Short idle samples cannot establish sustained idle power.

CSV total, observe, decision, oracle and server_ax_walk are ms. Total includes IPC, decoding, schema checks, answer and private audit. Fixture reset, sampling and logging sit outside. Verification differs with payload. CPU excludes Python and other system processes. Fixture CPU includes audit and possible asynchronous work. Worker bytes include the 36-byte header, CUA counts MCP response lines without newlines, excluding inner transport. Pair 0 is post-run idle only. Blank means unavailable. Order starts at zero.

## Current checks

Both the parity and startup runners accept an optional boolean `enabled` on each worker textbox. When present it must be false for Line0 and true for all other ledger fields. Missing metadata leaves the state unknown. The parity report counts reads with explicit confirmation of disabled Line0 (`disabled_seen=1`) separately from value correctness. An optional `actions` array may list `press` and `set`. The runners check its format without invoking actions. A successful read alone does not establish state parity.

## Opt in

Use a trusted isolated Apple silicon Mac with existing AX access, Swift 6, clang with C++20 support and Python 3.13+. No permission changes. From the root run the first two commands for offline checks. The last two build and measure in a new short private scratch directory. The runner downloads and verifies the pinned archive before extraction and prints the output directory. Keep the CSV only on successful exit. Remove the private scratch directory afterwards.

```sh
PYTHONPATH=.:bench:local/macos python3 -B local/mac-parity/test_parity.py
python3 -B local/mac-parity/report.py local/mac-parity/reads.csv
export MAKO_THREAD_SCRATCH_DIR="$(mktemp -d /tmp/parity.XXXXXXXX)"
sh local/mac-parity/run.sh
```

The [fixture](../../bench/Fixture.swift) keeps its offscreen, never-key, prohibited-activation and audit guards. Only the private seed pipe resets data. No input, focus changes, screenshots, external app targets or model calls. CUA uses private sockets with telemetry and overlay disabled. Stop on error. No inference about web views, popup compatibility, secure controls, real actions, Windows or other machines.
