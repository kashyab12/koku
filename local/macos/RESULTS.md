# Mac read results, 2026-12-26

Historical run before the C++20 migration. Apple silicon, macOS 26.6.2, Python 3.15.2, Blood 0.0.19 release, stock adapter and worker at 75dfbeb. CUA 0.86.1-nightly.20261225.51723782266 darwin-arm64 binary. [Reproduction and test mapping](README.md).

All 900 observations passed across five arms. Each task has 60 matched scenes over two runs, without discarded warmups. Totals are elapsed milliseconds, p50 / nearest-rank p95. Speedups are medians of within-scene time ratios from detail.csv, before rounding to microseconds. A value above one favors the worker.

| Task | Worker | CUA full | Full / worker | Compact / worker | Worker wins vs full |
|---|---:|---:|---:|---:|---:|
| Marker | 1.67 / 20.57 | 7.85 / 58.76 | 5.53× | 3.78× | 58/60 |
| Unicode | 2.50 / 23.89 | 8.59 / 41.49 | 5.01× | 3.11× | 53/60 |
| Ledger | 9.71 / 88.42 | 25.29 / 123.79 | 2.69× | 2.33× | 50/60 |

**No task reached 10× at the median.** The machine was shared and tails were large. These measurements include scheduling and test only the read path. They give no evidence about input, images or model latency.

## What accounts for the difference?

1. **More work per call.** Median full CUA marker RPC took 7.58 ms, with a reported 6 ms server total and 2 ms AX walk. For ledger those were 24.70, 21 and 15.5 ms. The worker's entire tree request took 1.52 and 9.34 ms respectively. Both paths pay for cross-process accessibility reads. Mako's narrow tree returns role, name and optional value. CUA also constructs a reusable snapshot, formats Markdown and provides richer element metadata. The timestamps cannot price each feature separately.
2. **Output matters, but byte reduction overstates the benefit.** Median ledger replies shrank from 17,900 to 5,910 bytes in compact mode. JSON decode fell from 0.175 to 0.048 ms. Median paired full / compact was 1.20× on ledger, 1.46× on marker and 1.31× on Unicode. Even the compact path still walks the tree. The independent echo medians ranged from 17 to 662 microseconds with substantial jitter across sizes. A pipe alone doesn't reproduce MCP, daemon work or the AX calls.
3. **No clear worker penalty or consistent batching win.** Worker / direct paired medians were 0.92×, 1.10× and 1.09× in table order. Worker / batch was 0.88×, 1.11× and 1.13×. The batch variant won 24, 33 and 35 of 60 pairs. Keep it experimental. Before changing production code, measure AX request counts and per-attribute time on a quiet desktop. Preserve the separate secure-field check before reading values.

This comparison changes protocols and responsibilities together. The Mako path uses Blood, a C bridge and Objective-C AX calls. Swift runs the fixtures shared by both arms. These results cannot rank Rust, Blood, Swift or C++ as languages.
