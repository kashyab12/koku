# Firefox first End probe

Public driver 766ceb54aa93392a0aa8c475784ce763969ece1c, 2026-12-27.
Disposable property-check renewal study. Keep P9b and general exact
command 8 disabled. No change to production, defaults, protocol or ABI.

## What is known

firefox-bind-proof/paired.txt 390–394 shows approval and scope, then
probe 86 0 -2 and stop phase=pre with issued=latest=86. The native
probe logged after begin_read succeeded and focus_read returned unknown.
This already excludes a startup failure and a worker-only conversion
of a positive native answer. No negative probe, send or verification
followed. The 1,639,367 us End step in paired.jsonl includes client work.
It cannot identify a specific timed-out RPC. No historical per-call
timing, GError, or return site exists.

Four new worker profiles reached and verified End. All 580 traced
focus_read RPCs succeeded. Each key had five reads (positive precondition,
negative postcondition before dispatch, dispatch validation and two
post-send observations). Each read had two Collection.GetMatches calls,
23 batched calls (frame children, seven roles, states and children, one
name), and four text calls (GetText, count, exact GetText, count).
Batch times overlap. See A.txt and B.txt for paths, callback elapsed us,
remaining native us, cap, domain, code and remote name. No error messages
or text values are captured by the added logger. Stage and line at exit
identify the last checkpoint and return site in the staged source.
Injected builds shift line numbers. Top-level validation inside begin_read
precedes the focus trace. Its time counts against the native deadline.
For example B.txt 52 shows 3,920,561 us left on entry to the negative
read. The trace cannot split that preceding interval by call.

Cumulative worker ms from the End request, limit 20,000 ms.

| Guest and seed | Pre | Negative | Authority | Send returned | Verified |
|---|---:|---:|---:|---:|---:|
| A 4172 |181|409|410|809|1675|
| A 8236 |276|483|483|706|2334|
| B 4172 |175|1454|1454|1815|2878|
| B 8236 |1228|1471|1471|1880|2799|

B.txt 517–549 shows a 1,059,795 us confirming GetMatches on frame 2
during the first precondition, leaving 3,785,312 native us. It succeeded.
This makes provider or scheduling delay plausible. Logging and emulation
also cost time. No traced failure isolates a recoverable transport cause.
A retry would assume a transient failure and could hide an identity or
lifecycle error. No read retry, relaxed check or change to dispatch.
The original renewal applies only before RUN. A.txt 897–904 shows y
approval discarded at 190 and renewed at 192 before one dispatch.

## Complete task attempts

Workflow seconds including independent audits, or time to failure.
Each group ran in listed order in a new disconnected guest.

| Guest | First | Second | Third | Fourth |
|---|---|---|---|---|
| A | CUA 4172 19.827 | Worker 4172 26.831 | Worker 8236 25.212 | CUA 8236 19.582 |
| B | Worker 4172 23.570 | CUA 4172 17.260 | CUA 8236 18.571 | Worker 8236 18.643 failed |

Worker 3/4, pinned CUA 4/4. CUA tree_match was false throughout.
The inherited checker accepts the independent pixels for CUA. Each
successful row audited End, x, Enter, y and Escape with final edited,
intact, closed. All eight serial screenshot hashes and pixel checks
matched. Successful proof images show the earlier ymemo audit.

B.txt 767–800 and B.jsonl row 4 show Enter approved, dispatch success,
removals including the old page field, and verification probe 136 1 -1.
RUN unknown, cause refused, verified 0. The failure image showed edited,
intact, memo. A later inspection reported UnknownObject for old field 85.
The specific refusal branch is outside the End trace. No replay or
further key. No speed or reliability inference from this small sample.

## Focused tests

faults.py injects synchronous errors into the real search path and
scripts batch, text and guard faults through the existing fake. Cases
1–3 give G_IO_ERROR_TIMED_OUT (24), remote UnknownObject (41) and
NoReply (4). Each returns MD_UNKNOWN while native time remains.
Case 4 cancels (-5), 5 expires the native budget before calling (-6).
Cases 6–13 cover missing confirmation, absent roots, absent role/state,
short state array, wrong name type, absent children, unknown text and
unknown guard. All return -2 with zero sends. Times here are synthetic.
A closed bus can return -2 from guard. A failed call goes through
failure(), which prioritizes cancellation, then the five-second native
deadline, then unknown. Each RPC has at most 1,500 ms within that deadline.
The worker separately checks elapsed time. worker.py tests precondition
failure at 1,639 ms, native timeout, cancellation, exact worker expiry
and late success. It retains stale generation, revoked authority and
unknown delivery blocking tests. See worker.txt, faults.txt, native.txt
and renewal.txt. Early test compilation found unused helpers and an
unresolved pixel dependency. The final isolated test extracts read_case
and stubs the unused pixel path. Strict compilation passed.

## Reproduce

From driver root with Python 3.10+, Git, curl and ARM64 Docker as for
desktop-matrix. Use an unused output directory on disposable storage.
Provisioning downloads the pinned CUA and smoke script, installs Debian
packages, disconnects the builder before staging fixture files and
checks both hashes before execution. Package versions can drift. Here
Firefox ESR 153.9.0, QEMU 7.2 TCG, 5 GiB, no NIC, CUA
0.86.1-nightly.20261225.51723782266. Each row has a new private home,
bus and unprivileged Xvfb. No host display, desktop mounts or input.

    l=local/firefox-first-key
    python3 -B "$l/check.py"
    tmp=$(mktemp -d)
    TMPDIR="$tmp" python3 -B "$l/reproduce.py" "$tmp/out"
    python3 -B "$l/check.py" "$tmp/out"

check.py uses the Firefox subset of the original checker with group B
order swapped. It checks evidence integrity and reports failed rows.
The paired runs used the same disconnected builder in separate steps.
The consolidated wrapper was tested through staging and renewal only.
No broad suites, live substitution, live cancellation or production tests.
