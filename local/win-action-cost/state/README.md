# Per-window UIA selector state

Opt-in pilot on 2026-12-27 from 7f13555fe3006fa262dc2f18aa00b325d2fc559c. Apply [state.patch](state.patch) only to the [Action experiment](../README.md) in scratch. No engine, ABI, protocol, foreground input or production changes. The same existing paired worker drives both DLLs. General exact binding stays off.

## State and safety

A bound window's MTA owns up to 32 exact role/name plans (names up to 256 UTF-16 units). Each plan keeps its compiled filtered subtree request. A successful live resolution during a probe replaces only that selector's identity hint. The existing WinEvent generation invalidates hints lazily, including on foreground or modal changes. Longer and overflow selectors use temporary plans. The existing snapshot index takes priority, including its ambiguity veto. No cached value decides a predicate.

An action with a hint refreshes just that element's PID, type, name, password bit and pattern together, comparing it with the original. A miss uses a live filtered search. A textbox search can also request the pattern with the matching subtree. All reads of actual values remain live. Before sending, the original complete selector-or-modal search runs again from the window, checking nested matches, root state and identity, enabled and offscreen state. Read-only, focus, generation, cancellation, worker authority and postconditions retain Action's checks. A missed WinEvent cannot turn an old hint into proof of uniqueness. Disappearance or identity mismatch can refuse. There is no replay after an uncertain send.

This is an incremental index of actionable selectors. It does not reconstruct arbitrary parent-child relationships or skip public tree reads. Each snapshot still enumerates the control view. UIA identity reuse, silent changes after the last check and provider-side non-atomicity remain risks. No attempt to cache confidence from quiet periods.

## Method

One shared Windows x64 host. Only disposable private desktops behind the job launcher. CUA 0.86.1-nightly.20261225.51723782266 archive SHA256 a39a7f9ed0336af5813d475959ac2c71a5756041e7bb87065214eb6449655ee4 verified before extraction. No foreground manipulation. No WinUI fixture. Runtime packages were present but no local Windows App SDK NuGet package, dotnet SDK, MSBuild or MakeAppx was found. No third-party apps or live agent runs.

* Direct Win32 uses both adapters on the same fixture with alternating order over 30 pairs. Timed from generation refresh through exact button probe, press and independent audit. Both must leave the text unchanged and increment the click count exactly once. Neither reads a tree here. The trace test requires a single compilation, probe hit, final search, stale refusal after notification, then cold resolution and revalidation. The race DLL drops object notifications and injects changes after pattern acquisition. Disabled, duplicate, replacement, cancellation and simulated changed focus must refuse without a click. WPF separately tests nested duplicates, a competing nested modal and a target that is itself modal.
* Standard Win32 and small WPF use 10 alternating pairs per read, edit and press per session against CUA. Each arm gets a new tree, uses background delivery and checks independent fixture effects. Additional Win32 stale and minimized pairs expect refusals. CUA failed the completeness check on the first 256-row nonvirtualized WPF list read ([record](broad/incomplete.log)). Subsequent large sessions measure only Mako, asserting all 256 list items. CUA still launches but receives no list requests. Builds use separate jobs in reversed order across two sessions. Build comparisons are descriptive. Only within-fixture pairs control for launch differences.
* The worker measures a tree, verified step and independent audit, alternating edit then press. These sessions use the same worker and 3000 ms command budget, with checks of future generation, wrong preconditions, already-met and fallback predicates. Failed sessions stop and contribute no latency samples. No worker equivalent in CUA. The trace and [WPF render](raw/fixture.png) are separate from timings.
* Tables report nearest-rank p50/p95 ms, mean process CPU ms per completed session and peak working set MiB. Adapter CPU includes negatives and the Win32 client also handles audits. Worker CPU spans timed steps. Startup measures adapter ready, server connection or worker open through first tree, respectively. Byte counts are maximum session worker wire bytes including headers, or CUA JSON lines with one newline each. DLL calls are in-process. COM packets, Node and fixture costs are unmeasured. Shared load varied markedly. These are pilots with few launches, no sustained performance claim.

## Results and failures

Keep this experimental. No sustained 10× or production recommendation. See [selector-only measurements](summary.txt), [discarded broad variant](broad.txt), [raw receipts](raw/) and [earlier receipts](broad/).

