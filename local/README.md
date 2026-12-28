# Local driver comparisons

Start with the [cross-platform scorecard](scorecard/SCORE.md) and its [measurement rules](scorecard/). It separates incomplete workflows, small pilots and repeated comparisons.

For new comparisons, use the [paired performance gate](cu-perf-gate/). A sustained 10× result requires at least three independent sessions of 20 or more verified pairs each. Both median and p95 must clear 10× in every session under isolated, equivalent, end-to-end conditions with passing controls. Evaluate CPU and memory separately.

## Application coverage and rollout limits

The [eight-case Firefox reliability test](firefox-reliability-set/) varied the field values and decoy in one workflow across two offline guests. Mako completed **3/8** and pinned CUA **8/8**. Mako timed out twice identifying the window, stopped once on stale state and could not verify two actions after sending them. Neither action was replayed. All 16 decoys were intact at exit. CUA passed the pixel checks despite missing all 40 accessibility tree matches. Mako also required a unique matching textbox. The completion counts describe these two policies on this fixture.

A [review of the same 16 records](firefox-verify-window/) found that both unverified sends matched on the first read and returned stale on the second. The logs identify events between those reads but omit which check failed. Both outcomes remain unknown.

A [separate six-profile diagnostic](firefox-guard-trace/report.md) recorded which check failed first. Two workflows completed. Two stopped before sending the next key because the window state had changed. Two stopped after sending a key because the driver received a child-change event along the textbox path during verification or the second focus and dialog query returned a different number of matches. No action was replayed. These traces cannot explain the earlier eight cases retroactively.

The [paired Firefox scheduling study](firefox-event-schedule/report.md) found no improvement. Serial and event-driven observation each completed 1/6 workflows. Four of the 12 sessions timed out during window identification before scheduling began. Only two pairs reached the scheduler in both runs, and each approach won one. Keep the scheduler disabled.

The [Firefox focus membership study](firefox-focus-membership/report.md) tracked the objects returned by each query. In three failed Enter confirmations, the dialog and its focused field remained present and a third object appeared. The traces do not establish its role or state. All three actions remain unverified. The three fresh groups completed 2/6, 0/3 and 0/3 workflows with scheduling disabled.

The [Firefox and VS Code matrix](desktop-matrix/) and [follow-up investigation](desktop-verification/) use offline guest sessions. In the three complete follow-up matrices, Mako verified 0/6 tasks in each application and CUA verified 6/6 in each. One additional container was lost and its outcomes are unknown. A separate Firefox trace completed once. Keep the verification experiments isolated. A visible edit alone cannot confirm which target received the action.

Later studies kept the adapter changes in disposable builds.

