# Fresh UIA validation in batches

On 2026-12-26, batching property reads with UIA8 cut median Win32 edit
and press times by 3.8–5.4% over UIA8 alone and 23.8–26.4% over the
default client. Keep this option experimental. Traversal still dominates
Win32 validation, and CUA completes the actions faster on these fixtures.

| Adapter p50 ms | Default | UIA8 | UIA8 + cache | CUA |
| --- | ---: | ---: | ---: | ---: |
| Standard edit | 27.98 | 21.66 | 20.68 | 11.67 |
| Standard press | 28.23 | 21.98 | 20.79 | 12.49 |
| Popup edit | 23.82 | 18.89 | 18.15 | 8.81 |
| Popup press | 23.87 | 18.91 | 18.20 | 9.64 |

| C++ worker p50 ms | Default | UIA8 | UIA8 + cache |
| --- | ---: | ---: | ---: |
| Standard edit | 55.14 | 44.15 | 41.78 |
| Standard press | 63.57 | 50.15 | 48.68 |
| Popup edit | 48.29 | 37.35 | 35.60 |
| Popup press | 56.53 | 44.88 | 41.93 |

[Nearest-rank p50/p95 and resources](summary.txt) come from [raw records](raw/).
Each adapter time includes a new tree, the action and a native audit. Standard
batch press p50 after lookup was 13.33 ms vs 1.76 for CUA. The worker times
include TREE and RUN with a precondition, an initially unmet postcondition,
dispatch, verified postcondition and separate audit. CUA has no matched
worker operation here. Reads use unchanged code. Small read differences
illustrate run variance.

## What changed

`MD_UIA_CACHE` adds ProcessId, ControlType, Name and IsPassword to the
existing modal-property request for each FindAllBuildCache. A separate
ElementFromHandleBuildCache fetches the root PID, WindowPattern, modal
flag and interaction state. A standard write replaces up to 16 explicit
current pattern/property calls with cached accessors across two resolutions.
UIA can perform work internally. This counts client calls, not measured RPCs.
The request lives for one query. No results carry across searches or calls.

Each pass still scans descendants for the exact target or any modal.
Both passes check the sole hit and the root. The popup fallback retains
its live native and UIA vetoes. Pattern acquisition, read-only checks,
password recheck after reading a value, identity comparison, live enabled
and offscreen checks, generation and cancellation checks remain. No
value is added to a cache. A provider can change while UIA enumerates
or after any check. Cached properties reflect the time of the fresh
search, which can be earlier than separate reads after enumeration.
There is no atomic validate-and-dispatch operation. The ABI, pipe, worker,
default client, tree and input paths are unchanged.

## Time and CPU

A separate instrumented build logged QueryPerformanceCounter intervals for
four worker actions per toolkit, then a stale and an already-met request.
In [standard traces](raw/detail-phases-standard.log) 24 resolutions had
median root, search and hit processing times of 0.90, 5.31 and 0.08 ms.
Each successful RUN needs at least five resolutions including probes.
A changed generation during verification can add more. The two standard
Invoke calls averaged 0.21 ms and SetValue averaged 0.40 ms. The next
performance question is whether a single fresh search can safely serve
both initial precondition and postcondition probes, with identical
absence, modal, password and duplicate semantics.

In [WPF traces](raw/detail-phases-wpf.log), descendant searches took a
median 5.09 ms. SetValue took 2,029 and 2,009 ms, Invoke 2,014 and
2,004 ms. The delay is inside the provider calls. Its underlying cause
on a private desktop remains unknown. The main WPF runs used 156–188 ms
worker CPU for roughly 25 seconds wall time per 12 actions. This does
not establish performance on a foreground desktop. In the detail logs
root/find/hit and compare/enabled/offscreen are successive intervals.
beforeSet and beforeInvoke span from the first resolution to dispatch.
edit and press measure dispatch only. Probe totals include their resolution.
Tracing adds overhead and is excluded from the tables.

