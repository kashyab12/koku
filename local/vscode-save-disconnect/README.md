# Save across client death

This is a private fixture based on local/vscode-save-receipt at
4f1197e9ac4e1357d71b86f235480cc3c5be1c6d. It has no driver integration,
worker, input delivery, general exact 8, production protocol or fallback.
The extension can only save the original pinned A. It uses the earlier
permit checks, including expiry, pinned tabs, selection, editor, versions,
full text and invalidation. The old dropped-promise path is gone.

## How to read the trial

Each profile has a fresh guest home, VS Code user directory, Xvfb, Openbox,
session bus, extension and SQLite file. The only request name is save-A-v2,
scoped to that home. The extension and fixture are trusted peers. They open
two generated UTF-8 files with identical basenames, dirty both by inserting x
and leave A focused. Python verifies two focused AT-SPI page reads. Neither
page distinguishes the files. Before sending, the harness checks the ready
and before snapshots and obtains a one-use fixture approval for A.

* client.py opens an existing record in read-write mode for consumption.
  Two processes first read approved. The supervisor releases the designated
  owner, independently checks the committed state, then releases the other
  process before allowing a send. A conditional SQLite update consumes the
  request. The second consumer must lose even with stale approved knowledge.
  This is controlled interleaving, with both processes alive, no simultaneous
  writer contention benchmark. Cancel consumes directly into cancelled and
  revokes the extension ticket. No client connects in that case.
* The owner commits unknown with synchronous FULL before opening its socket.
  Only a complete matching reply followed by EOF permits a transition to
  acknowledged. The client never consults editor state or disk file contents
  to infer a receipt. The SQLite file belongs to a disposable guest RAM
  filesystem. Its committed content survives client process loss and reopen
  in this test. Power loss, VM reboot, database deletion, rollback, storage
  faults and hostile writers are outside the evidence.
* tasks.py is a separate Python relay and witness. It accepts the client on
  one Unix socket and connects to the extension on another. The service
  appends invoked immediately after the pinned document's save() returns
  its promise. Only then may the relay kill the client. It reaps the client,
  reads EOF without further data, shuts down the upstream write half, reads
  upstream EOF without a receipt, and observes the service's close event
  before releasing the fixture's delivery gate. Control receives a full
  reply through the relay. The gate delays reply delivery only. Promise
  settlement can precede the kill. This tests loss after invocation before
  delivery, without claiming interruption during the write or after a
  successful reply send. The editor and extension host stay alive.
* A new interpreter runs the same client in restart mode and opens SQLite
  read-only. It has no dispatch path. The relay checks for queued extra
  connections after both consumers and the restart exit. The service stops
  accepting on the first connection and the ticket is independently spent.
  This fixed small local frame fixture expects a single Node data chunk.
  Fragmentation can fail closed. This is no general framing protocol.
* Only after restart does the supervisor issue a separate fixture grant
  for two read-only samples. This is trusted orchestration, with no OS
  isolation among same-user peers. Inspection cannot authorize another
  Save or promote an unknown record. The supervisor reads both entire
  files between snapshots and again after the second. Samples are sequential.
  Later events or invisible intervening changes are outside the observation.

## Evidence format

One JSON line per profile. relay is the independent supervisor's ordered
observations with guest monotonic nanoseconds. These are observation times,
not timestamps inside VS Code. server is the extension's append order at
the end of the client exercise. Control can finish before the service logs
its final close. clients lists event and reopened record state. exit is the
owner return code. The top-level state is recovery's answer. The service's
local acknowledgment in after and final is independent of that answer.
The verdict field is a compact client outcome. Use audit.py for the full
evidence check, including all diagnostics, row coverage and event ordering.

Checkpoint arrays use A then B. Live entries per URI contain pinned open
identity, version, dirty flag, SHA-256 of full text and exact equality to
the approved bytes. Tabs contain pinned URI and tab membership, active
and dirty flags. Events give kind, side index, version and original object
identity (null before pinning). Manual records will-save. Disk samples
include full byte comparisons, sizes and SHA-256. The inherited matchesTail
field checks the earlier participant suffix and should always be false.
Screenshots show the guest editor only. Transport claims come from the traces.

## Reproduce

From this directory in private scratch use Python 3.11+ with assertions on.
For a new run use Docker with ARM64 support and curl. Preparation downloads
the pinned VS Code archive and Debian packages in the builder setup, then
disconnects the builder before staging the experiment. The editor digest
is checked. Debian packages can drift. The guest has no NIC or host shares.
Do not run guest scripts directly. Give each boot a new output name.
Preserve failed rows, logs and screenshots before removing the builder.

    python3 -B audit.py boot2.jsonl
    python3 -B -m unittest -v test_audit
    sh prepare.sh
    sh run.sh >fresh.jsonl 2>fresh.log
    python3 -B proof.py fresh.log fresh
    python3 -B audit.py fresh.jsonl
    docker rm -f "$(cat builder)"
    rm builder code.gz

## Run history, 2026-12-27

One preparation. Editor archive SHA-256 matched. Debian reported
linux-image-cloud-arm64 6.1.195-1 and qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3.
Each boot stages files with harmless ignored macOS provenance metadata
warnings. Logs include those warnings and the original base64 captures.
Capture order is control, disconnect, cancel.

Boot 1 failed before dispatch on all three profiles. Python attempted to
launch an empty executable name via sys.executable. Each record remained
approved. No consumer started. The audit rejected the diagnostic rows.
boot1-to-2.patch shows the switch to the guest's /usr/bin/python3.
No permissions were changed. Each subsequent trial starts from a fresh
guest profile, with no reuse of the earlier record.

Boot 2 passed all three profiles, the offline audit and all four unittest
cases. No further boots. The disconnect service recorded request, invoked,
closed, acknowledged, undeliverable in that order. The relay reaped the
owner with status -9 and saw both EOFs before releasing delivery. Control
alone received a receipt. All competing consumers saw spent. Restart opened
the same committed record in a new process in each case.

| Boot 2 capture | Recovered | Save calls | A on disk (bytes) | A live |
| --- | --- | ---: | ---: | --- |
| 1 control | acknowledged | 1 | 1,935,062 | clean v2 |
| 2 disconnect | unknown | 1 | 1,935,062 | clean v2 |
| 3 cancel | cancelled | 0 | 1,935,061 | dirty v2 |

Both complete post-samples in disconnect were identical to control.
Exactly one manual will-save and one did-save of original A occurred in
each of those profiles. Cancel had neither. B stayed dirty at v2, with its
original 1,935,076 disk bytes throughout. No closes, extra changes after
seeding, duplicate invocations or replay connections were observed.

## Offline restart regression

Run `python3 -B -m unittest -v test_restart` separately from the guest.
It kills only the test client after the claim commits and before the send
gate opens. Fresh Save and cancel consumers must both report spent and
leave the result unknown. This covers process loss before dispatch with
no editor or relay connected.
