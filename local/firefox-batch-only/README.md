# Firefox batch-only discovery, 2026-12-27

On 7406916800232b419f984965e7560d2f8640a5ce both arms bound 5/6 valid
sessions. Batch completed 0/2 workflows. Keep this patch disposable and
general exact command 8 disabled. No ABI, protocol or default changes.

## Fresh trials

One binary per guest. Diagnostic pairs reverse order for each seed.
Four valid probes per arm including the timeout. stages.txt gives cumulative
native microseconds and worker milliseconds through first observation when
admitted. X includes setup from after_top through x_target. Client bind
includes transport. Startup, launch and initial pixels remain separate.

|Diagnostic medians|Through top ms|X ms|Worker end ms|Bound|
|---|---:|---:|---:|---:|
|0 serial|720.42|140.43|868.5|3/4|
|1 batch|633.68|117.58|760.5|4/4|

Batch X was shorter in all four pairs. Serial's second 8236 probe was
already late at the root reply (1023 ms), then spent 823 ms in X.
Both timeouts had native success rejected before TREE or input by the
original 1000 ms worker budget. Earlier stages vary substantially. These
few traced TCG launches establish no reliability gain, causal speedup or
comparison to the separate overlap study.

|Workflow order|Worker bind ms|Workflow seconds including audits|Result|
|---|---:|---:|---|
|CUA 4172|–|20.216|pass|
|Batch 4172|1567|1.677|bind timeout, root reply already 1265 ms|
|Serial 4172|916|22.342|pass|
|Serial 8236|894|24.225|pass|
|Batch 8236|688|12.896|End audited, x RUN stale, verified 0|
|CUA 8236|–|17.867|pass|

Failures are partial durations. The stale RUN stopped at send (generation
114), with initial, intact, closed pixels. No retry or inference of delivery
from pixels. Serial 8236 discarded generation 117 before dispatch and read
120. All four complete rows audited End, x, Enter, y and Escape once, ending
edited, intact, closed. Pre-Escape proofs show ymemo. Serial matched all five
trees. Both shared CUA rows missed all five tree comparisons and passed the
matrix pixel criteria. All 18 PNGs were hash checked and decoded using
firefox-bind-proof/proof.py. Images separate, manifests included.

## Safety

Apply batch.diff after refresh staging, property.diff and trace.diff.
Both registrations and fresh frame checks precede synchronous X setup.
No helper or join. TEST_BATCH=1 pipelines PID and potential child-list
requests for eight siblings per level on the private connection. Replies
are consumed in traversal order. Missing PID replies fail closed. Unused
subtrees are discarded on match, outstanding work on failure at disconnect.
Batch repeats discovery after checked structure subscription, requiring the
same unique mapped, non-override winner, title, PID and XRes owner, then
rereads identity and drains destruction events. This extra validation is
included in candidate cost. Composite, toolkit and delivery guards remain.

Each pass has depth one below root children and a 4096-child budget.
Width bounds requests, not reply bytes before child counts are checked.
Neither pass is atomic. A competitor can arrive after its part of the
last scan. XCB connection, replies and checked requests can block the
owner beyond budget, as can bus work. Elapsed rejection and cancellation
cannot interrupt blocked XCB.

Wrong PID and title returned unmet in both arms. windows.c covers nested
competition across batches, rename, spoofed PID, unique binding, destruction
and replacement. It also verifies subscription before injecting a competitor
just before batch's second scan. Stubs cover 999/1000 ms, first observation,
cancellation, revocation and unknown delivery. Scripted renewal and terminal
RUN controls passed. No live cancellation, hung X injection or broader suite.

## Reproduce from driver root

Use Python 3.10+, Git, curl and ARM64 Docker. The builder downloads
dependencies then disconnects. Three private QEMU guests have no NIC or
desktop mounts. Each launch gets a fresh home, Xvfb, bus and worker or
pinned CUA 0.86.1-nightly.20261225.51723782266. See discovery.txt for
package versions. Debian dependencies may drift.

    l=local/firefox-batch-only
    python3 -B "$l/check.py"
    out=$(mktemp -d)
    TMPDIR="$out" python3 -B "$l/reproduce.py" "$out/results"
    python3 -B "$l/check.py" "$out/results"

The checker verifies evidence and prints summaries including failures.
Setup, staging and execution ran separately. Wrapper staging matched byte
for byte. The combined wrapper was not rerun end to end.
