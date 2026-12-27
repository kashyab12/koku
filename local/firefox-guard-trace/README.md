# Firefox guard trace

Disposable diagnostic on b3994ef2e566bffc66d43b7235bfef95b3d105b5, 2026-12-27.
Read results in report.md. These samples describe this execution alone.
No change to the shared driver, ABI, worker, exact command 8 support or
protocol. No live desktop, CUA arm, performance comparison or retry of input.

## Schedule

One fresh ARM64 QEMU TCG guest, four virtual CPUs, 5120 MiB, no network or
host mounts. Six serial fresh homes, Firefox profiles, buses, Xvfb displays
and workers. The order file schedule was fixed before provisioning at SHA256
084da82d1f89590f89b6ab89eba8bda8175532a2a12403cb461defe9042befbf.
The values 8763 2459 7146 4938 3629 5814 were absent from earlier Firefox
JSONL seed fields. Each varies the initial Z slip, A field, xA edit and B
decoy in the same form. All original checks for End, x, Enter, y and Escape
are required in sequence. Scope checks include opening and returning.
Stop at first failure. Only the original bounded read renewal before RUN
can discard a tree. Audit frames are the retained original observations.
The failure snapshot cannot turn a failed worker result into a success.

## Reading the records

guard.diff applies after local/firefox-reliability-set staging. Both older
verbose adapter logs are off, including the old Enter detail used only for
postmortem role queries. Independent action checks and the worker are intact.
The new recorder uses fixed storage in the single-session worker. It performs
no provider calls, allocations for event records, per-record I/O or extra
clock sampling. It compares local strings and inspects existing variants,
including removal payloads and unequal confirmation replies. Logging can
still affect timing. The only new output is at adapter close after draining
the private context. A killed worker could lose its entire trace.

In results/trace, OBS fresh starts a profile. The two arrays print separately.

* OBS G sequence key phase ordinal entry exit status site depth predicate.
  G enumerates adapter wait, precondition, negative pre-send postcondition,
  send (including final validation), and post-send verification. Key 1–5 is
  the issued step plus one before send or completed send count afterwards.
  For waits between keys this is the current adapter state, not evidence of
  a RUN. Ordinals count probes within key and phase. The nested hint wait
  belongs to its probe. Entry and exit are local session generations.
  Depth zero is the focused field in node checks. A dash means no recorded
  predicate. MD_OK is 1. Zero means unmet, normally expected.text on the
  negative probe. Negative action results are terminal. Quiet waits may expire normally.
  The original worker's OBS stop can identify a rejection outside a probe.
* OBS E sequence key generation kind bits source. Generation is before the
  callback updates it. Sequence 0 means no active adapter sample. The three
  bits are membership in issued, verified and currently validating chains
  at callback time. RemoveAccessible uses the removed item. A missing chain
  has zero membership. No owner, path, text, decision, digest or dynamic
  signal name is copied into a recorder slot. The kind is allowlisted.
  Filtered events were coalesced. Generation denotes ordinary advancement.
  Nonobject, state, validating and other are the four ordered branches that
  mark the read invalid. Loss categories mark retirement or authority loss.
  A validation flag can be set multiple times. Use the first qualifying E
  in that sample. Its presence alone does not establish which guard returned.
* OBS overflow gives dropped samples then dropped events after 256 and 4096
  slots. No overwriting. An absent footer or nonzero drop count invalidates
  a complete trace claim for a bound profile.
* FAIL and SOURCE always return true on their right side. They preserve
  operand evaluation order and short circuiting. Only the first failing
  predicate sets the sample label. Confirmation comparison runs only after
  retirement and invalidation checks pass and the original equality fails.
  Count precedes the first unequal row's owner or path, modal or target.
  Site records the phase reached. External helper failures can have only a
  site and status, such as an injected guard that bypasses the actual guard.
  No new lower-level cause should be inferred for an opaque provider failure.
  Binding, tree traversal and worker budget internals are outside this focus
  recorder. The standard session rows remain authoritative.

## Recheck without input

From the pinned driver root with Python 3 and Pillow, after extraction:

    l=local/firefox-guard-trace
    python3 -B "$l/audit.py"
    python3 -B "$l/stage_guard.py" "$TMPDIR/guard-stage"
    (cd "$TMPDIR/guard-stage" && shasum -a 256 -c "$OLDPWD/$l/staged.sha256")

Use a private TMPDIR and an unused stage path. audit.py uses the original
reliability-set row checker and desktop-matrix pixel inspector. It checks
schedule, step order, renewals, audits, PNG hashes, slip consistency, distinct
slips, proof linkage, sample generations, overflow and duplicate sends.

The staged directory contains these focused tests for a disconnected ARM64
Debian builder with the desktop-matrix build dependencies and Python 3:

    sh platform/linux/build.sh
    python3 -B local/firefox-modal-scope/test.py
    python3 -B test.py
    sh worker-test.sh < worker-test.cpp
    sh worker-test.sh < verification.cpp
    python3 -B parity.py

parity.py compares the unchanged and traced adapters against the same fake
provider. It checks status, focus searches, generation and send counts in
order. Negative controls include changed fields, missing edges, replacement,
duplicate result, silent focus and role changes, cancellation, modal changes,
retirement, simultaneous event and changed confirmation, and overflow.
See parity.txt for synthetic records. Repeated cases are independent injected
states, never retries against Firefox. verification.cpp scripts a positive
probe across a generation change then stale, checking one send, zero verified,
unknown and blocked. The original worker and renewal tests cover revocation,
unknown, cancellation and no re-entry after RUN.

## Independent reproduction

Never resume a partial run or reuse an uncertain input. For a new experiment,
put this diagnostic directory alone in private scratch, select and freeze six
previously unused four-digit fixture values in its schedule, then run from
the driver root. The launcher rejects the archived sequence. It requires
ARM64 Docker, Git, curl, Python 3, and a private TMPDIR. Only provisioning
uses network, before source transfer. It fetches the pinned smoke.py import
and Debian dependencies, whose versions may drift. The builder disconnects
before it receives sources. No CUA binary is needed.

    python3 -B "$l/run.py" "$TMPDIR/new-run"
    python3 -B "$l/collect.py" "$TMPDIR/new-run" "$l/results"
    python3 -B "$l/audit.py"

Set l to the new diagnostic directory with no results subdirectory. The
collector requires COMPLETE, verifies rows and OBS against serial, and
stores lossless PNGs by SHA256. Keep raw console and build files private.
