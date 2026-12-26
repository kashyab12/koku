# Real GTK applications on a disposable desktop

Run from the driver root with Docker Linux ARM64, curl, tar and Python 3.
Each task starts its own Xvfb, Openbox, session bus, home, app and driver.
Only the package install uses container networking. No desktop mounts, models,
host input or clipboard. Screenshots stay inside the disposable
container. Results go to stdout. The checker exits 1 for incomplete parity.

```sh
python3 -B local/real-apps/test_flows.py
sh local/real-apps/run.sh > /tmp/real-apps.jsonl
python3 local/real-apps/check.py < /tmp/real-apps.jsonl
```

## Scope and provenance

Recorded at bbc4f63da9436ee5bcc4afcead56aa49c8d2fb52 in results.jsonl.
run.sh pins the Debian image, trycua/cua source revision
6d0ed90e7ed372a47125dd87e5144eb5b814a46c and Linux ARM64 release
0.86.1-nightly.20261225.51723782266. session.sh verifies both downloads
by SHA-256 and checks the binary version. Debian packages float within
Bookworm. Recorded versions were Mousepad 0.5.10-2 and Galculator 2.1.4-1.2.
The recorded run staged installation and source transfer separately while
developing in scratch. It included unused xclip and xdotool packages.

The imported scripts/ci/cua-driver-live-smoke/smoke.py runs unchanged.
CUA uses its Mcp, Smoke.call/read, tree, rows, find_row and token helpers.
We use the local conformance suite's embedded daemon startup pattern, stop,
sample and require. Window matching uses PID and exact current title because
upstream find_window requires its own fixture title. Mako uses the C++ worker,
v1 client and Linux adapter directly, with foreground permission. No fabricated
MCP results. No complete upstream fixture test runs here.

* edit adapts multiline_edit_check's alpha/beta set_value and verifies actual
  multiline text via a separate AT-SPI client. Mousepad's unnamed text row
  advertises no actions. We test CUA set_value anyway and use focused MD_TEXT
  on Mako because MD_SET requires a nonempty name. Save by Ctrl+S, check
  exact UTF-8 bytes, stop and relaunch the app, then read its text again.
  Relaunch is test setup. This omits the upstream action-list assertion.
* buttons adapts click_still_lands to 7 × 6 = 42 with fresh toggle button
  tokens and independent display checks after both digits and equals.
  The final answer tests the operator. The worker needs a pressable role
  and a distinct postcondition for every step.
* calc is a new keyboard correction test. Read before each key and check
  the display progresses through 7, 72, 7 and 76 after Backspace and 6.
* dialog is new. Ctrl+O must create a visible Open chooser in the same PID.
  Bind and read that window, send Escape, then check only the original remains.

All key sends use foreground delivery. The independent observer uses the
same accessibility service, outside either driver's response. Only stale
tree reads can retry. Errors stop the workflow. A fresh trial never shares
its document or process with a previous trial.

## Original observations before the GTK changes

Both orders gave identical outcomes. Times are summed driver calls in ms
for two trials per cell. Mako times end at the gap and cannot measure a speedup.

| Workflow | CUA completed | Mako stopped | First gap in both trials |
|---|---:|---:|---|
| edit | 429 / 236 | 109 / 91 | MD_TEXT refused (-1), no verified step |
| calc | 495 / 531 | 109 / 42 | first MD_KEY unsupported (-4) |
| buttons | 681 / 508 | 14 / 37 | toggle button surfaced as other, no send |
| dialog | 732 / 318 | 58 / 45 | no cross-window postcondition, no send |

CUA passed 8/8. Mako bound and read all eight initial windows but completed
0/8. The last two rows are harness capability stops. The worker rejects a
postcondition already true before sending. A chooser opening or a file
changing on disk cannot be proven by the same unchanged editor text.
Save has this additional limitation even if insertion succeeds. Investigate
focused text validation and X11 key support separately. Status codes alone
do not isolate the internal branch. Toggle role handling and effect checks
across windows would need separate driver work.

Reads consumed 2.859 of 3.929 s of CUA call time and 0.224 of 0.505 s
of Mako call time. CUA reads request full output, while worker TREE
returns a narrower projection. CUA's daemon plus MCP used 1100 ms CPU,
its apps 1220 ms. The worker used 290 ms, its apps 110 ms through early
stops. CPU sums user and system ticks from /proc at 10 ms resolution
from before binding through independent checks, including accessibility
work in the app. RSS sums resident pages and may double count shared pages.
Observer Python, X server, bus and window manager CPU are excluded.
Wall totals omit launch, one second for GTK registration, independent
checks, screenshots and relaunch. No profiling of individual CPU functions,
tail estimates, Wayland, or general performance claims.

