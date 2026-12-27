# More than one cooperative Save

This standalone study uses the staging scripts and two-tab observer from
local/vscode-save-disconnect at f8545c8263f54ea81c07c50fd6701d964d960b13.
See PLAN.md for the predeclared outcomes. No driver integration, worker,
input backend, general exact 8, protocol, permission or default change.
The extension and supervisor are cooperating trusted fixtures. There is
no evidence here about CUA speed, arbitrary apps or hostile clients.

## How the fixture works

In a disposable ARM64 QEMU guest with no NIC or host shares, each profile
starts its own Xvfb, session bus, user data, VS Code process and ledger.
The extension opens A and B in the same group and seeds B with an unsaved
suffix. The shared first 500 lines fit the focused AT-SPI text page.
All requested edits use zero-based lines far beyond that page, including
the last nonempty line. No scrolling, keys or clicks are used.

Python regenerates complete UTF-8 images from the row formula and insertion
list in verify.py. It separately authorizes each edit and each Save in a
new SQLite row with a random ID. A grant names the random session, pinned
tab, relative document and sibling, both versions and full buffer and disk
SHA-256 values, A dirty state, operation, exact edit if applicable and
postimage. The extension validates these values, independently applies
the declared insertion to the observed preimage for comparison, and keeps
a frozen flat grant. Pinned object identity includes the original editor,
group, both tabs, document instances and file URIs. Activation, selection,
tab and document changes invalidate outstanding approvals. Consumption
also invalidates other outstanding grants. The extension checks again
immediately before dispatch, including full byte comparisons to the
captured images. Grants expire after 60 seconds in the extension.

An ephemeral client conditionally consumes one ledger row into unknown
before connecting to the step's private Unix socket. Only the matching
complete reply and EOF permit an acknowledgment or refusal. The disconnect
case kills just that client after save() returns its promise. The extension
withholds delivery until socket close. Promise settlement can precede
client loss. An independent ledger read remains unknown regardless of
disk contents. Stale uses a still unconsumed Save grant held across a
separately approved edit. It should fail before any second Save call.

After every request the observer exports both full live buffers to the
guest supervisor, which separately reads both whole disk files, compares
all four byte strings and checks the entire event history before proceeding.
The same process hosts all steps in a profile. Only after normal completion
does a new VS Code process with fresh user data open the same files using
a read-only observer path. Stale and disconnect stop without another edit
or Save. There is no retry path. The observer shares the extension host,
so this is independent comparison of reported buffers and events, not an
independent implementation of the editor. Sampling is sequential. External
races, late changes, crash durability and attacks are outside the study.
Small socket requests expect a single data chunk and fail closed on
fragmentation. Approvals are local test data, not authentication.

## Evidence

One JSON object per profile. ready, afterN and reopened contain ranges,
selection, flags, tabs (pinned membership, active, dirty), live documents
(pinned and open, version, dirty, digest), events (kind, side index,
version, original identity or null before pinning) and samples (length,
digest, exact match in order A live, B live, A disk, B disk). server gives
extension order. Each step includes its grant, the client's exit code and
the entire ledger as read by the supervisor. The disconnect also records
the trace and committed state before killing the client. Screenshots are
from guest Xvfb before process termination. They show only the visible
page. The byte and transport evidence is in the JSON.

## Reproduce

Use a private empty working directory with these sources. Offline checks
need Node 22+ and Python 3.11+ with assertions enabled. For a fresh boot,
use Docker with ARM64 support and curl. Only dependency preparation uses
the network. The builder disconnects before staging any fixture code.
Debian packages may drift. Never run guest scripts on the host.

    node --test test.js
    python3 -B audit.py
    python3 -B -m unittest -v test_audit
    sh prepare.sh
    sh run.sh >fresh.jsonl 2>fresh.log
    python3 -B proof.py fresh.log fresh
    python3 -B audit.py fresh.jsonl
    docker rm -f "$(cat builder)"
    rm builder code.gz

The default offline audit checks the failed attempt as well as all completed
profiles. Passing a single fresh file instead requires all three profiles
in order and rejects incomplete runs. To reproduce the second boot alone
after the first, before removing the disconnected builder, use

    docker exec "$(cat builder)" touch /work/only-disconnect
    sh run.sh >second.jsonl 2>second.log
    python3 -B proof.py second.log second

## Run history on 2026-12-27

One preparation succeeded. The editor archive matched its pinned digest.
Debian reported linux-image-cloud-arm64 6.1.195-1 and qemu-system-arm
1:7.2+dfsg-7+deb12u18+b3. The staging logs include macOS provenance
metadata warnings. Screenshots are numbered in profile order within boots.

Boot 1 ran normal, stale and disconnect in order. Two of three completed.
Normal recorded three change, manual and did-save sequences on A.
Fresh reopen returned clean A at 1,935,109 bytes and clean B at 1,935,076
bytes. Stale refused the still unused Save for v3 after editing to v4.
Live A was 1,935,109 bytes and disk A stayed at the first Save's 1,935,077.
The disconnect attempt stopped early. Edit two was refused despite a
matching last checkpoint. There was no invocation or kill at that step.
The fixture does not log which revalidation predicate failed, so the cause
remains unresolved. There is no post-refusal sample in this failed profile.
Its failure is included in boot1.jsonl and the default archive check.

Boot 2 uses the same fixture with a profile-selection switch added to
init.sh and trials.sh. It runs only disconnect in a new guest with fresh
files, session, ledger and approvals. No operation from boot 1 was resumed.

Boot 2 reached the planned kill. The supervisor saw Save two invoked and
ledger unknown, then reaped the client with exit -9. The server recorded
socket close before local acknowledgment and undeliverable. The ledger
remained unknown. The last inspection showed A clean v3 with 1,935,093
bytes both live and on disk. No third edit or replay was observed.

Overall, three of four profile attempts reached their declared outcomes,
with one early refusal and no preparation failures. All sampled ranges
were [0,37]. The AT-SPI page was 22,471 bytes. B stayed dirty v2 at
1,935,092 live bytes during editing with its original disk bytes at every
checkpoint. No B Save or changes after seeding were observed. No claim
about the failed attempt beyond its last checkpoint and refusal trace.
The 30 Node tests and two Python tests passed, including 12 mutations of
the archived evidence. See node.txt, python.txt and results.txt.
