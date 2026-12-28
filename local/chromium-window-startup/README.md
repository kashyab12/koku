# Chromium startup under ARM64 emulation

Two fresh launches stopped at the title check despite a live, active
Chromium window. Neither reached binding. Why the page did not become
ready remains unresolved. No corrective trial was justified.

## Archive

Replaying all 36 slots of local/chromium-three-way with its own validators
reproduced its summary. Nine worker window failures (five event and four
base) all recorded other_title, which requires a matching process ID.
None saw Order desk. The three CUA launch failures lack title counters.
All 12 ran through the 120 s observation budget. Four other worker failures
timed out binding after launch and initial pixels. CUA 9620 failed in driver
startup before launch. Its RuntimeError alone cannot identify the cause.
Boot 3 splits into seven window failures, event 1023 bind timeout and CUA
9620 startup. No raw titles or Chromium stderr survive for those failures.

## Fresh observations

|Boot|Arm and seed|Launch seconds|Outcome|
|---|---|---:|---|
|1|event 3726|120.729|window unavailable|
|1|base 3726|120.419|window unavailable|
|1|CUA 3726|24.378|complete|
|2|CUA 8543|27.627|complete|
|2|base 8543|22.547|complete|
|2|event 8543|25.398|bind timeout|

All six driver constructors returned. On display :99 the two failed launches
first observed an active matching PID at 65.553 and 41.284 seconds after
the spawn sample. The only observed matching title was a temporary path
ending in orders.html, with 27 and 178 other_title observations respectively.
Both browsers were sleeping at failure, with no observed exit. Guest
MemAvailable stayed at least 2,479,108 kB across samples for these slots,
with over 1,990,000 KiB available on each of /tmp and /dev/shm and zero
recorded OOM kills. Samples cannot exclude transient contention, child exits
or host scheduling effects.

Both failures logged one Chromium network service crash-or-termination
and restart message each. No such message appears for any of the four
ready launches. All four transitioned from the same file-path pattern to
Order desk. The missing system bus warning also appeared on successes.
The service message gives neither the termination reason nor proof it
prevented the title change. No inference about historical service failures,
arm superiority or production follows. Further diagnostics could record
child termination reasons and navigation lifecycle before any fixture change.

Event 8543 passed initial pixels before its bind timeout with zero attempted
keys. See boot 2 event-8543-frame-0.png inside the serial output. Each of
the three completions passed the original six frames and five trusted keys.
No action was retried. No policy, deadline, driver or workflow change.
Exact 8 remains disabled.

## Method and accounting

The initial schedule in abandoned/ had a Python name collision with an
existing sample helper. All three slots on its first boot failed before
driver startup. The session returned 1 with no JSON rows. Its second boot
never ran. Its frozen inputs and console remain separate. The corrected
schedule used two new seeds and a distinct Python binding. Across both
schedules 12 slots were declared, three unrun, three probe failures and
six measured. Both corrected boots passed 13 controls, pin and plan tests.
Both matched archived worker and CUA pins and Chromium 156.0.8078.159.
The same disconnected builder packaged each new initramfs. Tar warned
about ignored macOS provenance metadata.

stage.py checks original staged hashes before adding the C++20 observer,
changing the schedule and collecting diagnostics. It reuses existing poll
and xprop calls. PROBE lines include guest steady milliseconds, phase, PID,
detail, display, resources and process state. Identical consecutive window
details are sampled at most once per ten seconds. The literal found. is
the final token of xprop's missing property response. Post-launch checks
can also emit window records. Browser excerpts are filtered after each
slot from the shared task log, limited to 60 lines of 300 characters.
Serial grouping does not establish cross-log ordering. Instrumentation
has overhead. No timings are paired performance measurements.

## Replay

Use mako-driver b0e46ed377ace1c43040d5d03eb963469e8de40c as working
directory, Python 3.13 with Pillow 13.0.0 and assertions enabled. Set w
to this extracted directory's absolute path. Use a private TMPDIR.

    (cd "$w" && shasum -a 256 -c SHA256SUMS)
    python3 -B "$w/check.py" --archive | diff - "$w/summary.txt"
    python3 -B local/chromium-dialog-reliability/extract.py "$w/results/boot2/console" "$TMPDIR/frames"

For independent trials use an empty private w containing only probe.cpp,
stage.py, run.sh, plan.txt, slots.txt and check.py. Declare new four-digit
seeds, one triplet per line, before freezing. Export S as another empty
absolute scratch directory. The stock preparation downloads dependencies
before disconnecting the disposable Linux ARM64 Docker builder. Package
versions can drift. Only run trials disconnected. QEMU uses TCG, no NIC,
no host display or shared mounts. Keep partial logs if interrupted and
never resume an unknown action.

    set -eu
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    (cd "$w" && shasum -a 256 plan.txt slots.txt probe.cpp stage.py run.sh > frozen.sha256)
    sh local/chromium-dialog-reliability/prepare.sh
    sh "$w/run.sh"
    python3 -B "$w/check.py"

The archive flag adds retrospective checks specific to the saved failures
and service messages. Leave it off for new schedules.
