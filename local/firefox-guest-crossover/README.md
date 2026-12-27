# Firefox guest crossover

Use the public driver at 40c1f2f04d08e72d4ca74618882d13225e4d99a7.
The plan digest in crossover.py fixes both schedules. Only the trial
list changes from local/firefox-dialog-witness. The prior control is
archived there. This run uses two fresh native boots and no control boot.
Every slot has its own home, browser profile, driver, Xvfb and bus.
Each boot has a new RAM root, no NIC, no host mounts and no display.
The existing scope and discarded-read policy applies to Mako only.
An unknown outcome ends the row. No additional keys or retries.
General exact 8 remains disabled.

## Offline verification

From driver root with Python 3.10+ and Pillow, set w to the absolute
path of this extracted directory in private scratch.

    (cd "$w" && shasum -a 256 -c frozen.sha256)
    python3 -B local/firefox-dialog-witness/verify_stage.py
    python3 -B local/firefox-dialog-witness/test.py
    python3 -B "$w/test.py"
    python3 -B "$w/report.py" | diff - "$w/summary.txt"

The original collector compares each guest's raw serial stream with
both extracts and retains PNGs by SHA256. The reliability checker
verifies the schedule, steps, audit prefix, pixel states and fixture
slips. report.py replaces the pooled summary. Keys include guest, arm
and seed. The original witness decodes the ordered DOM records and
checks identity and accessible lifetime within one row only. Row and
trace hashes in summary.txt bind each archived observation to its slot
alongside the file manifest. The guest number comes from the boot's
file pair. Identical observations cannot establish provenance alone.

## Independent reproduction

Only for a separately authorized fresh experiment. Never resume or
repeat an attempted schedule. From driver root with ARM64 Docker, curl,
Git and Python, use a fresh scratch directory. The preparation step
downloads public dependencies. The builder disconnects before transfer
of the pinned CUA files or any staged sources. Package versions may drift.

    set -eu
    export S=$(mktemp -d)
    export TMPDIR="$S"
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    sh local/firefox-dialog-witness/prepare.sh
    sh "$w/run.sh"
    python3 -B local/firefox-reliability-set/collect.py "$S/native" "$S/results"
    python3 -B "$w/report.py" "$S/results" > "$S/summary.txt"

Keep the new evidence separately and remove owned scratch after review.

## Observations on Firefox ESR 153.9.0

The clean split in the prior witness did not recur. Both arms completed
8307 in both boots. The other three matched outcomes changed. Seed
selection was deliberate, pair position was fixed and each seed's arm
order changed with guest. These data cannot separate causes or support
a speed or reliability ranking.

|Guest|Mako first|Mako second|CUA first|CUA second|Both completed|CUA alone|Mako alone|Neither|
|---|---|---|---|---|---|---|---|---|
|0|1/2|1/2|2/2|2/2|9426, 8307|3681, 7253|none|none|
|1|2/2|1/2|1/2|2/2|3681, 8307, 7253|none|none|9426|

All rows reached bind and audited End. The four failures below ended
at the key step, before its audit. Line numbers refer to results/G.jsonl.
The other rows audited x, Enter, y and Escape. The guard was intact in
each exit image and every observed DOM sample.

|Guest, line|Arm, seed|Terminal verdict|DOM and independent failure pixels|
|---|---|---|---|
|0, 4|Mako 3681|x RUN unknown, cause stale, verified 0|End and x keydowns, xA3681 focused, edited and closed|
|0, 7|Mako 7253|x RUN stale, cause none, verified 0|Only End observed, A7253 focused, initial and closed|
|1, 1|CUA 9426|x press_key failed|Only End observed, A9426 focused, initial and closed|
|1, 2|Mako 9426|Enter RUN unknown, cause refused, verified 0|End, x and Enter observed, memo focused, edited and modal visible|

Neither unknown was retried or advanced. Missing keydowns cannot prove
non-delivery. In guest 1 the 9426 modal is visible in the failure PNG
whose digest starts 7c29f5f9. The prior witness had closed pixels and
open DOM on its unknown Enter. There is no common clock. In this run
the last verified AT-SPI scope before Enter was page entry 85, with
no verified opened scope. At teardown 85 yielded UnknownObject while
document 65 and frame 2 responded. Both failed Mako x steps had page
entry 85 rechecked and no Enter probe. CUA has no such scope probes.

Every completion met the full DOM continuity test. Mako also showed
the original DOM node with a different returned accessible and the
old path gone at teardown. Entry IDs before Enter, in review and after
return were 85/150/158 and 85/151/159 in guest 0 (9426, 8307), then
85/104/161, 85/151/159 and 85/104/161 in guest 1 (3681, 8307, 7253).
IDs are local to one bus. Only reads were discarded before send, six
in guest 0 and two in guest 1. See summary.txt for per-slot evidence
and results/G.txt for raw probes, witness tokens and proof digests.