* [Firefox](firefox-continuity/) completed 0/10 Mako workflows against 10/10 CUA across five paired pilots. In the last two attempts, Enter opened the dialog, but the worker could not verify continuity of the original page. It stopped without replaying Enter.
* A separate [Firefox lifetime trace](firefox-lifetime/) confirmed that opening the dialog removed the original textbox from AT-SPI in one trial. The document and frame remained accessible. In the other trial, the worker stopped before sending Enter. Mako completed 0/2 and CUA 1/2. These observations do not establish the cause of the earlier failures.
* The [Firefox dialog experiment](firefox-modal-scope/) retired the original textbox and separately approved the dialog in a trusted fixture. Mako completed 1/6 workflows and CUA 4/6 across three variants. In the last variant each completed one case on opposite seeds. The other Mako case stopped before typing into the dialog. The fixture cannot distinguish an identical substitute already present at first observation.
* In the [Firefox property change study](firefox-property-check/), two parent changes outside the approved path invalidated the decision before typing. Mako checked the same dialog again, renewed approval and sent the key once. Both drivers completed case 8236 and failed case 4172 for different reasons. In a separate control, Mako stopped before typing in both cases and CUA completed both. These traces cannot identify the causes of earlier failures.
* The [Firefox startup trace](firefox-bind-proof/) recorded nine successful bindings for case 4172. A separate 8236 launch took 1,221 ms to identify the window and missed the 1,000 ms deadline. During the paired workflows, both Mako bindings succeeded, but the first check before End failed on 8236. Mako completed 1/2 and CUA 2/2. Earlier timeouts remain unexplained.
* The [Firefox first-key study](firefox-first-key/) verified End on all four fresh Mako profiles. All 580 traced accessibility calls succeeded, leaving the earlier failure unexplained. Mako completed 3/4 workflows and CUA 4/4. The remaining Mako run sent Enter once and stopped when it could not verify the dialog.
* The [Firefox dialog readiness study](firefox-dialog-ready/) exercised the new wait only in scripted tests. Mako completed 1/4 candidate workflows and 0/2 controls. CUA completed 4/4 and 1/2 respectively. Four Mako sessions timed out while identifying the window. One stopped before typing x. The only Mako session to reach the dialog found it ready on the first read.
* The [Firefox startup experiment](firefox-bind-overlap/) combined concurrent display setup with batched X11 requests. The candidate bound 6/6 valid windows and the serial version bound 4/6. Both candidate workflows completed all five checks but took longer than CUA. The experiment cannot separate the two changes, and a stalled display can block the helper thread. Keep it disabled.
* In the [Firefox batching-only comparison](firefox-batch-only/), serial and batched discovery each bound 5/6 valid windows. Serial and CUA completed both workflows. Batching completed neither. One startup was over budget before X11 discovery began, and a stale state stopped the other workflow after End. The shorter X11 phase did not translate into a reliability gain.
* The [Firefox observer](firefox-row-identity/report.md) saw the same three-result pattern with a stale document on a separate branch and with a nested modal dialog. Result counts alone cannot distinguish them. The observer sent no input and cannot identify the extra rows in earlier worker failures.
* The [Firefox scope experiment](firefox-scope-proof/report.md) produced identical replies across 80 reads with and without a transient modal in a controlled simulation. Both cases refused input. The worker retains its serial checks.
* The [Firefox cancellation experiment](firefox-bind-cancel/) stopped a stalled display connection promptly. Serial startup bound 4/4 windows and completed 2/4 workflows. The candidate bound 3/4 and completed 1/4. Four actions across both groups had visible effects but uncertain outcomes. None were replayed. The candidate stays disabled.
* In the [VS Code twin-editor preflight](vscode-twin-preflight/), rebinding after switching to a different dirty tab with the same name and visible text reached the last Save check. Input delivery was removed. Retaining the original accessibility path caught this switch, but path reuse and changes after the check remain unresolved. Keep the experiment disabled.
* In the [cooperative Save experiment](vscode-save-receipt/), VS Code acknowledged a file with 22 extra bytes appended by a save participant. The verifier caught the mismatch. A separate lost receipt stayed unknown despite matching disk bytes. The two screenshots were identical. This fixture uses an extension and does not exercise native input.
* In the [Firefox dialog study](firefox-dialog-witness/), the same DOM input regained focus under a new accessibility path in all three completed Mako runs. Mako and CUA each completed three of six workflows on opposite guests. No pair completed on both. One Enter remained unknown despite page events showing an open dialog.
* [Writer page fragments](writer-fragments/) explains why the [long Writer trials](writer-reliability/) stopped before input. Accessibility links exposed all 5,847 characters, but a two-paragraph control produced the same fragments as a single paragraph across pages. Keep the long case refused until paragraph boundaries can be verified.
* [VS Code](vscode-continuity/) verified both Mako edits in the final pair of cases. Mako and CUA each saved one file correctly on opposite seeds. The other Mako save stopped on stale state. No seed yielded a matched completion time.

* In the [VS Code Save follow-up](vscode-save-proof/), both drivers completed two fresh cases with exact file checks. Neither paired run needed a refresh during Save. A separate controlled trial showed that refreshing a stale observation before dispatch allowed exactly one Save. This experiment recognizes two fixture titles. The initial diagnostic failed its focus audit and remains in the record.

* The [VS Code holdout](vscode-holdout/) used a short note and a 1.9 MB log. Both drivers saved both files. A stale check on the note triggered a fresh observation before Mako sent Save once. Two separate log diagnostics failed before the planned event injection, leaving both files unchanged. The caller still supplies the expected editor page.

The [task breakdown](agent-task-metrics/RESULTS.md) separates a scripted Pluma workflow from an offline model running alongside it. The script made every decision. The model matched none of 72 actions. Both timing reports are pilots.

The [Linux window proof](native-window-proof/) explains why general exact binding remains unavailable. The [private planner](cu-plan-core/) requires a cooperating provider. The [capture router](capture-router/) and [hardware results](gpu-devices/) cover generated frames and do not establish live compositor or agent performance.

## Verified workflow pilots

The [GTK study](gtk-workflow-cost/) timed nine pairs per task on a shared Linux ARM64 host. All final pairs passed. Two earlier button trials stopped on stale plans. The new burst handling ran only in a unit test. The edit control includes saving to disk and requires a successful reopen outside the timed interval.