GetProcessTimes samples include adapter audits, exclude Node and the
fixture, and measure the CUA daemon separately. Over 40 standard batch
reads, edits and presses per task, CPU per operation averaged 3.12, 5.86
and 8.59 ms respectively (UIA8 alone 3.91, 8.20 and 7.81). The 12-action
standard worker used 172/250 ms CPU across two batch runs vs 156/203
for UIA8. These coarse process totals cannot isolate individual COM calls
or establish a consistent CPU improvement. Peak working set is process
lifetime through the sample.

## Scope and checks

One Windows 10.0.26300 x64 machine with Node 24.22.3. The
[Win32 comparison](../windows-cpp/README.md) runs on private desktops
with a nonactivating standard or popup fixture. Each session alternates
CUA and the adapter first, 20 pairs per positive task and four each for
stale and minimized windows. Round two reverses variant and window order.
There are 40 observations per positive task, style and adapter variant
and 120 pooled CUA observations per task and style. Worker sessions use
six edits and six presses per style and variant each round, plus a future
generation and already-met postcondition. The additional .NET Framework
WPF fixture runs one worker session per variant with independent textbox
and click-count checks on the UI thread. No WPF CUA comparison.

Every Win32 adapter session also checks disabled button and root, read-only
edit, replacement, duplicates, owned window, sticky cancellation, undersized
tree and frame buffers, and modal frame on popup. A separate test-only
DLL synchronously disables, duplicates or replaces the button between
pattern acquisition and the second resolution. All three returned MD_REFUSED
before the final generation check with zero clicks. The unmodified timing
builds never inject mutations. No forced in-flight cancellation, general
modal dialog provider suite, mixed DPI, foreground input, other OS builds
or upstream conformance suite. No real user windows.

## Reproduction

Start from bbc4f63 with these changes. Use the LLVM-MinGW UCRT 20261215
macOS toolchain described in [the original comparison](../windows-cpp/README.md),
zip, patch and Python 3. Run from the repository root with OUT set to a
new absolute scratch directory.

```sh
root=$PWD
mkdir "$OUT" && cd "$OUT" || exit 1
sh "$root/local/windows-cache/prepare.sh" "$root" || exit 1
python3 summary.py "$root/local/windows-cache/raw"
```

Transfer only private.zip to a new disposable x64 Windows folder.
Use Node 24, PowerShell, curl.exe, tar.exe and .NET Framework 4.x with WPF.
Run these commands in cmd.exe at the prompt, stopping on any failure.
The launcher creates a desktop and a bounded job. Never run Node or
fixtures directly. Never replay an uncertain send. The verify step pins
CUA 0.86.1-nightly.20261225.51723782266 and checks the archive SHA-256
`a39a7f9ed0336af5813d475959ac2c71a5756041e7bb87065214eb6449655ee4`.

```bat
tar -xf private.zip
call .\measure.cmd verify
set "BENCH_WORKER="
call .\wpf.cmd
for %v in (batch modern legacy) do @for %s in (standard popup) do @call .\session.cmd %v 1 %s || exit /b 1
for %v in (legacy modern batch) do @for %s in (popup standard) do @call .\session.cmd %v 2 %s || exit /b 1
for %v in (batch modern legacy) do @for %s in (standard popup) do @call .\exercise.cmd %v 1 %s || exit /b 1
for %v in (legacy modern batch) do @for %s in (popup standard) do @call .\exercise.cmd %v 2 %s || exit /b 1
for %v in (batch modern legacy) do @call .\exercise.cmd %v 1 wpf || exit /b 1
call .\race.cmd
call .\proof.cmd
copy /y timing.mjs run.mjs
call .\trace.cmd standard
call .\trace.cmd wpf
```

Copy legacy-*, modern-* and batch-* CSV and log files back into a fresh
results directory. Run `python3 summary.py RESULTS` in OUT. Inspect race-*
logs for three refusals and detail-* for phase times. The diagnostic WPF
build renders its own fixture to fixture.png on the second click.
Remove the disposable folders after collecting the records.
