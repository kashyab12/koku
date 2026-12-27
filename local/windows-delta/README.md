# Generation-bound Windows action targets

Measured 2026-12-26 on one Windows x64 machine with private, nonactivating
desktops. MD_UIA_DELTA is off by default. It removed one full search per
verified action. It did not deliver a tenfold improvement over the
[query plan](../windows-query/README.md). The large WPF difference from
default includes that plan's suppression of automatic focus.

## Verified worker

Each row gives nearest-rank p50 / p95 milliseconds for 12 successful
steps per build across two sessions. Small samples make p95 the maximum.
Timing starts before the tree request and includes the worker pipe,
precondition, initially unmet postcondition, dispatch, verification,
generation checks and independent effect audit. Startup is excluded.

| Task | Default | Query plan | Plan + delta |
| --- | ---: | ---: | ---: |
| Standard edit | 57.85 / 64.12 | 42.76 / 46.25 | 33.89 / 39.50 |
| Standard press | 71.29 / 81.29 | 49.75 / 59.99 | 44.70 / 53.81 |
| Popup edit | 51.53 / 56.60 | 34.48 / 46.14 | 29.46 / 37.28 |
| Popup press | 60.67 / 68.53 | 44.69 / 49.30 | 37.58 / 38.68 |
| WPF edit | 2074.14 / 2272.98 | 43.11 / 49.12 | 35.69 / 43.54 |
| WPF press | 2152.55 / 2169.96 | 40.32 / 50.08 | 34.57 / 41.42 |

[Full results](summary.txt) and [individual sessions](raw/) include
CPU milliseconds averaged per process session and maximum observed peak
working set. Worker CPU spans 12 steps. Adapter CPU includes negative
cases. These coarse process counters exclude Node and fixture processes.
Standard worker CPU fell from 203.12 to 148.44 ms against plan and peak
working set rose from 16.04 to 16.10 MiB.

CUA 0.86.1-nightly.20261225.51723782266 was paired only at adapter level.
Each adapter task includes a fresh tree and independent audit. Order
alternates within each session. Standard delta edit/press medians were
15.07/15.19 ms against CUA 12.13/13.29 ms, popup 13.32/13.55 against
9.42/10.13, WPF 16.29/15.46 against 19.88/18.86. Each build has 40
samples per Win32 task and eight per WPF task. CUA pools all three
pairings. Refusals and stale cases are excluded from latency results.
No matched CUA worker, model inference or real user workflow was measured.

## What changed

The existing WinEvent listener advances a binding's generation. On the
COM worker, a stable control-view snapshot retains at most 32 edit or
button references keyed by type and exact name up to 256 UTF-16 units.
Duplicate keys stay ambiguous. No value or password field is retained.
References are logically invalid at the first generation change, released
on the next snapshot or shutdown. Events do no UIA work. Overflow, long
names and cold targets keep both searches. A warm target receives four
live checks for PID, type, name and password before pattern acquisition.
A failed check aborts the operation.

The first search on a hit is replaced by this direct check. Consequently
a pattern can be queried before a newly opened modal or duplicate is
detected. Before dispatch the full selector-or-modal search still runs
from the bound HWND, with native root and popup checks, uniqueness,
CompareElements, enabled and offscreen checks, generation and cancellation.
Probes always resolve independently. Event silence cannot establish
uniqueness or exclude an unreported modal. There is no atomic provider
transaction, and identity depends on UIA runtime IDs. No automatic retry.

An instrumented DLL counted client-side UIA traversals in four steps per
fixture, excluding launch and negative tests. Each step had one full tree
FindAllBuildCache. Default then used five ElementFromHandle plus five
FindAllBuildCache calls for edits, six of each for Win32 presses and five
of each for WPF presses. Plan used five or six filtered
ElementFromHandleBuildCache calls. Delta used four or five respectively,
with a direct hit on all 12 steps. Two initial probes, one final dispatch
search and one or two verification probes remain. These are explicit
client requests. Internal provider calls and cross-process traffic were
not instrumented. Full snapshots still traverse the control view.

The same-title decoy test asserts an initial hit, stale refusal after an
explicit event and two searches after refreshing only the generation.
The existing mutation and WPF suites check duplicates, nested and self
modals, hidden, disabled, read-only, owned and replaced targets, exact
selectors, minimization, cancellation and races after pattern acquisition.
The worker also rejects future generations and already-met postconditions.
No global input, forced in-flight cancellation, large trees, MSVC or
unmodified application was exercised. A private desktop alone does not
isolate application profiles, stored history or single-instance forwarding.

## Reproduce

Start at d334dff with this change. Use LLVM-MinGW UCRT 20261215 on macOS
as in [the client comparison](../windows-cpp/README.md). In a new empty
scratch directory with the absolute driver root in ROOT run

```sh
sh "$ROOT/local/windows-query/prepare.sh" "$ROOT"
sh "$ROOT/local/windows-delta/prepare.sh" "$ROOT"
```

Transfer query.zip, delta.zip and checks.zip into a fresh disposable Windows
x64 directory. Use Node 24 (measured 24.22.3), .NET Framework 4.x, tar,
curl and PowerShell. In a clean cmd.exe run the following lines individually,
stopping on any error. Never repeat an uncertain action. The bench executable
starts Node inside a bounded job on a private desktop. Never run Node directly.
Verify downloads and checks the pinned CUA archive digest before extraction.

```bat
tar -xf query.zip
call .\measure.cmd verify
call .\wpf.cmd
call .\pair.cmd legacy 1 standard
call .\pair.cmd plan 1 standard
call .\pair.cmd plan 1 popup
call .\pair.cmd legacy 1 popup
call .\pair.cmd plan 1 wpf
call .\pair.cmd legacy 1 wpf
tar -xf delta.zip
for %s in (standard popup wpf) do @call .\pair.cmd delta 1 %s || exit /b 1
call .\race.cmd
call .\nested.cmd
for %v in (legacy plan delta) do @for %s in (standard popup wpf) do @call .\profile.cmd %v %s || exit /b 1
for %v in (delta plan legacy) do @for %s in (popup standard) do @call .\pair.cmd %v 2 %s || exit /b 1
for %v in (delta plan legacy) do @call .\pair.cmd %v 2 wpf || exit /b 1
tar -xf checks.zip
pushd checks
.\check.exe
popd
```

Collect the CSV and log files matching raw/, including checks/*.log,
into RESULTS and run `python3 local/windows-delta/summary.py RESULTS`
with Python 3.9 or later. Omit RESULTS to check the included records.
For a separate rendered WPF proof run `call .\proof.cmd` followed by
`call .\exercise.cmd delta 3 wpf`. Remove disposable folders after collection.
