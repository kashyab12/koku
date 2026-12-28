# Opt-in C++20 v1 client for the fake worker

Base mako-driver b038dd5578b8f5040fc75c8861192c26738db012. Extract at the driver root. Only use fresh trusted private output directories. The executable loads worker and md_fake.so from that directory. Never substitute a real adapter or accept an untrusted path.

From the driver root with Clang and a C++20 standard library, run the demo and native tests without Python.

```sh
out=$(mktemp -d)
sh local/native-cu-client/check.sh "$out/native" release
```

For a standalone rerun use `"$out/native/demo" "$out/native"`. To include differential tests with the existing Python oracle, tee, cmp and shasum, run these in the same shell. Discard the temporary directory afterwards.

```sh
sh local/native-cu-client/check.sh "$out/release" release --oracle
sh local/native-cu-client/check.sh "$out/sanitize" sanitize --oracle
```

## What runs

- build.sh builds the pinned worker via engine/build.sh and only the v1 fake from engine/fake.c. No exact bind, foreground flag, model, network or real input.
- client.hpp implements commands 1–7. One serialized owner and one pending request. begin_wait or begin_run allows cancel before receive. Always drain the original receipt. Cancellation can lose to completion. A cancellation after dispatch can leave an unknown outcome. No concurrent use or background cancellation thread.
- fixture.hpp launches the disposable child with posix_spawn, stdin/stdout over a private Unix socket pair, and only MD_ADAPTER in its environment. Use a standalone process with standard descriptors open, no other sensitive inheritable descriptors and normal SIGCHLD handling. Each exchange shares one monotonic deadline for writes, cancellation and reads, worker budget plus two seconds. The fixture kills and reaps its child at teardown. Spawn and OS reaping are outside the I/O deadline.
- Requests have a 1 MiB body ceiling and up to 32 steps. Replies are checked before payload allocation against command, request ID, generation, verified prefix, caller capacity, 4 MiB tree and 64 MiB frame maxima and tight BGRA size. Failed size hints never trigger reads. Strings distinguish absent from empty. The worker checks UTF-8 and operation grammar. Tree bytes are opaque to the codec.
- An MD_UNKNOWN receipt preserves cause and verified prefix but terminates the client. Truncated or invalid exchanges and transport failures throw Unknown and also terminate it. Discard the pair and reconcile externally. No retry, rebind, replay or automatic restart after uncertainty.
- demo.cpp checks the exact fake tree and plans select, type and press one at a time from a fresh operation probe. Each action requires its before condition and a verified after condition. The fake records operation numbers and send counts only. This cannot establish application identity, text correctness, durability, inference quality, GPU behavior or speedup.
- tests.cpp compares the actual native stream with unchanged local/tests/worker/test_bounds.py and engine/client.py via a test-only tee wrapper when --oracle is selected. The capture shim truncates the final string of the first batch and adjusts framing to reproduce the oracle's malformed request. Each client uses its own fresh fake worker. Only the five bounds exchanges are compared byte for byte. Other tests use native assertions. Fake batches use known generation increments. Never extrapolate them for application plans.

## Evidence

2026-12-28 UTC, macOS arm64, Apple Clang 21.0.0, Python 3.15.2 for oracle only. Both final commands with --oracle exited zero. release.txt and sanitize.txt contain their respective complete output. Warnings treated as errors, release -O3 and ASan/UBSan -O1. No sanitizer diagnostics observed. Cancellation tests capture worker stderr for the waiting marker. Forced teardown does not cover graceful worker exit or leak checks on exit.

Tests include signed scroll, UTF-8, a million-byte text value, oversized strings and counts, overlapping calls, stale and torn observations, a partial stale batch, high generations, a delayed change, five uncertain second actions, cancellation before and after send, malformed headers, broken writes, short headers and payloads, idle timeout and closed peer. Corruptions check that attempted continuation adds no write.

During development the short-read simulation initially left a buffered byte readable after termination. The final test consumes and discards that byte before forcing EOF. An unused stderr socket caused a setup failure and is now created only for marker tests. A temporary script editing error also failed compilation before correction. Final runs used clean output directories. No Linux run, Windows transport, production integration, desktop checks or performance benchmark.
