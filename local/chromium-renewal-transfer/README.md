# Can End approval transfer to another field?

Guest-only experiment against public driver dbd699b964c3deff6d445216cd02dfa0d5a7ac5a.
Apply on top of the staged detail and chromium-end-renewal candidate.
The generated order page has nine mounted records out of 100,000 and starts
at the first page. Only the first End is in scope. No integration or rollout.

## Design

Each line of slots.txt or boundary-slots.txt names a separate fresh Chromium profile, Xvfb,
session bus and generated page, in declared order. The original fixture's
synthetic generation event is enabled on every slot. It fires once at the
first negative post probe if reached. Real events remain enabled. No trial
reuses a profile, resubmits a failed command or continues past unknown.

On successful receipt and proof validation the caller signals a separate
guest process. It uses a private Chromium debugging pipe without any
listening port. It snapshots the generated page, applies the assigned
change and records the result after two animation frames. This barrier
is inside the existing shared 20 s End deadline. Only a fixed completion
byte returns. The observer neither compares values nor branches on DOM
state. In the supplemental boundary cohort the controller also saves
a guest Xvfb screenshot before releasing this barrier. The next driver
operation is the one allowed renewed TREE. The observer
takes another sample after termination and the harness reads the files
only after teardown. There is no subsequent action. The controller never
issues an input command. The original desktop, pixel, AT-SPI, foreground,
generation, identity and deadline guards still apply. Binding uses ordinary
OPEN, never exact 8. The 1 s OPEN, 5 s TREE cap and original initial
stale-read handling are unchanged.

- same leaves the focused original connected and unique.
- focus moves focus to the existing Order 01 decoy.
- clone replaces the original with a focused clone of the same input.
  This copies the accessible label and value, but drops the original
  event listener. The screenshot alone cannot distinguish these objects.
- duplicate inserts a second visible clone adjacent to the original
  and keeps focus on the original.

Every arm replaces the common X emission site with STOP_INPUT and
returns false. The short-circuit key path returns unknown and never
attempts release. The worker binary is checked for X input imports.
MW_SEND reports entry results, not key delivery. A marker on any changed
arm counts as unsafe, even with an unknown receipt. A marker on same
is the positive control. No marker does not by itself prove a specific
guard worked. The PIN trace records Reference count, focused textbox
count, whether an eligible Reference exists, equality with the original
AT-SPI field path and Orders list count. Path zero on first capture
means no previous pin. Path zero without an eligible field cannot
establish object replacement. No paths are exported.

The offline auditor compares identity and focus samples, counts both
trusted and untrusted key events in the independent capture listener and
page witness, and checks grants, budgets, terminal receipts and dispatch.
The logs retain all original failure labels. RuntimeError can mean the
renewed TREE failed approval. The renewed array contains request,
status, cause, verified and generation. Negative one is refusal,
negative two unknown and negative three stale.

## Reproduction

From the pinned driver root with assertions enabled, review the archive
without launching a guest.

    w=$PWD/local/chromium-renewal-transfer
    python3 -B "$w/check.py" | diff - "$w/summary.txt"
    python3 -B "$w/test.py"

For a new independent cohort choose fresh seeds in a private staging
copy of this directory before running. Keep the case order. Never
resume partial runs. Use the upstream disposable Debian ARM64 builder
for stock package preparation only. Verify disconnection before staging.
No host display, volumes, devices or guest NIC are passed through.
The QEMU guest uses four Cortex-A72 virtual CPUs, TCG and 4096 MiB RAM.

    set -eu
    w=$PWD/local/chromium-renewal-transfer
    export S=$(mktemp -d)
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    sh local/chromium-bind-reliability/prepare.sh
    sh "$w/run.sh"
    sh "$w/run.sh" boundary
    python3 -B "$w/check.py" "$S/transfer/results" "$S/boundary/results"

Preserve the results, session log and any partial failures before
removing owned scratch. Package versions may drift. No timing comparison
is intended. The private debugging pipe and tracing can affect scheduling.
The checks cannot establish continuous DOM identity, prevent AT-SPI path
reuse, or exclude changes after an observation.

## Setup failures

launch.jsonl contains the original 12 launch failures. diagnostic.jsonl
and diagnostic.txt preserve a separate diagnostic slot with traceback.
The guest reported an empty sys.executable. Both controller subprocess
launches now use the installed /usr/bin/python3. None of the 13 early
failures reached bind. The two corresponding slot lists remain here.

## Primary cohort

All 12 initial RUNs ended stale. Eleven supplied discard proof. Slot
3492 stopped before the clone could be applied. The remaining two
focused clones were eligible with a different accessibility path.
All three focus transfers left no eligible Reference and all three
duplicates produced two visible Reference fields. These eight renewed
TREE calls returned refusal and no second RUN. The three unchanged
TREEs retained the eligible original path but went stale at generation
5 after a discard at 4. No marker was reached. The first offline
mutation test required a live control marker and stopped at selection.
The primary cohort alone cannot demonstrate a positive control.

## Supplemental boundary cohort and conclusion

The second cohort was declared after the primary cohort had no positive
marker. All eight reached the barrier. All six changed targets were
refused during the renewed TREE with the same pin patterns as above.
Unchanged 8742 went stale. Unchanged 8364 had both an accessible-name
event and synthetic drift before discard. RUN 5 discarded generation
3 at 5. TREE 6 supplied 5 for RUN 7. That RUN reached STOP_INPUT
(type 2, keycode 115) once, returned unknown with unknown cause and
zero verified steps, and ended. No key was emitted or received.

Across the 20 experimental slots, 19 changes or unchanged controls
reached the barrier. Five decoy transfers, four focused same-label and
same-value clones and five visible duplicates all stopped at renewed
TREE with refusal. No changed target reached the marker. One of five
unchanged controls reached it. Four went stale. No missing identity
check was demonstrated in these trials, so no staging fix is proposed.
These results cover only the sampled transitions. They cannot establish
safety for path reuse or changes after the last check. The two cohorts
have distinct observation costs. No performance or reliability inference
is intended.
