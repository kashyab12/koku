# Four exact values in changing order groups

This is an opt-in, read-only fixture experiment at driver 28f988d on macOS 26.6.2 arm64. It changes no native defaults, protocol, ABI, actions or targeting. The question is whether four named amounts have the expected values in one window. Each name must occur exactly once for its role. The selected items are the first, midpoint, penultimate and last. The last changes even in the sparse case.

## Why scan again?

A retained element plus unchanged child arrays cannot prove uniqueness. [The control](negative.py) puts a second textbox in the same window under another name before discovery. A getter then silently reports the original name on the second textbox, without adding a child or posting a notification. [Observed result](negative.txt) on the unchanged worker with MD_AX_INCREMENTAL=1 was success on the original amount. The default exact probe refused the duplicate. The batched reader rejected it even when the other value differed. A unit control also rejects identical duplicates. A late invalidation can make the pin fail safely on another run. Other controls cover stale values, protected fields with zero protected reads, modals, sheets and zero deliveries. None sends input.

[The reader](checks.py) combines four conditions into one fresh, generation-bracketed worker TREE, with MD_AX_TREE_ACTIONS=0 on its dedicated worker. It checks all occurrences before comparing values. It discards every row after that observation. This saves three tree traversals versus four PROBEs and skips capability discovery versus stock TREE. TREE reads values of unrelated nonsecure controls too. It retains the adapter's separate AXValue read after protection checks. No raw AX call tracing. A tree cannot prove continuous identity across reads, and no AX walk is atomic. Keep pins out of action preconditions and postconditions. These controls establish no production authority.

## Method

- Each arm gets its own processes bound to the same private fixture. Stock probes require the same positive generation across four separate checks. Stock tree enables normal capability discovery. Batch disables it. All three use the C++ worker, the same adapter and MD_AX_INCREMENTAL=0. Commands are OPEN, WAIT, PROBE and TREE only.
- CUA compact and full use separate embedded servers and MCP bridges, private sockets, no overlay or telemetry, and get_window_state with exact PID and window ID, accessibility on and screenshot off. Pinned version 0.86.1-nightly.20261225.51723782266, release archive SHA256 d70c5ecccaa7e9a51b8410fba67b3a36842373b70c84b6d6440ebbe73cec14d5, checked before extraction. Each session also verifies the executable version. Both modes parse the fixture's numerical Markdown fields because SwiftUI static text can be absent from indexed elements. Require identity, snapshot, no image, no truncation and equal returned and total counts. Record elements_complete separately. All tree paths check field and group counts. Only the four common conditions are scored. These endpoints return different metadata and support different follow-up operations.
- [AppKit and SwiftUI](fixture.py) use offscreen never-key, prohibited-activation windows. Each order contains eight named amounts inside an NSBox or SwiftUI accessibility group. A reset and seeded update precede each arm. Dense changes every amount, sparse changes one. A model pipe independently validates every amount, the seed marker, window identity, safety and zero deliveries after each attempt. No application outside this fixture is targeted.
- [Immediate](immediate.csv) starts after the update acknowledgement, one session per case with one first plus three warm attempts per arm. [Settled](reads.csv) uses three fresh sessions per case with one first plus 24 warm attempts per arm. Before each settled read, a separate observer waits for a 16 ms notification gap via WAIT, bounded to 512 iterations. This is a fixture preparation condition applied to every arm. It is neither a production fix nor a guarantee against late events. No stale result is retried. Both tracks keep the extra observer bound. Early exploratory pilots found unrelated window title labels in the tree and late SwiftUI notifications. The final field counter counts order items only.
- Pair zero measures first access after binding. Process startup with binding is separate. The CUA number also includes the version check and MCP initialization. Shared OS caches and randomized startup and first-read order mean these are not cold disk tests. Warm pair one is a seeded shuffle per case and session. Every subsequent warm pair reverses that order. The five positions in each CSV determine which side goes first for each comparison. Each 24-pair run has twelve of each order.
- Wall time covers requests, parsing, comparison and independent audit. observe_ms excludes the audit. Reset, notification gap, startup and resource sampling are separate. CPU is summed user plus system ms for the worker or server plus bridge. Fixture CPU includes the audit. Neither includes Python or the monitor. RSS and physical footprint are post-attempt sums in bytes. peak_bytes sums lifetime peak footprints, which need not coincide. Bytes count worker replies with 36-byte headers or MCP lines without newlines, excluding the inner socket and audit pipe.

