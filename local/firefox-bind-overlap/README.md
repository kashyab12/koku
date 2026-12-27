# Firefox bind overlap, 2026-12-27

Disposable experiment on 93ae7e0a1b3a2561506240bdf1b60ffc0e6f27ac.
Keep P9b and general exact command 8 disabled. No public ABI, protocol,
default or production change. Apply overlap.diff only in the staged
refresh fixture after property.diff and firefox-bind-proof/trace.diff.

## Findings

All six fresh valid candidate binds passed, versus four of six serial.
This includes the two workflow binds per arm. The four diagnostic pairs
reverse order for each seed. Times below include both serial timeouts.
The worker checks the original 1,000 ms budget through first observation.
stages.txt gives cumulative native microseconds, preparation start and
finish, and worker milliseconds. Missing stages use a dash or -1.
JSONL bind times also include client overhead. Startup, browser launch
and initial pixels are separate inherited measurements.

|Diagnostic median, 4 valid per arm|Through AT-SPI top|From top through X|Worker end|
|---|---:|---:|---:|
|0 serial|518 ms|149 ms|726.5 ms|
|1 overlap|439 ms|66 ms|537.5 ms|

The X interval was shorter in all four diagnostic pairs. Serial connection
and atom setup alone took 8–15 ms. Candidate preparation finished before
the accessibility bus opened. Most X savings appear to come from batching.
There was no separate thread-only arm. Earlier stages also varied substantially.
The serial 4172 diagnostic passed X at 953 ms but ended at 1,078 ms after
the toolkit read. Serial 4172 in the workflow was already late at the
Firefox root reply (1,326 ms), before X discovery. Neither reached TREE
or RUN. Overlap cannot fix a bus path already over budget. These few
traced TCG runs cannot establish reliability or a causal overall speedup.

|Workflow order|Worker end ms|Workflow seconds including audits|Outcome|
|---|---:|---:|---|
|CUA 4172|–|17.040|pass|
|1 4172|793|25.399|pass|
|0 4172|1770|1.795|bind timeout|
|0 8236|978|45.973|pass|
|1 8236|918|24.943|pass|
|CUA 8236|–|19.688|pass|

Both candidate workflows were slower than pinned CUA. CUA had five tree
misses per row. The matrix accepts their pixel audits. Each successful
worker had five tree matches, End, x, Enter, y and Escape audited once,
the retired textbox gone with document and frame still live, and final
pixels edited, intact, closed. Pre-Escape captures show ymemo. Renewals
discarded stale reads before dispatch. No RUN or key replay. The two CUA
rows are shared by both comparisons. All 18 serial screenshot hashes and
decoded states passed firefox-bind-proof/proof.py. PNGs kept separately.

## Safety limits

Both arms use one binary. TEST_OVERLAP=1 starts a joinable helper inside
md_open after the native deadline starts. It owns one XCB connection,
screen and atom lookup only. No Xlib calls, global error handler, environment
writes, title pointer, main context, bus or session in the helper. The
fixture has a fixed local DISPLAY and environment. The owner joins before
reading helper results on every path, closes speculative resources on bus
failure and otherwise takes exclusive ownership. Thread creation failure
selects synchronous preparation. A failed preparation is never repeated.
The test patch uses the thread pointer as a boolean after join. A future
implementation should save that boolean before join because join releases
the reference.

Both registrations and fresh frame checks precede window discovery.
The candidate pipelines up to 32 siblings' PID and possible child-list
requests per level. It consumes replies in traversal order, discards
unused child replies on matches and disconnects on traversal failure.
Depth, 4096-child limit, title, XRes owner, map and override checks,
ambiguity rejection, structure subscription, final identity reread,
Composite redirect, toolkit, generation and delivery guards remain.
Speculative child replies can cost memory before the traversal limit.
Sibling reads can age during traversal. Neither traversal gives an
atomic snapshot against concurrent churn. Early atom absence can fail
closed. A stuck X server can block join even on bus failure. Cancellation
is sticky in the bridge until publication and cannot interrupt XCB.
Elapsed rejection is not a hard runtime bound. Do not deploy this patch.

Wrong PID and title returned unmet in both arms. windows.c used a third
guest to check a nested same-PID/title competitor after preparation across
a batch boundary, rename, spoofed PID, destruction and replacement.
Budget and worker stubs cover 999/1000 ms, first observation, cancellation,
revocation and unknown delivery. Scripted renewal controls passed after
adapting the test extractor to the extra row field. No live cancellation,
fault injection for stalled X, sanitizer or broader platform suite.

## Reproduce from driver root

Use ARM64 Docker, Python 3.10+, Git, curl and a fresh scratch path.
The matrix builder fetches dependencies before disconnection and verifies
both pinned hashes. Guests have no NIC or desktop mount. Each launch gets
a new home, Xvfb, bus and worker or CUA 0.86.1-nightly.20261225.51723782266.
See discovery.txt for package versions. Debian packages may drift.

    l=local/firefox-bind-overlap
    python3 -B "$l/check.py"
    out=$(mktemp -d)
    TMPDIR="$out" python3 -B "$l/reproduce.py" "$out/results"
    python3 -B "$l/check.py" "$out/results"

check.py checks evidence integrity and runs both matrix summaries.
A failed workflow remains a failed row even when evidence checks pass.
The wrapper combines the steps run separately. Fresh staging matched the
tested files byte for byte. The combined wrapper was not rerun end to end.