| Task | Mako median / p95 ms | CUA median / p95 ms | Mako / CUA median driver CPU ms |
| --- | ---: | ---: | ---: |
| Galculator keys | 491 / 610 | 480 / 495 | 20 / 40 |
| Galculator buttons | 514 / 533 | 784 / 799 | 40 / 80 |
| Mousepad chooser | 448 / 664 | 165 / 175 | 220 / 30 |
| Mousepad edit control | 65 / 135 | 150 / 174 | 20 / 40 |

The chooser is the largest CPU regression. Cancellation alone took 342 ms at the median. In the key sequence both drivers spent more than 390 ms waiting for independently verified releases. A 48 ms target for that workflow would require changing how quickly the application completes its transitions. Dropping the release checks would change the task.

The [Mac study](mac-verified-cost/) verifies four values from one fresh tree. All 2,250 settled attempts passed across five methods. Immediate reads passed 96 of 120 attempts. All 24 stale results occurred on SwiftUI. The original indexed reader missed a silent sibling rename. The [window graph follow-up](ax-window-state/) rechecks membership and names on every observation and rejects silent duplicates. Its internal four-value reader verified all 168 settled attempts but returned stale on 17 of 18 immediate dense SwiftUI reads. The worker still refuses actions in indexed mode.

The [chooser follow-up](chooser-cost/) reduced median driver CPU from 200 to 60 ms by waiting for layout changes after a stale plan. One-cycle median elapsed time rose from 427 to 441 ms and p95 rose from 511 to 709 ms. CUA used 30 ms of driver CPU and took 157 ms at the median. Each arm completed 12/12 single cycles. In a separate two-cycle test both Mako variants completed 12/12 and CUA completed 10/12. Keep the scheduling change opt-in for this fixture.

The [GTK window graph](gtk-graph/) reduced asynchronous requests per Cancel lookup from 427 to 36. In the same pilot, chooser median time fell from 433 to 415 ms against CUA's 157 ms. Editor p95 rose from 265 to 396 ms. Keep this opt-in for trusted applications. The worker and direct fixture adapter reject graph and delta modes for window-only grants because the provider can return metadata about other windows.

The [editor task study](editor-task-cost/) measured two edits with scripted decisions and independent disk and reopen checks. Waiting for two change bursts before a fresh Pluma read raised completion from 12/24 to 24/24. CUA also completed 24/24 and had a lower median of 1.360 s against 1.811 s. On FeatherPad the client completed 24/24 while CUA refused foreground input on every run. There is no paired FeatherPad speed comparison.

The [Windows study](win-action-cost/) combines two initial textbox predicates in one fresh observation. Full worker medians improved 13–20% over the previous delta build. Only adapter timings are comparable with CUA. One default WPF worker session lost its log, leaving 12 planned steps unknown. Both patches remain experimental.

## Other comparisons

The [X11 capture study](linux-gpu/) compares elapsed time for forced reads and damage-driven observation on a private display. Vulkan ran in software. Hardware modes require a matching device.

The [editor startup study](task-startup/) compares readiness events with full observations. Inspect the incomplete sessions before interpreting timing differences.

The [scripted task benchmark](task-loop/RESULTS.md) includes startup, observation, local scripted decisions, actions, verification and cleanup in Pluma and FeatherPad. No live model was measured.

The [Linux incremental observation study](linux-delta/) measures consecutive keys separately from complete calculator and dialog workflows. Keep this GTK experiment off for window-only grants because the provider returns application-wide metadata.

The [Chromium and Electron study](chromium-matrix/) retains the initial dialog failures and the verified rerun. Timings come from an emulated ARM64 guest.

The [office application tests](office-matrix/) check saved and reopened documents in Writer and jEdit. The separate Swing Notes fixture tests a standard text control. Both batches include unsuccessful trials.

The [Windows stream experiment](windows-stream/README.md) compares CPU and Vulkan processing on a cooperating renderer before presentation. Windows Graphics Capture did not provide a usable frame on the private desktop.

The [macOS incremental probe study](mac-delta/README.md) measures repeated checks of one field. The opt-in reader can miss silent sibling changes until refresh. Keep it disabled for action workflows.

The [macOS package checks](trust/) verify the worker and adapter against a pinned manifest before launch. They use a local test package and a private staging directory.

Run these experiments manually on disposable fixtures. They have no CI job.
The reporter uses the Python 3 standard library and never drives a desktop.
From the repository root, use the first command to check the reporter and the
second to compare fresh samples. Omit the paths to read all archived platform
samples under this folder.

```sh
python3 -B local/test_report.py
python3 -B local/report.py /path/to/samples.csv
```

## C++20 measurements

