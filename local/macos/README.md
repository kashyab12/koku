# Local Mac accessibility comparisons

Both native variants use the pinned f803dce Mac adapter. Fetch that commit before running. For the current adapter use [the C++ comparison](../mac-cpp/).

The checked-in measurements describe the historical Blood worker. New runs build the C++20 worker with `sh engine/build.sh "$out"`. Measure it separately before drawing performance conclusions.

Apple silicon, macOS 14.2 or newer, existing Accessibility access, Xcode command line tools with Swift 6, C++20 and Python 3.13+ are needed. Run from a trusted checkout on an isolated test login. Leave permissions unchanged. No CI, input, screenshots, live models or external app targets. The script downloads the [nightly binary archive](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266), verifies its pinned SHA-256 before extraction and checks the executable version. The CUA server and client communicate over a private socket with overlays and telemetry disabled.

From the repository root, use a short, private, absolute path for scratch (at most 80 bytes for Unix sockets).

```sh
export MAKO_THREAD_SCRATCH_DIR="$(mktemp -d /tmp/ax.XXXXXXXX)"
PYTHONPATH=.:bench python3 -B local/macos/test_suite.py
sh local/macos/run.sh 30
python3 -B local/macos/summary.py local/macos/detail.csv
```

The script prints the new results directory. The last command independently summarizes the checked-in run. Run 47 and run 193 each use fresh processes and deterministic fixture seeds. Every round shuffles five arms over the same scene, resetting before each arm through the private fixture pipe. Full and compact share the same CUA client and server. First reads count. The first CUA arm may pay shared initialization. Setup, binding, reset, teardown and logging are outside the timer. Stop on the first failure, including a lost response. The current pair is written in a finally block, with unattempted arms marked error and time blank in samples. Setup errors can leave incomplete output. Check exit status before interpreting results.

## What the tests cover

- [AppKit snapshot](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_appkit_test.rs#L945-L973) motivates matching a static text marker by content. The marker case also requires both named fields, including the decoy.
- [Tree only](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/capture_contract_test.rs#L391-L414) motivates requesting AX without screenshots, rejecting image blocks and checking a known marker. CUA must echo the fixture PID and window number. Mako binds by PID and unpredictable exact title, with foreground flags zero.
- [AppKit non-BMP replacement](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_appkit_test.rs#L1521-L1547) motivates checking the entire Unicode string. The fixture itself changes its content. This checks readback only. CUA writes may activate a target and are excluded.
- Ledger extends the existing local task. It verifies all 40 exact strings and the independently computed winning row. A stale nonwinning value also fails.

[Fixture.swift](../../bench/Fixture.swift) prohibits activation, refuses key and main status, ignores mouse events and checks the offscreen bounds before ordering behind windows and on private replies. The fixture exits on activation or key/main notifications. These checks say nothing about other applications. No desktop inspection or global focus assertions are part of the suite.

## How to interpret the controls

[samples.csv](samples.csv) compares the stock Blood worker to CUA full output in rounded microseconds through decision and independent fixture audit. No separate lookup precedes these reads. [detail.csv](detail.csv) uses milliseconds except for byte counts, indices and seeds. Observe includes the driver round trip and client decoding. Oracle includes the fixture exchange. Nested metrics overlap.

- Worker tree includes private IPC, generation checks and the native tree call. Direct uses ctypes with one generation read. Their difference also includes different calling and scheduling costs. Direct receives JSON bytes, worker receives JSON plus its 36-byte header, and CUA counts MCP reply bytes excluding line terminators.
- Full uses structured CUA fields and the static marker in tree Markdown. Compact parses only the known fixture syntax from Markdown. Both validate the same answer. Full also exposes metadata such as action tokens. This is task equivalence only.
- CUA RPC includes server and transport time. [Server AX walk](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-macos/src/tools/get_window_state.rs#L530-L571) includes scheduling and snapshot construction, with launch wait deducted. CUA also [stores snapshot state](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-macos/src/tools/get_window_state.rs#L851-L870). Server times have integer-ms precision. The RPC residual includes uninstrumented work and rounding. [echo.csv](echo.csv) measures an independent /bin/cat pipe at representative sizes, including first calls. Never subtract echo time from RPC.
- Batch builds a scratch-only variant of [Driver.m](../../platform/macos/Driver.m) combining three window metadata reads into one AX request. The candidate keeps PID, identity, modality and minimized checks. Secure subroles still gate AXValue reads. Only fixture reads were tested. Do not deploy the patch without testing error mapping, modal windows and retargeting.

See [results](RESULTS.md) for this machine's measurements.
