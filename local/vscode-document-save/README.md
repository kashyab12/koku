# One approved document Save in a disposable VS Code fixture

Driver base 40b6e67f307ac39d31f539d75a95545190d3ad08, 2026-12-27.
The earlier twin preflight found that the dirty sibling could pass the final
key guard on rebind. This experiment omits the entire driver, worker and input
backend. There is no key path, fallback, production integration or change to
general exact 8. Only the extension in the disposable Linux ARM64 guest edits
the generated files. See PLAN.md for expectations.

## Reproduce

Run in a new private scratch directory containing these sources. Use Node 24,
Python 3.11+, curl and ARM64 Docker. The preparation step downloads the pinned
editor and Debian packages, then disconnects the builder before unpacking
the verified editor. No host directories, devices or NIC are passed to QEMU.
The guest uses a RAM filesystem, TCG, Xvfb, Openbox and a private session bus.
Each profile starts a new VS Code with a fresh home, profile and extension.
Run only for fresh measurements. Never resume or repeat an outstanding request.

    node --test test.js
    sh prepare.sh
    sh run.sh >fresh.jsonl 2>fresh.log
    python3 -B verify.py fresh.jsonl
    python3 -B proof.py fresh.log fresh
    docker rm -f "$(cat builder)"
    rm builder code.gz

The measured builder used linux-image-cloud-arm64 6.1.195-1 and
qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3. Package availability and timing
can change. Proof images follow successful captures in console order.

## Scope

Python supplies a single explicit decision for generated A after checking both
dirty files, live state and A's focused AT-SPI text. The guest has no outside
request surface. Approval is a fixture convention in a trusted process, with
a fresh activation and 60-second monotonic lifetime. The closure pins the editor,
selection, group, documents, tabs, file URIs, versions and full expected UTF-8
bytes for this ASCII fixture. Observed selection, focus, tab, document or
lifetime changes can invalidate it. The terminal check consumes authority
before invoking the original A object's save method on the same synchronous
stack. A true answer is an acknowledgment. A false, thrown, rejected or lost
receipt leaves dispatch unknown. No second invocation is allowed.

Python reads both files in full at each checkpoint. A separate JS observer
enumerates live documents by path and hashes getText, recording content changes,
saves and closes per file. Event triples give kind, side (0 A, 1 B), version.
Each live entry gives version, dirty flag and SHA-256. The observer shares the
extension host. Disk, accessibility and event samples are separate observations.
The 500-line accessibility page excludes the distinct tail. A has 1,935,061
original bytes and B has 15 more. Both gain a leading x, and the version case
adds y at A's end.

VS Code can deliver events late. A switch away and back between observations
can escape detection. Extension objects cannot lock the native window, model
or filesystem. After invocation the editor can resolve by URI, replace a model,
run save participants, lose a receipt or write different bytes. Even a positive
receipt alone cannot certify which bytes persisted. Measurements end at the
reported samples and say nothing about later writes. No native atomicity,
adversarial isolation, general editor support or rollout claim follows.

## Measurements

Boot 1 was stopped during setup. The staged Python launcher lacked its file
copy loop and the minimal image lacked gdbus. The first file records the
abort and two session failures transcribed from the console before termination.
No third result was observed. Boot 2 restored the loop but still lacked gdbus.
All three failures are retained. Neither boot established a Save attempt.
Boot 3 used dbus-send for the same guest accessibility setting. All three
rows passed verify.py. The pre-commit observations for both negative rows
already show revoked authority. These are event-driven refusals. The unit
tests exercise final validation separately without sending those events.

| Guest capture | Active before commit | Dispatch | Content changes A/B | Saves A/B | Disk |
| --- | --- | --- | --- | --- | --- |
| boot3-1.png | A v2 | acknowledged | 1/1 | 1/0 | A gained x, B original |
| boot3-2.png | B v2 | refused | 1/1 | 0/0 | both original |
| boot3-3.png | A v3 | refused | 2/1 | 0/0 | both original |

All six accessibility reads matched the same 22,472 bytes. No closes were
observed. B remained dirty at v2 in every final sample. All 23 Node tests
passed. Replacement, cancellation, expiry and lost receipts use test doubles
only. The lost-receipt double never settles and the ticket remains unknown.
