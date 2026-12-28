# Chromium order workflow with natural generation changes

Run from public driver 4728350ef43cace6b16f9fb92a93f0f3140e22d8. This local
experiment stages only the required Linux fixture files. Both arms run the
same worker and caller in fresh guest homes, Chromium profiles, session buses
and Xvfb displays. The six adjacent pairs share generated seeds. Three pairs
start with each arm, split 2/1 then 1/2 over two fresh ARM64 TCG boots. Slots
are fixed before launch. There is no replacement slot or action replay.

## What differs

stage.py layers the detail guard and end-renewal candidate, removes the
synthetic callback and ordinary reader's quiet wait, and ports the private
certificate checks from renewal-read. Both arms use the same logging, pins,
byte comparison, approval and proof code. Base ends on stale renewal TREE.
Only extra can spend one more TREE on certified drift. The same ordinary OPEN
and five-attempt limit for initial stale TREE reads apply in both arms. Readiness
and pixel checks still observe the required state. No quiet interval, external
controller, forced event or browser scripting channel participates.

End requires the original X target, application owner, window, focused
eligible Reference and Orders paths, foreground and uniqueness checks,
expected values and all nine list rows. The positive and negative probes
precede the discard check. The original 32-byte proof under the reply lock
allows only a pre-send discard. The first renewal TREE must immediately
follow that discard. The 40-byte certificate requires a complete scan,
successful surrounding observations, unchanged bytes and pins, and a
strict generation advance. Both proofs require no send entry, cause,
verified step, cancellation or revocation. The caller checks IDs, binding,
generations and receipts. Only a fresh successful byte-identical TREE that
passes approval supplies its own generation for one new RUN. The same
monotonic 20 s End deadline covers both plans and renewal reads capped at
5 s apiece. Unknown is terminal even when pixels or DOM show the action.

The generated page emits DOM events to its log. Only after teardown does
the fixture decode them. check.py extracts the archived guest consoles,
checks slot order and successful setup controls, validates the discard trace
separately, then runs the existing detail auditor on logical actions. It
checks trusted keydowns, page identity, decoy, order range, input, focus and
modal transitions plus the initial and five resulting pixel states for
completed rows. Failures keep the observed prefix and final frame. X requests
are attempts. These observations cannot rule out path reuse or changes after
the last guard. No changed target receives live input. Changed observations
are tested only with stubs and no send path. No exact binding (8), ABI,
public wire, default or installed artifact changes.

## Reproduce

Use Python 3.9+ with assertions and Pillow. From the pinned driver root,
check the archive without starting a browser.

    w=local/chromium-renewal-workflow
    python3 -B "$w/check.py" | diff - "$w/summary.txt"

For a separate experiment use a fresh private scratch directory and choose
six new paired seeds in a scratch copy of slots.txt before launch. The stock
Debian ARM64 builder obtains packages before disconnecting. Only after
disconnection does it receive any fixture code. Guest boots use no network
adapter, host display, input devices or shared mounts. Never resume a partial
run. Retain both session logs and consoles, including any failures, before
cleaning scratch.

    set -eu
    export S=$(mktemp -d)
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    sh local/chromium-bind-reliability/prepare.sh
    sh "$w/run.sh"
    python3 -B "$w/test.py" "$S/boot1/fixture" | diff - "$w/tests.txt"
    sh "$w/controls.sh"
    python3 -B "$w/check.py" "$S"

Both browser boots run the parent pin, discard and caller tests. test.py
adds stub cases for malformed proofs, byte mismatch, binding changes,
deadline, second drift and unknowns. controls.sh separately boots a minimal
no-browser guest for cert.c against the staged bridge with a stub pin result.
This unit test cannot send input. It checks the five certificate fields,
single use and denial cases independently of the natural sample.

## Observed outcomes

All 12 profiles launched and bound. Both sets of six completed five
workflows. Four pairs completed in both arms. Base renewed twice (7352,
8296), extra three times (7352, 8296, 2658). Each of the five discards
had a first renewal TREE that succeeded at generation 4. Each supplied a
fresh grant and the renewed RUN succeeded. **No slot exercised the additional
read.** Its certificate path has unit coverage only in this experiment.

Base 4837 and extra 9173 stopped on their first End RUN. Both reported
unknown with stale cause, zero verified steps and exit 103 after send.
Each logged one trusted End keydown, a mutation to the A reference and
rows 99992 through 100000, and final pixels consistent with that change.
Neither attempted another action. Both remain failures. There were 57 RUNs,
52 send entries, 104 X requests, 52 trusted keydowns and 50 acknowledged
actions with matching pixel audits. These data support no estimate of an
extra-read benefit, speed claim or production conclusion.

results/boot1 and results/boot2 contain session package versions and
complete serial output including the PNGs. To inspect individual frames
and JSON rows, run the following with a fresh output directory per boot.

    python3 -B local/chromium-dialog-reliability/extract.py "$w/results/boot1/console" "$S/frames1"

The control log is separate. The static control link warned about glibc
dlopen in unused mw_start. The test calls the proof functions directly
and uses no dynamic loading. Tar ignored macOS provenance metadata during
staging. No setup or control failure occurred.
