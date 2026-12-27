# A fresh value for a known control

The opt-in [macOS value probe](../../platform/macos/README.md#repeated-value-checks-on-a-known-control) exceeded 10× on single-field updates in both 192-control fixtures. When every value changed, only the 512-label SwiftUI case reached 10× over the default driver. Keep the default for global uniqueness checks, changing selectors and unfamiliar providers.

## Measured limits

macOS 26.6.2 arm64, Apple clang 21.0.0 with deployment target 14.2, Swift 6.3.3 in Swift 6 mode. The following are verified **warm p50 / p95 milliseconds**. The factor divides the default median by the indexed median before rounding. Wins compare the two on the same seed. All 880 warm and 22 first measurements in the three CSVs returned the expected result and passed the independent model audit.

| Fixture | Changed / total | Default | Indexed | CUA compact | Factor | Wins / 40 |
|---|---:|---:|---:|---:|---:|---:|
| AppKit | 1 / 192 | 15.294 / 40.630 | 1.270 / 4.033 | 46.910 / 88.039 | 12.04× | 39 |
| SwiftUI | 1 / 192 | 46.657 / 91.181 | 2.657 / 4.619 | 80.812 / 147.817 | 17.56× | 39 |
| AppKit | 8 / 8 | 2.470 / 10.405 | 1.760 / 17.011 | 9.407 / 47.280 | 1.40× | 25 |
| SwiftUI | 8 / 8 | 4.027 / 55.351 | 1.835 / 10.811 | 11.362 / 66.558 | 2.19× | 35 |
| AppKit | 192 / 192 | 23.472 / 108.643 | 3.055 / 28.172 | 102.558 / 289.607 | 7.68× | 39 |
| SwiftUI | 192 / 192 | 52.180 / 229.056 | 5.528 / 47.337 | 111.160 / 269.236 | 9.44× | 38 |
| AppKit | 512 / 512 | 84.290 / 463.471 | 9.680 / 123.319 | — | 8.71× | 37 |
| SwiftUI | 512 / 512 | 124.647 / 606.486 | 10.334 / 97.896 | — | 12.06× | 39 |

The eight-field AppKit p95 regressed. First checks pay for discovery. For example, the first 512-label SwiftUI check took 579.369 ms indexed versus 260.244 ms default. System load, pending notifications and the order of first reads can affect these small samples. The single-field study and dense studies ran separately. Do not infer a causal difference between runs.

## What was timed

- A never-key, prohibited-activation offscreen child sets the values to a reset state and then to a seeded state before **each** arm. The AppKit field uses NSTextField. The SwiftUI label uses Text in NSHostingView. The last control's expected value is seed plus its zero-based index. Each arm checks this value, then asks the fixture over a private pipe for its model state, seed marker, window identity, safety and delivery count.
- The total includes the lookup, comparison and pipe audit. Observation alone is in the CSVs. Process startup, binding and fixture changes are outside both. Two driver sessions share one library and have independent observers. Arm order is shuffled within each pair. Pair zero records first calls and is excluded from warm statistics. The p95 is nearest rank. Every sample includes its result code. Avoid ratios for incomplete or failed tasks.
- CUA 0.86.1-nightly.20261225.51723782266 uses its embedded server and MCP bridge with a private socket. The equivalent task uses get_window_state with compact AX output, exact PID and window ID, and no image. It parses the rendered tree because SwiftUI static text was absent from the element list. This includes transport and more data than a direct in-process md_probe. There is no claim of equivalent API cost. A separate 256-field AppKit pilot returned truncated output. We stopped that pilot and omitted CUA from the 512-control study.
- These are driver observations of private fixtures. They do not measure inference, an action loop, desktop input, graphics, or third-party application compatibility. The indexed mode still transfers child arrays. It saves per-leaf metadata calls and does not guarantee constant time.

## Reproduce

Use a trusted checkout with existing Accessibility access and a current macOS arm64 SDK. From the driver root run

```sh
export MAKO_THREAD_SCRATCH_DIR="$(mktemp -d)"
sh local/mac-delta/run.sh --test
sh local/mac-delta/run.sh 40
for file in local/mac-delta/*.csv; do
  PYTHONPATH=bench python3 -B local/mac-delta/study.py "$file"
done
```

The test-only command is offline. It runs the AX-only suite with both settings and checks an unrelated sibling's AX role read counter for hits, layout invalidation, periodic rediscovery and fallback above 32 branches. It checks a 4,096-child overflow, silent value, name and protection changes, zero protected value reads, duplicate controls, retained detached control with an identical replacement, modal, sheet, replacement window and cancellation. The test edit to a replacement must be refused with the new fixture's value unchanged. No event is posted.

The study command also runs the tests, verifies the release archive digest and executable version and writes [pairs.csv](pairs.csv), [sparse.csv](sparse.csv) and [large.csv](large.csv) in a new scratch subdirectory. The final loop reads the committed measurements. APPKIT denotes text fields, HOSTED denotes SwiftUI and rc 1 denotes success.
