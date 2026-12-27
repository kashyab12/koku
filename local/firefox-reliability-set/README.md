# Firefox serial renewal reliability set

One run on mako-driver 9879fc87c789a258a28d4253a253560480163193, 2026-12-27.
CUA completed 8/8 and Mako 3/8. Both completed 9362, 1596 and 4275.
Five CUA-only pairs, zero Mako-only, zero neither. Guest 0 had one shared
completion and guest 1 had two. These are observations on this fixture only.
No performance claim or change to the driver.

## Frozen design

Before provisioning, plan.py had SHA256
c96175b4a27a832b824a49cb3c483786f3d740c5da806930fe12f3ab5b97a142.
C means pinned CUA, M means Mako. Run left to right, one row per arm.

| Fresh guest | Pair 1 | Pair 2 | Pair 3 | Pair 4 |
|---|---|---|---|---|
|0|5931 CM|2684 MC|7419 CM|9362 MC|
|1|3548 MC|6827 CM|1596 MC|4275 MC|

None of these seeds appeared as a seed in the earlier local/firefox* JSONL
rows checked at this revision. The fixture varies Z plus four digits at
launch, A plus those digits at End, xA after typing, and B plus the same
digits in the editable decoy. The readonly slips change with them. The
modal memo, layout, focus, list and key sequence stay fixed. This tests
new values within one workflow. It does not test arbitrary forms.

The wrapper stages firefox-modal-scope refresh, property.diff, then bind
trace.diff exactly as firefox-bind-proof does, with DIAGNOSTIC=0. It changes
the schedule, marks successful bind and retains the already observed RGB
frames until after execution for lossless encoding. This adds memory use.
No new batching, overlap, dialog-ready change, general exact command 8,
weaker check, deadline change or retry of an action. Three discarded Mako
reads were renewed before RUN. Each row has a fresh home, bus, Xvfb and
driver. Two successive ARM64 QEMU TCG boots used four CPUs, 5120 MiB,
no NIC, no host mounts, Firefox ESR 153.9.0 and pinned CUA
0.86.1-nightly.20261225.51723782266. The builder disconnects before source
transfer. See results/0.txt and results/1.txt for dependency checks and traces.

## Outcomes

Launch requires reaching initial inspection. Bind requires a returned bind.
Key denominators count measured action calls, including refusals. Numerators
require the matching pixel audit and applicable scope checks. All stages
had eight scheduled per arm. Final counts the original scheduled workflows.

| Stage | CUA verified / attempted | Mako verified / attempted |
|---|---|---|
|Launch|8/8|8/8|
|Bind|8/8|6/8|
|End|8/8|6/6|
|x|8/8|4/6|
|Enter|8/8|3/4|
|y|8/8|3/3|
|Escape|8/8|3/3|
|Final|8/8|3/8|

All five failures were Mako. The JSONL files use one-based line numbers below.

| Guest and line | Seed | Terminal evidence |
|---|---|---|
|0 line 2|5931|Bind timeout. Native open returned success at 1624 ms against 1000 ms. First page unchanged.|
|0 line 3|2684|Bind timeout. Native open returned success at 1043 ms against 1000 ms. First page unchanged.|
|0 line 6|7419|x stale at send. End audited. Exit still shows A7419.|
|1 line 1|3548|x unknown with stale cause. End audited. Exit shows xA3548.|
|1 line 4|6827|Enter unknown with stale cause. End and x audited. Exit shows the memo dialog.|

Zero observed false successes among 11 completions and 59 audited actions.
Decoy intact at every retained observation, including 16/16 outcomes.
Two unknowns, zero action replays in the step records. Exit pixels never
upgrade a failure. The inherited CUA tree match was false on all 40 reads.
CUA uses the pinned baseline's pixel checks. Mako additionally required a
unique matching textbox on every action. No inference about equal targeting
guarantees or unobserved transient states.

## Recheck offline

From the driver root at the revision above, with Python 3.10+ and Pillow
(tested with 3.14.3 and Pillow 13.0.0), after extracting the archive:

    l=local/firefox-reliability-set
    python3 -B "$l/test.py"
    python3 -B "$l/check.py"

Nine regression tests cover incomplete or mispaired rows, duplicate actions,
unexplained reads, missing audits, bad pixels, wrong exit, valid completion
and unknown followed by another action. The checker validates the fixed
order, step prefixes, renewal records, retained frame digests and original
desktop-matrix pixel inspector. It compares reference strips within each
pair and checks distinctness across seeds, without OCR. The 75 initial and
audit frames plus 16 proof references share 76 unique PNGs by SHA256.
Successful proof references point to y. Escape is retained separately.
Failed proof references point to the exit snapshot. The serial export was
checked against the session JSONL and OBS lines during collection.

## Reproduce in new disposable guests

Requires ARM64 Docker, Git, curl, Python and a private scratch directory.
Provisioning downloads the pinned inputs and current Debian packages, which
can drift. Use a fresh directory for each independent experiment. Never resume
or replay a partial schedule. The original schedule ran once.

    l=local/firefox-reliability-set
    out=$(mktemp -d)
    TMPDIR="$out" python3 -B "$l/reproduce.py" "$out/run"
    python3 -B "$l/collect.py" "$out/run" "$out/results"
    python3 -B "$l/check.py" "$out/results"

The staged property renewal, budget and worker refusal tests passed before
the run. No wider platform suite, live device or production validation.
