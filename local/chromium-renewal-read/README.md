# One additional observation after proven discard

Guest-only overlay on mako-driver eeb2dae303a0e5fd468fb6b86cbc772e3b813967.
No installed driver, default, ABI or protocol changes. Ordinary OPEN only.
The parent chromium-renewal-transfer boundary fixture supplies the generated
page, pre-dispatch discard proof, observer, screenshots and input stub.

## Design declared in slots.txt

Four cold unchanged pairs share generated values within each pair. Order
alternates. Each slot has a new Chromium profile, home, bus and Xvfb display.
Both modes include the same instrumentation and first screenshot. Base ends
on any stale renewed TREE. Extra can spend one more TREE on certified drift.
Both retain the parent synthetic post probe event, with all real events on.
The unchanged controls have no injected TREE drift.

Focus moves to the guard, duplicate adds a visible second Reference and
clone focuses a replacement with identical label and value. These three
changes happen before renewal. Three late slots instead increment the
session generation immediately after a successful first renewed scan,
before the worker observes again. This deliberately tests the drift branch.
A controller then makes the real change between reads. All extra reads,
including unchanged, incur a second controller barrier and screenshot.
The observer returns only a completion byte. No DOM value grants approval.

The worker saves the completed initial TREE. A valid discard binds the
single eligible read ID to the original request, binding and generation.
Only a successful full md_tree and successful surrounding observations
can certify a generation increase. This requires the existing unique
focused eligible field and unique list with unchanged paths, owner, window,
X target, foreground and live session. The candidate also requires byte
equality with the original observation. The worker uses this comparison
only to deny a reread on mismatch. The stale bytes never reach the caller.
A separate 40-byte certificate goes over the inherited private proof pipe
under the reply lock, with no send, cancellation, revocation, cause or
verified step. Receipt metadata alone is insufficient.

The caller checks the certificate and consumes the single allowance.
Only a successful full fresh TREE can pass both byte equality and the
original approval predicates. Its own ID and generation authorize at most
one fresh RUN. The initial discard cannot be reused. Any other outcome
ends the attempt. The original 20 s deadline covers both barriers, both
reads (each capped at 5 s) and both plans. Initial setup stays unchanged.
No delay or quiet interval was added. STOP_INPUT replaces the X send
site in every slot. Marker entry returns unknown and ends the attempt.

## Reproduction

Use Python 3.9+ with assertions enabled. From the pinned driver root

    w=$PWD/local/chromium-renewal-read
    python3 -B "$w/check.py" | diff - "$w/summary.txt"

For independent trials choose new paired seeds before launch in disposable
staging. Use the upstream stock Debian ARM64 package builder. Only the
disconnected builder receives staging. The QEMU guest has no NIC, mounts
from the host, host display or input devices. Never resume a partial run.

    set -eu
    export S=$(mktemp -d)
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    sh local/chromium-bind-reliability/prepare.sh
    sh "$w/run.sh"
    python3 -B "$w/test_read.py" "$S/read/fixture"
    python3 -B "$w/check.py" "$S/read/results"

Keep evidence including any partial failures before cleaning scratch.
The guest runs upstream pin and discard tests. test_read.py uses stubs
to test the caller independently, including malformed certificates,
uncertainty, second drift, changed predicates, binding, deadline and
terminal outcomes. The archive includes the complete generated results,
screenshots, guest console and build session log. Guest scheduling and
the controller affect timing. Neither sampling nor path equality rules
out path reuse or a change after the final check.

## Observed results

All 14 slots reached the discard barrier. No setup failures occurred.
Unchanged controls reached STOP_INPUT in 2/4 base and 4/4 extra slots.
Only one extra control needed the additional read. For 9621, RUN 5
discarded generation 3 at 4. The complete pinned TREE 6 drifted from
4 to 5. TREE 7 succeeded at 5 and supplied the grant for RUN 8 with
17,199 ms left. The stub saw type 2 keycode 115 and returned unknown.
The paired baseline stopped stale during the fresh RUN. For 6812, the
baseline stopped on stale TREE but the candidate's first TREE succeeded.
Both modes reached the marker for 6713 and 9237. This small sample cannot
attribute both additional markers to the change or estimate reliability.

All six changed fields received TREE refusal, including all three real
changes between reads. Focus left no eligible Reference, clones changed
the pinned path and duplicates produced two References. None received a
fresh grant. Across 21 RUNs there were six unknown marker outcomes, zero
delivered keys in either witness and zero successful tasks. A second stale
TREE was tested with a stub only. summary.txt retains original terminal
labels. RuntimeError denotes the caller stopping at its policy check.
