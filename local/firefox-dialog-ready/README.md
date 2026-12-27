# Firefox dialog readiness, 2026-12-27

Public driver 0e8042a31720070327d0b3c0143e0960ec78f84d. Evidence only.
Keep P9b and general exact command 8 disabled. No change to production,
defaults, protocol or ABI. Scripted recovery only. No live pending sample.

## Attribution

firefox-first-key/B.txt 767–800 shows Enter sent, StateChanged and
MD_REFUSED at generation 136. No collection or return site was recorded.
In control.txt an empty collection matches that result at 1921. A lone
new dialog instead gives MD_STALE at 1941. Other guards including
ambiguity and role or state contradictions can also refuse. Generation
alone cannot establish the historical branch.

B.txt 109–128 shows x approval at 117 followed by ChildrenChanged and
two accessible-parent changes on 100 and 99. Branch 2128 returned stale
at 120 during the positive precondition. The site combines text, X11
and the last guard. The generation mismatch independently rules out
dispatch. The trace cannot isolate the first failing subcall. No x sent.
Four other worker failures were bind timeouts before any probe. No
finer bind instrumentation was included.

B.txt 337–384 shows Enter on 85 under document 65 and frame 2, removal
of 85, StateChanged and TextCaretMoved, then a complete pair 101 and
104 on the first read at 137. Both positive probes passed. Separately
approved y and Escape sent once each. Lines 650–663 show returned
field 161 and UnknownObject for 85. Screenshot before Escape shows
edited, intact, ymemo. Final pixel audit records closed.

## Observation

Apply ready.diff to staged refresh plus property-check only. The original
hint schedules the first collection. Only after Enter and before a first
verified result may an empty set before any dialog or a single live,
visible, unfocused modal dialog reciprocally attached to the pinned web
document wait for a newer event. A seen dialog must persist. Generation
is sampled before collection to catch events during reads. At most 16
samples under the existing five-second native deadline and unchanged
worker budget. Missing signals time out. A pair proceeds to the original
fresh checks including the confirming collection. No failed guard
reenters the loop. No approval from hints or samples. No RUN or input
replay. Retirement, owner, ancestry, foreground, modal, unique focus,
independent approval, pixel and decoy checks remain. An indistinguishable
same-document substitute before first observation remains unresolved.
X11 and AT-SPI cannot provide one atomic check.

## All rows

Workflow seconds include audits. Failed times measure time to stop.

|Guest|First|Second|Third|Fourth|
|---|---|---|---|---|
|A control|CUA 4172 pass 19.150|worker 4172 bind 1.151|worker 8236 bind 1.208|CUA 8236 End failed 5.127|
|B candidate|worker 4172 stale x 12.837|CUA 4172 pass 19.750|CUA 8236 pass 18.677|worker 8236 pass 34.077|
|C candidate|CUA 4172 pass 19.253|worker 4172 bind 1.015|worker 8236 bind 1.327|CUA 8236 pass 19.537|

Candidate 1/4 versus pinned CUA 4/4. Control 0/2 versus CUA 1/2.
No speed or reliability estimate. Tracing can affect timing. JSONL
includes tree misses. The inherited Firefox checker uses pixel audits.
All twelve screenshot hashes and states checked against serial output
with proofs.py. Images separate. A.key and B.key identify staged return
lines before instrumentation. B.key also covers C.

## Tests and reproduction

native.txt covers 15 cases with staged focus_read and scripted replies,
events and transport. Delayed focus, intervening child events and events
during collection passed. Missing hints, cancellation, document loss,
retired page, switched or missing modal, changed confirmation, invalid
modality, detachment, contradictory focus and storms stopped. guards.txt
covers inherited policy and native tests plus worker revocation and
unknown delivery blocking the binding after one send. No live fault
injection, host desktop access, recording or broad platform tests.

From the pinned driver root with Python 3.10+, Git, curl and ARM64
Docker, use a fresh scratch directory as TMPDIR. Provisioning downloads
dependencies before disconnecting the builder. QEMU ARM64 TCG, no NIC
or desktop mounts, new unprivileged Xvfb, bus and home per row. Firefox
ESR 153.9.0, QEMU 7.2, CUA 0.86.1-nightly.20261225.51723782266.
Debian packages may drift.

    l=local/firefox-dialog-ready
    python3 -B "$l/check.py"
    out=$(mktemp -d)
    python3 -B "$l/reproduce.py" "$out/runs"
    python3 -B "$l/check.py" "$out/runs"

The checker validates evidence and reports failures as data. The wrapper
combines separately executed steps. STAGE_ONLY=1 verified branch keys.
guest.sh ran three times. Native tests ran separately in the disconnected
builder. The combined wrapper was not rerun end to end.