The archived table predates the C++20 migration. Use the individual studies
below for the current work. Each records its fixture, driver version and
timing boundary. None measures an entire model-driven desktop task.

| Question | Evidence | Remaining gap |
|---|---|---|
| Can we reduce GTK name lookups? | [Role hints](gtk-cpu/) measures driver, app, client and bus CPU. | The X11 saving did not generalize to Weston. |
| Can the drivers edit the right tab in another toolkit? | [Pluma and FeatherPad](app-holdout/) includes undo, redo, save, reopen and an untouched decoy. | Both passed Pluma. Mako passed FeatherPad after the Qt fix. CUA declined the first key. |
| Can both finish real workflows? | [Mousepad and Galculator](real-apps/) test editing, dialogs, buttons and keyboard correction. | Mako rose from 0/8 to 8/8 twice. CUA passed both reruns and led calculator timings. |
| Can we run CUA's own tests? | [Linux GTK smoke checks](conformance/) run two unchanged helpers plus one adapted scenario in both orders. | The transport supplies tokens. Full upstream coverage remains open. |
| Does richer observation still save time? | [Mac AX](mac-cpp/) returned disabled state and action hints. Median ledger time rose from 3.27 to 4.83 ms, versus 8.47 ms for compact CUA. | Geometry, hierarchy and persistent handles differ. |
| Can Windows accelerate actions without removing a live check? | [UI Automation](windows-cpp/) compares two COM clients with the same guards. | CUA still wins edits and presses. The new client is opt-in. |
| Can requests overlap without reusing stale values? | [Linux](linux-cpp/) schedules metadata requests using previous paths and verifies the fresh tree. | X11 reliability and press CPU costs constrain adoption. |
| Should a frame go to the GPU? | [Metal](gpu-cpp/) and [Vulkan](vulkan-cpp/) compare CPU and GPU costs for identical tile maps, including transfer costs. | Copying both frames can eliminate the gain. |
| How much does action discovery cost? | [Mac AX reads](ax-cost/) measures full and values-only reads on four layouts. | Readers that need action hints must keep discovery enabled. |
| What caused the WPF delay? | [Windows query and focus tests](windows-query/) isolate automatic focus on private desktops. | CUA still leads the comparable edits and presses. |
| Does batching Windows properties help? | [Fresh UIA validation](windows-cache/) compares Win32 and popup operations with UIA8 and CUA. | CUA still leads writes. WPF calls stalled on a private desktop. |
| Does keeping a Mac window stream open help? | [Stream versus one-shot](metal-stream/) includes initial frames and verified transitions. | The existing adapter also streams. No CUA comparison. |
| Does Windows capture feed Vulkan? | [Private Windows capture](wgc/) checks frame stamps and 4,000 CPU and GPU comparisons. | WGC session creation failed. PrintWindow failed the 4K freshness check. |
| Does direct texture access help live capture? | [ScreenCaptureKit and Metal](metal-surface/) measures both comparison and fresh window capture. | Capture dominates single requests. Stream throughput is unmeasured. |
| What happens after closing a window? | [Worker memory](../engine/README.md#frame-memory-after-close) samples a live process after a synthetic frame. | OS capture resources are outside this test. |

## Reading the results

Each task has its own target. Each CSV row represents one measured attempt.
Keep both attempts even if one driver refuses. Use the same driver versions,
fixture, workload, machine and order balancing when comparing revisions.
Never pool revisions or machines into one report.

```csv
platform,task,run,pair,driver,status,total_us,prepare_us
macos,read,1,1,mako,ok,1200,
macos,read,1,1,cua,ok,5300,
```

Use macos, windows, x11 or wayland. Pair numbers are scoped to platform,
task and run. Use ok only after independent verification. Other outcomes
are refused, stale, unsupported and error. Include lookup in total_us.
Optional prepare_us records the lookup portion. Exclude warmups.

* Pass counts include every measured attempt. Timing columns use only
  pairs where both succeeded. The pooled p50 and p95 use nearest ranks.
* Speed is the median of CUA time divided by Mako time within each pair,
  reported separately for each run. The target requires every attempt to
  succeed, at least two runs of 20 or more pairs each and an unrounded
  median of at least 10 in every run. This is a local engineering target.
  It does not estimate performance across apps or model inference.
* Before keeping an optimization, compare failures and p95 with the prior
  revision, rerun the negative cases, then repeat with a different workload.
  A lower median can hide a slower tail or a lost safety check.

The [caller study](https://github.com/kashyab12/mako-cu/tree/f803dcee07f77670885789136c55a82be4f05cb3/local/languages) controls for the native implementation by
varying only the language and where the observation loop runs. It measures
immediate state checks, with no UI or model round trip.

## Platform experiments

Earlier results describe the implementations at the linked revisions.
The C++20 worker is now the default. The language comparisons are archived
in Git and are not build dependencies.

The December 26 comparisons use CUA 0.86.1-nightly.20261225.51723782266.
Keep the exact build fixed while changing one variable at a time.

* [Mac](macos/) compared the Blood worker with full and compact CUA
  responses on three offscreen AppKit reads. Across 60 pairs per task the
  median paired advantage for marker, Unicode and ledger was 5.53×, 5.01×
  and 2.69× against full output, or 3.78×, 3.11× and 2.33× against compact.
  The shared CSV uses full output. [Detailed timings](macos/RESULTS.md)
  show why shrinking replies alone cannot explain the gap. No input was sent.
* [Linux](linux/) tested the native adapter on GTK with X11 and Weston.
  Only Weston button presses cleared 10× in all three runs with every
  attempt verified. X11 missed 12 of 120 presses. Neither driver provided
  Weston capture. Deliberate stale and disabled cases are checked separately
  from latency. The single-send observation strategy is in the test client.
* [Windows](windows/) ran on a private x64 desktop. Combining modal and
  selector queries cut four tree walks to two. Prepared edit and press
  medians fell from about 32 ms to 19 ms. CUA still completed standard
  edits and presses more than twice as fast including lookup. Both drivers
  rejected every stale and minimized case. Mako refused all 40 popup
  actions in that historical run. The [subsequent standalone popup fix](windows-targeting/)
  passed 60 edits and 60 presses on the same window style. Those count as missing coverage, even when the regression
  test correctly predicts the refusal.

## Recorded comparison

The [combined table](RESULTS.md) uses the checked-in samples. Regenerate
it from the repository root with `python3 -B local/report.py > local/RESULTS.md`.
Individual studies may use midpoint medians for even counts. Here pooled
latency uses nearest ranks and speedups use the median of paired ratios.
Each platform has different tasks and bindings. No row includes inference.

## Cost studies

The [Rust lookup experiment](https://github.com/kashyab12/mako-cu/tree/f803dcee07f77670885789136c55a82be4f05cb3/local/rust-cost) compares two safe scans, an
unchecked variant and C++ on identical inputs. On this arm64 build the
guarded indexing and unchecked implementations shared machine code.
This result applies to the tested scan, not to all Rust indexing.

The [Mac accessibility study](mac-parity/) compares exact ledger values,
disabled-state visibility, extra action queries and resource use. CUA retains
handles for later actions and exposes disabled state. The worker checks that
state at dispatch. Equal answers on a ledger do not imply equal driver capabilities.

The [GPU frame comparison](frame-cost/) measures synthetic tile changes on
Apple Metal and AMD D3D11. Compare resident textures separately from uploads.
The original Vulkan probe checked capabilities only. See [the later shader study](vulkan-cpp/) for dispatch costs. No GPU backend is enabled by this study.

The [Linux resource study](linux-efficiency/) counts process and reaped
child CPU separately. Waiting for possible layout changes improved X11
press reliability on the GTK fixture but increased latency. That pacing
experiment stays outside the production driver.

The [Mako Control startup study](control-startup/RESULTS.md) uses a synthetic
daemon to isolate session startup and request routing. Compare first and
repeat calls separately. The measurements exclude native driver execution.

## Startup and reuse

* The [language experiment](https://github.com/kashyab12/mako-cu/tree/f803dcee07f77670885789136c55a82be4f05cb3/local/startup-languages) measures a shared fake adapter
  and byte-checked requests. Zig had the lowest median in both runs. The
  variation between runs exceeded the spread between minimal implementations.
* The [native startup experiment](native-startup/) uses fresh processes and
  two verified AppKit reads per launch. The historical worker beat the CUA
  nightly in 10 of 12 pairs. Its very first launch was the slowest of the three.
  CUA had a version preflight and returned richer metadata.
* The [control study](control-startup/RESULTS.md) measures a separate path
  with a stub daemon. Do not add its timings to the native results.

For a first integration, keep the worker replaceable behind the private pipe
and the native adapters behind the C interface. Test a lazy first request
and reuse only within the authorized session. Measure from the caller through
the first verified result, including session setup. Include cancellation,
revocation and teardown before considering shared workers.

The [full C++ and Zig worker comparison](https://github.com/kashyab12/mako-cu/tree/f803dcee07f77670885789136c55a82be4f05cb3/local/duel) includes independent
protocol tests and native Windows and Linux tasks. Both share the same
C bridge and platform adapters.
