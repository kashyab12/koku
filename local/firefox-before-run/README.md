# Firefox before RUN

Driver 4b0f07b2974fcd3dd1e7a27e8a43387f119d6a8b. Fixture only. Keep disabled.
No demonstrated benefit. All 10 spontaneous preflights matched, including
three for x. None caused renewal. Serial verified x 3/4 and finished 2/4.
Probe verified x 1/4 and finished 1/4. This small timing-sensitive sample
cannot establish a rate or causation. No unknown receipts in these boots.

| Boot | Seed | Serial | Probe |
|---|---|---|---|
|0|7253|Enter stale in RUN post probe|complete|
|0|3681|complete|x stale at native final read|
|1|3681|complete|x stale in RUN pre probe|
|1|7253|x exhausted three reads|x exhausted three reads|

The successful probe arm on 7253 retired Enter through the existing
second WAIT. All five probe-arm discards and seven serial discards came
from existing generation sampling. No recovery is credited to PROBE.
Both 3681 candidate rows logged only End in the document and retained
initial, intact, closed pixels. See results/0.txt 686–698. After a
successful standalone probe and both RUN predicates, ChildrenChanged
and two accessible-parent events accompanied 118 to 121 during the
sealed guard. The adapter refused before key delivery. In results/1.txt
466–564, x passed at 120 then hit 163 in RUN's first predicate.
This is the same *phase* as guest-crossover 0.txt 1104–1115, where
7253 changed 115 to 118. The traces do not establish when events queued.

All eight DOM streams retained the original and decoy at sampled points.
All three completions met the offline DOM and accessible return checks.
26 distinct PNGs include failure proofs and audit frames. Success proof.png
represents the y audit, with final pixels in frames. The two raw JSONL
files keep arm=mako. Join by boot and position using plan.txt and OBS fresh,
never seed alone. summary.jsonl gives that join. No DOM result authorizes
input. No second action after a failed RUN.

## Why the boundary matters

The original fixture is unchanged in tasks.py. Only candidate.py uses
fresh.py plus a remaining-budget argument for send. It keeps three rounds
and the original five TREE attempts per read. Its stricter shared 20 s
admission budget starts before the first read for each key. The outer
360 s session cap remains. Blocking reads can overrun admission time.
Each renewal uses a new matching TREE, pixel/title audit, pinned scope
before new approval, separate exclusive decision, full recheck and WAIT.
The old decision is removed before another round. No observed generation
gets copied into the command. PROBE uses the positive RUN predicate and
does no input. It can set native match bookkeeping. RUN still performs its
own positive, negative, authority, deadline and native final checks.
No worker, ABI, command 8, native guards or production defaults changed.

In worker.cpp execute, a negative native result bypasses the second
observation. A change before the leading observation or across a successful
native probe can expose an advanced stale reply. An internal stale can
leave latest at the issued generation. A later WAIT cannot distinguish
identity rejection from churn at that instant. Such a reply is terminal.
Only strictly advanced stale replies from the extra probe permit another
round. An advance is grounds to discard, never grounds to send.

injected.txt contains 24 synthetic Python cases using staged Scope,
decision files and command construction. Worker replies and identity
sources are scripted. worker.txt uses the staged C++ worker with a stub
bridge, including cancellation, pre-probe change, change across the probe,
native stale, authority failure and a single unknown send blocking the
binding. These tests show possible paths, not spontaneous recovery.
No general targeting, timing neutrality or cross-platform claim.

## Verify

From the indicated driver root with Python 3.10+ and Pillow, set w to
this extracted folder's absolute path. Use fresh private scratch S.

    export S w
    (cd "$w" && shasum -a 256 -c frozen.sha256)
    python3 -B "$w/report.py" | diff - "$w/summary.jsonl"
    python3 -B "$w/stage_case.py" "$S/check"
    (cd "$S/check" && TMPDIR="$S" python3 -B "$w/test.py") > "$S/tests"
    diff "$S/tests" "$w/injected.txt"

For a separately authorized independent experiment only, never resume
or replay a prior schedule. Use ARM64 Docker and macOS bsdtar. The existing
preparation downloads public build dependencies before disconnecting the
builder. Versions may drift. CUA is a baseline dependency only. No CUA
rows. Both QEMU boots have no NIC, display or host mounts. Each slot has
a fresh home, bus, private Xvfb and browser. Remove only the owned builder
and scratch after retaining evidence.

    set -eu
    export TMPDIR="$S"
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    sh local/firefox-dialog-witness/prepare.sh
    (cd "$S/check" && COPYFILE_DISABLE=1 tar --no-xattrs -cf - engine include) | docker exec -i "$(cat "$S/build/id")" tar xf -
    sh "$w/worker.sh"
    sh "$w/run.sh"
    python3 -B local/firefox-reliability-set/collect.py "$S/native" "$S/results"

The collector checks serial extracts and decodes PNGs by digest. To audit
new results, place report.py, plan.txt and stage_case.py alongside the
new results directory and run that copy from driver root.
