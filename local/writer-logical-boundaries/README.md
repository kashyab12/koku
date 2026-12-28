# Writer logical paragraphs, 2026-12-27

Fixture-only diagnostic at public mako-driver 4b02922c2e35ae16429530482f5c09bac4dcbe2d.
Keep long input refused and exact opcode 8 disabled. The observation
requires a cooperating instance launched with a UNO listener. No stock
worker, action backend, performance comparison or authorization.

## Method

plan.json fixes the shared generated suffix and the expected font,
fragment lengths and logical paragraph lengths, in that order. The
26-character protected sibling is a separate writable document in each
case. declaration.sha256 was recorded before the measured batch after
exploration. The split retains the space via text:s and starts Section 53
in its own paragraph. The suffix control changes the first nonce character
to z. Other controls change the default paragraph font.

stage.sh imports only selected setup and read functions from office-matrix,
writer-reliability and writer-fragments. It strips the worker generation
reads from the direct AT-SPI walk. In each fresh Xvfb, D-Bus and home,
two distinct Writer processes open generated FODTs in separate profiles.
Each has one random guest-local UNO pipe. The observer checks the Linux
listening socket inode against the Writer PID in the launched process group
before resolving it and on subsequent samples. No TCP transport. The
listener itself offers powerful capabilities. Keep it confined to an
isolated disposable guest. Read-only is a property of this script.

The only component must be the current unmodified Writer document at the
exact generated URL. Retain its UNO references and runtime UID. Require
one current controller with the reverse model link, one current frame
pointing back to that controller, and the same container window and body.
Compare its X11 handle with the launch foreground XID, title and PID.
Require a unique matching AT-SPI window, and check foreground and ACTIVE
independently. Frame.isActive() can be true in both processes.

Each target read brackets two direct snapshots with two fresh body
enumerations. Require a collapsed body view cursor at the first paragraph
start, full paragraph coverage through the text end, a sole indexed
editable paragraph focused at offset zero, and stable reciprocal flows.
The background sibling must lack focus. Read it separately before and
after the target. Compare ordered live strings in full, preserving the
model's list boundaries. No inference of a missing character or separator.
Only after both channels agree does the harness check generated truth,
layout and original files. Each recorded pair is a length and SHA256
of one ASCII value. The original flag compares the logical list to a
single unchanged paragraph. It grants no permission.

## Limits

This identifies the first paragraph by fixture constraints and matching
collapsed positions. There is no shared durable paragraph ID across APIs.
It cannot resolve arbitrary selections, repeated content, embedded objects,
other scripts or geometry for offscreen targeting. UNO proxy comparisons,
PID, URL, inode, XID and accessibility paths are sampled identities.
A transient change and restoration, reuse, stale caches, or a race after
sampling could go undetected. The two channels have no shared revision or
atomic read. Substitutions test binding rejection using real sibling
objects, without inducing a live reload or mutating a document. No evidence
about worker invalidation, edits, saves or dispatch safety.

## Reproduction

Use Python 3.10+, ARM64 Docker with the pinned bookworm-slim image already
cached, and the indicated driver revision. The host prepares Debian archives
before isolation. The container has no mounts and network mode none.
Run once from the driver root in a new private directory. Inspect failures
in the retained work directory. Never resume a partial batch.

~~~sh
set -eu
h=local/writer-logical-boundaries
(cd "$h" && shasum -a 256 -c declaration.sha256)
python3 -B "$h/test.py"
work=$(mktemp -d)
echo "$work"
python3 -B "$h/prepare.py" "$work"
sh "$h/batch.sh" "$work"
~~~

The recorded run used writer-reliability's host downloader restricted
to Debian packages and two separate host downloads from extra. All 391
archive digests were verified. prepare.py combines those steps for reuse.
The bootstrap attempt with python3-uno alone failed before launch due
to missing libpython3.11. Both dependencies are pinned here. An exploratory
unknown case named pilot was refused before launch. Exploratory primary,
split and large reads checked X11 handles, enumeration and pipe support,
then a primary integration read checked the first set of substitutions.

## Recorded batch

Debian ARM64, Writer and GTK3 4:7.4.7-1+deb12u14, 1280 by 1024.
Five scheduled sessions, five complete records, zero failed sessions.
Eleven negative binding checks per session were refused, 55 in total.
All five sibling observations matched before and after, with both
generated files unchanged at final audit.

| Case | Direct AT-SPI lengths | UNO logical lengths |
| --- | --- | --- |
| Primary | 3787 + 2060 | 5847 |
| Split | 3787 + 2060 | 3787 + 2060 |
| Suffix | 3787 + 2060 | 5847 |
| 10 pt | 5652 + 195 | 5847 |
| 14 pt | 2805 + 2807 + 235 | 5847 |

Both direct fragment hashes match between primary and split. UNO
enumerates two separate paragraphs only in split. The changed suffix
alters the second direct hash and the whole paragraph hash while keeping
the first direct hash. Both font controls preserve the primary model hash.
test.py also checks synthetic missing, unstable, ambiguous, split, focus,
edge, caret, range and mismatched-tail inputs.
