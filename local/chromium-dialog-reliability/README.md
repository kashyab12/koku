# Chromium long form and modal reliability

Public driver e3b0c05996aafe33c6c09a929c0eefd14f2fb937, Linux ARM64 TCG.
The earlier local/chromium-matrix focus-results short form passed both
Chromium seeds per arm after embedded dialog scoping. Here the form from
local/desktop-matrix adds a 100,000-order virtual list (nine mounted)
and an End transition before x, Enter, y and Escape. The same input is
reused for the last order. This tests element continuity and the rendered
order range. It cannot prove stable business record identity.

## Paired boot

|Seed|First arm|Mako|CUA|
|---|---|---|---|
|3614|Mako|bind timeout|complete|
|7928|CUA|bind timeout|complete|
|5643|CUA|window unavailable|complete|
|9285|Mako|End unknown, timeout, zero verified|complete|

Mako completed 0/4. There was one RUN attempt, one mw_send returning
MD_OK and zero worker-verified steps. For 9285 see results/results.jsonl
line 8. After a stale TREE read and fresh match, verify stopped at
engine/worker.cpp:103, the negative checked postcondition probe. The
timeout came back during a 20 s RUN that took about 12.3 guest seconds.
The adapter also has its own five-second read deadline. The trace does
not locate an individual AT-SPI call. DOM events 3–5 show trusted End,
a list mutation and keyup on the original page field with A9285 and rows
99992–100000. The independent failure frame mako-9285-proof.png shows
the last order, unchanged B9285 and page focus. Unknown stands. No x or
further action followed. No native modal behavior was established.

CUA completed 4/4. Twenty foreground press_key calls returned without
an MCP error and the page independently recorded all 20 trusted keydowns.
CUA internals were opaque. Empty dispatch arrays on CUA mean uninstrumented.
Its full tree entry matcher found 0/20 expected values. Both arms had
a known action sequence and pre-action pixel and active-window checks.
This does not establish autonomous target discovery. In each completion
the page recorded the x input on the original field, memo focus and y
input in the sole review modal, then focus back on the original after
Escape. See cua-9285-frame-4.png and frame 5. B stayed intact at all
observations with a page. The launch failure has no page or frame evidence.

## Separate diagnostic boot

Three new Mako seeds, no pooling. For 6432 and 8157, mw_open returned
1 and budget.checked returned -6. The elapsed samples immediately after
the checks were 1735 and 1070 guest ms. See trace/results.jsonl details
(operation, raw, checked, elapsed ms), engine/client.py Worker.call
(default 1000 ms) and engine/worker.cpp execute (checked open precedes
first observation). This isolates a late successful open in these two
rows only. The original two bind failures lack this split. 2719, like
5643, never met the active PID and title launch predicate within 120 s.
No evidence identifies which launch subcondition failed. Neither launch
failure reached bind. No trace row attempted input.

The data give no basis to accept late results, change authorization or
extend deadlines. No repair, retry of input, exact 8, wire, default or
production change. Further investigation could separate accessibility
registration from the window lookup inside open. Software emulation,
guest scheduling, tracing overhead and the small sample limit inference.
No speed comparison or general reliability estimate.

## Method and evidence

stage.py derives the fixture from local/desktop-matrix/tasks.py, Chromium
app mode from local/chromium-matrix and the page-owned object witness
and control from local/firefox-dialog-witness. It adds list range records,
Chromium console logging and private stderr diagnostics. Worker exit
numbers refer to the original worker.cpp lines. The control runs first
in its own profile without either driver. It focuses the guard, opens
a nested clone dialog, returns twice and focuses a replacement input.
The original disconnects and the clone has a distinct object ID. This
checks observer discrimination only. It does not certify driver refusal.

No DOM feedback reaches either driver. Events are extracted after teardown.
A screenshot audit uses reference glyphs, list stripe, dialog state and
focus outlines. A separate proof image records the edited modal or a
failure snapshot. Events and frames have no shared clock and cannot
exclude transient edits or lost trailing events. Counts include every
scheduled failure. The driver policy permits stale reads only. The
worker uses regular foreground PID/title binding with focused-textbox
preconditions and postconditions. No browser automation interface.

CUA 0.86.1-nightly.20261225.51723782266 and smoke helper commit
6d0ed90e7ed372a47125dd87e5144eb5b814a46c use the pinned SHA256 checks in
local/chromium-matrix/session.sh. Chromium 156.0.8078.159-1~deb12u1,
linux-image-cloud-arm64 6.1.195-1 and qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3.
Fresh homes, Xvfb and session buses, sandbox enabled, no NIC or shared
filesystem in either QEMU boot.

## Verify offline

From the driver root, set w to the absolute extracted study directory.
Use Python 3.10+ with Pillow and assertions enabled. Tests target archived
evidence. summary.txt reports joint outcomes even when the audit passes.

    (cd "$w" && shasum -a 256 -c SHA256SUMS)
    python3 -B "$w/audit.py" | diff - "$w/summary.txt"
    python3 -B "$w/test.py"

## Independent reproduction

Only for a new disposable experiment. Never resume a partial run.
Use ARM64 Docker, curl, tar, Python and space for a 4 GiB guest plus
the initramfs. Stock packages float. Setup downloads dependencies before
disconnecting the builder. Sources and pinned CUA enter after disconnect.
Use a fresh scratch path. Keep results separately and remove scratch
after inspection.

    set -eu
    export S=$(mktemp -d)
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    sh "$w/prepare.sh"
    sh "$w/run.sh"
    mkdir -p "$S/trace/build"
    cp "$S/build/id" "$S/trace/build/"
    S="$S/trace" sh "$w/run.sh" trace
    mkdir "$S/check"
    mv "$S/results" "$S/check/results"
    mv "$S/trace/results" "$S/check/trace"
    python3 -B "$w/audit.py" "$S/check/results"

The audit expects all slots and the archived evidence layout. If a new
failure lacks a frame or events, retain the raw console and inspect the
missing observation before interpreting the run.
