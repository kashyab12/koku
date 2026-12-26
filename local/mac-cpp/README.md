# Mac AX observation with the C++20 worker

On macOS 26.6.2 arm64 the new adapter identified the disabled field on every ledger read. It also reported `set` for the other 39 fields. The prior adapter could read their values but could not answer which field was disabled. All four paths returned the right 40 values and winning index in all 240 reads. No retries, image requests, inputs or fixture activations.

## What changed

The adapter now batches four window checks in one AX API call per window. The application window list and process, owner, title, identity and modal checks still run each time. The number of underlying Mach messages was not measured. Tree reads now request AXEnabled with metadata, check action names for enabled named controls and check writability for enabled named textboxes. Probes skip action discovery. Neither path batches AXValue with the secure-field check.

[Probes](probes.csv) used the six-row private AppKit form, checking Entry against Empty through the same worker on each path. Two sessions each ran one excluded first pair then 100 shuffled warm pairs. Before and after warm p50/p95 in ms were **0.790/2.035** and **0.726/2.143**. After was faster in 146/200 pairs. Median paired saving was 0.050 ms. The per-session medians fell from 0.688 to 0.631 and 1.056 to 0.885 ms. The pooled p95 got worse. Driver CPU fell from 154/278 to 135/261 µs and fixture CPU from 573/1123 to 526/1032 µs. No equivalent single-probe CUA result here.

## Cost of an audited read

[Ledger reads](reads.csv) use the same C++ worker with the adapter from f803dce or the updated adapter. CUA uses [this release](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266) in two separate embedded sessions. Each of two runs used fresh processes and 30 shuffled four-way pairs with equal seeds and a reset before each read. First reads after binding are recorded separately. The table gives nearest-rank p50/p95 for the 58 remaining pairs. Times are ms per task.

| Path | First reads | Warm elapsed | Driver CPU | Fixture CPU | Reply B |
|---|---|---|---|---|---|
| Before | 5.00, 4.51 | 3.267/4.203 | 0.631/0.850 | 2.476/3.103 | 2154/2159 |
| After | 4.96, 4.58 | 4.830/6.295 | 0.973/1.381 | 3.674/4.784 | 3498/3503 |
| CUA compact | 58.15, 58.01 | 8.470/10.318 | 1.695/2.254 | 5.439/6.434 | 5937/5947 |
| CUA full | 71.26, 66.26 | 10.448/12.706 | 2.551/3.418 | 5.810/7.105 | 17915/17930 |

Adding metadata and batching validation together cost a median paired **1.601 ms and 1,344 bytes** over the old tree. The new path took less elapsed time than each CUA mode in 57/58 warm pairs. Per-run medians were 4.78 and 4.86 ms versus compact 8.16 and 8.85 and full 9.76 and 11.31. This is one synthetic read task. CUA full also returned frames, parent indices, action lists and 40 unique element tokens. Compact reported disabled state in Markdown. Both modes reported `elements_complete=false` despite no truncation, 41/41 elements returned and exact fixture coverage. The adapter still lacks those handles, geometry and hierarchy. No general speed, parity or power claim follows.

| Path | Max sampled RSS B | Max sampled physical footprint B | Max sum of lifetime peak footprints B | Executables logical / allocated B | Counter read / write B |
|---|---:|---:|---:|---:|---:|
| Before | 20447232 | 3621440 | 3621440 | 136600 / 139264 | 0 / 0 |
| After | 20496384 | 3719768 | 3719768 | 136936 / 139264 | 0 / 0 |
| Compact | 57245696 | 22643768 | 22660152 | 26301696 / 26304512 | 8192 / 0 |
| Full | 57442304 | 22758456 | 22774840 | 26301696 / 26304512 | 0 / 12288 |

Wall time covers IPC, decoding, schema checks, decision and private fixture audit. Reset and sampling are outside. CPU uses Darwin rusage v4 user and system time, excluding Python and unrelated processes. The worker loads its adapter. CUA counts the server and MCP bridge together, the executable once on disk. RSS can double count pages and process peaks can occur at different times. File sizes exclude SDKs, themes, system libraries, archives, fixtures and build tools. Disk deltas cover sampled intervals only, including two one-second idle intervals per path. They depend on cache state. Reply sizes include the worker's 36-byte header or MCP lines without newlines. CSV timings are ms except CPU in µs. Ledger pair 0 measures idle, probe pair 0 measures first call.

## Reproduce

Run the offline checks from the repository root.

```sh
python3 -B local/mac-cpp/test_report.py
python3 -B local/mac-cpp/report.py local/mac-cpp
```

For a live run use an isolated Apple silicon Mac with existing Accessibility access, Git history including f803dce, Swift 6, clang and Python 3.13+. Use a short private scratch path for Unix sockets. Avoid concurrent UI tests.

```sh
export MAKO_THREAD_SCRATCH_DIR="$(mktemp -d /tmp/mac-ax.XXXXXXXX)"
sh platform/macos/test.sh --ax-only
sh local/mac-cpp/run.sh
```

The comparison pins the fixture and Python benchmark helpers with the old adapter, disables Line0, builds the current worker once and checks both the release archive SHA256 and the binary version. It uses only offscreen, never-key, activation-prohibited fixtures. The read-only CUA sessions target only the ledger PID and window with private sockets, telemetry and overlay disabled. Keep the two CSVs only after a successful run, then remove the scratch directory. The separate AX test makes one private press and edit. No foreground delivery, screen capture, user apps, models, GPU workloads or upstream desktop suite were tested here.

Recorded with Python 3.15.2, clang -O3 for the worker and bridge, -O2 for the adapters. Worker source SHA256 was 4d2f8483231be7d709d80e0e2eba67f0d9b2bc7bc03c93aa0e0e34c33713cfc4. The measured run reused the pilot's compiled Swift fixture after comparing the generated sources byte for byte.
