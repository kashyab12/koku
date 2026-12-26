# Local Windows comparison

Manual only. This table predates the [standalone popup fix](../windows-targeting/).
New runs require successful popup actions. On 2026-12-26 the optimized x64 C++ driver used about 13% less
time for a fresh standard read (CUA took 1.14× as long). CUA still won
edits by 2.37× and presses by 2.22× including lookup. No 10× result.

Median milliseconds on matched successes, including the first pair in each
process. Prepared time subtracts lookup from each action before taking medians.
The two CUA columns are the controls run alongside each Mako build.

| Task | Mako before | CUA before | Mako after | CUA after |
|---|---:|---:|---:|---:|
| Read | 9.296 | 10.584 | 9.400 | 10.764 |
| Edit | 41.255 | 11.581 | 28.216 | 11.915 |
| Press | 41.642 | 12.481 | 28.162 | 12.691 |
| Prepared edit | 32.122 | 0.901 | 18.916 | 0.922 |
| Prepared press | 32.395 | 1.816 | 19.004 | 1.815 |
| Popup read | 7.362 | 7.617 | 7.268 | 7.696 |

[Before](before.csv) used 75dfbeb. One of 60 standard edits was refused by
Mako for an undiagnosed reason, leaving 59 successful pairs. [After](samples.csv)
had all 60 successes per standard task. In both, popup reads passed 20/20.
Mako refused 20/20 popup edits and 20/20 popup presses without effect, while
CUA passed all. Both rejected all 12 stale and 12 minimized actions. An earlier
connection loss interrupted a longer baseline trial with no complete CSV.
Its fixture was retired. A [separate rerun](recheck.csv) of the final scripts
also passed, including an additional untimed duplicate-selector check.
The table excludes that rerun and all instrumentation.

## Why

[Separate call traces](profile.csv) use QueryPerformanceCounter inside
the DLL. Each standard profile covers 10 edits and 10 presses, with two
resolutions per action. The baseline medians per traversal were 6.863 ms
for FindFirst looking for modal descendants and 7.027 ms for FindAll looking
for the selector. Four walks explain most of the 32.152 ms median query.
SetValue and Invoke themselves took 0.373 and 0.188 ms. These nested
measurements include tracing overhead in the parent and cannot be added exactly.

FindAllBuildCache now searches for either condition in one walk per resolution
(7.987 ms median). Multiple hits fail. A sole hit must have a false cached
WindowIsModal and pass the live selector, owner and password checks. The
second search, CompareElements, root WindowPattern, process, title,
generation and dispatch checks remain. Neither search reuses an old tree.
The measured drop of about 41% in prepared time still leaves two full walks.
The main next experiment would be a snapshot-bound target with fresh identity,
ambiguity and modal guarantees, measured against large and mutating trees.

The [Rust set path](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-windows/src/tools/set_value.rs#L18-L143)
takes a resolved token and can call ValuePattern. The
[click path](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-windows/src/tools/click.rs#L311-L355)
supports Invoke. We timed the external release through its pipe, without
instrumenting its internals. These results compare targeting policies, IPC
and UIA work. They cannot isolate a language effect.

On WS_POPUP all 20 instrumented baseline actions threw while acquiring the
root WindowPattern, before either search. This localizes the refusal but does
not distinguish a null pattern from a failed HRESULT. Accepting a Pane
without equivalent modal and interaction checks would lose a safety check.
The separate popup rows retain this compatibility failure.

## Upstream behaviors and coverage

The independent Win32 fixture adapts upstream
[window read](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/cross_platform_behavior_test.rs#L641),
[background click by snapshot target](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/cross_platform_behavior_test.rs#L1218-L1280)
and [set value](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_wpf_test.rs#L1063-L1099).
Each action uses fresh lookup and an independent WM_GETTEXT and button-count
audit. Only the audit may repeat while waiting for an asynchronous press.
An uncertain dispatch aborts the session.

* [Stale token](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_wpf_test.rs#L431-L460)
  uses a newer snapshot for CUA and an observed generation advance after a
  fixture WinEvent for Mako. Both must reject the old target.
* [Minimized window](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_wpf_test.rs#L640-L708)
  minimizes after lookup and checks refusal without changing the counter.
  Mako returns stale and CUA returns window_minimized. Negative preparation
  includes invalidation setup. Exclude these cases from speed comparisons.
* The additional Mako check creates two Add buttons and requires probe and
  press to refuse. The test does not implement a custom modal UIA provider,
  WPF, a foreground sentinel, screen capture or physical input. Results on
  one small window do not establish safety or latency on arbitrary apps.

## Reproduce

Use LLVM-MinGW UCRT 20261215 on PATH. From the repository root run

```bash
root=$PWD
out=$(mktemp -d)
cp experiments/windows-benchmark/{bench.cpp,build.sh,run.mjs,measure.cmd} "$out/"
cp local/windows/{suite.cmd,check.mjs} "$out/"
(cd "$out" && sh build.sh "$root")
```

For the baseline substitute the original driver.cpp from 75dfbeb in a
disposable source directory with the same include and platform layout.
For call traces only, use `python3 local/windows/profile.py INPUT OUTPUT`
to instrument a disposable driver.cpp before building. Use distinct paths.
The script targets these exact source revisions. Collect the numeric trace
lines from stderr.log separately per session. Do not publish the log.

Transfer bench.exe, md_driver.dll, run.mjs, measure.cmd, suite.cmd and
check.mjs to a fresh disposable x64 Windows directory with Node 24,
Windows PowerShell and curl.exe. In cmd.exe there run

```bat
.\suite.cmd
```

The [existing harness](../../experiments/windows-benchmark/README.md)
downloads and verifies the pinned CUA 0.86.1-nightly.20261225.51723782266
archive against SHA-256
`a39a7f9ed0336af5813d475959ac2c71a5756041e7bb87065214eb6449655ee4`.
Each job creates a private noninteractive desktop and never switches to it.
Three standard sessions and one popup session use 20 alternating pairs per
positive task and four per negative task on standard windows. No warmups.
Save samples.csv, then delete the disposable directories. The validator
requires exact pair coverage and flags unexpected statuses. For archived
pre-fix sessions only, run `node check.mjs --historical-popup-refusals`
on the four session CSVs. The current default rejects those refusals.
