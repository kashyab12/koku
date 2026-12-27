# Windows verified action cost

Measured 2026-12-27 at 28f988db79b68a6a6a5c1a3ceba4ceea1eda4fde on one shared Windows x64 machine. Everything here is local and opt-in. Apply the patches only in the disposable harness. There are no changes to the shipped worker, DLL, exported ABI, command numbers or default flags. No exact binding experiment or foreground input.

## Experiment

The [worker change](worker.patch) fuses two initial predicates on one live observation only when both use the same exact textbox name with non-null expected values. The parser already enforces strict UTF-8, excluding embedded NULs. This Windows probe uses exact UTF-16 equality. After the first equality succeeds, comparing expected strings determines the other predicate at the same instant. Equal strings refuse the action. Missing values, other roles, different names and exact bindings keep both probes. Never use this private worker with adapters with different comparison semantics.

This changes when a transition can be seen. The second probe used to have a chance to catch a value change immediately after the first. The fused predicate sees one consistent value. Events still invalidate generation and the send still searches afresh. Neither approach protects against every silent change between observation and dispatch. The precondition can refer to a different control from the action, as in the press fixture. No value cache crosses calls. Post-dispatch verification always observes again and repeats when generation changes.

The [DLL experiment](action.patch) replaces four current-property calls on a delta hit with one live element-only BuildUpdatedCache. It checks PID, role, exact name and password status before pattern acquisition. It samples focus and activation on the bound GUI thread before lookup and just before final validation, refusing changes, capture or busy GUI states. No automatic focus. The existing root and popup checks, complete filtered search for a unique target and no modal, CompareElements against the original reference, current visibility, enabled state, edit read-only check, cancellation and generation fences remain. The focus check spans dispatch preparation only. An ABA change or a UIA runtime ID reused without notification could escape detection. No atomic provider transaction or proof of every internal cross-process message.

## Results

No sustained 10× win. Keep both changes experimental. Nearest-rank p50 / p95 milliseconds from [raw records](raw/) are checked by [summary.py](summary.py). See [summary.txt](summary.txt) for all arms, startup, CPU, memory, pipe bytes and client call counts.

| Matched adapter task | Default | Delta | Action | CUA paired with Action |
| --- | ---: | ---: | ---: | ---: |
| Win32 edit | 37.46 / 49.54 | 18.74 / 22.69 | 17.74 / 24.99 | 13.71 / 16.92 |
| Win32 press | 35.33 / 46.16 | 18.74 / 21.79 | 18.59 / 22.17 | 17.98 / 24.99 |
| WPF edit | 2044.91 / 2242.38 | 19.33 / 27.59 | 21.59 / 29.20 | 21.36 / 26.75 |
| WPF press | 2035.13 / 2145.66 | 17.91 / 27.60 | 20.54 / 24.68 | 23.86 / 41.53 |

Each adapter pair used the same private fixture and an independent fresh tree plus background action and audit per arm. CUA used get_window_state without screenshots and a fresh token. The Mako adapter used its DLL directly through the fixture client. No worker predicate fusion here. Win32 lost both action medians. WPF gained only on press versus its paired CUA. BuildUpdatedCache plus focus checks did not consistently beat delta. The default WPF stall is the [known automatic focus issue](../windows-query/README.md).

| Full worker, 40 steps/session | Delta | Fused | Action |
| --- | ---: | ---: | ---: |
| Win32 edit | 40.18 / 68.99 | 35.41 / 50.47 | 34.48 / 57.58 |
| Win32 press | 48.35 / 80.61 | 43.81 / 52.96 | 42.30 / 56.48 |
| WPF edit | 40.33 / 54.26 | 33.54 / 46.23 | 32.15 / 42.78 |
| WPF press | 39.21 / 61.97 | 32.40 / 44.95 | 31.42 / 44.09 |

Delta uses the stock worker and [previous best DLL](../windows-delta/README.md). Fused pairs the modified worker with that DLL. Action adds the modified DLL. Each row has 60 observations per build. Against delta, Action saved 13–20% at median. Fused alone had better Win32 tails. A separate 12-step comparison including default gave WPF edit p95 of 60.24 ms for Action against 48.75 for delta. Load varied across sessions. There is no matched CUA worker or model timing.

An instrumented worker measured tree/pipe, initial authority and precondition, initial postcondition, dispatch with final checks, verification and audit. Means of two samples per task appear under each table in summary.txt. Against delta, one filtered full search disappeared in every diagnostic step. Win32 went from four to three for edit and five to four for press, WPF from four to three for both. A tree traversal still precedes every step. Win32 press verification took 17.70 ms with two searches, longer than dispatch at 7.96 ms. Even deleting dispatch could not yield 10×. These are client calls, not measured COM packets. Stderr instrumentation is excluded from the timing series.

## Coverage and limits