## GTK follow-up

The two new runs are in `gtk-workflows.jsonl` and `gtk-workflows-repeat.jsonl`.
Use check.py on each file separately. The historical results.jsonl is unchanged.
The base was c7c494e with the earlier GTK CPU changes included. All optional
Linux optimizations were off. The same pinned downloads and checks ran in
a disposable ARM64 Bookworm container with only loopback during testing.
The install also included GTK development headers, Weston and X11 utilities
for native tests and diagnosis. Both runs used session.sh with the original
order, fresh Xvfb sessions and the same independent observer and disk checks.

Each arm completed 8/8 twice. Summed driver calls per trial in milliseconds
across the four observations follow. These are small samples.

| Task | CUA range | Mako range |
|---|---:|---:|
| edit | 148–194 | 138–248 |
| calc | 343–378 | 1432–1474 |
| dialog | 359–411 | 641–658 |
| buttons | 555–609 | 1480–1753 |

Mako waits for an 80 ms quiet interval on subsequent calculator reads and
on the chooser read, and observes that calculator toggles have released.
The wait is measured. GTK can update the display before releasing the
corresponding key and finishing layout. A time-only wait in development
still yielded a stale second key in one trial. Reads may repeat within
a bounded interval. No action retries. These outcomes do not guarantee
reliability on other desktops or show a general speed advantage.

