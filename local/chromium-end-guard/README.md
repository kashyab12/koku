# Chromium End guard

Fixture only, public driver f022d6878b30ec7d9ff775771e85e4967d53badc.
Two disposable Linux ARM64 guests, cold startup only. Each slot ran the
generated 100,000-order form with its own profile, D-Bus session and Xvfb.
No network in either guest. Chromium 156.0.8078.159-1~deb12u1, cloud kernel
6.1.195-1, qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3, TCG. Nothing here
changes the installed worker, protocol, ABI, defaults or exact binding.
The fixture never issues command 8.

All eight cold slots bound. Three finished the five-key sequence with
matching DOM and pixel evidence. Four stopped before emitting End and
one remained unknown after emission. All failures are included.

| Guest | Seed | Outcome |
|---|---|---|
| First | 3467 | End stale before emission |
| First | 6218 | End unknown during verification |
| First | 3705 | Complete |
| First | 5826 | End stale before emission |
| Detail | 4612 | Complete |
| Detail | 7531 | End stale before emission |
| Detail | 8124 | End stale before emission |
| Detail | 2649 | Complete |

The complete rows verified End, x, Enter, y and Escape with five trusted
keydown events and six audited states each. The target changed from
Z plus the seed to A plus the seed and then xA plus the seed. The decoy
remained B plus the seed. The focused dialog field changed to ymemo and
Escape returned focus to the page. See results/first/cold-3705-frame-4.png
and frame 5. The first guest recorded 1254 spans for 3467 but kept only
512. The independent event trace retained the causal comparison.

## Why End stopped

In fresh runs 3467 and 5826 the request and positive focused-textbox
observation both carried generation 3. During the pre-dispatch check for
the *absence* of the postcondition, AT-SPI delivered one PropertyChange
with detail accessible-name. Its source path differed from the validated
textbox and all eight of its traversed ancestors below the bound window.
That event advanced the session to 4. The worker still passed the caller's
3 into md_send. It entered at 4 and the first guard compared 3 against 4
after draining. The failed predicate was gen && gen != s->generation.
Neither call got as far as top revalidation or an X11 emission. The worker
returned stale at instrumented exit 151 with zero verified steps. Neither
page saw a keydown and both screens retained the initial state.

See platform/linux/driver.c lines 542–544 (event), 594 (comparison),
1195 (begin_read), 1709 (focus generation), 1728 onward (md_send), and
platform/linux/x11.c lines 329 and 284 (final key guard and emission).
engine/worker.cpp lines 137–150 issue the two probes and send. The earlier
binding study did not record these fields. This reproduces its signature
but cannot identify the historical event or prove no historical emission.

Fresh 6218 emitted both requests, returned native OK and then failed the
verification probe with stale at worker exit 103. One trusted End and the
new list stripe and value are visible. The receipt stays unknown with
zero verified steps. Nothing was sent again. Earlier 9285 stays unknown.

## Decision

7531 and 8124 reproduced the same mismatch with SOURCE 0 0 -1 -1 -1. This rules
out equality with the bound window and the application root as well as
the captured focus chain in both runs. The event source was absent from
the bounded positive sample. Its role, parent, prior identity and relevance
to uniqueness remain unknown. As a positive control, 4612 recorded both
text changes on the focused entry itself at distance zero after End.

No behavioral repair. Filtering that signal could hide a change to a
competing selector or an object outside the sampled subtree. Accepting
a different generation would violate the supplied observation. A longer
startup delay or an extra probe to shift timing would only move the race.
A future experiment could query the unmatched source and parent chain
after a terminal stale receipt on a separate diagnostic connection. Even
a live role at that point would not establish identity at event time.

Checks in test.py exercise the archived observations and corrupt copies
to test the auditor. The replacement, focus, trust, cancellation and
comparison mutations do not inject live faults into the adapter. There
is no proposed new send path. The unknown case is an actual guest result.
The original 1000 ms open, 5000 ms TREE and 20000 ms RUN budgets, stale
TREE handling and worker identity checks are unchanged. No retry of RUN.

## Evidence format

Staging composes the existing cold bind fixture. The worker marks pre,
post and identity, then the adapter marks entry, top, before-x, x-validate
and key. The first cohort flushes just after mw_send. The detail cohort
also retains events through verification on a successful send and flushes
at step exit. Each step keeps the first 16 event records and counts all
events even after the independent 512-span RPC buffer fills. No raw paths,
window names or field contents in guard records. Each guard line gives

    GUARD requested validated entry compared depth phase failed emits events

Validated is the generation saved after matching the positive predicate.
Compared is the last nonzero-generation guard comparison. Depth counts
the focus path and nodes below the bound window, excluding the window.
Phase records the last checkpoint. A dash indicates no tagged guard
failure. Emits counts entries immediately before xcb_send_event_checked,
including press and release. It cannot certify acceptance or delivery.

    CHANGE generation phase signal detail flag distance
    SOURCE window root role web showing

Distance zero is the focused path, one its immediate parent, and -1
means outside that path through the last ancestor below the bound window.
Comparison uses exact paths on the watched application bus owner. SOURCE
is present only in detail. The first two fields match bound window and
application root directly. The others describe the last match in up to
256 inspected nodes of the positive traversal, using numeric AT-SPI role,
document-web ancestry and SHOWING state. -1 means unclassified. The trace
uses the existing traversal and does not fetch additional metadata.

The page witness records object continuity and trusted input independently
of the driver. The pixel checks compare glyphs to reference slips, the
focus outline, list stripe and modal. The two checks run offline against
each complete row. Partial rows retain all frames, receipts and the last
screen. The page is a generated fixture and cannot prove record continuity
in an arbitrary application. No inference about speed.

## Reproduction

From the pinned driver root, use Python 3.10+ with Pillow and assertions
enabled. For the archived evidence run

    w=$PWD/local/chromium-end-guard
    (cd "$w" && shasum -a 256 -c SHA256SUMS)
    python3 -B "$w/check.py" | diff - "$w/summary.txt"
    python3 -B "$w/test.py"

For fresh independent trials only, use local Linux ARM64 Docker with room
for a 4 GiB guest plus initramfs. The existing prepare script provisions
a stock builder and disconnects it before any source is staged. Packages
float. Boot once per cohort. Never resume a partial run. Preserve failed
slots and the console if extraction fails. Remove owned scratch after review.

    set -eu
    w=$PWD/local/chromium-end-guard
    export S=$(mktemp -d)
    root=$S
    trap 'if test -f "$root/build/owned"; then docker rm -f "$(cat "$root/build/owned")" >/dev/null; fi' EXIT
    sh local/chromium-bind-reliability/prepare.sh
    sh "$w/run.sh"
    mkdir -p "$root/detail/build" "$root/evidence"
    mv "$root/results" "$root/evidence/first"
    cp "$root/build/owned" "$root/detail/build/"
    S="$root/detail" sh "$w/run.sh" detail
    mv "$root/detail/results" "$root/evidence/detail"
    python3 -B "$w/check.py" "$root/evidence"
