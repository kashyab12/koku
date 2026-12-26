# Windows filtered UIA queries and automatic focus

On 2026-12-26, disabling UIA automatic focus removed a two-second delay on
a private WPF desktop. Fetching the root with matching descendants helped
Win32 less. The combined build still took longer than the pinned CUA
nightly to edit and press on all three fixtures. Keep both switches off
by default.

## Measurements

Adapter p50 ms include a fresh tree, action and independent effect audit.
Read includes the tree and audit. Legacy is the default driver at f9ba8a7,
batch uses MD_UIA8 and MD_UIA_CACHE, subtree adds MD_UIA_SUBTREE to batch,
focus adds MD_UIA_NO_AUTOFOCUS to batch, and plan adds both to batch.

| Adapter | Legacy | Batch | Subtree | Focus | Plan | CUA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard read | 9.27 | 7.26 | 7.30 | 7.32 | 7.22 | 10.70 |
| Standard edit | 27.77 | 20.46 | 19.96 | 20.83 | 20.12 | 11.63 |
| Standard press | 27.95 | 20.74 | 19.88 | 20.63 | 19.90 | 12.47 |
| Popup read | 7.20 | 5.82 | 5.78 | 5.87 | 5.88 | 7.78 |
| Popup edit | 23.97 | 18.31 | 17.44 | 18.13 | 17.51 | 8.79 |
| Popup press | 23.82 | 18.47 | 17.38 | 17.96 | 17.60 | 9.64 |
| WPF read | 9.14 | 9.00 | 9.89 | 8.63 | 9.23 | 15.83 |
| WPF edit | 2027.61 | 2032.36 | 2029.66 | 22.25 | 22.43 | 18.49 |
| WPF press | 2024.74 | 2032.70 | 2031.47 | 20.57 | 22.30 | 18.22 |

The C++ worker adds the pipe, initial precondition and postcondition
probes, generation checks and verified postcondition to the audited task.
CUA has no matched worker path in this comparison.

| Worker p50 ms | Legacy | Batch | Subtree | Focus | Plan |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard edit | 54.60 | 40.67 | 38.75 | 40.04 | 38.49 |
| Standard press | 64.01 | 47.46 | 44.71 | 47.47 | 44.43 |
| Popup edit | 48.24 | 36.12 | 33.61 | 36.04 | 34.19 |
| Popup press | 54.79 | 42.60 | 39.89 | 42.21 | 40.47 |
| WPF edit | 2060.50 | 2052.06 | 2049.94 | 39.94 | 37.13 |
| WPF press | 2149.53 | 2156.20 | 2049.75 | 39.82 | 37.21 |

[Nearest-rank p50/p95, CPU, peak memory and phase counts](summary.txt)
come from [raw records](raw/). Per Win32 style, two rounds gave 40 samples
per positive task per adapter variant, 200 pooled CUA and 12 per worker
action per variant. Rounds reversed style and variant order. WPF had
four per adapter task per variant, 20 pooled CUA and six per worker
action per variant. Each pair alternated first driver. WPF measures
presses by counter even if the field already reads clicked. One earlier
batch WPF session ended before the second click could be confirmed.
It was abandoned. The WPF audit budget now starts at dispatch return
so a slow call cannot consume the entire 500 ms readback allowance.
The table uses separate fresh WPF sessions. No refusal or unknown
observation contributes a speed sample. CPU numbers are coarse process
totals per session including negative adapter cases, excluding Node and
the fixture. Peak working set covers the process lifetime to that point.

## What the timings mean

A separate instrumented DLL measured four worker actions and two
negative requests per fixture. In plan the root interval now includes
the entire filtered traversal. Compare the sum of root, find and hit.
Its median moved from 6.56 to 5.88 ms on standard, 5.79 to 5.82 on popup
and 6.11 to 5.39 on WPF. Standard plan took 6.56 ms p50 in verification
probes alone, 18.37 ms at p95. The phase report groups probes following
each dispatch, excluding the next two initial probes. It excludes waits
and pipe overhead from that subtotal. RUN includes both. Verification
can repeat if generation changes. The five or more fresh traversals per
successful step dominate Win32. One less root round trip cannot deliver
a tenfold improvement. On standard even the initial 7.22 ms read exceeds
one tenth of CUA's entire edit time.

