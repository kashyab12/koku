# Cooperative Writer Save experiment, 2026-12-27

**Incomplete. Keep native long input refused and exact opcode 8 disabled.**
The four controls passed. The positive called edit once and store once.
Neither was replayed. The scheduled run stopped in the disk audit. A separate
read of the persisted bytes demonstrated reopening in a fresh process at
a different URL. Clean shutdown and the scheduled same-path reopen remain
unverified. No worker integration, CUA comparison or speed inference.

## What ran

Public mako-driver a3b9e0a6b5127a12e147bd9929925580cdee5ba3, Debian ARM64
bookworm-slim, Writer GTK3 4:7.4.7-1+deb12u14. Plan digest recorded ahead of
the schedule. The nonce comes from writer-reliability's A long Mako row.
The launch and observation code comes from writer-logical-boundaries.
stage.sh adapts a guest copy to require writable models, check dirty state,
track the accessible document and first node, and check the collapsed
view cursor against offset zero or one. No worker or global input runs.

Each case has a private home, D-Bus and Xvfb in one disposable network-none
container with no mounts. Guard and target run in separate processes and
profiles with random guest-local UNO pipes. No TCP listener for UNO or X.
The pipe grants broad control to local peers. Use only isolated generated
fixtures. The fixture grants are in-process checks, never a sandbox.

The script requires the sole current model at the generated URL, runtime
UID, reciprocal controller and frame, window and body references retained
at launch. It checks listener inode and owner, process group, XID, title,
foreground, AT-SPI focus, ranges and reciprocal flows. It compares two
logical enumerations and two accessibility reads against generated truth.
Each grant binds the original launch bundle by identity, operation, ordered
paragraph strings, fragment strings, font sizes, accessible paths, dirty
state, caret and target file stamp including inode and SHA256. The guard
must independently equal its launch state on each observation. Consumption
precedes validation and exceptions spend the grant. Only a clean original
at offset zero qualifies for the single x insertion. Save requires the
exact edited model with the original disk state and a fresh grant.

| Case | Observation |
| --- | --- |
| split | Matching direct hashes at 3787 + 2060, two logical paragraphs. No edit grant. |
| suffix | Matching first fragment, changed tail. No edit grant. |
| wrong | Guard supplied as recipient of A's edit grant. Refused before dispatch. |
| stale | Edited A, replaced A's file with identical bytes on another inode after save approval. Refused Save. |
| primary | One 5847-character paragraph became 5848, direct fragments 3788 + 2060, caret 1, dirty, disk still original before store. |

## Failure record

results.jsonl is the original schedule. Fingerprints are ASCII lengths and
SHA256. In failure.txt the saved sample reached disk() after store returned,
the guard matched and live clean UNO and direct reads matched the edit.
No completed saved sample was emitted. The strict inline parser rejected
Writer's empty text:soft-page-break. The session ended without a clean
close. No further operation was sent to those processes.

After verifying the original processes were gone, a separate forensic
session checked full XML with the marker correction in marker.patch,
including exactly one empty break after character 3788. It copied both
files byte for byte into a fresh home without copying stale lock files.
forensic.py checked both new processes and the reopened model and direct
strings, then took reopen.png before close. The screenshot shows xSection
and 5,848 characters. Its SHA256 is
ea24f024b19e25eb786137a4aedd60d67a2dbff4281ac008b4e712c840913a89.
Document close returned but the launcher did not exit within 15 seconds
(forensic-failure.txt, launcher arguments redacted). No successful close
record was emitted. post.py separately checked both disk pairs after exit
of that session. post.json shows identical full file digests and the
expected single paragraph in both files. The generated guards matched.
Process exit after document close needs separate investigation with a
listening desktop. A document closing does not prove that desktop exited.

## Reproduction

Use a private disposable source directory with the indicated driver revision,
Python 3.10+ and the pinned ARM64 Docker image already cached. The host
downloader verifies all 391 Debian archives before guest isolation.
Use only new fixtures. Never resume a failed run. The recorded commands
used the setup, stage and schedule steps separately to retain the guest
for read-only analysis. batch.sh combines them with automatic cleanup.
The included audit.py contains the marker correction used for forensics.
For the original strict schedule only, reverse marker.patch in the private
copy before staging, after running the offline tests. The corrected full
schedule and combined wrapper have not been run. The forensic scripts
describe the separate evidence collection and are outside the schedule.

~~~sh
set -eu
h=local/writer-cooperative-save
(cd "$h" && shasum -a 256 -c declaration.sha256)
python3 -B "$h/test.py"
work=$(mktemp -d)
echo "$work"
python3 -B local/writer-logical-boundaries/prepare.py "$work"
sh "$h/batch.sh" "$work"
~~~

Passing results.jsonl as a test argument enforces complete success and
correctly fails on this record. The offline tests without arguments check
the retained incomplete evidence, XML subset and grant behavior.

## Limits

Only generated plain ASCII paragraphs and the fixed controls are in scope.
There is no durable cross-API paragraph identity, atomic snapshot, revision
lock or conditional store. Paths and proxies can be reused. Intermediate
changes and restoration, cached observations and focus or disk replacement
after validation can escape detection. Full body checks do not certify
arbitrary styles, hidden metadata, embedded content or hostile documents.
The wrong recipient is a local substitution, not an induced focus race.
Cooperation requires launching Writer with a privileged listener. Nothing
here establishes safety for a stock accessibility worker.
