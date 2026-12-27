# Whole GTK workflow cost

This is a Linux client experiment against 28f988db79b68a6a6a5c1a3ceba4ceea1eda4fde.
To opt in, import `checked_step` from `platform/linux/targeted.py` with
`engine` on PYTHONPATH and use the v1 Linux worker in a trusted GTK fixture.
The measurements use MD_LINUX_DELTA=1 and MD_LINUX_TRANSITIONS=1. Read
local/linux-delta/README.md for the application-wide metadata scope.
The adapter, command 8 policy, worker, protocol and default path are unchanged.

A known keyboard action or named toggle can use RUN's existing live positive
precondition and negative effect checks. WAIT with generation zero gets a
current generation without a redundant full tree. A generation alone proves
nothing. Input still requires fresh window, role and state checks in the
existing Linux paths. Foreground keystrokes remain window-targeted, with
the same non-atomic validation gap as before. This does not discover new
controls or establish stable native identity. Use only when planning from
an exact selector and effect again is acceptable.

Only a single Linux key or semantic toggle with a stale receipt, zero cause
and zero verified steps can be replanned. Linux checks staleness before
emission, and verification failure after dispatch yields unknown. Replanning
probes the precondition again and keeps one deadline for the step. Missing
observations, ambiguous targets, disabled dispatch, cancellation and unknown
delivery cannot establish success. After three stale toggle plans, WAIT
drains the burst until a 20 ms event gap or the remaining budget runs out.
A gap permits another probe. Every action still needs a verified receipt.
The burst heuristic is specific to the measured display cadence.

## Reproduce

Run from the driver root with Docker on ARM64. The default is a shorter
smoke run. For the measured schedule use

```sh
sh local/gtk-workflow-cost/run.sh 3 3 > trials.jsonl
python3 local/gtk-workflow-cost/check.py 3 3 < trials.jsonl
```

The runner installs dependencies before disconnecting the network.
session.sh checks SHA256 for the harness and ARM64 binary archive and
checks the extracted binary version, 0.86.1-nightly.20261225.51723782266.
The smoke script is from 6d0ed90e7ed372a47125dd87e5144eb5b814a46c.
The image is pinned. Debian package repositories can change. Recorded
versions were Galculator 2.1.4-1.2, Mousepad 0.5.10-2 and libatk-bridge2.0-0
2.46.0-5. This run used two disposable containers for development, one
for the platform suite and another for workflows and the other guards.
The reproduction script combines the dependencies and checks.

Each arm runs in a new home, Xvfb, D-Bus, Openbox, app and driver. Three
blocks of three pairs per task alternate first arm by block and pair.
Blocks 1 and 3 start with Mako. One host was shared, with no dedicated
cores. Small samples make nearest-rank p95 the maximum. These results
cannot certify sustained throughput or tail latency.

## Endpoint and clock

* calc enters 7, 2, Backspace and 6. buttons computes 7 × 6 through
  accessible toggles. Both drivers use the same independent AT-SPI
  observer for the four expected displays, including unchanged 7 on
  multiplication, ordered checked and unchecked edges for the intended
  label, and fresh states for all 27 visible toggles after each release.
  The final release counts. CUA needs a current element token per click.
  Neither keyboard path requests a separate window tree.
* dialog opens Mousepad's file chooser, checks its role and title, takes
  a screenshot, rebinds and sends Escape. Only the original window may
  remain. The inherited read hooks are empty for both arms. Mako verifies
  the editor, active chooser, Cancel button and closed dialog via RUN.
* edit retains the existing edit, modified title check on Mako, save,
  independent disk check, stop, reopen and independent text check.
  This unchanged workflow is a control.

wall_ms covers bind through the last in-session effect audit, including
all intermediate reads, waits, releases, replans and the chooser screenshot.
The edit endpoint is disk persistence. Reopen is a mandatory additional
pass check outside this clock, as are final screenshots. Driver construction
is recorded as startup_ms. This includes MCP setup for CUA and process spawn
for Mako, whose first handshake falls in bind. App launch and the standard
one-second startup allowance are excluded. cpu_ms and app_cpu_ms are driver
and application tick deltas for the measured interval. peak_bytes sums
process lifetime VmHWM for the driver processes at the endpoint. Peaks may
occur at different times. bytes counts client pipe requests and replies from
bind, excluding internal RPC, D-Bus and startup. Observer CPU and memory
are excluded. steps_us is diagnostic and does not replace wall_ms. stale
counts replans on completed calls only.

