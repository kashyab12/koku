# Editing two similar documents on a disposable X11 desktop

This is a manual holdout for the stock Linux adapter and C++ worker. No app
plugin, patched toolkit, agent or driver-specific fixture. Run on a Docker
host with Linux ARM64 support, curl, tar, and Python 3, from the driver root.

```sh
python3 -B local/app-holdout/test_holdout.py
sh local/app-holdout/run.sh > /tmp/holdout.jsonl
python3 -B local/app-holdout/check.py < /tmp/holdout.jsonl
```

The last command requires eight complete trials in order. It withholds both
ratios for an app if either arm fails once. It checks parity, with no speed
gate. Each run downloads the upstream helper and binary, then installs
Debian packages. The container has no host mounts. The script disconnects
the bridge and checks for loopback alone before unpacking the binary,
compiling or running either driver. Each trial gets a fresh home, runtime
directory, D-Bus session, Xvfb screen, Openbox, driver and editor.
Apps and drivers run as nobody. The shell aborts on a 90 second trial timeout. Never resume an interrupted
trial or retry an action. Only observation can repeat.

## Contract

Open ledger-10.txt and ledger-01.txt together. They contain distinct
multiline UTF-8 records and a fresh random order identifier. The first
document must be active. First require refusal of a non-current reference.
Then type x at the start, undo, redo and save. Independently read the
focused editor over AT-SPI and check its title after every action. Check
exact bytes on both paths after the refusal and after each action. Require
the target to stay unchanged on disk until save. Terminate the process,
reopen both documents and read the edited buffer again. The observer also reads the hidden
editable decoy buffer, so changes there fail even without saving. It
cannot exclude transient changes between checkpoints. For accessible
text only, strip one final LF because Pluma omits it and FeatherPad
exposes it. Disk comparison includes the LF.

The upstream source is trycua/cua at
6d0ed90e7ed372a47125dd87e5144eb5b814a46c, scripts/ci/cua-driver-live-smoke/smoke.py.
The runner verifies SHA-256 for that file and the Linux ARM64
0.86.1-nightly.20261225.51723782266 release and checks the binary version.
It uses Mcp and Smoke.call/read, tree and find_row directly, adapting
the stale half of token_without_pid_check. It uses the embedded startup
pattern and sample, stop and require from local/conformance. No full
upstream scenario runs. Sessions bind by PID and exact title. CUA uses
foreground press_key against the window ID. Mako uses foreground MD_KEY
with a textbox precondition and an exact window-title postcondition, then
closes and rebinds on each title change. The stale checks use an invented
snapshot token for CUA and a mismatched generation for Mako. They test
rejection of invalid references, not real handle expiry.

## Timing boundaries

* steps_us reports elapsed microseconds per call group, including repeated
  TREE observations. workflow_us covers first bind through the save audit
  including independent checks, or up to the first failure.
* driver_cpu_ms and app_cpu_ms cover that interval using Linux process
  user plus system ticks. CUA includes daemon and MCP. Mako includes the
  worker. Small values can round to zero.
* total_us starts before document creation and includes startup, launch,
  the workflow, relaunch verification and teardown. children_cpu_us uses
  wait accounting for reaped child processes over this longer interval.
  Neither CPU measure covers the Python observer, X server, window
  manager or session bus. No package setup or desktop startup is timed.
* Full CUA state and worker TREE have different detail. These are
  application-level comparisons with each driver's actual validation
  cost, on one X11 environment. Two trials per arm cannot estimate tails
  or establish general toolkit coverage.

## Observations on 2026-12-26

Base f9ba8a76639e4ddc5efb17778b07a8a7b840b18c. The package install,
file transfer and execution were staged separately using the pinned
image, then session.sh ran in the disconnected container. Packages float
within Bookworm. This used FeatherPad 1.3.5-1, Qt GUI 5.15.8+dfsg-11+deb12u3
and Pluma 1.26.0-1+deb12u1. See results.jsonl. The checker exits 1.

| Pluma | Complete | Workflow ms | Total ms | Driver CPU ms | App CPU ms |
|---|---:|---:|---:|---:|---:|
| CUA | 2/2 | 859, 1795 | 1308, 2566 | 210, 460 | 240, 450 |
| Mako | 2/2 | 1387, 1499 | 1750, 1854 | 240, 290 | 160, 180 |

