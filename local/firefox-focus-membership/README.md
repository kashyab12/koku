# Firefox focus membership diagnostic

Disposable local study at 0e2f6c10a214c250331d7989f6c9312656ce66e4.
See report.md for findings. The primary schedule and supplemental detail
schedule have separate plans and manifests. Neither invokes the event scheduler.
No change to production behavior, command 8, the public ABI or the wire.

## Evidence

stage_guard.py builds on the pinned firefox-guard-trace staging script.
Only the scheduled fixtures, output filter and diagnostic C additions change
in the staged sources. The second stage applies detail/detail.diff on top.
The callbacks already subscribe to the bound owner. The recorder adds no
requests, sleeps, drains, retries or clocks. It inspects existing replies and
callback parameters, with local work that can affect timing. Data is printed at
close, separately from the original G and E arrays. See the guard trace README
for those fields. Use one worker at a time. Each OBS fresh resets numbering.

* OBS M G A|B count marks... records GetMatches in wire order, including
  duplicates. A is the first successful search reply, B the confirmation
  reply even if an earlier guard eventually wins. Zero rows is an empty
  reply. A missing B means no returned confirmation to compare. The query is
  MATCH_ANY of focused, modal, stale, defunct, capped at three. A row alone
  does not identify which state matched, even when it is the sole result.
* OBS C E operation index detail2 source child links to the one-based E
  callback ordinal. The primary allowlist accepts literal add and remove.
  The supplement recognizes additional fixed variants. A prefix category
  preserves only the prefix. Unknown is never reclassified as an addition.
  Index and detail2 are signed integers from the event. E records the active
  G or 0 between samples. The audit shows A, B, AB or - for same-sample
  path overlap, ? for unavailable identity. Sequential IDs permit checking
  relationships across samples within that worker only.
* Each mark is id:bits:scope:tree:sample:role:state. A positive ID denotes a
  bound provider path, not an object lifetime. A foreign row, absent child or
  unsupported child yields zero. Bits from low to high denote issued target,
  document, issued dialog, saved original page field, issued chain, verified
  chain and currently validating chain. These are string comparisons at
  observation time. They cannot prove continuity or current attachment.
* Metadata is last observed at the time the mark was made. Scope 0 means
  unknown. Scope 1 means outside web content, including frame ancestors and
  browser controls. Scope 2 denotes the web document and 3 web descendants.
  Tree is the local tree attempt number. Sample 0 denotes tree metadata.
  Positive samples identify a focus batch node inspection after the chain
  anchor check. It can precede rejection of an edge or state. The result
  sets do not return metadata. Never assume an earlier state held during B.
  Numeric roles and state masks are AT-SPI values. Focused, modal, stale
  and defunct have bit positions 12, 16, 27 and 6 respectively.
* OBS MEnd paths searches changes drops closes the fixed buffers. At most
  4096 paths shorter than 128 bytes, 512 replies of three rows and 4096
  changes (bounded by E). Path strings stay in worker memory only. Check
  both footers. The synthetic overflow checks deliberately exceed limits.
  The primary and supplemental guest audits require zero drops.

## Recheck from the pinned driver root

Use Python 3 with Pillow. Set l to this directory. Use a private TMPDIR
and new stage destinations outside the checkout.

    l=local/firefox-focus-membership
    python3 -B "$l/audit.py"
    python3 -B "$l/audit.py" detail
    for d in "$l" "$l/detail"; do
        (cd "$d" && shasum -a 256 -c frozen.sha256)
        stage=$(mktemp -d "$TMPDIR/recheck.XXXXXXXX")/stage
        python3 -B "$d/stage_guard.py" "$stage"
        (cd "$stage" && shasum -a 256 -c "$OLDPWD/$d/staged.sha256")
    done

audit.py retains the serial guard audit and the independent reliability-set
row and desktop-matrix pixel checks. membership.py joins G with M and E with C,
compares multisets without losing order or multiplicity, checks callback masks,
and prints failed actions with metadata. The same path can disappear from a
match set while still existing in the tree.

For synthetic checks, put membership.py and replay.py beside parity.py in
the stage in a disconnected Linux ARM64 builder with the desktop-matrix
build dependencies. From that directory run

    sh platform/linux/build.sh
    python3 -B local/firefox-modal-scope/test.py
    python3 -B test.py
    sh worker-test.sh < worker-test.cpp
    sh worker-test.sh < verification.cpp
    python3 -B parity.py
    python3 -B replay.py

replay.py reuses the pinned parity harness, compiles the baseline and
instrumented adapters against identical fake replies and checks two independent
instrumented runs byte for byte. Cases cover modal and focus changes, duplicate
and reordered results, a missing reverse edge, an original page path, the
document, a browser control, add and remove during validation, a foreign
owner, an empty confirmation and fixed storage exhaustion. Synthetic results
do not estimate Firefox frequencies.

## New runs only

Never restart a partial run, reuse an uncertain input or run an archived
schedule. Use a private copy of this diagnostic directory only with no results
directories. Freeze unused four-digit seeds and a new plan first. The primary
uses six seeds and the optional detail diagnostic uses three different seeds.
The launcher rejects this study’s archived fixture values. From the pinned driver root,
set l to the private diagnostic directory and TMPDIR to private scratch.

    python3 -B "$l/run.py" "$TMPDIR/primary"
    python3 -B "$l/collect.py" "$TMPDIR/primary" "$l/results"
    python3 -B "$l/audit.py"
    python3 -B "$l/run.py" "$TMPDIR/supplement" detail
    python3 -B "$l/collect.py" "$TMPDIR/supplement" "$l/detail/results"
    python3 -B "$l/audit.py" detail

Requires ARM64 Docker, Git, curl and Python. Provisioning fetches pinned
smoke.py and Debian packages before disconnecting. Package versions can
drift. No host mounts or guest networking. The collector checks one COMPLETE,
exact OBS and row agreement with serial and extracts the original proof PNGs.
Keep raw serial private. Each fixture has a new home, profile, bus, Xvfb and
worker. The original worker budgets, renewal before RUN, negative probes,
approval, cancellation, freshness and terminal outcomes remain in force.

For compact cross-sample links to failed rows run joins.py with no argument
or with detail. It prints all child changes in a failed sample and changes in
other samples mentioning a failed row ID. The optional supplemental test
detail/labels.py runs beside parity.py in the supplemental stage and checks
that unsupported detail strings cannot escape the allowlist.

## Final child-list diagnostic

The edges stage includes both earlier patches. It adds OBS L G childID
parentMark for direct members of returned root and node child lists (up to
2048 children per list, 16384 links total), and OBS P E sourceMark for
object property callbacks. Link observations precede reverse edge checks.
They can be stale or contradictory. A prior observed parent is useful for
classification only. A property callback does not establish why a row
matched. An absent link says nothing about descendants below unqueried
siblings. E and G are still one-based per worker, with G 0 outside calls.

Use edges in place of detail for run.py, audit.py and joins.py, with three
new independent seeds in edges/schedule and separate destinations. Repeat
the stage manifest check with d="$l/edges". No change to the primary or
detail cohorts. The isolated edges stage also accepts the same synthetic
replay. Run edges/check.py from the driver root to verify the synthetic
links in edges/tests.txt and the archived guest links.
