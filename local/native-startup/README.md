# First verified Mac AX read

The checked-in measurements describe the historical Blood worker. New runs build the C++20 worker with `sh engine/build.sh "$out"`. Measure it separately before drawing performance conclusions.

On a shared arm64 Mac running macOS 26.6.2, the Blood worker with the Objective-C adapter reached a checked ledger answer sooner than Mako's CUA pin in 11 of 12 pairs and sooner than the nightly in 10. **The first observed worker launch was slowest** at 756 ms, including 670 ms to readiness. It remains in the results. Both CUA binaries ran a version check before timing. The newly built worker had no comparable preflight launch. The cause of that first delay is unknown.

These are fresh processes with uncontrolled OS caches. Successive runs can benefit from cached pages and trust checks. No reboot, cache purge, installation or true cold-machine comparison was performed. The programs ran sequentially on a busy machine. The small sample and changing load make tail predictions unreliable.

## Results

Elapsed milliseconds unless specified. Medians across 12 launches each except where labeled. Each launch uses a new home. Each second read reuses the live processes and target with new field values. The first launch row shows one observation per arm.

| Measurement | Blood + Mac | CUA 0.28.2+mako.34 | CUA 0.86.1 nightly |
|---|---:|---:|---:|
| First launch to verified answer | 755.8 | 609.8 | 317.1 |
| Spawn through ready | 14.6 | 192.4 | 70.1 |
| Of ready, server to verified socket | — | 129.3 | 29.8 |
| Of ready, MCP launch and initialize | — | 40.7 | 34.8 |
| Bind | 30.7 | 0.051 | 0.050 |
| First read through audit after bind | 7.3 | 301.2 | 186.3 |
| **Spawn through verified answer** | **60.5** | **471.2** | **295.1** |
| Maximum spawn through verified answer | 755.8 | 675.4 | 745.5 |
| Median paired time / worker time | 1 | 6.96 | 4.56 |
| Second read through audit | 13.4 | 135.4 | 35.2 |
| First reply bytes | 2,154 | 17,145 | 5,807 |
| CPU through both reads | 14.1 | 274.2 | 67.8 |
| Resident MiB after both reads | 19.17 | 73.24 | 53.94 |
| Physical footprint MiB after both reads | 3.03 | 40.10 | 20.94 |
| Idle footprint MiB, three samples | 3.02 | 41.67 | 21.02 |
| Idle CPU ms per ~1 s, three samples | 0 | 0 | 0 |
| Shutdown and reap | 1.29 | 5.61 | 2.93 |

The nightly's maximum one-second idle CPU was 22.67 ms. Neither other arm accumulated measurable CPU during those three windows. Short windows cannot establish long-term idle cost. CPU and memory sum the direct driver processes using proc_pid_rusage, excluding the fixture, Python and system services. Summed RSS can double-count shared pages. The peak column sums per-process lifetime high water marks, which can occur at different times. Cleanup includes pipe closure, termination and waiting for the children, excluding home removal.

## What the numbers cover

* The runner uses the same offscreen, never-key AppKit ledger and disabled first field as [Mac parity](../mac-parity/). A single fixture lives across the run. Each ordering of the three arms occurs twice, with matched seeds. All 72 observations recovered all 40 values and the correct maximum, with independent fixture audit, stable window ID and zero deliveries. Preparation of each scene is outside timing. No screenshots, input, app discovery, agent or Mako host are requested.
* Ready for the worker includes loading its native library and one expected refusal of CLOSE before binding. OPEN validates the PID and exact random title and establishes a generation. A direct caller can send OPEN first. For CUA the runner checks the private Unix socket's peer PID against the freshly launched embedded daemon, then starts an embedded stdio MCP client and initializes it. Socket observation retries at 0.5 ms intervals subject to scheduling. CUA bind only stores PID and window ID locally. Target work falls in the first read. Compare complete verified times. Nested stages overlap and medians do not add.
* The pin returns structured elements, the nightly uses compact tree markdown, and the worker returns a smaller role/name/value projection. Replies count MCP JSON without the line ending or worker payload plus 36-byte header. CUA can provide richer metadata, including disabled state absent from this worker projection. This measures equivalent ledger answers only. A smaller response and simpler process topology are plausible contributors. No language, serialization or feature cost was isolated.
* For integration, start a native worker only on the first native request, send OPEN directly, then reuse the binding for the same authorized target while active. Release it on invalidation or scope exit. Measure an idle eviction policy against real request gaps before setting a timeout. Keep unrelated discovery, capture and model setup off the read path. These are design suggestions. The measured worker still links the capture and input frameworks. This experiment cannot predict host startup or isolate the effect of implementation language on latency.

## Reproduce

Use a trusted checkout on an isolated arm64 Mac test login with existing AX access, Swift 6, Clang with C++20 support and Python 3.15. Never grant access for a run. Use an absolute private scratch path shorter than 76 bytes. Supply PIN_APP pointing to a trusted signed CuaDriverLocal.app of the exact version above and PIN_SHA256 from its independent build or installation receipt. Locally signed binaries can differ. This run used binary SHA-256 be4cd1a96fe356ee39a3e897d07a10543ecdaf76808a95b8cbc0befadfc125c4. The script downloads 0.86.1-nightly.20261225.51723782266 and checks archive and executable hashes. Both CUA signatures and version strings are verified before trials. Local builds use the toolchain's default signing.

From the repository root, with those variables and MAKO_THREAD_SCRATCH_DIR exported, run

```sh
p=local/native-startup
PYTHONPATH=.:bench:local/mac-parity:local/macos python3 -B "$p/test_startup.py"
python3 -B "$p/report.py" "$p/startup.csv"
PRIVATE_AX_BENCH=1 sh "$p/run.sh"
```

The included CSV comes from a staged build and direct measure.py invocation at a362ea8. The shell wrapper combines those steps. It leaves a fresh b.* directory under scratch for inspection. Remove that run directory after collecting startup.csv. An error stops the run and the report refuses incomplete data.