* Sessions 11–13 used fresh jobs, desktops, servers and fixtures per build and style. Standard Win32 build order was legacy/delta/action, action/legacy/delta, delta/action/legacy. WPF used action/delta/legacy, delta/action/legacy, legacy/action/delta. Each adapter task has 20 pairs per session except default WPF with four because of the stall. Within a task, pair zero starts with CUA and order alternates. For an offline gate, use separate tasks by style, variant and CSV task. Map run to session, pair plus one to pair, driver to arm, order unchanged, ok to verified, total_us divided by 1000 to wall_ms. All 936 positive pairs completed across read, edit and press. All 72 Win32 negative pairs produced expected refusals or stale outcomes. These are synthetic screens on one shared system, with three independent launches, no control of background load or thermal state, and small samples for tails.
* Each adapter session also had an independent 12-step worker session timed from tree request through verified receipt and fixture audit. 17 of 18 completed, 204 verified steps. Default WPF session 13 exited 1 with no stdout. The next independent session overwrote its result log. All 12 planned steps remain unknown and excluded from percentiles. No replay. Setup before collection also caught a duplicate JavaScript declaration and a Win32 audit expectation of NaN after one confirmed click. Both harness defects were fixed before the numbered series.
* Sessions 21–23 were worker-only. Each used one edit then one press repeated 20 times. Build order rotated delta/fused/action, fused/action/delta, action/delta/fused. Win32 ran first except in session 22. All 720 steps verified. All 924 proven worker steps include an independent click count and text-change count plus value after each action. Win32 counts BN_CLICKED and EN_CHANGE. WPF counts Click and TextChanged. A redundant write that produces no event is not detectable solely from effects. Separate diagnostic DLLs also count exactly one Invoke or SetValue per verified step. The [rendered WPF proof](raw/fixture.png) comes from a separate run after the second click.
* Tests cover wrong preconditions, already-met postconditions, fallback presence and different selectors, future and stale generation, a same-title decoy, hidden, disabled, read-only, replaced, owned, duplicate, minimized and nested modal cases. The race DLL injects changes after acquiring the pattern, including cancellation and a simulated changed focus reading without manipulating the desktop. No actual focus theft, in-flight provider cancellation, standalone popup, third-party application, large tree, GPU or MSVC test here.
* Adapter CPU sums process time deltas across the measured tasks including negative pairs. Mako's fixture client also handles native Win32 audits for both arms. Worker CPU spans timed steps only. Peak working set is the process high-water mark. Excludes Node, fixture and other processes. Startup is process launch to adapter ready or server pipe connection, or worker launch through open and first tree. Different scopes preclude direct startup comparisons. Counter granularity and startup outliers matter. Pipe bytes include both worker headers and payloads during timed steps only. Adapter transport bytes were not measured. Executable sizes were 18,432 bytes for either worker, 795,648 / 800,768 / 801,792 for default / delta / action DLLs and 34,214,736 for the broader CUA server.

## Reproduce

Use the base revision above plus this folder. In an empty disposable directory with the absolute driver root in ROOT and LLVM-MinGW UCRT 20261215 on PATH ([archive hash](../windows-cpp/README.md)), use macOS sh, patch, Python 3.9+ and zip.

```sh
sh "$ROOT/local/win-action-cost/prepare.sh" "$ROOT"
python3 "$ROOT/local/win-action-cost/long.py"
```

Transfer act.zip, diagnostics.zip and long.mjs to a new disposable Windows x64 directory. Use Node 24.22.3, .NET Framework 4.x, curl, tar and PowerShell. Never start Node directly. The bench launcher owns the private desktop and kill-on-close job. Run the following in cmd.exe individually, stopping on any failure. Preserve result.log immediately on failure, never repeat an uncertain action. measure.cmd verify downloads and checks CUA 0.86.1-nightly.20261225.51723782266 before extraction. Observed archive SHA-256 was a39a7f9ed0336af5813d475959ac2c71a5756041e7bb87065214eb6449655ee4.

```bat
tar -xf act.zip
call .\measure.cmd verify
call .\wpf.cmd
call .\pair.cmd legacy 11 standard
```

Complete the remaining 17 pair.cmd combinations using the session numbers and orders above. Use wpf for WPF. If splitting slow default WPF sessions across commands, set BENCH_WPF=1 before session.cmd and follow with exercise.cmd, both with the same three arguments as pair.cmd. Clear BENCH_WPF afterwards.

```bat
tar -xf diagnostics.zip
call .\race.cmd
call .\nested.cmd
pushd checks
.\check.exe
popd
for %v in (action delta legacy) do @for %s in (standard wpf) do @call .\profile.cmd %v %s || exit /b 1
call .\proof.cmd
call .\exercise.cmd action proof wpf
call .\wpf.cmd
mkdir fused
copy delta\* fused\
copy /y long.mjs worker.mjs
call .\exercise.cmd delta 21 standard
```

Complete the remaining 17 long exercise.cmd combinations as above. Collect only CSV, completed session and diagnostic logs by the names in raw/, checks/*.log and fixture.png. Use a companion -worker.failure file for a missing short worker log. Run `python3 summary.py RESULTS` from this folder or omit RESULTS to check the supplied records. Remove both disposable directories.