On WPF both SetValue and Invoke took 2004–2027 ms in batch and 1–2 ms
in plan. Subtree alone retained the delay. Focus alone removed it.
This isolates UIA automatic focus on this nonactivating private desktop.
The internal Windows wait mechanism and foreground effects remain unknown.
Providers may still focus windows or rely on focus events. Standard edit
p95 increased from 22.50 to 23.69 ms. This single x64 Windows 10.0.26300
machine and these small fixtures give no general latency guarantee.

## Safety

Each targeted probe and each of the two write resolutions fetches a new
filtered subtree from the bound HWND. The UIA filter is the original
exact role and name condition OR WindowIsModal. At most one filtered
child may exist and that child must have no filtered children. Any deeper
match would require a second node in this filtered tree. The sole hit
still needs a false modal property and matching PID, role, exact name and
non-password state. The cached native root HWND must match. No values are
cached. Root policy, popup vetoes, live pattern acquisition, read-only and
password checks, CompareElements, live enabled and offscreen checks,
generation, cancellation and worker verification remain. No change to
the ABI, pipe, full tree or input. UIA enumeration is not atomic. A larger
subtree can age the root properties before the result returns. Providers
must expose complete and truthful properties.

Win32 checks cover absent, wrong-role, wrong-case and positive probes,
stale, minimized, hidden, disabled, read-only, replaced, duplicate, owned,
disabled root, popup modal frame, buffer bounds and sticky cancellation.
The race DLL changes the button between pattern lookup and revalidation.
Disabled, duplicated and replaced targets returned refusal before the final
generation check with zero clicks. Custom WPF peers verify nested duplicate,
nested modal and self-modal refusals in batch and plan, including absent
selectors with a modal present. Worker runs check future generation and
already-met postconditions. No foreground input, real applications, large
trees, mixed DPI, forced in-flight cancellation, MSVC or other OS testing.

## Reproduce

From f9ba8a7 with these changes use LLVM-MinGW UCRT 20261215 on macOS
as in [the prior build](../windows-cpp/README.md), patch, zip and Python 3.
Use an empty absolute OUT directory.

```sh
root=$PWD
cd "$OUT" || exit 1
sh "$root/local/windows-query/prepare.sh" "$root"
python3 "$root/local/windows-query/summary.py"
```

Transfer query.zip to an empty disposable Windows x64 folder. Use Node
24, .NET Framework 4.x WPF, PowerShell, tar and curl. Run from a fresh
cmd.exe prompt, stopping on any error. The launcher creates a bounded job
on a new private desktop. Never launch fixtures or Node directly or retry
an uncertain action. The inherited verify script checks the SHA-256 of
CUA 0.86.1-nightly.20261225.51723782266 before use.

```bat
tar -xf query.zip
call .\measure.cmd verify
set "PROFILE="
set "BENCH_WORKER="
set "BENCH_WPF="
call .\wpf.cmd
for %v in (plan batch legacy subtree focus) do @for %s in (standard popup) do @call .\pair.cmd %v 1 %s || exit /b 1
for %v in (focus subtree legacy batch plan) do @for %s in (popup standard) do @call .\pair.cmd %v 2 %s || exit /b 1
call .\race.cmd
call .\nested.cmd
for %v in (plan batch focus legacy subtree) do @call .\exercise.cmd %v 1 wpf || exit /b 1
call .\adapters.cmd
for %s in (wpf standard popup) do @for %v in (batch plan) do @call .\profile.cmd %v %s || exit /b 1
```

Copy the five variant prefixes, race-, nested-, detail- and phases- CSV
and log files to a clean RESULTS folder. Run
`python3 local/windows-query/summary.py RESULTS` at the repository root.
For a separate rendered fixture proof run proof.cmd then
`call .\exercise.cmd plan 3 wpf`. Discard temporary folders after collection.
