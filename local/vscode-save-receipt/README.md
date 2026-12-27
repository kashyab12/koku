# What a cooperative Save acknowledgment proves

This isolated experiment extends local/vscode-document-save at
038306b3743fd952e072fa70230c517ffed208b9. PLAN.md records the cases
chosen before preparation. No driver, worker, key delivery, global input,
production integration or general exact 8. All editor interactions are in a
fresh disconnected ARM64 QEMU guest. The extension edits generated files only.

## Reading the evidence

A and B have the same basename and first 500 lines. A initially has 1,935,061
bytes. B adds "protected tail" and a newline. Both get one leading x before
approval. Python checks original disk bytes, both dirty live models and the
focused AT-SPI page twice before dispatch. permit.js retains the original
admission checks including expiry and synchronous consumption. The only
changes count invocations at the save call and allow the loss test to discard
the promise result. That path suppresses an unhandled rejection and never
uses a fulfillment value. No retry, repair, rollback or fallback occurs.

The controller registers an onWillSaveTextDocument listener for the participant
case only. It passes one TextEdit to waitUntil for the end of A. The observer
also listens in every case for the save reason. After dispatch it waits for
did-save and clean document and tab state. Python reads both complete files
after the extension publishes its first post-save snapshot. Only then does
Python request the final snapshot and read both files again.

* Each JSON line represents one fresh profile. The checkpoints are ready,
  before, after and final. Hashes are SHA-256 of all UTF-8 bytes. Pair order
  is A then B. The approved hashes cover both expected dirty buffers. Only
  A is approved for Save.
* Events give kind, side (0 A or 1 B), version and pinned object equality.
  Seed changes precede pinning. A manual event is a manual will-save.
  Live entries list every document at each URI, giving original object still
  open, version, dirty flag, digest and exact equality to expected bytes.
  Tabs give pinned object with matching text URI, active flag and dirty flag.
  VS Code tabs have no independent version. Editor and group booleans check
  the original active objects and membership.
* Python independently regenerates expected bytes. Disk fields include full
  equality to original and approved buffers, lengths and digests, plus an
  exact test for A with the extra suffix. No screenshot or page hash
  substitutes for either full read.
* verify.py separates verdict(row) from the experiment oracle verify(row).
  The former ignores the profile label. Only acknowledgment plus two complete
  matching samples and the prerequisite evidence yield verified. Divergent
  indicates observed mismatching disk bytes. Other incomplete or conflicting
  evidence cannot produce success. Receipt loss stays unknown. A passing
  experiment can include a divergent or unknown Save.

## Limits

This is one trusted extension host and a separate Python reader, one ticket
per fresh private session, fixed ASCII data and one pinned editor build.
The observations are sequential, not an atomic snapshot. Events can arrive
late or miss an intervening replacement. Neither reference identity nor a
hash locks a model or path. Byte reads establish observed content only, with
no durability guarantee or coverage after the last read. A participant can
already have persisted unapproved bytes when detected. The loss case drops
a real invocation's return value locally. It does not kill a process, break
an IPC link or demonstrate a real transport outage. No conclusions about
other editors, untrusted extensions or production safety follow.

## Reproduction

Use Node 24, Python 3.11+, curl and Docker with ARM64 support. In a private
scratch directory containing these files, run the offline tests against
the included evidence, then optionally collect one new boot under a new
name. Do not reuse a pending request or overwrite earlier results.

    node --test test.js
    python3 -B -m unittest -v test_verdict
    python3 -B verify.py boot1.jsonl
    sh prepare.sh
    sh run.sh >fresh.jsonl 2>fresh.log
    python3 -B proof.py fresh.log fresh
    python3 -B verify.py fresh.jsonl
    docker rm -f "$(cat builder)"
    rm builder code.gz

Preparation fetches the pinned editor and Debian packages, disconnects
the builder and checks the editor digest before extracting it. Debian
packages may change. The measured kernel package was linux-image-cloud-arm64
6.1.195-1 and QEMU was qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3. QEMU
uses TCG, no NIC or host shares, a RAM root and private Xvfb, Openbox and
session bus per profile. Proof images follow capture order. Preserve
setup errors as well as any console rows on failure before cleanup.

## Measured 2026-12-27

One successful preparation and one completed boot. No setup failures,
aborts or other attempts. All three profiles met their predeclared outcomes.
The warning about ignored macOS tar provenance metadata affected staging
metadata only. All 25 Node tests and six Python tests passed.

| Capture | Receipt | A live | A disk bytes | Verdict |
| --- | --- | --- | ---: | --- |
| boot1-1.png | acknowledged | clean v2 | 1,935,062 | verified |
| boot1-2.png | acknowledged | clean v3 | 1,935,084 | divergent |
| boot1-3.png | dropped | clean v2 | 1,935,062 | unknown |

Both post-save reads in the participant case matched the exact approved
content plus the 22-byte suffix. Its change to v3 came between manual
will-save and did-save. In every case there was one invocation, one manual
will-save and one did-save of A. No closes or B saves were observed. B stayed
dirty at v2 and its disk file kept its original 1,935,076 bytes. All six
pre-dispatch page reads matched the same 22,472 bytes. The participant and
loss screenshots are pixel-identical despite different persisted content.
See boot1.jsonl for all four checkpoints per profile and the full hashes.
