# Windows UIA client comparison

On 2026-12-26, switching the COM class to CUIAutomation8 cut median
adapter latency about 20–23% on this Win32 fixture. Each of the two
rounds agreed on direction. Mako read faster than CUA here. CUA still
completed edits and presses about twice as fast. Keep the new client
opt-in until it has coverage on more providers and OS builds.

| Window and task | Default ms | UIA8 ms | CUA ms |
| --- | ---: | ---: | ---: |
| Standard read | 9.30 / 10.79 | 7.37 / 8.43 | 10.70 / 11.81 |
| Standard edit | 28.11 / 31.37 | 21.90 / 23.24 | 11.68 / 12.48 |
| Standard press | 28.32 / 30.63 | 21.93 / 22.88 | 12.49 / 14.18 |
| Popup read | 7.41 / 8.07 | 5.79 / 6.67 | 7.78 / 8.65 |
| Popup edit | 23.75 / 25.50 | 18.95 / 20.24 | 8.83 / 9.56 |
| Popup press | 24.35 / 26.30 | 19.44 / 21.04 | 9.75 / 10.83 |

Nearest-rank p50 / p95 from [raw records](raw/). The [summary](summary.txt)
also shows the cost after lookup. On standard windows the UIA8 median
press still took 14.69 ms after lookup versus 1.78 ms for CUA. The driver
performs two independent live searches before sending. It never trusts a
tree result to replace either pass. Only the client class changes.

## Method and limits

One x64 Windows 10.0.26300 machine, Node 24.22.3. The
[adapter comparison](../../experiments/windows-benchmark/README.md) runs
on private desktops with the [additional cases](../windows-targeting/fixture.patch).
A standard or borderless nonactivating Win32 window exposes a label,
edit and button. Each session alternates Mako and CUA first, with 20 pairs
per task including cold reads. Round two reverses variant and window order.
For each style and task there are 40 successes per Mako variant and 80
for CUA pooled across both comparisons. Times cover the fresh tree, action
if any, and native audit, excluding startup. The fixture reports the edit
value and click counter independently of the driver's reply.

These cases adapt the upstream [WPF stale token and counter tests](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_wpf_test.rs)
to Win32. They do not run WPF, WinUI, the upstream foreground sentinel
or the full upstream suite. Each session also checks four stale and four
minimized pairs. Staleness uses an invalidating event for Mako and a
second snapshot for CUA. Mako alone checks disabled button and root,
replacement after observation, duplicates, owned surfaces, sticky cancellation
and the popup modal frame. Replacement returned stale in all eight runs.
This does not force a race between the two live searches.

The separate C++20 worker runs use the same private launcher and fresh
fixtures. A button click now also changes the edit text so RUN can verify
a postcondition. Each of eight launches checks six edits and six presses,
a future generation and an already-met postcondition. Worker times include
TREE, RUN with precondition and postcondition, and an independent audit.
On standard windows median edit / press fell from 54.15 / 64.05 ms to
42.90 / 50.66 ms. These measurements have no matching CUA RUN operation.
A failed receipt stops the run. Never retry an uncertain send.

GetProcessTimes covers the adapter process (including native audits for
both sides) or CUA daemon, excluding Node and the fixture. CPU totals cover
all five timed tasks per session. Peak working set is process lifetime to
the last sample. Standard default / UIA8 / CUA medians were 484 / 250 /
344 ms CPU and 16.25 / 16.16 / 66.06 MiB peak. Worker CPU spans the
12 actions only. The popup worker CPU median increased from 78 to 109 ms.
CPU accounting is coarse and each Mako variant has only two resource
samples per style. Both DLLs were 795,136 bytes, the worker 17,408 bytes
and cua-driver.exe 34,214,736 bytes. These are individual file sizes with
different feature sets and stripping, excluding dependencies and runtime data.

## Reproduce

Run `python3 summary.py` here for the recorded results. For new measurements,
use LLVM-MinGW UCRT 20261215 on PATH. The measured macOS universal archive
had SHA-256 `b4351e7d29b9b0a706802a29e9006b0c617e06608d8d781d521d463c783bf46c`.
From the repository root with an empty absolute scratch path in OUT, run

```sh
root=$PWD
x86_64-w64-mingw32-gcc -O3 -c engine/bridge.c -o "$OUT/bridge.o"
x86_64-w64-mingw32-g++ -std=c++20 -O3 -static -s engine/worker.cpp "$OUT/bridge.o" -o "$OUT/release.exe"
mkdir "$OUT/test"
cd "$OUT/test"
sh "$root/local/windows-cpp/prepare.sh" "$root" "$OUT/release.exe"
```

The measured worker used the C++20 candidate on f803dce with the include
changed to ../include/md_driver.h and unchanged bridge.c. Worker source
SHA-256 was `4d2f8483231be7d709d80e0e2eba67f0d9b2bc7bc03c93aa0e0e34c33713cfc4`.

Transfer only *.cmd, *.mjs, *.dll and *.exe from test to a fresh disposable
Windows x64 directory with Node 24, curl.exe and Windows PowerShell.
Run each command from cmd.exe there, stopping at the first failure.

```bat
call .\measure.cmd verify
call .\check.cmd 1
call .\check.cmd 2
```

The first command downloads CUA 0.86.1-nightly.20261225.51723782266
and checks the [release](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266)
archive SHA-256 `a39a7f9ed0336af5813d475959ac2c71a5756041e7bb87065214eb6449655ee4`
before extraction. Never launch the Node scripts directly. The launcher
sets the desktop and bounds the child job. Copy legacy-* and modern-*
CSV and log files to a results folder, run `python3 summary.py RESULTS`
from this directory, and remove both disposable build and Windows folders.