Median CUA/Mako was 0.919× for the workflow and 1.075× for the full
trial. The order varied and there is no convincing speed win. Mako
spent 1131 and 1196 ms in reads, including waits. During development,
rapid reads hit TREE stale at launch and RUN stale on undo. The measured
client now observes an 80 ms quiet interval before planning each valid
key and after stale TREE replies, as in local/real-apps. A generation
can still race a send. The four Mako RUN calls for keys took 181 and
226 ms combined versus 24 and 51 ms for CUA press_key. Mako also
verifies the title inside RUN. Both arms pay the external audits.
Optimizing reads alone cannot reach 10× here.

FeatherPad completed 0/2 per driver. All four trials left both
documents unchanged. No speed ratio. CUA refused the first key after
the active focused window failed its _NET_WM_PING check. Separately,
an upstream set_value token changed the Qt buffer and produced the
expected leading asterisk. That diagnostic did not test save or
substitute for the failed key.

Mako bound the Qt window but the first TREE returned MD_UNKNOWN.
A separate dbus-monitor trace on the private accessibility bus
showed GetRole returning 29 (label), Name returning
"Encoding: UTF-8   Lines: 3   Sel. Chars: 0   Words:" and Text.GetText(0,
65537) on that same object returning org.freedesktop.DBus.Error.UnknownObject.
A fresh read through AT-SPI get_interfaces() on that label reported
Accessible, Action and Component only. To inspect this independently,
iterate descendants(win) after launch and print get_interfaces() for
the label whose name starts with Encoding:. In platform/linux/driver.c,
walk calls read_text for every visible label. Check Text support before
reading labels and preserve the accessible name for labels without it.
Do not swallow unrelated errors or weaken textbox verification.
Qt input, undo, redo and save remain unproven on Mako.

## Follow-up on 2026-12-26

Base ecbf208389316ccb701fe23d5843c1ef3d0a2661 plus the Linux text
changes. The earlier results.jsonl stays unchanged. Run the same commands
above and use qt-results.jsonl for the new evidence. The same pinned
downloads passed the session hashes and version check. Package versions
matched the earlier run. Setup and transfer ran separately before session.sh
in a disconnected ARM64 Bookworm container. No experimental flags were set.

The original driver reproduced TREE unknown. With the label fix alone,
the editor still appeared empty. The bridge returned an empty string for
GetText(0,65537) on a 27-character document and the full text for
GetText(0,27). An editable search field and the active document both had
empty accessible names. The worker now uses the Linux focused-textbox
precondition in both editors, checking the exact name and full TREE value
on the unique focused editable textbox. The ordinary textbox selector
still rejects duplicate names. All title, stale, editor, decoy, disk and
relaunch checks remain in place. No action was repeated.

| Editor | Driver | Complete | Workflow ms | Total ms | Driver CPU ms | App CPU ms |
|---|---|---:|---:|---:|---:|---:|
| FeatherPad | Mako | 2/2 | 593, 626 | 1100, 1204 | 70, 80 | 100, 120 |
| FeatherPad | CUA | 0/2 | — | — | — | — |
| Pluma | Mako | 2/2 | 1352, 1382 | 1717, 1740 | 240, 220 | 170, 160 |
| Pluma | CUA | 2/2 | 827, 1065 | 1272, 1494 | 200, 230 | 230, 280 |

Both CUA FeatherPad trials stopped on the first key at the foreground
_NET_WM_PING check. Both files and editors remained unchanged. The checker
exits 1 and gives no FeatherPad ratio. Pluma median CUA/Mako was 0.692×
for the workflow and 0.800× overall. CUA was faster on this sample.

A separate read-only diagnostic bound two workers to the same fresh
Pluma window. After a quiet observation on each, it timed one TREE call
at a time with a 1 MiB buffer and a 5 s budget in base, patch, patch,
base order for 15 rounds. See pluma-reads.json for elapsed microseconds.
The negative entry marks a stale first baseline observation. Successful
medians were 30.094 ms (29 baseline) and 29.755 ms (30 patched).
Successful trees in this sample matched byte for byte. Earlier exploratory
reads saw stale generations and differing snapshots during launch.
This small diagnostic cannot rule out overhead on empty-field-heavy trees.