The worker verifies the display for digits, correction and equals. For
multiplication, the display still reads 7, so it verifies a complete cycle
of the exact toggle. The independent calculation must still yield 42.
For insertion and save, the worker observes the modified and clean titles
on the same accessible path, with an explicit close and rebind between
steps. The save precondition checks the inserted text. Only the external
file read and relaunch prove persistence. The chooser must be an active
modal before explicit rebinding. Escape must leave just the active original
frame. The fixture assumes English UI strings and an asterisk dirty marker.
Those expectations belong to this test alone. See the [Linux probe
semantics](../../platform/linux/README.md#gtk-transitions-through-the-v1-worker).

## Event-driven GTK comparison

From the driver root, with the baseline commit available locally, run

```sh
python3 -B local/real-apps/test_flows.py
sh local/real-apps/run.sh --paired 4 > /tmp/paired.jsonl
python3 -B local/real-apps/report.py < /tmp/paired.jsonl
```

The optional pair count defaults to four. Use at least two for reporting.
Each pair shuffles the task order and the three arms with a fixed seed,
then reverses each task's arm order. Every observation gets a fresh home,
session bus, Xvfb, Openbox, app and driver. Even pairs use the original
inputs. Odd pairs substitute a different multiline document and filename,
8 → 83 → 8 → 89 by keyboard and 9 × 8 = 72 by button. The chooser opens
from the alternate document but uses the same English title and shortcut.
The exact same fixture substitutions apply to both workflow revisions.

The baseline uses the archived workflow and adapter from
`f9ba8a76639e4ddc5efb17778b07a8a7b840b18c`. The worker, client and
conformance helpers are shared and unchanged at that revision. The candidate
enables only `MD_LINUX_TRANSITIONS=1`. CUA uses the same pinned binary and
smoke helpers as before. Reproduce on this revision, since later worker or
helper changes can change the baseline. The recorded run staged the same
source and verified downloads separately in a disposable ARM64 container,
also installing GTK headers and Weston for native tests. The package
installer used libeatmydata during installation only. Runtime was disconnected
with only loopback. No toolkit animations were disabled.

### Why wait on events

The original reader restarted an 80 ms timer for every notification. A
development trace with the timer removed showed a key release 103 ms after
dispatch entry. Bounds reports on that very control followed at 110, 128,
144 and 163 ms. The tree read that began at 130 ms finished at generation
45. More events arrived during validation and the next send refused that
generation. In a second pilot, coalescing recurring allocations alone still
missed the pause before release. Both experiments stopped on stale dispatch.

The new reader accepts a fresh worker tree immediately when the task's
predicate holds. Calculator controls must be present and all unchecked.
If a control is still down, WAIT starts from that tree's generation and
the reader takes another tree on change. A timeout fails the predicate.
The chooser still needs the exact active modal, explicit rebind, fresh tree,
Cancel precondition, verified transition and independent window check.
No input is repeated. Only an observation can retry, within four seconds.

The adapter schedules tree reads around observed bounds bursts and releases.
It counts allocations separated by 4–40 ms to avoid treating a single chain
of parent allocations as an animation. During a burst or after an unchecked
event it waits at most the remainder of 40 ms from that hint, about two
observed frame intervals with margin. An event invalidates the read. An
expired hint permits a fresh scan. Unrelated events still invalidate every
generation but cannot extend this hint. A batch that sees the tree generation
change can stop before visiting more descendants. A sparse textbox probe
reads names only for fresh matching roles while still checking every edge,
state and duplicate. No role or path prediction is enabled here. Exact
toggle-cycle evidence still requires both events on the pressed path and
a live unchecked match. A release hint cannot satisfy a predicate.

These hints can miss late frames, and unrelated animations from the same
owner can delay a read. The worker rejects stale dispatches. There is no
portable animation-complete signal here. Independent display and document
checks prove the tested effects only. CUA and Mako differ in tree projection
and verification cost. A matched effect does not imply identical internal
guarantees. See the CPU and timing exclusions above.

### Recorded comparison

[Raw trials](gtk-transitions.jsonl). The report validates the matrix and
the independent effects. Cells show nearest-rank p50 / p95 milliseconds,
using only complete three-way matches. Pass counts include all trials.
With eight observations, p95 is the maximum. The driver and application
CPU estimates use 10 ms ticks. Calls sum the instrumented operations,
including waits. They exclude setup, independent checks and relaunch.

| Task | Arm | Passed | Matched | Calls | Reads | Driver CPU | App CPU |
|---|---|---:|---:|---:|---:|---:|---:|
| edit | base | 8/8 | 8 | 206.4 / 337.4 | 50.4 / 79.1 | 100 / 130 | 50 / 100 |
| edit | mako | 8/8 | 8 | 158.4 / 385.0 | 50.3 / 62.5 | 70 / 90 | 50 / 130 |
| edit | cua | 8/8 | 8 | 254.7 / 350.0 | 150.8 / 270.2 | 70 / 160 | 50 / 250 |
| calc | base | 7/8 | 7 | 1547.9 / 2052.0 | 1131.7 / 1255.9 | 380 / 670 | 210 / 390 |
| calc | mako | 8/8 | 7 | 1330.2 / 1522.2 | 1074.4 / 1131.6 | 250 / 420 | 190 / 240 |
| calc | cua | 8/8 | 7 | 395.3 / 517.7 | 366.2 / 485.0 | 100 / 150 | 90 / 180 |
| dialog | base | 8/8 | 8 | 669.6 / 769.0 | 484.7 / 547.0 | 150 / 270 | 160 / 280 |
| dialog | mako | 8/8 | 8 | 604.0 / 721.9 | 470.0 / 532.1 | 180 / 300 | 140 / 260 |
| dialog | cua | 8/8 | 8 | 407.3 / 516.0 | 281.4 / 362.5 | 100 / 170 | 170 / 230 |
| buttons | base | 8/8 | 8 | 1575.5 / 2018.4 | 943.4 / 1143.1 | 390 / 940 | 170 / 440 |
| buttons | mako | 8/8 | 8 | 1476.1 / 1690.4 | 927.4 / 1033.6 | 410 / 660 | 220 / 370 |
| buttons | cua | 8/8 | 8 | 578.6 / 769.0 | 352.0 / 526.3 | 110 / 180 | 90 / 170 |

The candidate and pinned CUA each finished 32/32. Baseline finished 31/32.
In pair 2, forward order, the second keyboard step returned stale after the
display reached 7. No replay. All three timings for that trial are excluded.
The report intentionally exits 1 after printing this matrix because one
trial failed. Original samples remain unchanged.

Median calls improved over baseline in all four tasks. Only edit beat CUA
at the median (1.61×), and its p95 was worse. Calculator correction, dialog
and button multiplication still took 3.36×, 1.48× and 2.55× the CUA median.
Driver CPU improved on edit and keyboard correction versus baseline but
rose on dialog and buttons. The opt-in experiment does not achieve 10×.
The dominant remaining cost for correction is rereading between actions
during animation. The observer still rejects every overlapping generation.
These are small samples on one synthetic desktop configuration.

On the same isolated container, the worker tests (`CC=gcc CXX=g++ sh
engine/check.sh /work/check`) passed. The Linux native tests (`sh
platform/linux/run.sh`) passed both with the flag unset and with
`MD_LINUX_TRANSITIONS=1`, including X11 and nested Weston. The duplicate
fixture now repeats a textbox across sibling batches and requires refusal
for both probe and set. These native fixtures do not establish real-app
Wayland parity.
