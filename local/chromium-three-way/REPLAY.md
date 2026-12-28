# Replay and independent replication

Work from the mako-driver root at e3c45dfb3bf112ca3edaffbe0def0d7ffb9b80ea.
Set w to the absolute path of this extracted folder. Use Python 3.13 with
Pillow 13.0.0 and assertions enabled. Export an empty private TMPDIR.

    set -eu
    (cd "$w" && shasum -a 256 -c SHA256SUMS)
    python3 -B "$w/check.py" | diff - "$w/summary.txt"
    python3 -B "$w/test.py" | diff - "$w/tests.txt"
    python3 -B local/chromium-dialog-reliability/extract.py "$w/results/boot1/console" "$TMPDIR/frames"

The first two Python commands work offline. They use the original validators
and stagers directly from that revision. The third extracts individual PNGs
and JSON from a console. The numbered frames are initial, End, x, Enter, y,
Escape. A separate proof image is not a substitute for any numbered frame.

## New trials only

Use a fresh private working folder for w with only plan.txt, run.sh, stage.py,
check.py and test.py. Predeclare **new** generated four-digit seeds in slots.txt
in the same order pattern. Set S to a separate empty absolute private scratch
directory and export it. Use a local Linux ARM64 Docker engine. Only initial
dependency setup requires network access. Package versions may drift. Inspect
the session logs. The checker requires this experiment's worker hashes.

    set -eu
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    (cd "$w" && shasum -a 256 plan.txt slots.txt stage.py run.sh > frozen.sha256)
    sh local/chromium-dialog-reliability/prepare.sh
    sh "$w/run.sh"
    python3 -B "$w/check.py" "$S"
    python3 -B "$w/test.py" "$S"

The original setup here used verification-start/prepare.sh for the same
Debian builder and fetched the two dialog-reliability/prepare.sh dependencies
separately. Both were copied after network disconnection. The commands above
combine those steps. The guest checks each precede the first trial.
Retain each boot's stage.txt, session.log and raw console. On interruption keep
all partial evidence, count all scheduled slots and report incompleteness
separately. The strict replay refuses incomplete boots. Never resume, backfill
or retry unknown actions. Discard the disposable builder and scratch.
