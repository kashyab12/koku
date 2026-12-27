# Read-only observation after terminal Firefox unknown

2026-12-27. Public driver bfc63aff241ec7017bd7acdddee02c8a9f0b5f22.
Fixture only. Leave exact command 8 disabled and serial checks in place.
No workflow passed. None of these results identify the cause of a state,
verify a lost action, grant input or change a historical result.

## One fixed schedule in a disconnected ARM64 TCG guest

Each row had a new profile, home, Xvfb, bus and worker. The plan in
stage.py was fixed before boot. Only a successfully dispatched planned
key triggers a dropped receipt. Every row and OBS line is retained.

| Seed | Planned loss | Terminal event | New semantic observation | Independent failure screenshot |
|---|---|---|---|---|
|4027|x|TREE timeout before x|none|initial|
|6193|Enter|bind timeout|none|first|
|7952|Enter|x unknown, stale cause, no injection|expected xA7952|edited|
|1468|x|stale RUN|none|initial|
|8691|x|dropped x|expected xA8691|edited|
|3874|Enter|dropped Enter|insufficient, read error|edited and memo|
|5129|Enter|dropped Enter|insufficient, combined row count|edited and memo|
|9537|x|stale RUN|none|initial|

All four unknowns remained unknown with zero verified steps in that RUN,
closed input and no subsequent dispatch. All eight decoys looked intact.
Both complete samples per x matched the original chain and B plus the seed.
No live conflicting observation. The 3874 observer read memo then failed
before completing decoy evidence. Only the exception class was retained.
The 5129 count failed before accepting any modal. No inference about which
extra or missing row. Both postmortem lifetime checks found UnknownObject
for the old page entry, document web and frame for the original anchors.
Pixels cannot supply missing identity or text evidence. No rate estimate.

## Boundary

stage.py reuses firefox-reliability-set staging without bind cancellation,
overlap, CUA dependencies or any worker edits. terminal.diff is against
that staged tasks.py. The client uses the identical one-step RUN bytes
and budget. On the selected key it waits for reply availability and checks
the increase in successful native dispatch trace lines. It discards the
fixed header without decoding it and raises a synthetic terminal unknown.
This models receipt loss at the client, not worker death or a known
underlying reply. The non-injected unknown keeps the original cause.
Gate seals on exceptions and closes the only worker input pipe before
any reconciliation. The observer has no worker argument. The existing
fixture still takes its independently authorized failure audit.

Separate page and review grants in the private trial script name each
seed. The page grant permits pinning the decoy before End. A review
grant additionally permits the named Order review dialog directly under
that same document with a new disjoint form and Reference entry. There
is no read grant inferred from input. These are trusted fixture controls,
not an adversarial authorization service. Denial or revocation at a read
boundary prevents acceptance. An in-flight synchronous call cannot be
recalled. No live mid-read revocation was attempted.

Two fresh direct AT-SPI samples must agree, including state words,
ordered paths and text. Each brackets chain checks with the complete
frame MATCH_ANY focused/modal/stale/defunct query capped at three. No
row is discarded. The expected cardinality is one for x and two for
Enter. Checks include PID, owner, active window, frame, exact chain to
the original document, reverse edges, names, live states, removal hints,
character counts and exact pinned decoy text. A different complete target
text alone is conflicting. Changed guard, ambiguous scope or missing
evidence is insufficient. No mutation fence exists. As in firefox-scope-proof,
transient changes between reads or missed lifetime events can escape
sampling. These are fixture observations only. The independent observer
does not replicate XRes or prove an atomic live snapshot. The synthetic
modal success assumes the original guard remains accessible, which was
never established in either live modal case.

## Reproduction

From the pinned driver root, with Python 3.10+ without optimization,
Pillow, Git, patch, ARM64 Docker and fresh private scratch as TMPDIR.

    l=local/firefox-reconcile
    python3 -B "$l/test.py"
    python3 -B "$l/verify.py"
    sh "$l/reproduce.sh" "$TMPDIR/new-run"

The first two commands need no guest. The last builds with Debian
packages before disconnecting the builder. No NIC or desktop mount in
QEMU. Package versions and timings can vary. See results/0.txt. The
wrapper combines separately run commands and was syntax checked only.
The run used Debian Pillow in the disconnected builder for verification.
The bind-cancel collector limited to one guest compared all JSON and OBS
lines against serial and extracted PNGs by hash. verify.py reuses the
reliability checker with this schedule, checks terminal order and decodes
all 22 PNGs. summary.txt lists planned actions first. The first checker
draft incorrectly compared 7952 to the planned Enter. It now checks
the actual unknown key. No rows changed. The renewal test initially
invoked from unstaged sources could not find fresh and passed from the
staged tree. tests.txt covers 37 scripted observations and three gate
controls. No broader suite or production changes.
