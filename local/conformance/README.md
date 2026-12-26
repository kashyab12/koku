# GTK3 live smoke on Linux arm64

Run manually from the repository root with Docker, curl, tar and a POSIX shell.
Use a native arm64 Linux VM for timings. The four transport tests need only Python 3.

```sh
PYTHONPATH=engine python3 local/conformance/test_suite.py
sh local/conformance/run.sh > /tmp/live-smoke.jsonl
```

The second command downloads the [nightly release](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266)
and two files from [its source commit](https://github.com/trycua/cua/tree/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/scripts/ci/cua-driver-live-smoke).
The release target and tag resolved to 6d0ed90e7ed372a47125dd87e5144eb5b814a46c.
The Linux arm64 binary archive hash matches the release asset digest.
The source hashes pin the downloaded bytes. See [the upstream MIT license](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/LICENSE.md).
No upstream files are redistributed here.

The script installs Debian packages inside a throwaway container, disconnects
its network, checks all three hashes and the binary version, and builds the
worker and Linux adapter there. The base image is pinned. Bookworm package
updates can change the environment. No host display, bus or directories are
mounted. Each pair uses a private Xvfb display, Openbox and D-Bus. Each arm
starts a new unmodified fixture_gtk3.py and new driver processes. A failure
aborts the run. Only complete pairs are printed, in execution order.

## What runs

[suite.py](suite.py) imports [smoke.py](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/scripts/ci/cua-driver-live-smoke/smoke.py)
unchanged. CUA uses its MCP client and embedded daemon. Mako uses the same
upstream Smoke class with a narrow Python transport over the C++ worker.
The transport presents names and roles as numbered rows, translates textbox
to text, and maps tokens to rows of the latest read of one bound window.
A send consumes all tokens. The worker receives the original generation,
a unique named target and before/after predicates. Only stale reads can be
retried. A send error or lost receipt ends the trial.

| Upstream entry | Execution and required effect |
| --- | --- |
| click_still_lands, line 687 | Unchanged. Read, locate Increment, click by token and read until the counter advances. An extra fresh read checks the exact count, including transitions past 9. |
| run_checks, step 5 | Independent port of effects only. After the first click set Name field to Ada, click Apply and click Increment again. Check Applied and count 2. Both arms resolve fresh tokens between sends. This skips single-batch execution and its observation envelope. |
| token_without_pid_check, line 701 | Unchanged after the timed loop. A valid token alone increments to 22. An unknown token must yield stale_element_token. Check the final counter and applied label again. Mako's refusal and PID inference are implemented in the scoped test transport. This establishes no native token API or cross-session guarantee. |

These checks cover a single visible window. They skip the rest of run_checks,
including output format, diffs, combos and live desktop tools. No Rust E2E
catalog, model benchmark, foreground isolation, modal, cancellation, Wayland,
Windows or macOS coverage is implied.

## Pilot on 2026-12-26

[Raw observations](results.jsonl) from f803dcee07f77670885789136c55a82be4f05cb3
with the C++ candidate moved to engine/worker.cpp and its relative include
adjusted (SHA-256 4d2f8483231be7d709d80e0e2eba67f0d9b2bc7bc03c93aa0e0e34c33713cfc4).
The pilot used a local build script compiling bridge.c as GNU C11 and the worker
as C++20, both at -O3 with pthread and libdl. The reproduction uses the
repository's engine/build.sh. Debian g++ 12, Python 3.11, GTK 3.24.38,
AT-SPI 2.46.0. Both checks and the port passed in each arm.

| Order | Driver | p50 ms | p95 ms | CPU ms | RSS KiB |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | CUA | 256.856 | 270.947 | 1200 | 88912 |
| 2 | Mako | 42.399 | 55.095 | 820 | 6148 |
| 3 | Mako | 44.231 | 53.545 | 870 | 6144 |
| 4 | CUA | 249.526 | 278.293 | 1210 | 92040 |

Nearest ranks over 20 warm calls to click_still_lands per arm after one
untimed click and the edit and Apply actions. Timing includes transport,
reads, action and verification inside the helper. The extra exact read is
outside each timer. CPU covers all 20 iterations including those extra reads.
It sums process user and system ticks for the worker or MCP plus daemon.
RSS sums the same processes after the loop and can count shared pages twice.
Both metrics exclude the Python runner (including Mako translation), fixture
and desktop services. Binary lengths were 73,080 bytes for the worker plus
77,816 for the adapter and 34,083,936 for cua-driver, excluding dependencies.
CUA provides substantially more functionality and a different read payload.
These are measurements of two paths through one fixture, insufficient to
establish a general speedup, memory ratio or installation footprint.

## Integrated worker rerun

The [integrated run](integrated.jsonl) on December 26 used engine/build.sh
with GCC and the C++20 worker after the reply buffer mapping change. The
Linux adapter was still at f803dce. The script ran end to end with a
disconnected container. Both unchanged checks and the sequential port
passed in both orders. Other work was running on the host.

| Order | Driver | p50 ms | p95 ms | CPU ms | RSS KiB |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | CUA | 294.839 | 341.455 | 1770 | 86700 |
| 2 | Mako | 94.169 | 267.350 | 2010 | 6176 |
| 3 | Mako | 95.796 | 253.992 | 2070 | 6148 |
| 4 | CUA | 277.598 | 331.851 | 1600 | 72704 |

Mako had lower latency and resident memory but used more measured process
CPU in both orders. The CPU ordering changed from the pilot. The runs
did not isolate the cause. Keep the raw trials separate.

## Compare a fresh run

Run `python3 -B local/conformance/compare.py /tmp/live-smoke.jsonl` after
the launcher completes. Without a path the command checks the integrated
sample. It validates both orders, task outcomes, sample counts and timing
ranks before dividing each CUA cost by the corresponding Mako cost.
An RSS ratio above ten applies only to the sampled processes. It says
nothing about latency or the cost of clients and system services.
