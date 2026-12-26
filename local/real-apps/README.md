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
