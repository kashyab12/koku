# Firefox property changes before dispatch

2026-12-27, public driver ff926b865bd513e918166c2c56cf84f87fb5c14d.
Disposable experiment only. Keep P9b and general exact command 8 disabled.
No protocol, ABI, production or default change. One live recovery on 8236.
Two instrumented control refusals before the first y probe.

## What changed the generation

The older firefox-modal-scope/refresh.txt lines 384–390 lack sender, path,
detail and branch data. They cannot be attributed retroactively. In these
new guests the session's bound sender was :1.1. Paths below omit the
/org/a11y/atspi/accessible/ prefix. Numbers are local to each fixture.

* control.txt 143–234 and 371–462. After approval for y, 45 PropertyChange
  events per seed had detail accessible-parent. None was on the approved
  chain. The first paths were 113 and 106 respectively. Even the first
  change invalidated the issued generation. The worker entered run_steps
  with a matching generation. observe drained the events and returned OK.
  The second comparison of b.latest with s.generation returned MD_STALE
  (153 to 198 and 151 to 196) before either probe or mw_send. Both dialogs
  still showed memo. The fixture retired with no second RUN.
* paired.txt 274–297. After approval for y at 194, paths 150 and 151
  emitted accessible-parent. The postapproval wait observed 196. The
  harness removed the decision, repeated TREE, audit and independent
  approval, then confirmed the same chain 103, 101, 100 under document
  65 and frame 2. One y dispatch followed at 196, then Escape received
  separate approval at 199. The returned chain started 160, 157, 155.
  The original field 85 gave UnknownObject. Final pixels showed edited,
  intact, closed. The screenshot captures the earlier ymemo audit.
* Path 150 also emitted accessible-name before that first y approval
  with no active TREE. It advanced 193 to 194. The inherited filter can
  coalesce certain off-chain name, description and value notifications
  during an unsealed matching TREE. Parent changes never qualify. After
  a generation mismatch or sealing, the full stream counts. The patch
  retains this policy. Off-chain parent changes could affect attachment.
  Neither the event nor its path proves that the target is safe.

## Scope and limits

property.diff applies only after staging firefox-modal-scope refresh.
Both groups use identical native instrumentation and reject any observed
removed object in a later candidate chain for the session. Control uses
the original refresh harness. Paired requires a matching worker TREE,
checks the generation before approval and repeats full independent scope
validation after approval before sampling generation again. A change
allows a new read only before RUN. At most three rounds per key, each
using the prior read helper's five-attempt stale TREE bound. Unlinking
the decision on exit also handles a refusal before native consumption.
The exclusive new decision binds key, owner, generation, modal and path.
The original frame, document, reciprocal ancestry, modal and unique focus,
role, text, title, foreground, pixel, decoy, cancellation and postcondition
checks remain. Every failed RUN is terminal, including unknown delivery.

The initial page and newly opened review stay pinned across rounds.
Removing an object before the session, silent reuse of every identity
and fact, or a perfect impostor at first observation remain unresolved.
The approval writer is a scripted independent reader in a trusted home.
A local adversary is outside this model. A race after the final wait
can still stop RUN. AT-SPI and X11 cannot provide an atomic transaction.
No live adversarial substitution or cancellation test.

## Every row

Workflow seconds include independent checks. Failed rows measure time
to stop. Groups ran in the order shown, each in a fresh guest.

| Group | CUA 4172 | Worker 4172 | Worker 8236 | CUA 8236 |
|---|---|---|---|---|
| paired | End press_key failed 5.394 | bind timeout 1.137 | pass 30.685 | pass 18.516 |
| control | pass 18.541 | stale y 20.573 | stale y 22.004 | pass 25.200 |

No reliability or speed estimate. Bind and CUA failures remain unexplained.
The original Firefox subset checker returned 1 for both groups with
failures. JSONL preserves all rows, including CUA tree_match misses.
The CUA checker uses pixel evidence for this task. Each .proofs file
lists guest screenshot hashes checked against the serial capture and
states independently read by tasks.inspect. All eight agreed. Images
are separate from this source archive.

## Reproduce from driver root

Python 3.10+, Git, curl and ARM64 Docker as for local/desktop-matrix.
Use fresh output paths. Fetch the pinned smoke script and CUA binary,
provision Debian, disconnect before transferring fixture source and
verify both hashes before execution. QEMU ARM64 TCG, 5 GiB, no NIC,
no host desktop mounts or input. Per row use unprivileged Xvfb,
a new bus and a new Firefox home. Firefox ESR 153.9.0, QEMU 7.2 and
CUA 0.86.1-nightly.20261225.51723782266. Package versions may drift.

    l=local/firefox-property-check
    python3 -B "$l/check-evidence.py"
    python3 -B "$l/run.py" --test-only
    out=$(mktemp -d)
    python3 -B "$l/run.py" "$out/paired.console" >"$out/paired.jsonl" 2>"$out/paired.txt"
    python3 -B "$l/run.py" "$out/control.console" --control >"$out/control.jsonl" 2>"$out/control.txt"
    for group in paired control; do
        python3 -B local/firefox-continuity/report.py <"$out/$group.jsonl"
    done

The runs reused a disconnected builder with separate guest launches.
The wrapper combines the steps for reproduction. Its staging and Python
tests ran directly. The full wrapper was not run end to end. Native C
cases compiled in the disconnected builder against the staged driver
and fake reads and delivery. The added filter and retirement tests ran
separately after launching paired. worker-test.sh compiles run_steps
against a scripted bridge, checking stale before probes, authority
revocation and uncertain delivery blocking the binding. During test
development a renamed main produced a warning and an unused execute
failed strict compilation. The final helper extracts only the needed
source and passes with warnings as errors. test.py exercises the staged
Python policy including stale decisions, substitutions across every
chain position, duplicate focus, cancellation and bounded exhaustion.
See native.txt, worker.txt and scripted.txt. No broad platform suites.