## Regression coverage

The live delta fixture removes the driver's notification subscription,
mutates text, adds a duplicate, then opens a modal. Its redaction and
non-delivery assertions passed. The test build adapts the old synthetic
walker calls to the current arguments inside the container. Platform
fixtures passed 330 checks under Xvfb and 267 under nested Weston, including
disabled and duplicate controls, stale generations, late modals, twins
and toggle state. See fixtures.txt. Native nested Wayland covers semantic
input only. These workflows require X11 foreground delivery or CUA and were
timed only under Xvfb. Writer collapsed-popover and focused-paragraph
guards and Chromium web-dialog guards passed as synthetic tests. No live
Writer or Chromium workflow was run. No physical GPU or native desktop
was used.

## Findings

The earlier full-tree strategy paid for layout animations after release
and omitted the last release. A 40 ms burst gate in md_tree restarts on
layout events. The targeted path avoids this gate on stable plans. In
the keyboard task the independent release phases still took 392.8 ms
at the median for Mako and 418.6 ms for CUA. An application that holds
four controls for about 100 ms each leaves no path to a 10x wall-time
win under this endpoint. The cheaper keyboard-only CUA path requires
no speculative get_window_state. Its timings differ from previous
full-read trials.

The dialog is a loss. Mako cancellation consumed 341.8 ms at the median
versus 64.8 ms for CUA. Removing the outer read left repeated fresh
subtree scans of the chooser during content changes. The median Mako
workflow replanned eight times. The existing Cancel predicate scans
for uniqueness and modal safety. CUA sends Escape to the bound window.
The independent role, title, screenshot and dismissal checks are shared.
The implementations have different internal assurances even when the
external endpoints match.

initial.jsonl records all 72 attempts before the event drain. initial.diff
shows how that client differed. Both failed attempts stopped at the
multiplication step after exhausting stale plans. No uncertain operation
was replayed. The first button series verified 7/9 Mako and 9/9 CUA.
On the seven matched pairs Mako took 524.5/587.3 ms versus CUA
771.3/948.2 ms. After adding the toggle-only drain, the entire button
series was run again with new sessions on both sides. No other task uses
the changed branch. Rebuild the final schedule from the two recordings
with

```sh
cd local/gtk-workflow-cost
python3 merge.py initial.jsonl buttons.jsonl > results.jsonl
python3 check.py 3 3 < results.jsonl
```

Final matched p50 / p95 in milliseconds. Each cell verified 9/9.

| Task | Mako | CUA |
| --- | ---: | ---: |
| calc | 490.65 / 609.87 | 480.28 / 494.61 |
| buttons | 514.01 / 533.09 | 783.80 / 798.83 |
| dialog | 448.02 / 663.55 | 165.31 / 175.18 |
| edit | 65.14 / 134.90 | 149.70 / 173.59 |

The new button runs recorded at most two replans per workflow. None
reached the third-stale drain. Its timeout and fresh validation were
exercised with a scripted worker only. Shared load varied. The successful
rerun cannot establish that the two earlier failures are fixed. The
measured button gain is consistent with avoiding CUA's four token reads
(309.6 ms median combined). Multiplication includes the worker's verified
cycle, so part of its release time is inside the action. Release here is
semantic. Theme animations, hover tooltips and pixel changes can persist.
See summary.txt for all paired metrics. No workflow approached 10x.

## Shared VM overlap

A peer reported exploratory editor activity on the same Docker VM from
about 10:54 to 10:57:35 UTC on 2026-12-27. This overlaps the start of the
initial series (about 10:56:20 to 10:58:39 UTC), including the first
failed button pair. The second failure occurred in the final block after
the reported pilot. Individual rows have no absolute timestamps. The
button rerun (about 10:58:41 to 10:59:17 UTC) fell outside that reported
pilot. The other tasks retain the initial measurements. Treat the two
series as different load conditions. Neither the change in failure rate
nor the timing difference between series isolates the event drain.
