# Firefox bind cancellation experiment

Keep disabled. On c9bc99bc93663ddf2e0d6c72f634a0c95880b0f1, the candidate
bounded a hung startup but showed no reliability gain. No change to
production, defaults, public ABI, wire, exact command 8 or action verification.

## Predeclared offline pairs

plan.py fixed four pairs and their order before the Firefox runs. Guest
0 ran serial first for 7624 and candidate first for 3815. Guest 1 ran
candidate first for 9246 and serial first for 6538. Each row used a new
Firefox profile, home, Xvfb, worker and bus. Same staged property renewal
and bind tracing in both arms. No CUA, key replay, session retry or excluded
workflow. Initial screen plus one independent pixel audit per completed
key. Terminal failure screenshots do not count as successful audits.

|Seed|Serial bind ms and outcome|Candidate bind ms and outcome|
|---|---|---|
|7624|620.488 pass|615.611 Enter unknown, stale|
|3815|939.665 pass|1009.038 bind timeout|
|9246|574.278 Enter unknown, refused|716.255 pass|
|6538|637.538 x unknown, stale|722.830 x unknown, stale|

Client bind times include pipe and scheduling overhead. Serial bound 4/4
and audited End, x, Enter, y, Escape in 4, 3, 2, 2, 2 rows. Candidate
bound 3/4 and audited 3, 2, 1, 1, 1. All four unknown actions had visible
effects at the failure snapshot. Each stopped with verified 0. All eight
decoys intact. All three successes had the old textbox gone and document
and frame live. No observed false success. 34 distinct screenshot hashes
including two wrong-target probes. See summary.txt and results/.

The three candidate successes at bind finished speculative X discovery
by 111 ms, before after_top. For 3815 the last recorded native stage was
sending Firefox root GetChildren at 535.829 ms, with 464 ms remaining.
No reply or after_top was logged before termination. There is no helper
completion trace on that path. This tiny traced TCG sample cannot isolate
effects of overlap, batching or scheduling, or explain past failures.

## Ownership and limits

cancel.diff applies only to the disposable Linux fixture staged by
firefox-reliability-set. TEST_CANCEL=1 selects a fresh single-OPEN worker.
A detached watchdog uses the bridge's original monotonic request start,
including time before md_open, and the existing 1000 ms limit. Cancellation,
revoke, deadline and final commit serialize under the bridge lock. Failed
startup writes one ordinary empty failure header and exits the worker.
The fresh worker has a dedicated empty response pipe. The kernel reclaims
threads, sockets and allocations even during xcb_connect, blocking bus
calls and teardown. No join or thread cancellation. Success disarms the
watchdog under lock after first observation and a final deadline check.
This is a worker boundary. Calling the adapter alone has no such guarantee.
A stalled scheduler or blocked output pipe is outside the guarantee.
Cancellation after commit cannot recall a reply. This does not bound
subsequent operations or permit reuse of a failed worker.

The helper owns its title copy and XCB connection. A reference-counted
queue transfers a subscribed selection or disposes of abandoned results.
The owner still performs both event registrations and the live AT-SPI
frame check. It repeats batched uniqueness discovery after subscription,
requires the same XID, PID, title and XRes owner, checks destruction,
redirects for capture and revalidates map, override and lifetime. Toolkit,
generation, scope, renewal and dispatch guards remain. Early discovery
can reject a target that appears later. Depth and child limits remain,
but pipelining can buffer extra replies. Concurrent changes are not atomic.

## Controls and failures

controls.txt covers stub budget edges at 999/1000 ms including first
observation, revocation and terminal unknown, private Xvfb competitor after
subscription, rename, nested duplicates, spoofed PID and replacement.
scripted.txt records the existing renewal tests. Both Firefox probes
returned bind unmet with no actions. initial.txt retains the first fixture
assertion failure. It read the bus greeting once and assumed the next
read must be EOF. The revised fixture consumes the complete authentication
line before testing closure. No browser session ran in that initial guest.

stall.py held a private X socket at handshake and first atom reply with
the bus also pending. All six cancel, revoke and expiry cases returned a
single failure, no binding, closed sockets, no late reply accepted, worker
reaped and unchanged parent FD count. Cancel/revoke took 1.097–2.290 ms
from ready. Expiry reached the client at 1051–1052 ms from sending OPEN
to a cold worker. The worker clock begins when its reader receives the
request. This is not a 1000 ms client wall-clock guarantee.

After the comparison, extra.txt records a second guest control with a
stopped private Xvfb behind a setup proxy. Cancel took 3.085 ms after
forwarding, expiry 1050.608 ms from cold send and bus failure 7.090 ms
after forwarding. Worker exit, EOF and reaping checked. The X socket
directory ownership warning was left alone. A same-client replacement
using the same XID, title and PID before final discovery was refused.
No sanitizer, long-run leak test, real desktop or broader suite.

## Reproduction

From the pinned driver root with ARM64 Docker, Git, patch, Python 3.10+
and Pillow. Use a fresh absolute scratch directory. The builder installs
Debian packages before disconnection. Package versions can drift. Guests
use no NIC, desktop mount or global input. The two Mako arms omit the
unused CUA dependency. Exact versions are in results/0.txt.

    l=local/firefox-bind-cancel
    python3 -B "$l/check.py"
    tmp=$(mktemp -d)
    TMPDIR="$tmp" sh "$l/reproduce.sh" "$tmp/run"

The wrapper combines separately executed steps. It was syntax checked,
not rerun end to end. The local Python lacked Pillow so evidence checking
ran with Debian Pillow in the disconnected builder. collect.py compares
all OBS and JSON lines to guest serial logs and extracts PNGs by digest.
check.py reuses the original reliability checker with the fixed schedule,
checks arm order, controls, lifetime and budget, and decodes the PNGs.
A successful evidence check does not turn a failed workflow into a pass.
