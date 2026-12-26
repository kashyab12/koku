# Windows targeting on a private desktop

Windows targeting sessions finished between 10:07:06 and 10:07:56 UTC.
A roughly ten-second AMD frame test around 10:07 may have overlapped.
The 10:09 and 10:10 frame tests were later. Treat Windows timings as
shared-machine estimates. The affected samples are unknown.

2026-12-26, x64 Windows build 26300. Manual local study on one three-control
Win32 fixture. The popup fix passed 60/60 edits and 60/60 presses on the
previously refused popup. Snapshot targeting cut median standard action
latency by 27–28% versus the fix alone. CUA remained faster on actions.
Only the popup fix is in the driver.

## Results

Milliseconds, warm p50/p95 including a fresh lookup, dispatch where applicable,
and independent text and press-count verification. Each build has its own
paired CUA control. The last column is the one paired with the experiment.
[All controls, first use, prepared actions and resources](summary.txt)
and [raw pairs, process counters and assertion logs](raw/) are included.

| Task | Base 5288d77 | Popup fix | Snapshot experiment | CUA with experiment |
|---|---:|---:|---:|---:|
| Standard read | 9.74/11.89 | 10.46/11.91 | 10.42/12.03 | 11.88/13.22 |
| Standard edit | 29.54/34.29 | 32.88/34.61 | 23.77/26.43 | 12.86/14.49 |
| Standard press | 29.68/35.26 | 32.58/35.00 | 23.93/25.72 | 13.78/15.32 |
| Popup read | 8.41/11.82 | 7.69/8.99 | 7.89/9.55 | 8.18/9.76 |
| Popup edit | refused | 24.87/29.21 | 19.36/23.16 | 9.26/10.75 |
| Popup press | refused | 25.04/30.11 | 19.41/23.32 | 10.14/12.11 |

Three sessions per shape and build, 20 alternating pairs per positive task.
Pair zero per session is reported separately (three first uses, p95 is the
maximum). Only the first read is cold to UIA. Process startup is excluded.
Warm results use the other 57 paired successes, median and nearest-rank p95.
Only the baseline popup actions had no matched successes. CUA passed all
positive cases. Prepared time subtracts that action's lookup before computing
percentiles. The fixture checks a unique label-associated edit, exact current
text, a unique Add button, and the resulting value and counter. Calls use
different pipes and encodings. Builds rotate across separate jobs and are
not simultaneous pairs with each other. Both drivers slowed on some standard
runs. Avoid attributing the entire baseline-to-fix difference to the change.

All builds and CUA rejected all stale and minimized cases (four pairs per
task per session per shape). Both updated builds also refused a disabled
button, same-label replacement, disabled root, duplicate buttons and visible
owned popup in each session. Popups also refused a modal frame. Logs report
-1 for refusal and -3 for stale. These are immediate readbacks with a bounded
wait for expected presses. A delayed side effect after the final audit could
escape detection. No automatic retry. Replacement triggered a WinEvent in
these runs. Silent provider replacement, HWND reuse, custom UIA modal
providers, unrelated processes, elevated apps and large trees remain untested.

## What changed

The original root WindowPattern request succeeded with a null interface on
the native popup. Diagnostics identified a UIA Pane (50033) with the expected
HWND. The [fallback](../../platform/windows/README.md#standalone-panes)
checks native and UIA evidence on each resolution. A normal WindowPattern
still requires both interaction and modality checks. Dispatch still makes
two complete selector-or-modal searches, compares element identity and
checks the live process, window, generation and target before acting.

The [experimental patch](snapshot.patch) retains up to 64 button/edit
references with names up to 256 UTF-16 units on the UIA worker. A stable
successful tree read tags candidates with the observation generation.
An eligible send takes a matching candidate for the first resolution,
checks the root and current process, type, name and password state, and
obtains the action pattern. It still runs a full fresh uniqueness and
modal search and compares identity before dispatch. Other selectors use
the ordinary path. Standard prepared edit/press medians fell from
22.31/21.85 to 12.90/12.99 ms. CUA measured 1.10/1.87 ms alongside it.

Keep the experiment out of the default build. A control-view observation
can omit raw descendants. A transient modal or duplicate present only at
the skipped scan could go unseen. A generation can cover multiple trees,
so it cannot stand in for a caller-selected snapshot ID. UIA references
can retain provider state even with a bounded count. Prove identity under
unreported provider changes and measure larger trees before adopting it.
These timings isolate no compiler, safe Rust, GPU or serialization effect.

## Resource scope

GetProcessTimes kernel plus user deltas cover 20 attempts per task, averaged
over three runs including first use. At roughly 15.6 ms counter granularity,
treat these as coarse. The adapter also audits both drivers. The server
figure excludes that work. Neither includes Node, the fixture, external
provider processes or system-wide costs. Standard edit/press CPU ms per
attempt were 11.46/12.76 fixed, 6.51/6.77 experimental and 5.99/5.21 for
the paired CUA process. Maximum cumulative peak working sets through the
standard press task were 16.22, 16.21 and 66.08 MiB respectively. Working
sets include shared pages. DLL sizes were 793600, 795136 and 799232 bytes
(base, fixed and experimental). The adapter was 68096 bytes and the CUA
executable 34214736 bytes. Their feature sets and dependencies differ.

## Reproduce manually

From the updated repository with 5288d77 available, LLVM-MinGW UCRT 20261215
on PATH, bash, patch and Python 3, run the following in a disposable folder.

```bash
root=$PWD
study="$root/local/windows-targeting"
out=$(mktemp -d)
(cd "$out" && bash "$study/prepare.sh" "$root")
python3 "$study/analyze.py" "$study/raw"
```

Transfer bench.exe, base.dll, fixed.dll, snapshot.dll, run.mjs and the three
.cmd files from the output to a fresh disposable Windows x64 folder with
Node 24, Windows PowerShell and curl.exe. Run from cmd.exe there.

```bat
.\suite.cmd
```

The [existing launcher](../../experiments/windows-benchmark/README.md)
verifies CUA 0.86.1-nightly.20261225.51723782266 against SHA-256
`a39a7f9ed0336af5813d475959ac2c71a5756041e7bb87065214eb6449655ee4`.
It creates a noninteractive desktop per job, never switches desktops,
and limits each process tree to 90 seconds. There is no global input.
The recorded run used the same session commands in batches. An earlier
prototype shared a DLL path and encountered a file lock. The final suite
uses separate build directories. An early modal test compared unrelated
derived style bits and aborted before dispatch. The final test checks
the requested bit. Only complete final sessions appear here.

Run `python3 analyze.py DIRECTORY` with the Windows output directory or
the copied session CSVs and matching session logs. Exclude stderr and
unrelated logs from publication. Delete the disposable folders afterwards.
The old local/windows validator expects historical popup refusals.
