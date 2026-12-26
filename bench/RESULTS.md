# Offscreen Mac measurements, 2026-12-25

These historical worker timings predate the C++20 migration. The [current commands](README.md) measure a different worker.

## CUA 0.86.1 nightly

Against [0.86.1-nightly.20261225.51723782266](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266), the Blood worker passed all 120 paired reads alongside CUA. Each row gives 30 alternating pairs, p50 / p95 in milliseconds and the median of per-pair speedups. The Darwin ARM64 binary archive had SHA-256 `d70c5ecccaa7e9a51b8410fba67b3a36842373b70c84b6d6440ebbe73cec14d5`.

| Workflow | Seed | CUA nightly | Mako worker | Paired speedup |
|---|---|---:|---:|---:|
| Verify two fields | [47](measurements/nightly-47.jsonl) | 5.57 / 45.46 | 1.01 / 10.11 | 5.83× |
| Maximum of 40 rows | 47 | 11.17 / 59.06 | 4.11 / 18.48 | 2.92× |
| Verify two fields | [193](measurements/nightly-193.jsonl) | 5.49 / 26.88 | 1.06 / 4.56 | 5.36× |
| Maximum of 40 rows | 193 | 14.23 / 74.76 | 4.81 / 50.14 | 2.81× |

These offscreen AppKit reads include transport, parsing and independent verification. CUA returns full output over MCP and Mako sends a compact tree over pipes. The comparison leaves visual inference, input delivery and full tasks unmeasured. [Reproduction commands](README.md#compare-a-nightly).

## CUA 0.86.0

**The Blood worker with the native Mac adapter was 4.5–4.7× faster on the form and 2.9–3.0× faster on the ledger than CUA 0.86.0.** These are paired median speedups on offscreen AppKit reads. No 10× result, model inference or production application performance is established.

## Paired Mac driver reads

Each row covers 30 pairs in alternating order. Both paths passed all 180 measured comparisons, including the application's independent audit. Times are p50 / p95 in milliseconds. Speedup is the median of per-round CUA time divided by Mako time. It can differ from the ratio of the two medians.

| Workflow | Mako path and seed | CUA 0.86.0 | Mako | Paired speedup |
|---|---|---:|---:|---:|
| Verify two fields | [Direct library, 47](measurements/run.jsonl) | 5.88 / 15.04 | 1.21 / 3.54 | 4.70× |
| Maximum of 40 rows | Direct library, 47 | 12.54 / 48.83 | 4.55 / 16.87 | 3.10× |
| Verify two fields | [Worker, 47](measurements/worker.jsonl) | 5.64 / 26.60 | 1.18 / 10.27 | 4.65× |
| Maximum of 40 rows | Worker, 47 | 11.33 / 76.91 | 4.32 / 34.04 | 2.88× |
| Verify two fields | [Worker, 193](measurements/repeat.jsonl) | 5.07 / 32.51 | 0.96 / 11.63 | 4.50× |
| Maximum of 40 rows | Worker, 193 | 15.25 / 88.84 | 5.60 / 32.42 | 3.01× |

Each path answered the same question. CUA uses embedded MCP with structured full output. Mako returns a compact tree through a local library or a private worker pipe. This is a comparison of usable paths, with different payloads and transports. It does not isolate language performance. Load varied between runs. No input or screenshot was needed for these two tasks.

## Earlier CUA version comparison

The installed 0.28.0 and upstream 0.86.0 executables passed strict signature verification with matching signing teams. The [0.86.0 Darwin ARM64 binary archive](https://github.com/trycua/cua/releases/tag/cua-driver-rs-v0.86.0) SHA-256 was `412c00fce748136335e64c15fc71fa333bf4233a9cdbfce57e8ffbc4270057ce`. See [protocol and commands](README.md). Times are milliseconds with one warmup excluded per driver and workflow. Both runs used seed 47, 30 alternating pairs per workflow, separate embedded servers and an independent fixture audit. No personal windows were targeted.

## AX reads through verification

| AppKit workflow | CUA | Successes across runs | First p50 / p95 | Second p50 / p95 |
|---|---|---:|---:|---:|
| Verify two fields | 0.28.0 | 60/60 | 14.38 / 18.70 | 22.28 / 86.55 |
| Verify two fields | 0.86.0 | 60/60 | 3.72 / 5.97 | 6.27 / 43.09 |
| Find maximum of 40 rows | 0.28.0 | 60/60 | 31.52 / 39.57 | 57.44 / 280.56 |
| Find maximum of 40 rows | 0.86.0 | 60/60 | 10.33 / 16.38 | 26.57 / 207.07 |

All measured reads passed the fixture guard. In the second run the median paired speedups of 0.86.0 over 0.28.0 were 3.79× and 2.64×. These are reciprocals of the reporter's current-over-old median ratios rounded to two decimals. Variation between runs makes comparisons against separately timed candidates unreliable. Run both drivers together.

Second-run stage medians follow. RPC includes server processing. CUA 0.86.0 reported integer AX walk and total server times. The older release did not report these in this interface.

| Workflow and version | Inclusive RPC | AX walk | Server total | Client JSON encode / decode | Decision | Oracle |
|---|---:|---:|---:|---:|---:|---:|
| Form 0.28.0 | 22.040 | — | — | 0.009 / 0.036 | 0.010 | 0.167 |
| Form 0.86.0 | 5.741 | 1 | 4 | 0.008 / 0.041 | 0.009 | 0.123 |
| Ledger 0.28.0 | 56.791 | — | — | 0.012 / 0.116 | 0.027 | 0.285 |
| Ledger 0.86.0 | 25.396 | 10 | 22 | 0.013 / 0.128 | 0.026 | 0.257 |

## Limits encountered during development

* Offscreen screenshot warmups returned no image for the SwiftUI board on both versions and the PDF chart on 0.86.0. The current embedded driver reported ScreenCaptureKit capture failure, disabled shell fallback and no SkyLight image. No valid capture latency, image fidelity comparison or desktop pixel action resulted. No permission or foreground workaround was used.
* Two distinct 0.86.0 AX write warmups failed. The first fill returned a tool error. The route warmup returned window_not_key and the fixture pipe was closed at audit. Delivery and focus effects are uncertain. Neither was replayed. No further desktop writes were run. No clicks, presses, typing, pointer moves or global input were requested. Use a dedicated disposable desktop for follow-up.
* Earlier independent trials on a different fixture recorded 10 paired verified fills with medians of 1285.86 and 560.35 ms, and 12 paired 1366 × 884 captures at 531.91 and 180.75 ms respectively for 0.28.0 and 0.86.0. Those timings excluded the final fixture audit or image decode, and an earlier press test tripped an activation guard. These figures provide context only. They cannot substitute for successful runs under the current safety checks.

## Fixture-rendered pixel control

No desktop driver participates in this table. Both test applications rendered their own 800 × 500 images. A deterministic color classifier received only pixels. The advance task sent a fixture-local command and verified a second image and exactly one app transition. Per-stage medians include both frames where applicable. Verification includes decoding and classifying the second frame.

| Workflow | Passed | Render | PNG | Decode | Decision | Execute | Verify | Oracle | Total p50 / p95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SwiftUI board | 30/30 | 1.93 | 5.75 | 1.73 | 1.21 | — | — | 0.50 | 14.33 / 73.82 |
| SwiftUI advance | 30/30 | 2.49 | 6.63 | 2.24 | 1.02 | 0.14 | 7.19 | 0.12 | 14.89 / 169.18 |
| PDFKit chart | 30/30 | 0.96 | 3.10 | 1.28 | 1.08 | — | — | 0.24 | 7.93 / 20.74 |

The first control run, before adding advance, passed 30/30 each with board p50 / p95 of 6.26 / 6.91 ms and chart 5.60 / 17.93 ms. Independent local echo calibration passed 100/100 each for 2, 4, 16, 20 and 32 KiB. Round-trip p50 ranged from 0.008 to 0.011 ms and p95 from 0.009 to 0.015 ms. Actual CUA transport, remote transport and model inference remain unmeasured.
