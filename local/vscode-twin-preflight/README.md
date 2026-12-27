# VS Code twin-editor preflight

2026-12-27 · b5c151e4eccf9a06b2d5013d45dbc321b70b2fc3

A switch to dirty B **before rebind** reached the same final key guard as
unchanged dirty A. A switch **after acquisition** on dirty A stopped on a
different accessibility path. Clean transfer stopped on generation drift
alone. This is evidence about the staged Linux editor pilot, including
the disposable Save refresh policy inherited from the twin study. It
does not test a shipping Save operation or establish delivery.

## First boot

Each row ran in a fresh guest home, Xvfb and session bus. Each had its own
worker and VS Code process. Screenshots are guest captures at the end of
each row. See 1.jsonl, ordered as below, and 1.txt for build checks.

| Image | Profile | Active at last sample | Native result |
| --- | --- | --- | --- |
| 1-1.png | dirty-control | A | STOP_BEFORE_KEY 5 Control+s |
| 1-2.png | dirty-before | B | STOP_BEFORE_KEY 5 Control+s despite the fixture veto |
| 1-3.png | dirty-after | B | deny path -3, converted to pre -1 by md_probe |
| 1-4.png | clean-control | A | STOP_BEFORE_KEY 25 x |
| 1-5.png | clean-after | B | generation 25 to 60, stale -3 before the predicate |

A marker means the diagnostic passed foreground, symbol, keycode and
last generation checks. In x11.c the marker replaces the first emit
call immediately after guard. It always returns MD_REFUSED. Every RUN
returned a negative status and zero verified steps. The dirty control
had an intermediate stale guard and the clean control a stale tree.
The original read-only acquisition and generation refresh rules apply.
There is at most one RUN per profile. No retries of an action.

The worker checks the focused proxy path against s->editor in editor_read
when that chain exists. A fresh binding has no chain. The first successful
dirty tree then establishes the currently focused B as its reference.
The matching title, name, page and page digest cannot identify A. The
first boot follows the seeded twin fixture, with a clean OPEN and external
A focus check before seeding. There is no clean RUN or simulated receipt.
The pinned experiment additionally claims a clean native TREE before seeding.

## Isolation and evidence

Only the guest extension seeds the generated documents. It edits A and
applies a WorkspaceEdit to B, each inserting x once in dirty profiles.
It switches with showTextDocument once for a transfer. Document and tab
object references are captured before seeding. Every snapshot reports
active document and selected tab separately, URI membership, uniqueness,
tab activity, window focus, dirty flags, versions, complete getText hashes
and cumulative content, save and pinned close events. Side 0 is A.
There is one group and two tabs. The external Python fixture compares
both disk files byte for byte with their original data. B has 15 extra
bytes beyond the visible page. The clean and seeded accessibility pages
are 22,471 and 22,472 bytes. A separate AT-SPI walk compares the focused
proxy and exact page and X properties check title and PID. The gate vetoes
each transfer. The emitting fixture is never run. Only a separate inert
worker can continue observing the vetoed state. No titles, data, flags
or generation checks are changed to make B look like A.

The disposable patch removes the low-level X event code and AT-SPI
mutation calls, rejects all non-key operations, fixes the Linux worker
to the diagnostic library and omits alternate drivers, Find and legacy
test executables. Before each guest boot the disconnected builder checks
the VS Code archive hash, compiles with warnings as errors, scans symbols
and literals for input backends, verifies the stop literal and fixed
library path and records both binary digests. The guest runs ARM64 TCG
without a NIC, mounts from the host or a host display. No command 8,
wire, ABI, deadline, trust or product changes.

## Pin experiment

pinned.diff layers a native negative check over diagnostic.diff. One
fresh worker per row holds the first successful clean owner, window and
editor object path across CLOSE/OPEN. A missing clean pin, a different
window or a different proxy refuses a dirty observation. The Python
diagnostic separately requires the original extension document and tab
pins plus the full expected state before rebind and again before RUN.
Read-only TREE may still probe a failed prebind pin to isolate the native
result. A failed pin cannot reach RUN. The first boot records the
document check in shadow only.

A stable proxy is not a document identifier. Recreation can reject the
same document, reuse can conceal a switch, and the extension snapshots
are neither atomic with worker checks nor independent of the controller
process. There is no claim about all timing windows, malicious actors,
other editors or general dispatch safety.

## Failed pin build, boot 2

All three rows retained in 2.jsonl. The control timed out waiting for the
seed reply. No reply was invented. The separate final snapshot shows both
expected changes. No diagnostic RUN. The prebind transfer had a real B
veto but hit deny pin-window. The last row also hit deny pin-window while
still attempting clean acquisition on A. Neither refusal is credited as a
document check. The experimental code copied owner after the ancestor
loop had rebound it to storage owned by a released parent variant. The
corrected patch copies the validated session owner. This is the only
staged file difference between boots 2 and 3. The invalid version is
excluded from the runnable wrapper. No deadline or guard changes.

## Reproduce

From the pinned driver root with this directory present, use Python
3.11+, patch, curl and ARM64 Docker. Set TMPDIR and OUT to empty private
directories outside the checkout. The two preflight invocations are for
new disposable measurements only. The builder fetches Debian packages
and the pinned editor before disconnecting. No guest is online.

    p=local/vscode-twin-preflight
    python3 -B "$p/test.py"
    python3 -B "$p/check.py"
    for boot in first pinned; do
        python3 -B "$p/preflight.py" "$boot" >"$OUT/$boot.jsonl" 2>"$OUT/$boot.log"
    done

All three measured boots reused the same isolated package builder, with new
initramfs images and guest processes. The wrapper makes a builder per
boot. PROOF through PROOFEND in stderr encloses each base64 PNG. Numbered
txt files retain the rest of stderr. Timings and event schedules can vary.
check.py regenerates expected content and verifies the retained evidence.

## Corrected pin, boot 3

| Image | Profile | Evidence |
| --- | --- | --- |
| 3-1.png | pin-control | A remained active. Both document checks passed. STOP_BEFORE_KEY 10 Control+s, refusal, zero verified. |
| 3-2.png | pin-before | B active before rebind. Document check false. Native dirty TREE refused with deny pin-proxy -1. No RUN. |
| 3-3.png | pin-after | A through dirty observation, then B. Document check changed from true to false and stopped before RUN. No native refusal claimed. |

Across 11 rows, all final snapshots and disk checks matched the generated
expectations, including the final sample after the missed seed reply.
Six rows reached diagnostic RUN. Four reached the stop marker. Five real
transfers plus the failed build's prebind transfer had an active B,
changed proxy, equal page and a fixture veto. None of those observations
prove what would happen after the marker. This is a small scoped
counterexample and prototype, with no promotion recommendation.
