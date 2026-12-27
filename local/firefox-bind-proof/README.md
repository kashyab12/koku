# Firefox bind timing under the renewal policy

Public mako-driver 02e7111941cab5523494d7e021da01b248989063, 2026-12-27.
Disposable instrumentation only. Keep P9b and general exact command 8 disabled.
No driver fix, production switch, wire or ABI change.

## What timed out

The historical 4172 failures took 1,136,935 us in firefox-property-check/paired.jsonl
and 1,712,692 us in firefox-modal-scope/early.jsonl (both row 2). They have no
per-call trace. Their cause remains unknown. Neither was repeated in its session.

In discovery.txt lines 120–153 a fresh valid 8236 timed out. The worker entered
native open with 999 of 1,000 ms left. The following times are cumulative
from inside md_open, rounded to milliseconds.

| ms | Observation |
|---:|---|
|373|First GetAddress sent, after local setup and session bus connection|
|448|Address reply|
|509|AT-SPI bus connected|
|533|One registered application|
|542|PID matched the sole owner|
|568|Object and Window registration calls both succeeded|
|865|Firefox root GetChildren returned, about 296 ms in flight|
|1017–1028|Batched frame role, state and name replies completed|
|1029|Top check succeeded, active, visible and showing with matching title|
|1206|X target bound|
|1221|Gecko toolkit confirmed|

The worker sampled 1,221 ms after successful native open. Budget.checked
turned MD_OK into MD_TIMEOUT and skipped first observation. No TREE or RUN.
No individual RPC failed. The first observed deadline crossing was between
submitting the frame batch and its first callback. The aggregate delay includes
bus setup, listings, subscriptions, provider latency and scheduling. The trace
does not separate Firefox CPU, bus queuing, QEMU scheduling and logging cost.
The first interval includes setup before GetAddress, not a slow GetAddress reply.

The native five-second deadline and 1,500 ms RPC cap already exceed the
client's one-second bind budget. The worker checks elapsed time on either
side of open and on first observation. Shortening a native wait could reject
sooner but would not make a late positive result usable. X work alone came
after expiry here. I found no safe call to omit. No readiness sleep, cached
owner, omitted ambiguity check, timeout increase or retry.

The fixture requires a matching foreground X title and PID at launch, then
independent initial pixels. The trace records AT-SPI active/visible/showing
at inspection and X target success separately. Native top(BIND) does not
require active and x_bind alone does not prove keyboard focus at delivery.
All existing scope, cancellation, foreground and input checks remain in place.

## Fresh bind results

All nine valid 4172 binds passed. Discovery gave 871 and 719 ms, the paired
workflow gave 613 ms, and the extra six gave 728, 813, 715, 727, 778 and
874 ms on the worker clock. The earlier 4172 timeout did not recur.
Two of three 8236 binds passed (860 and 927 ms). The 1,222 ms timeout above
illustrates one failure mechanism, without identifying the historical cause.
All 16 screenshots matched their expected states and serial hashes.

## Runs

Each row used a fresh Firefox home, bus, worker or pinned CUA and Xvfb.
Guests were disconnected, one per group. Discovery then paired then extra.
Discovery and extra never enter browser_task. Their passed field describes
only bind. The fixture's generic exit snapshot is named after_failure even
on successful diagnostics. All these snapshots show first, intact,
closed. Wrong PID gave unmet before registration (231 ms). Wrong title gave
unmet after active frame inspection (566 ms). Neither reached X binding.

| Paired order | Workflow seconds | Result |
|---|---:|---|
|CUA 4172|18.673|All five audits|
|Worker 4172|29.581|All five audits|
|Worker 8236|10.505|End precondition unknown, zero audited|
|CUA 8236|19.286|All five audits|

4172 bound in 613 ms on the worker clock. End, x, Enter, y and Escape
passed. The guest screenshot records ymemo before Escape. Final pixels in
paired.jsonl show edited, intact, closed. The original textbox was gone,
while its document and frame remained (paired.txt 343–345). Both CUA rows
have five tree_match misses. The inherited checker accepts their pixel audits.
8236 bound in 927 ms. The precondition probe returned -2 at unchanged
generation 86 (paired.txt 390–394), before mw_send. RUN unknown was terminal.
No further action was attempted. The Firefox subset checker returned 1.
Worker 1/2, CUA 2/2. No speed or reliability inference.

## Reproduction

From driver root on ARM64 Docker with Python 3.10+, Git, curl and fresh paths.
The wrapper uses desktop-matrix provisioning, disconnects the builder before
source transfer and checks both smoke and CUA hashes. QEMU TCG ARM64, 4 vCPUs,
5 GiB RAM, no NIC or desktop mounts. Debian Firefox ESR 153.9.0, QEMU 7.2,
CUA 0.86.1-nightly.20261225.51723782266. Debian packages may drift.

    l=local/firefox-bind-proof
    python3 -B "$l/check.py"
    out=$(mktemp -d)
    TMPDIR="$out" python3 -B "$l/reproduce.py" "$out/results"
    python3 -B "$l/check.py" "$out/results"
    python3 -B local/firefox-continuity/report.py <"$out/results/paired.jsonl"

trace.diff applies to the staged refresh fixture after property.diff.
extra.py changes only the launch plan in the third guest. The wrapper combines
the executed steps. Fresh staging matched the tested sources byte for byte.
The wrapper was not rerun end to end. During preparation, applying property.diff
without the cases file failed before compilation. The final staging includes
it and resolves the prior experiment from driver root for out-of-tree use.

budget.cpp tests the staged execute function with a deterministic bridge,
including 999 vs 1,000 ms, timeout at first observation, masked refusal,
revocation and cancellation. See budget.txt. The inherited renewal and
no-replay tests passed (scripted.txt and worker.txt). No broad platform suite.
proof.py decodes the guest serial screenshots by digest and rechecks pixels
with tasks.inspect. The proof lists retain hashes in row order. Screenshots
are external to the source archive. All times in stages.txt are cumulative
microseconds from native start except worker fields in milliseconds. A dash
means no such observation. after_top on a failed locate is the propagated
status, not evidence of a frame inspection.
