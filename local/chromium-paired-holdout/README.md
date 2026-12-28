# Paired Chromium order form holdout

At driver 53f13083f9abebe47816a79a146c7514a8381f46, the one-read Mako
base completed 6/8 and CUA completed 8/8. Both completed six pairs.
CUA alone completed 5927 and 2379, one on each boot, both CUA first.
No pair finished only on Mako or failed on both. All 16 slots produced
rows, DOM logs and pixel evidence. No replacements or missing observations.

|Arm and observation|End|x|Enter|y|Escape|
|---|---:|---:|---:|---:|---:|
|Mako attempts and trusted keydowns|8|6|6|6|6|
|Mako acknowledgments and passed pixel audits|6|6|6|6|6|
|CUA attempts, trusted keydowns, acknowledgments and passed pixel audits|8|8|8|8|8|

Both failures were the first End RUN, receipt [3,-2,-3,0,4].
Each send returned 1. The postcondition probe and checked result were
both stale (-3), exit marker 103. Zero verified steps, unknown outcome.
Each page recorded trusted End, then the A reference, rows 99992–100000
and keyup. Failure pixels show the same transition with B intact and
dialog closed. Neither attempted x. This locates the stop at verification
without establishing which change caused it. No unknown was replayed.

Only 3846 renewed. A generation change from 3 to 4 preceded send.
The first plan was discarded with zero send entry and zero X requests.
One TREE returned generation 4. The new RUN verified End and the form
completed. No other renewal or additional renewal read occurred.

## Comparison and limits

slots.txt and the launch scripts were hashed before launch. Each of two
disconnected Linux ARM64 TCG boots ran four adjacent pairs with two
starts per arm. Each slot got a new home, browser profile, Xvfb display
and bus. Chromium 156.0.8078.159 ran the same generated long form.
The runners use their original action policies. Mako uses cold binding,
ordinary stale TREE handling and the frozen renewal-workflow base.
CUA uses dialog-reliability foreground press_key with the pinned
0.86.1-nightly.20261225.51723782266 binary. The dialog session block
checks both the binary archive and smoke client SHA256 before extraction
on each boot. Neither a control page nor induced drift ran in the trials.
Only session packaging and trial routing differ from the base fixture.
No changes to exact 8, ABI, wire, installed driver or defaults.

An acknowledgment means a verified Mako receipt or a non-error CUA
response. The tree matcher found 32/32 expected Mako values and 0/40
CUA values. CUA uses the foreground window and does not require a tree
match. Its internal sends are opaque. The comparison measures completion
of this application task under each policy. It cannot establish equivalent
target guarantees, business record identity, timing or general reliability.

check.py calls the original arm validators and applies common DOM checks.
Completed slots require the initial and five audited frames, trusted keys,
original connected fields, intact B, the final nine orders, edited xA
reference, ymemo, closed dialog and restored page focus. Events are
decoded after teardown. Frames and events have no synchronized clock.
A success proof.png shows the open edited modal. Frame 5 shows return.
A failure proof.png is a postmortem, never a successful step audit.
summary.txt uses action order above. Missing rows count against scheduled
slots. Corrupt logs or missing required frames invalidate verification.

## Offline reproduction

From the pinned driver root with Python 3.13, Pillow 13 and assertions
enabled, use a private temporary directory for TMPDIR.

    w=local/chromium-paired-holdout
    (cd "$w" && shasum -a 256 -c SHA256SUMS)
    python3 -B "$w/check.py" | diff - "$w/summary.txt"
    python3 -B "$w/test.py" | diff - "$w/tests.txt"
    python3 -B local/chromium-dialog-reliability/extract.py "$w/results/boot1/console" "$TMPDIR/frames1"

The two original consoles include every PNG. The base files extract with
a base prefix. The checker temporarily renames them for the cold validator.
The tests mutate evidence in memory and compare staged runners offline.

## Independent new experiment

Use an empty private S, exported, and a scratch copy of this folder as w.
Predeclare fresh paired seeds in its slots.txt, update frozen.sha256 there
and keep both failed and completed logs. Never resume a partial run.
Only dependency preparation needs network. The builder disconnects before
receiving source. The guests have no NIC, shared mount or host display.

    set -eu
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    sh local/chromium-dialog-reliability/prepare.sh
    sh "$w/run.sh"
    python3 -B "$w/check.py" "$S"
    python3 -B local/chromium-renewal-workflow/test.py "$S/boot1/fixture" | diff - local/chromium-renewal-workflow/tests.txt

Debian packages may change. Session logs record versions. The original
tar transfer warned about ignored macOS provenance metadata.
