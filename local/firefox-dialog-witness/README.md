# Firefox dialog witness

On driver 2779a187501e58d81ea13efff125f522907a3285, Firefox ESR 153.9.0
returned focus to the exact original input under a different accessibility
path in all three completed Mako workflows. Firefox no longer resolved
the old accessible after return. This establishes a distinction in this
generated file only. A native caller cannot infer node equality from a
new path, equal text, a stable document accessible or pixels.

## Evidence

The predeclared order is in plan.md. Both arms completed 3/6. Only CUA
completed the first guest's pairs, only Mako the second guest's pairs.
This split and the small sample preclude a comparative reliability claim.
All six completions show the full DOM sequence. Only Mako has scope and
lifetime probes. The document web path ended in 65 and the frame in 2
in each of the following separate buses. Never compare IDs across rows.

| Mako seed | Entry before Enter | Modal entry | Entry after Escape | Old entry at teardown |
|---|---|---|---|---|
|3681|85|151|159|UnknownObject|
|7253|85|103|159|UnknownObject|
|4869|85|103|158|UnknownObject|
|9426|85|unverified|unreached|UnknownObject|

See results/1.txt, OBS scope, enter and after. For 3681 the witness
records Enter at sequence 9, memo focus at 11, Escape at 18, cancel at
19, original focus at 21 and close at 25. The original remained connected
and strictly equal to the selected node at every observation. The stable
anchor includes the same document, internal frame, scroll pane, panel and
frame IDs. UnknownObject is observed on the final probe, with document
and frame still responding. The traces cannot date the removal precisely.

Failures are retained. Mako 5714 timed out at bind, 8307 refused x as
stale after End, and 9426 ended unknown on Enter with stale cause.
For 9426 (results/0.jsonl line 5), the failure pixel inspection showed
closed while DOM events 9–14 show Enter, modal focus and open state.
These are separate observations without a common clock. No y, Escape
or replay followed. CUA 3681 failed Escape with ymemo visible and CUA
7253 and 4869 failed x with the initial A value. Those three failed
keys were absent from the collected keydowns. No inference of guaranteed
non-delivery. The guard stayed intact in all 12 exit observations.
Three Mako reads were discarded before send under the existing policy.

## How to read the patch

stage_witness.py stages local/firefox-reliability-set in a fresh directory.
It sets Firefox's content console stdout logging preference in the throwaway
profile and appends witness.js to the generated offline page. No extension,
new permissions, browser automation channel or network. The witness holds
actual object references, reads focus, values, connection, modal membership
and event targets, and writes base64 JSON to the existing browser log.
IDs use object equality within one closure. The trial shell exports FW1_
records after the task exits. The checker joins by slot and event order.
Logs and callbacks cost time, so zero observer effect is not established.
There are no new native waits or probes. Unobserved intervals and missing
trailing records remain limitations. No policy uses these records.
No changes to general exact 8, worker, input, deadlines or wire formats.

The separate control boot appends control.js without launching a driver.
It exercises the decoy, an identically labelled nested modal, both focus
returns and a cloned input replacing the original. In controls.txt the
clone is other7 at sequence 14, the original disconnected. The control
alone waits for its end marker. No control actions run in native rows.

## Verify offline

From driver root with Python 3.10+ and Pillow, extract only into a
private scratch workspace. The scripts can also live outside the root.
Set w to the absolute extracted local/firefox-dialog-witness directory.

    (cd "$w" && shasum -a 256 -c frozen.sha256)
    python3 -B "$w/verify_stage.py"
    python3 -B "$w/test.py"
    python3 -B "$w/audit.py" | diff - "$w/summary.txt"

audit.py uses the original reliability checker with the frozen order.
It checks the independent desktop-matrix inspector against all 51 unique
PNGs, hash references, step prefixes and verdicts. The last 12 JSON
lines in summary.txt join outcomes and events. False joint means joint
evidence is absent. It does not establish a replacement.

## Independent reproduction

Only for a newly authorized experiment in new scratch. Never resume a
partial schedule. Use the same driver revision, ARM64 Docker, Git, curl
and Python. The stock Debian builder needs downloads before disconnect.
Only after disconnection are pinned files and staged sources transferred.
Each guest is disposable ARM64 TCG with no NIC or host mounts. Package
versions may drift. Run from driver root with w as above.

    set -eu
    export S=$(mktemp -d)
    export TMPDIR="$S"
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    sh "$w/prepare.sh"
    sh "$w/run.sh" control
    mkdir "$S/check"
    cp "$S/control/0.txt" "$S/check/controls.txt"
    cp "$S/control/0.jsonl" "$S/check/controls.jsonl"
    PYTHONPATH="$w" python3 -B -c 'from audit import *; controls(Path(sys.argv[1]))' "$S/check"
    sh "$w/run.sh" native
    python3 -B local/firefox-reliability-set/collect.py "$S/native" "$S/check/results"
    PYTHONPATH="$w" python3 -B -c 'from audit import *; main(Path(sys.argv[1]))' "$S/check"

Keep results separately and clean the scratch directory after review.
The regression tests target the archived sample. New runs may differ.
No other platform, user application or production validation.
