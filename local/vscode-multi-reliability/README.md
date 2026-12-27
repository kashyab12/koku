# Observing a cooperative edit refusal

Private fixture study, 2026-12-27. The base is local/vscode-multi-save
in public mako-driver 4dfba4af6563752ddb99c90692d0697eda4f4588.
The inherited scripts and tests were compared byte for byte to that tree
before modification. original.js is its permit.js for paired tests.
See PLAN.md for the schedule frozen before execution. All inputs are generated.
Nothing here installs a worker, uses an input backend or enables exact 8.
No driver integration, production, protocol, ABI or defaults change.

## What changed

The grant book keeps an append-only array outside the serialized snapshot.
A row in timeline has a one-based sequence, kind, detail, current epoch
and, for grant events, a random grant ID and issuance epoch (start).
An invalidation or consumption increments the epoch once. A document
event carries side index (0 for A), version, dirty bit and content change
count, even when the count is zero. Other invalidators are active editor,
window state, selection, tabs, tab groups and document close. No filter
was added. Consumption records the increment immediately before dispatch.
The server array separately records invocations, outcomes and closes.

An issue error or refused use records the first failing predicate in the
existing short-circuit order. In particular, equality of the serialized
snapshot includes selection, visible ranges, tabs, live state and observer
event history. It precedes the epoch check, full byte comparisons and
strict 60-second deadline. A label identifies the first failure only.
The actor burns the ticket before frame comparison. No action retry,
debounce, quiet period or change to the deadline. Logging has cost and
can change scheduling. Paired tests compare verdicts for identical
controlled schedules, not identical timing in VS Code.

Python separately supplies a single-use read-on-refusal authorization
for the session and two relative paths before any action. The observer
captures references to both pinned documents. It checks scope and closed
state and exports all four byte strings to separate evidence files in the
guest. It has no editor or dispatch callback. The supervisor compares
each byte string against independently regenerated pre-step bytes and
rereads both disk paths. stop.samples contains length, SHA-256 and exact
match for live A, live B, disk A and disk B in that order. diskAgain
records equality of the disk reads. Failure of the read never permits
an action. A refusal at the disconnect step ends the waiting client
without an acknowledgment. Only actual invocation permits the planned
kill. Neither observation nor disk state resolves an unknown ledger.

## Scope

Every profile starts a new home, Xvfb, bus, VS Code and SQLite ledger.
In the pinned pair B has an unsaved suffix and an extra protected line on
disk. A and B have the same basename and initial visible page. The
supervisor checks the focused AT-SPI text page against 500 generated
lines. The extension inserts markers at zero-based lines 12000, 29000
and 43001 and calls Save separately for each. Fresh reopen uses separate
user data and a read-only extension path. Disconnect ends the ephemeral
client after Save two returns its promise. The extension withholds
delivery until socket close. Local settlement can precede client death.

These are trusted cooperating components. The read ticket is separate
fixture authority, not authentication. Live snapshots and events share
the extension host. Byte comparisons are sequential. Matching bytes
and event history cannot exclude transient external writes or prove
crash durability. No claim about arbitrary applications, speed, production
readiness or the cause of an earlier uninstrumented refusal.

## Reproduction

From this directory with Node 24 and Python 3.11+ (assertions required)

    node --test test.js controller.test.js
    python3 -B audit.py
    python3 -B -m unittest -v test_audit

The audit verifies evidence consistency including terminal refusals,
and reports completions separately. It fails closed for missing data.
The synthetic stop test modifies an in-memory copy of a successful row
only. Synthetic rows are never included in counts.

For a new schedule copy only *.sh, *.py and *.js to an empty private
scratch directory. Use Docker with ARM64 support, curl and a POSIX shell.
Never run guest scripts on the host. Only preparation downloads Debian
packages and a digest-checked VS Code archive. Package versions may drift.
The builder disconnects before it receives fixture sources. Each launch
uses a new in-memory ARM64 QEMU guest with no NIC or host shares.

    sh prepare.sh
    sh schedule.sh
    cat boots.txt
    python3 -B audit.py
    python3 -B -m unittest -v test_audit
    docker rm -f "$(cat builder)"
    rm builder code.gz

The schedule refuses existing output paths. Check for exactly three
records per boot. Missing or failed slots remain failures. Never resume
or replace them. Guest screenshots show the visible page only. Inspect
JSON for offscreen edits, sibling bytes and transport outcomes.

The Node controller tests run the actual controller source in a mock
extension environment with an in-memory filesystem and socket stand-in.
Each injects exactly one invalidating callback between the third grant
and use, with unchanged snapshot and bytes. They check refusal, first
predicate, epoch transition, scoped readback of all four complete images,
and absence of a second edit or any follow-on dispatch. They are controls
only. No synthetic callback occurs in the guest schedule.

## Results on 2026-12-27

Both boots exited zero. All six scheduled rows are retained in sequence
in boot1.jsonl and boot2.jsonl. Each boot completed normal, normal and
disconnect. No early stop, missing slot, retry or extra trial. Four of
four normal sessions completed all three edit/Save pairs and a new clean
reopen with exact A (1,935,109 bytes) and B (1,935,076 bytes). Both
disconnects recorded Save two once, client exit -9, socket close before
local acknowledgment, undeliverable reply and ledger unknown. A measured
1,935,093 bytes live and on disk in both. No replay. All 42 checkpoints
(4 x 8 + 2 x 5) matched all four regenerated images. B retained its
1,935,092-byte dirty live image through each editing session. No further
B change or Save event appeared after the initial seed, and no B disk
change was observed.

In every row Save one consumption was followed by two zero-content
document notifications for clean A v2 with a tab event between them.
All three preceded issuance of edit two at epoch 8, sequence 11.
Consumption followed immediately at sequence 12, epoch 9. Boot 2 row 1
also saw a window event before issuance of Save three. No invalidation
fell between issue and consumption. The previous early refusal therefore
remains unexplained. Controlled tests establish that an intervening
notification alone suffices to refuse on epoch despite unchanged sampled
state. They cannot identify what occurred previously. No behavioral fix
was justified or tested. Terminal readback was exercised in controlled
tests only.

All 65 Node tests passed, including 27 comparisons of original, untraced
and traced verdicts and invocation counts. All three Python tests passed.
See node.txt, python.txt, boots.txt and results.txt. Test tools were Node
24.19.0 and Python 3.15.2. Debian reported linux-image-cloud-arm64
6.1.195-1 and qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3. The editor
archive matched the pinned SHA-256 in prepare.sh. fixture.patch is a
review diff for the runtime and schedule against the original directory.
The runnable files here already include those changes.
