# Writer, jEdit and a standard Swing text area

Manual Linux ARM64 holdout. Run from the driver root with Docker, curl, tar
and Python 3.10+. The base image and upstream CUA helper and binary are
pinned in run.sh and session.sh. Debian Bookworm packages float. Expect
a large package install. No model or host desktop is involved.

```sh
python3 -B local/office-matrix/test_office.py
sh local/office-matrix/run.sh > /tmp/office.jsonl
python3 -B local/office-matrix/check.py < /tmp/office.jsonl
```

To retain screenshots, set OFFICE_PROOFS to a new directory path when
running run.sh. Each numbered subdirectory corresponds to a row, starting
at one. The checker exits 1 on incomplete parity and suppresses both
ratios for an app if even one trial fails. An interrupted trial invalidates
the batch. Never resume one or replay an uncertain input.

## Isolation and contract

The container has no host mounts. Package installation precedes network
disconnection. session.sh requires loopback alone before unpacking CUA or
building the stock adapter and C++ worker. Every trial creates a private
home, profile, socket, D-Bus session, Xvfb display and Openbox session.
Apps and drivers run as nobody. The outer limit is 90 seconds per trial.
The order is CUA, Mako, Mako, CUA with all three applications per arm.

Writer opens flat OpenDocument text. jEdit runs its packaged main class
with a fresh settings directory and the first-run help and tip disabled.
Both Swing cases use Debian's ATK wrapper. Notes.java is a separate
control with a standard JTextArea, dirty title and Ctrl+S. It has no
driver interface. Never count Notes as a jEdit success.

Each trial opens order-01 as a decoy in its own process, then order-10
with a distinct prefix and fresh random suffix. Require a unique active
window owned by the launched process group. Before each action bind by
PID and exact title, request TREE or full get_window_state and require the
document text in that output. Node counts come from different formats.
An independent read-only AT-SPI client checks focused editable text and
the decoy buffer. X properties check the foreground PID and title. Compare
both files byte for byte before input. No fallback to direct editing,
focus manipulation, clipboard, an application API or injected helper.

Reuse local/app-holdout's Driver including its fabricated invalid
generation or stale element token and strict receipts. CUA uses the
upstream MCP helper and foreground press_key. Mako uses MD_KEY with a
focused textbox condition for Notes and window-title postconditions.
The stale test checks rejection of a synthetic reference, not expiry.
After refusal require no change. Insert x at the start, verify it in
memory with both files unchanged, then use Ctrl+S. Check the foreground
window, document text and decoy after every step. Swing Notes marks
unsaved changes with an asterisk. Writer keeps its title, so check the
exact paragraph, status-bar character count and Undo enablement. A
worker requiring a changing title cannot certify this Writer transition.
An already-satisfied postcondition must still refuse.

Require exact saved text bytes including the terminal LF for Java. Writer
reserializes its XML, so verify a single text paragraph with exact content,
including text in formatting spans. Ignore style metadata and sequence
declarations. Terminate the target, verify process exit, reopen in a fresh
process, and check the focused buffer, saved file, decoy buffer and decoy
file again. Checkpoints cannot rule out transient mutations. Failure rows
report the last attempted stage. decoy_intact describes disk bytes at the
end of the workflow. A preflight failure does not prove buffer integrity.

workflow_us runs from first bind through the save audit, including the
observer and any failed attempt up to its stopping point. observe steps
include binding. total_us includes document setup, driver startup, launches,
proof capture, reopen and teardown. Neither includes dependency installation,
desktop setup or inference. Two trials per arm on a shared Docker host
support no tail or general desktop performance claim.

## Measurements on 2026-12-26

Based on d334dff. CUA 0.86.1-nightly.20261225.51723782266 and smoke.py
at 6d0ed90e7ed372a47125dd87e5144eb5b814a46c from trycua/cua.
Writer and GTK3 plugin 4:7.4.7-1+deb12u14, jEdit 5.5.0+dfsg-2,
OpenJDK 17.0.21.1+2-1~deb12u1, Java ATK wrapper 0.40.0-3.
I staged installation, transfer and session.sh separately. To reduce
installation delays I used libeatmydata during apt installation only,
and extracted the matching Debian JDK package separately. Neither driver
ran with a preload. The one-command wrapper uses ordinary apt installation.

The initial batch (pilot.jsonl) exposed two issues. Sending SIGTERM to
Writer after save left a lock and blocked both CUA reopens. The final
runner uses Ctrl+Q via CUA and requires exit and lock removal. It stops
if a worker reaches this point without a process-exit postcondition.
A Notes worker save returned unknown after 5,008,907 us. The observer
saw the edited file and clean title. The trial stopped without replay or
reopen. The receipt is authoritative even when a later disk read matches.
This is a verification timeout. Its underlying event ordering is unproven.

The final batch (results.jsonl) uses entirely new fixtures. To include
the earlier failure when checking parity, run from this directory

```sh
cat pilot.jsonl results.jsonl | python3 -B check.py
```

Final batch times in milliseconds. Failed trials measure time to stop
and must not be compared as successful work.

| App | Driver | Verified | Workflow ms | Total ms |
|---|---|---:|---:|---:|
| writer | cua | 2/2 | 2242.275, 1733.528 | 9368.871, 6329.217 |
| writer | mako | 0/2 | 307.154, 259.941 | 3371.139, 2869.705 |
| jedit | cua | 0/2 | 194.089, 134.408 | 3343.825, 3398.672 |
| jedit | mako | 0/2 | 84.744, 142.275 | 4337.792, 3632.020 |
| notes | cua | 2/2 | 557.286, 554.311 | 4104.751, 3427.204 |
| notes | mako | 2/2 | 171.248, 203.814 | 2357.718, 2590.989 |

* Writer completed with CUA. Both Mako TREE requests returned refused
  before input. The receipt alone does not identify the internal rejection
  site. The independent observer found the focused content under a
  paragraph. The stock Linux textbox mapping covers entry and text.
  A Writer path needs paragraph support and observable save and close
  postconditions. Relaxing the existing title or tree checks would make
  the result unsafe.
* jEdit displayed the document. Neither driver's returned tree contained
  the randomized text. The independent inspection showed a focused panel
  in the editor instead of a standard editable text area. Neither driver
  received an action. The next test needs a reliable way to verify the
  custom editor and decoy contents.
* Both drivers completed both final Notes trials. Including the pilot,
  Mako completed three of four and CUA four of four. All recorded decoy
  disk checks passed. No app established a tenfold verified improvement.