| Task, p50 / p95 ms | Previous Action | Selector-only State | CUA paired with State |
| --- | ---: | ---: | ---: |
| Win32 adapter edit | 32.41 / 65.88 | 21.23 / 34.75 | 15.12 / 17.78 |
| Win32 adapter press | 20.66 / 52.51 | 20.07 / 52.18 | 18.34 / 76.92 |
| WPF adapter edit | 21.31 / 27.55 | 18.17 / 26.18 | 20.64 / 25.97 |
| WPF adapter press | 16.83 / 35.23 | 17.21 / 22.19 | 20.09 / 25.14 |
| Win32 worker edit | 37.25 / 170.38 | 33.89 / 53.79 | unavailable |
| Win32 worker press | 48.71 / 188.38 | 41.42 / 67.88 | unavailable |
| WPF worker edit | 39.19 / 49.41 | 34.55 / 43.58* | unavailable |
| WPF worker press | 39.07 / 50.69 | 34.75 / 39.38* | unavailable |

Selector-only State won both WPF adapter action medians versus its paired CUA and lost both on Win32. Small-window read medians regressed against Action. Session load varied enough to move identical CUA server startup from tens of milliseconds to over five seconds. These timings do not establish a causal speedup. The 256-row task remains expensive even with targeted refresh. State median edit took 629 ms at the adapter and 1004 ms in its only completed worker session, versus 774 and 870 ms for Action. Only four list adapter samples per task and arm.

* Both sets of numbered runs passed all 240 small-window positive adapter pairs and 32 negative pairs each. The selector-only series additionally verified 24 list adapter tasks across builds. Of 12 worker sessions, 10 completed, with 152 verified steps. State had one WPF and one list failure (44 and 45). Both returned unknown with timeout cause, so the starred WPF results cover only ten samples per task. No timings credited for either partial session, 24 scheduled steps excluded. The separate selector-only direct command exited 1 without final audit JSON. No outcome inferred or replay. The render proof separately verified 20 worker steps.
* The preliminary broad build showed a Win32 direct press median of 18.77 ms vs 27.36 ms for Action, p95 of 45.09 vs 84.86, faster in 28/30 pairs with all 60 clicks independently audited. This workload never invokes the snapshot code that differs between builds. Only this build completed the direct series. Broad list reads regressed from 424 to 524 ms at median. Of 12 worker sessions, 10 completed with 200 verified steps. State 33 timed out at a tree request and State 35 returned unknown with timeout cause. The control call for 33 also expired, and the preserved log established the worker error. No replay. The earlier setup caught a duplicate JS declaration before any benchmark action, corrected before session 32.
* Probe trace and all five race and three nested refusals passed for both builds. No cause isolated for the worker timeouts. The next measurement should capture per-step receipts and times before each subsequent send on an isolated machine. The previous Action DLL was 801792 bytes, selector-only 806400, broad 806912 and paired worker 18432.

## Reproduction

From an empty disposable macOS directory use LLVM-MinGW UCRT 20261215 ([digest](../../windows-cpp/README.md)), Python 3.9+, Node, patch and zip. Set ROOT to the absolute driver root. Run the following once.

```sh
sh "$ROOT/local/win-action-cost/state/prepare.sh" "$ROOT"
```

Transfer pilot.zip to a new disposable Windows x64 directory with Node 24.22.3, .NET Framework 4.x, tar, curl and PowerShell. Run each command separately in cmd.exe. Never launch Node outside the private launcher. On failure preserve result.log, end that session and never repeat an uncertain operation.

```bat
tar -xf pilot.zip
tar -xf tests.zip
call .\measure.cmd verify
call .\wpf.cmd
call .\pair.cmd state 42 standard
```

Run pair.cmd with the following arguments in order, including the first command above only once. The last column is the style. WPF and Win32 runs use 10 worker edit/press cycles each. Large uses two cycles and two adapter samples per task to bound run duration.

```text
state  42 standard
action 42 standard
action 42 wpf
state  42 wpf
state  44 wpf
action 44 wpf
action 44 standard
state  44 standard
action 43 large
state  43 large
state  45 large
action 45 large
```

Run the checks and capture a separate proof after completing the timed runs.

```bat
call .\nested.cmd
call .\race.cmd
pushd checks
.\check.exe
popd
pushd direct
state\test.exe
popd
call .\proof.cmd
call .\exercise.cmd state proof wpf
```

Collect only the named result CSVs, completed logs, sanitized failures, checks/*.log, direct/direct.json and fixture.png as in raw. Run python3 summary.py to check the supplied evidence. The summary checks this exact failure inventory. For the discarded variant pass broad as the second argument to prepare.sh in another empty directory. This adds [broad.patch](broad.patch), requesting a ValuePattern on every snapshot node, and uses ten cycles even for large. Subtract ten from session numbers. Its large 33 pair came before 34. Run python3 summary.py broad for those records. Remove both disposable build and test folders.
