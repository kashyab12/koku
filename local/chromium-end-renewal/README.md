# End renewal in the disposable order fixture

Pinned to public driver 334cadf2bfa4275c0f20dd9bf3b160cd23842a83.
Only the staged Linux fixture changes. No installed artifacts, exact
binding (8), public protocol, ABI, permissions or defaults change.

## What authorizes each plan

The staged worker handles a single generated form in one process with
one ordinary binding. The first traversal captures AT-SPI application
owner, bound window, focused field and Orders list paths, and the native
X target. TREE must pass X foreground validation. Every successful
traversal before send requires the same paths, a single visible showing
Reference textbox, editable, enabled, sensitive and uniquely focused,
and one visible showing Orders list in web content. The staged adapter
refuses graph mode. The policy checks the unique initial value, absence
of the destination value in textboxes and the complete visible order
sequence including row nine against generated expectations. An approval
is scoped to binding, TREE request and generation, consumed immediately
by the next RUN. The native positive and negative probes run on each
plan. No browser scripting interface, DOM result, guard trace or log
is an input to the policy. The existing fixture still checks foreground
and initial pixels before attempting a logical action.

Only single-step End calls observe again after MD_UNMET and before the
final identity and deadline guards. A successful observation with a
different generation terminates that RUN as stale. It cannot reach
mw_send. On this branch alone the worker marks a discard. Under the
reply lock the private bridge checks for zero lifetime send entries,
zero verified steps, no cancellation or revocation, no cause and a
strict advance. Before publishing the ordinary receipt it writes a
fixed 32-byte record to a dedicated inherited pipe. The caller requires
both the complete receipt and exact request, binding, previous and new
generation in the pipe. A stale result from anywhere else is terminal.

With proof, at most one new TREE may establish another approval. It
must succeed on the original binding, with a new request and a generation
at least as recent as the discard. Its own generation goes into a newly
constructed step. There is no additional quiet wait, no second renewal
and no replacement of a submitted generation. The initial TREE retains
existing stale-read handling. Open is 1000 ms, TREE at most 5000 ms,
and all End plans including renewal share a 20000 ms monotonic allowance
with remaining time rounded down at each call. The underlying synchronous
calls retain their existing deadline and cancellation checks.

## Scope of evidence

Each slot uses a fresh profile, session bus, Xvfb and generated page.
The two arms boot independently with no NIC under ARM64 QEMU TCG, 4 GiB,
four virtual CPUs, kernel package 6.1.195-1, Chromium
156.0.8078.159-1~deb12u1 and qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3.
Both use the detail guard staging. For inspecting list shape, baseline
also printed the first generated TREE to its guest console. The extra
output can perturb timing. The comparison is descriptive only.

The control slots follow the four candidate comparison slots and inject
one synthetic event through the adapter event callback when the first
negative End probe reads its mismatch, if reached. They do not simulate
a particular real source. No event is removed. C tests exercise the
actual pin and proof predicates with replacement, focus, duplicate,
list, owner and window changes, cancellation, revocation, send entry,
unknown, timeout, verified and nonadvancing cases. Python tests use
stub receipts, including stale inside send without proof, malformed or
missing proof, cancellation, expired budget, lost receipt, post-send
unknown, changed context and a second stale. These are component tests,
not live fault injection into Chromium.

The independent offline auditor runs the existing detail checks on
logical actions after accounting separately for any discarded guard.
It verifies trusted keydowns, original page and field continuity,
decoy, range, input and modal focus events, and glyphs, stripe, focus
and modal in the initial and five resulting frames for complete rows.
Failures keep the prefix and final screen. X requests are attempts at
press and release, not delivery receipts. A page observation never
changes an unknown outcome.

Paths can be reused without notice. This fixture cannot prove continuous
DOM identity, detect all silent changes after a read or guarantee atomic
dispatch. The list check assumes this exact generated TREE shape.
The pipe trusts its private child and single caller. This is not a
general authorization or recovery mechanism. The original eight slots
in local/chromium-end-guard remain unchanged, including four stale
End failures and the post-send unknown. No historical action was retried.

## Reproduce

From the pinned driver root with Python 3.10+, assertions and Pillow,
check archived results with

    w=$PWD/local/chromium-end-renewal
    python3 -B "$w/check.py" | diff - "$w/summary.txt"

For new trials use a fresh local ARM64 builder, never resume a partial
run. The upstream prepare script retrieves stock packages before
disconnecting the builder. Only then stage source. Package versions
can change. Keep all partial evidence if extraction fails.

    set -eu
    w=$PWD/local/chromium-end-renewal
    export S=$(mktemp -d)
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    sh local/chromium-bind-reliability/prepare.sh
    mkdir "$S/results"
    for arm in baseline candidate; do
        sh "$w/run.sh" "$arm"
        mv "$S/$arm/results" "$S/results/$arm"
    done
    tr -d '\r' < "$S/candidate/console" | grep '^PASS '
    python3 -B "$w/check.py" "$S/results"

Review and remove owned scratch after preserving the results.

## Results

| Cold arm | Complete | End RUNs | All RUNs | Send entries | X requests | Trusted keydowns | Audited actions |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 2/4 | 4 | 12 | 11 | 20 | 10 | 10 |
| Candidate | 3/4 | 5 | 17 | 16 | 32 | 16 | 15 |
| Separate synthetic controls | 1/2 | 4 | 8 | 5 | 10 | 5 | 5 |

Baseline 4612 stopped before pre and 8124 went stale inside send
without emitting after a post-probe accessible-name event. Baseline
7531 and 2649 completed. Candidate 7531 observed that event during
post, discarded request 5 at generation 3 without entering send and
approved request 7 from TREE 6 at generation 4. Exactly one trusted End
and all five audited actions followed. Candidate 8124 and 2649 completed
without renewal. Candidate 4612 emitted once and returned unknown with
stale cause during verification. It stayed unknown despite the changed
screen and one trusted End. No subsequent RUN.

Control 5147 exhausted the one renewal when a second change arrived
during pre. Both plans stopped before send. Control 6593 moved from 3
to 5 across two events and completed after one new plan. The summary
counts stops at the renewal checkpoint separately from proofs consumed
by the caller. The sample demonstrates the branch, not a reliability
or performance improvement.
