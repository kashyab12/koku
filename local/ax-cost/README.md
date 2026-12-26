# What a Mac AX tree costs

For a ledger reader that only needs names, values and enabled states, launch its C++ worker with `MD_AX_TREE_ACTIONS=0`. Across four private ledgers this reduced median audited read time by 34–39% and median combined worker and fixture CPU by 29–38% against bbc4f63. It won 194 of 240 shuffled warm pairs. A client needing supported actions should keep the default.

The default still checks every named enabled control for AXPress and checks writable AXValue for textboxes. It folds the root metadata into the existing window validation batch, saving one AX API call per scan. Its paired median elapsed savings in table order were 0.113, −0.123, −0.091 and 0.206 ms. This was inconsistent, winning 131 of 240 warm pairs. The 8-field p95 got worse. No general speedup for full metadata was established.

## Where the work goes

The adapter reads metadata in one batch per node and reads AXValue separately after ruling out a secure role or subrole. The values mode removes two additional AX calls per enabled named textbox and one per other enabled named control. At 40 fields that avoids 78 calls on textboxes alone. This count comes from the code, not a trace of Mach messages. A disabled named control keeps an empty list. An enabled control omits unqueried actions. Capability checks for sending remain mandatory, and there is no cross-read cache.

On the grouped 96-field ledger, median driver CPU went from 4.318 to 2.329 ms and fixture CPU from 12.921 to 8.347 ms. Most CPU was in the app serving AX and the final audit. Most elapsed time was in observation, which includes IPC, decoding and schema checks. CUA reported a median 22 ms AX walk in both modes on this layout. Large elapsed tails exceeded the sampled CPU costs. Scheduling and other system work were uncontrolled. Even the baseline flat 40-field median varied from 6.62 to 23.11 ms across sessions. The values path lost 46 warm pairs and its grouped 96-field p95 exceeded the rich path's.

## Audited reads

macOS 26.6.2 arm64, Python 3.15.2. Each cell is nearest-rank p50/p95 in milliseconds over 60 warm samples. The suffix on the layout is the number of textboxes. Grouped layouts use eight NSBox columns with titles. Base uses the rich adapter at bbc4f63. Rich is the updated default and values is the updated opt-in mode. All three use the same C++20 release worker. Compact and full use separate embedded MCP sessions of [CUA 0.86.1-nightly.20261225.51723782266](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266).

| Layout | Reader | Total | Observe | Driver CPU | Fixture CPU |
|---|---|---|---|---|---|
| flat8 | base | 3.260/26.851 | 3.124/25.165 | 0.462/0.877 | 1.706/3.598 |
| flat8 | rich | 2.524/38.362 | 2.386/37.556 | 0.463/0.946 | 1.621/3.741 |
| flat8 | values | 1.976/25.362 | 1.774/19.684 | 0.284/0.665 | 1.219/2.897 |
| flat8 | compact | 6.518/57.131 | 6.221/54.138 | 1.528/2.513 | 2.451/4.369 |
| flat8 | full | 8.705/49.853 | 8.452/49.455 | 2.020/3.126 | 2.924/5.414 |
| flat40 | base | 10.477/91.908 | 10.223/90.609 | 1.831/3.026 | 5.778/11.850 |
| flat40 | rich | 11.467/79.858 | 10.677/79.486 | 1.758/3.136 | 5.956/12.336 |
| flat40 | values | 6.902/72.852 | 6.566/72.512 | 1.129/2.238 | 4.140/8.644 |
| flat40 | compact | 21.533/133.943 | 21.232/128.699 | 3.153/4.707 | 8.301/16.064 |
| flat40 | full | 29.535/131.617 | 27.083/130.899 | 4.011/6.473 | 9.621/15.558 |
| grouped40 | base | 9.812/34.143 | 9.515/33.804 | 2.165/3.099 | 6.636/9.246 |
| grouped40 | rich | 9.918/30.395 | 9.466/30.026 | 2.221/3.059 | 6.835/9.005 |
| grouped40 | values | 6.433/17.791 | 6.127/17.378 | 1.248/1.819 | 4.452/6.673 |
| grouped40 | compact | 17.653/44.534 | 17.301/43.892 | 3.186/4.745 | 9.456/15.409 |
| grouped40 | full | 18.611/65.282 | 18.257/50.819 | 4.131/6.104 | 10.056/15.099 |
| grouped96 | base | 18.997/86.121 | 18.438/85.734 | 4.318/6.524 | 12.921/20.482 |
| grouped96 | rich | 17.729/61.051 | 17.293/60.547 | 3.963/5.653 | 12.301/19.028 |
| grouped96 | values | 12.409/79.554 | 11.922/52.657 | 2.329/3.979 | 8.347/15.013 |
| grouped96 | compact | 28.168/92.600 | 27.736/92.068 | 4.658/6.794 | 17.842/28.474 |
| grouped96 | full | 32.142/120.013 | 31.706/119.575 | 6.746/8.841 | 18.810/25.161 |

Each layout ran twice with fresh processes. Each session used one first pair and 30 warm pairs in shuffled five-way order with equal seeds and a reset before each arm. Pair 0 in [the raw data](reads.csv) is the excluded first read after binding. All 1,240 reads passed without retry. Each checked the field count, unique names, values, disabled Line0 and winning index against the fixture's private pipe, with an independent arithmetic check. Total includes observation, decision and audit. Reset and sampling are outside. Darwin rusage v4 user plus system CPU counts the worker or both CUA processes together, and the app separately. It excludes the Python client. The CSV stores CPU in microseconds. Combined CPU medians use per-read sums.

CUA full also returned frames, parent indices, actions and unique tokens. Compact conveyed disabled state in Markdown. Both reported `elements_complete=false` despite matching expected field coverage and no reported truncation. CUA flattened groups. Only the ledger task is comparable. The opt-in adapter omits enabled action hints and the default still lacks CUA tokens and geometry. No real application, global input, image capture, power, model or general parity result is implied.

## Reproduce

From the driver root, verify the stored data offline with `python3 -B local/ax-cost/report.py local/ax-cost/reads.csv`. For a live comparison use an isolated Apple silicon Mac with existing AX access, Swift 6, clang, Python 3.13+, network access for the checksum-pinned CUA release and Git history containing bbc4f63.

```sh
export MAKO_THREAD_SCRATCH_DIR="$(mktemp -d /tmp/ax.XXXXXXXX)"
sh local/ax-cost/run.sh
```

The script builds both adapters and runs the private AX-only platform test, including a single press and Unicode edit. A separate regression compares all default and projected rows on the same secure, disabled and duplicate controls. The timed reads use a variation of the existing offscreen, activation-prohibited Swift ledger fixture. All CUA calls target only its PID and window with screenshots, overlay and telemetry disabled. Keep the resulting reads.csv after success and remove the private build directory. For the recorded run the build, tests, checksum and comparison commands ran individually in private scratch.
