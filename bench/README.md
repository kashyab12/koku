# Verified desktop benchmark

Measure one observation through an independently checked answer. See [measurements](RESULTS.md) for successes, refusals and limitations. This directory contains no driver binaries.

## Reproduce on a disposable Mac desktop

Use an isolated test login with existing AX and screen recording access. Never change permissions for a run. Use a private, short scratch path on a local disk for Swift build products, test homes and Unix sockets. Use Swift 6 with a recent macOS SDK, Python 3.13 and Pillow 13.0.0. Supply trusted executables for [CUA 0.86.0](https://github.com/trycua/cua/releases/tag/cua-driver-rs-v0.86.0) and 0.28.0. The runner checks version strings. Verify signatures and release hashes separately.

From the repository root, with MAKO_THREAD_SCRATCH_DIR, OLD and CURRENT set to absolute paths, run

```sh
S="$MAKO_THREAD_SCRATCH_DIR"
sh bench/build.sh
python3 -B bench/test_bench.py
python3 -B bench/run.py --old "$OLD" --current "$CURRENT" --rounds 30 --tasks read ledger > "$S/ax.jsonl"
python3 -B bench/run.py --render --tasks board chart advance --rounds 30 > "$S/control.jsonl"
python3 -B bench/transport.py 2048 4096 16384 20480 32768 > "$S/pipe.jsonl"
cat "$S/ax.jsonl" "$S/control.jsonl" "$S/pipe.jsonl" | python3 -B bench/report.py
```

Supply a library exporting [md_driver.h](../include/md_driver.h) to include the candidate. Use one invocation for a paired comparison. For example, with MD set to its absolute path, run

```sh
python3 -B bench/run.py --current "$CURRENT" --md "$MD" --rounds 30 --tasks read ledger > "$S/paired.jsonl"
python3 -B bench/report.py < "$S/paired.jsonl"
```

Use separate runs for `--tasks board` and `--tasks chart` with the same driver flags to attempt bound-window capture. If the compositor cannot supply an offscreen frame, keep the failure. Do not move the fixture onscreen, enable shell fallback or grant foreground access. Only on an unoccupied, disposable test desktop, `--disposable --tasks fill` and `--disposable --tasks route` opt into one AX value assignment per trial. **CUA may attempt to focus the target even for set_value.** The flag is an operator attestation. The runner cannot detect whether the desktop is dedicated. Never run writes on a live desktop. A refused, uncertain or failed write stops the run. Do not replay it.

## What is measured

* Four separately built test applications use native frameworks. They share a private stdin protocol. None reads a document from disk. There is no facility to attach to an existing PID or window. The child prohibits activation, disallows key and main status, ignores mouse events and checks its offscreen position before ordering behind other windows. It exits on activation, key or main notifications. This guard can detect trouble but cannot prevent a third party attempting focus. No claim about global focus or other apps follows from the fixture check.
* Each CUA version has its own embedded server, socket, home and MCP client with overlays and telemetry disabled. AX uses structured elements with full output on 0.86.0. The driver receives only the fixture PID and window number. Pixel tasks request an 800 pixel maximum dimension and disable AX. Returned identities are checked when present. Missing pixel identity prevents a paired ratio. A tool may do internal work outside the caller's visibility.
* Native sessions bind once by PID and random exact title with flags zero. Each read obtains a generation, then a fresh tree or BGRA frame into a bounded buffer. A write uses the observed generation and requires a second tree plus fixture audit. The caller does not infer success from a generation increment. This adapter is portable ctypes code, but the supplied fixtures and embedded runner require macOS. Synchronous library calls can block. Use a disposable test process.
* `read` verifies both AppKit fields. `fill` changes Entry and checks the decoy. `route` derives a destination and value from the observed batch. `ledger` finds the maximum among 40 changing AppKit entries, independently recomputed by the app. `board` locates a green tile among six SwiftUI queues. `chart` transfers the same unmodified pixel rule to a generated PDFKit chart. The ledger and chart are held-out workflow variants, not statistical holdouts from a trained model.
* The separate `--render` control uses SwiftUI ImageRenderer and PDFKit thumbnails to generate PNGs. It never invokes a desktop driver. Only this control offers `advance`, a private app command chosen from pixels, followed by a fresh image classification and a fixture check for exactly one transition. The visual rule uses a 96 × 60 RGB thumbnail and votes by tile. No model, network inference, click or keypress is involved.

## Reading JSONL

Each task discards one warmup per driver (i = −1), then rotates first position each round using identical seeds within a pair. Set `--seed` to change inputs. The reporter gives successful trial counts, errors, failed warmups, median, nearest-rank p95 and maximum. Incomplete runs have fewer rows. Inspect exit status and failures before comparing. Paired ratios divide 0.86.0 time by the other driver's time within each round. A value above one favors the other driver. The median interval uses binomial order statistics assuming independent pairs. Shared-machine load can violate that assumption. Equal resolution alone does not establish equal fidelity or safety.

All timings are elapsed milliseconds. Missing metrics are unobserved. Total starts after fixture setup and ends after the independent audit. It excludes compilation, startup, binding, scene preparation and logging. Observe, decision, optional pre-write guard, execute, verify and oracle are phases. Verify includes any second observation. Lower-level stages nest within them and accumulate over calls. Never add nested values to total.

* RPC includes pipe, MCP, daemon and driver time. JSON encoding and decoding are client work. Server metrics come directly from optional CUA timings in integer milliseconds. Capture and encode zeros for AX-only calls mean those stages were unused. Native capture measures md_frame including output transfer. Tree measures md_tree including serialization.
* Render RPC includes drawing, PNG encoding, scheduling and pipe transfer. Receive tail only measures consumption after the header, which can already buffer image bytes. The separate cat echo measures local round trips including client buffering at fixed payload sizes. It cannot isolate CUA transport. No residual is labeled inference.
* Decision is local rule execution. Oracle is a private fixture exchange and validation. No end-to-end timing here includes an LLM. A field's live string value does not establish document persistence.

## Include the C++20 worker

Use a C++20 compiler. From the repository root build the [worker](../engine/README.md) and [Mac adapter](../platform/macos/README.md) in the same private scratch directory as the fixtures. The test uses a stub adapter and needs no desktop access. The paired run needs the isolated desktop described above.

```sh
S="$MAKO_THREAD_SCRATCH_DIR"
sh engine/build.sh "$S"
sh platform/macos/build.sh
WORKER="$S/worker"
MD="$S/libmd_driver.dylib"
PYTHONPATH=. WORKER="$WORKER" python3 -B bench/test_bench.py
PYTHONPATH=. python3 -B bench/run.py --current "$CURRENT" --md "$MD" --worker "$WORKER" --rounds 30 --tasks read ledger --seed 47 > "$S/worker.jsonl"
python3 -B bench/report.py < "$S/worker.jsonl"
```

Repeat with seed 193 and a separate output path. The worker mode is restricted to reading accessibility trees. Each application has its own worker process. The timer includes the private pipe request, both generation reads around the tree, data transfer, decoding, decision and fixture audit. Binding, worker startup and shutdown are outside the timer.

## Compare a nightly

Set CURRENT to the verified nightly binary. The [Mac runner](../local/macos/run.sh) shows the pinned Darwin arm64 archive URL and SHA-256 check before extraction. With the worker and library built as above, pass the exact version to both commands so the comparison has the correct baseline.

```sh
v=0.86.1-nightly.20261225.51723782266
for seed in 47 193; do
  PYTHONPATH=. python3 -B bench/run.py --current "$CURRENT" --current-version "$v" --md "$MD" --worker "$WORKER" --rounds 30 --seed "$seed" --tasks read ledger > "$S/nightly-$seed.jsonl" || exit 1
  python3 -B bench/report.py --current-version "$v" < "$S/nightly-$seed.jsonl"
done
```