## Results

**No 10× result.** The settled batch saved 2.05–2.94× at p50 against four individual probes, 1.11–1.49× against stock TREE, and 1.37–3.50× against CUA. All 2,250 settled attempts passed, including 90 first reads. CUA reported elements_complete=false throughout despite the matched field counts. The task is exact verification in this controlled fixture only.

Warm p50/p95 ms, 72 observations per cell, nearest rank. The three sessions ran on a shared machine. Each pooled p95 has just three higher samples. Scheduling, OS caches and asynchronous fixture effects limit extrapolation.

| Toolkit and update | Batch | Stock TREE | Four PROBEs | Compact | Full |
|---|---:|---:|---:|---:|---:|
| AppKit 8 dense | 1.82/3.93 | 2.08/4.20 | 3.73/6.62 | 4.91/8.80 | 6.38/10.54 |
| AppKit 96 dense | 8.49/15.05 | 11.83/18.42 | 20.57/35.16 | 18.81/33.79 | 21.94/32.61 |
| AppKit 96 sparse | 7.71/12.22 | 11.51/16.54 | 19.81/32.63 | 18.23/29.31 | 20.33/35.80 |
| SwiftUI 8 dense | 3.60/6.72 | 4.01/7.28 | 10.59/16.25 | 8.01/12.59 | 9.45/18.08 |
| SwiftUI 96 dense | 24.61/38.85 | 27.43/83.50 | 63.00/97.36 | 33.84/69.19 | 36.08/51.17 |
| SwiftUI 96 sparse | 22.49/33.17 | 26.64/33.20 | 59.86/84.91 | 31.59/42.43 | 34.26/48.20 |

The settlement check itself took 19.05/22.29 ms across settled attempts. Including that interval gives 46.23/65.64 ms for dense 96-field SwiftUI batch versus 55.36/92.57 compact and 57.79/71.63 full. With no settlement, **24 of 120 attempts returned MD_STALE**, all on SwiftUI. Of 12 immediate SwiftUI attempts per arm, batch lost 9, tree 7 and probes 8. Both CUA modes passed all 12 each. The worker rejects generation changes during a read. The independent model remained correct. This small diagnostic does not establish which notification caused each rejection. Do not use settled results to predict immediate update latency or reliability.

Dense SwiftUI 96 warm CPU and reply medians illustrate the remaining cost. Startup medians and maximum peak sums cover all settled cases.

| Arm | Driver CPU ms | Fixture CPU ms | Reply bytes | Startup ms | Peak bytes |
|---|---:|---:|---:|---:|---:|
| Batch | 2.002 | 22.627 | 7325 | 34.90 | 4555352 |
| Tree | 2.582 | 24.845 | 8742 | 34.79 | 4375128 |
| Probes | 4.307 | 56.735 | 144 | 34.44 | 4260440 |
| Compact | 3.504 | 28.423 | 10178 | 43.87 | 25379872 |
| Full | 4.622 | 29.496 | 26652 | 46.21 | 25756680 |

The fixture consumes much more CPU than the driver here. Even eliminating all worker CPU would leave substantial provider work. Avoiding that work while maintaining unique names would require reliable evidence that unvisited siblings cannot have changed. Branch membership and event silence failed that test.

## Reproduction

From a trusted driver checkout, first replay the offline reports and tests. The optional second report argument writes paired warm JSONL for the offline gate, one task per toolkit, size, change and CUA mode. Each comparison reuses the batch observations. Failed attempts stay in the export. The two modes are correlated.

```sh
python3 -B local/mac-verified-cost/test_report.py
python3 -B local/mac-verified-cost/report.py local/mac-verified-cost
```

For live fixtures use an isolated Apple silicon Mac with existing AX access, Swift 6, clang with C++20 and Python 3.13+. The first command below runs just the focused native negatives. The full command downloads and verifies the pinned archive and runs both studies in a fresh scratch subdirectory. Remove the private build directory afterwards. No other application, input delivery, screens, permission changes, exact binding command or live model required.

```sh
export MAKO_THREAD_SCRATCH_DIR="$(mktemp -d)"
sh local/mac-verified-cost/run.sh --test
sh local/mac-verified-cost/run.sh
```
