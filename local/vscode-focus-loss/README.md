# Missing editor after x in VS Code

Disposable experiment on 986a9ab2bb4ee2ac16ae8503b3dfdfb243e15ebb.
PLAN.md records the two decisions before their respective guest boots.
Each line in first.jsonl or second.jsonl has a matching screenshot by
boot name and one-based index. The txt files retain asset checks,
versions and guest test markers. The guest has no network device,
mount from the host or global input. Debian setup and downloads happen
before isolation. ARM64 TCG, pinned VS Code, separate Xvfb, bus, home
and profile per trial. No shipped edits. Exact command 8 stays disabled.

## Reading the evidence

The underlying large-save fixture walks visible AT-SPI descendants.
After x only, fault() suppresses a completed singleton result when the
same proxy still has the complete dirty page and expected states.
post_x reports actual counts before suppression. scans reports what
the existing decision saw. Missing children or GLib errors consume a
slot without a complete result. The control completed in slot 2 with
one recorded audit error. This does not establish a natural zero.

Transfer suppresses one result and sends Ctrl+F once to the guest's
focused VS Code X window using checked non-propagating events. A
separate walk saw the Find entry focused and editable in the same
process, old editor unfocused, page intact, title still dirty. The
existing pin veto then stopped the next scan. See first-4.png. The
controller is separate from driver commands. No simulated change to
the pin, its states or native observations. Competing nodes and
identical replacement are unit cases only. These observations share
AT-SPI, cannot exclude path reuse or races, and do not measure the
frequency of spontaneous focus loss.

verified records titles from X properties and page lengths after full
page equality and first-line checks. The worker independently checks
the focused page. emit includes the native chord immediately before
the press/release pair. send and outcome record dispatch and
verification. A call alone does not imply delivery. disk compares
every byte against the 1,935,061-byte original or that file prefixed
by x, and all 1,935,076 sibling bytes. Both negative profiles stopped
after one verified x with disk unchanged. On-chain invalidations after
emission remain visible. No guard, deadline or retry policy changed.

## Reproduction

From the pinned driver root with Python 3.11+, patch, curl, tar and
Docker supporting ARM64, follow local/desktop-matrix prerequisites.
Use an empty disposable output directory for OUT. The measured boots
reused one disconnected builder and downloads, replacing trials.sh
and rebuilding the guest. The wrapper starts an independent builder
per boot. Its staged tar inputs were compared byte for byte with both
measured sets and the shell parsed. No timing equivalence assumed.

    p=local/vscode-focus-loss
    python3 -B "$p/test.py"
    python3 -B "$p/check.py" "$p/first.jsonl" "$p/second.jsonl"
    python3 -B "$p/loss.py" first >"$OUT/first.jsonl" 2>"$OUT/first.log"
    python3 -B "$p/loss.py" second >"$OUT/second.jsonl" 2>"$OUT/second.log"
    python3 -B "$p/check.py" "$OUT/first.jsonl" "$OUT/second.jsonl"

The logs delimit base64 PNGs with PROOF and PROOFEND. Keep incomplete
or stale attempts. Timing may lead to earlier refusals on other runs.
The checker requires all six rows and at least one verified recovery.

## Outcomes on 2026-12-27

| Boot and row | Profile | Workflow seconds | Result |
|---|---|---:|---|
| 1.1 | Control | 54.485 | One verified Save |
| 1.2 | Once | 10.637 | Stale before x emission, unchanged disk |
| 1.3 | Exhaust | 32.268 | Three suppressed singletons, focus count veto |
| 1.4 | Transfer | 36.232 | Find focused, dirty pin veto |
| 2.1 | Once | 47.427 | Recovered in slot two, one verified Save |
| 2.2 | Once | 47.598 | Recovered in slot two, one verified Save |

Both recoveries completed a new traversal and passed a further audit
before Save and a final one after. All successful rows ended with
1,935,062 target bytes. All six protected the sibling. No reason to
alter the bounded policy surfaced. No production recommendation.
A local test helper initially collided with the upstream run module
before staging and was renamed loss.py. Both boots completed, with
no guest setup failures. Twelve unit tests passed after the rename.
