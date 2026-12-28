# First Chromium verification after End

Event completed 8/8 and base 7/8. Seven pairs completed on both arms.
The only discordant pair was 9185 on boot 2, event first. One pair
cannot establish a general reliability improvement. No timing inference.

Base 9185 delivered trusted End. The page changed to A9185 and the final
nine orders before keyup. The first postcondition returned stale, raw
and checked -3, exit 103. Receipt [3,-2,-3,0,4] was unknown with zero
verified steps. There was no replay or x attempt. Event 9185 woke at
generation 6 above floor 4 and completed all five steps. Both logged
21 changes on End. The first two were text delete and insert. Neither
the cause of the stale result nor a saved traversal can be inferred.

All 16 slots produced rows, DOM and pixels. Event observed an increase
on 8/8 dispatched Ends, including 5962 at just one beyond the floor.
No live fallback, cancellation or error at that wait. Each guest passed
all 13 scripted scenarios. Base renewed before delivery on 6148, 4619
and 5962, event only on 6148. Each discard had zero send entries and
one renewal TREE. See summary.txt for every receipt and key count.

## Scope and mechanism

Private generated order fixture only, driver dd7e911e1800bf47669246b5e7ff79ab9d1480ba.
The earlier local/chromium-paired-holdout result stands separately at
6/8 Mako and 8/8 CUA. Mako stopped after trusted End on 5927 and 2379
with stale postcondition checks and unknown outcomes. No old slot was
rerun or replaced. The new comparison uses two Mako workers.

The original worker starts verify with observe after zero. That drains
pending events but can start a traversal before the page responds.
In platform/linux/x11.c, x_send already increments generation once on
successful dispatch. md_wait in platform/linux/driver.c returns on a
strict increase after guard, driving the GLib context as needed. The
bridge validates identity on success. A wait after the pre-send number
alone could accept the send increment. The event worker uses the same
observe after pre-send plus one, without sampling a later baseline that
might skip queued changes. This applies only after one successful
single-step End send. An unrelated event also wakes it. No event proves
delivery, focus, identity, list stability or a matching selector.

The first wait can use only what remains above the existing five-second
native begin_read budget shared by both traversal attempts. With less,
the wait is nonblocking. A wait timeout falls through to fresh immediate
observation under the original RUN budget. Expiry or cancellation still
stops verification. Reserving a probe budget can still defer a silent
success until late in the request. There is no added quiet interval,
timeout adjustment to RUN or native reads, event filtering, extra scan
retry or new stale handling. Each positive probe still needs an unchanged
generation. The one original certified pre-send plan discard remains
possible. Neither arm enables the extra renewal read or exact 8.
No changes to shipped code, protocols, defaults or public interfaces.

## Evidence

The two boots use the same disconnected ARM64 TCG recipe, Chromium
156.0.8078.159 and generated page. Each has four adjacent pairs with
two starts per arm. Each slot has a fresh home, browser, Xvfb and bus.
frozen.sha256 records scripts and schedule fixed before launch. The
base worker builds from the unchanged renewal-workflow sources. The
same build script separately compiles event.cpp in the disposable
builder. Both share the same native objects. worker.patch shows the
delta against that staged base. No induced faults ran in normal slots.

check.py reuses the renewal validator and original paired DOM checks.
Every completion requires initial and five audited frames, trusted
End, x, Enter, y and Escape, original connected fields, intact B,
orders 99992–100000, xA reference, ymemo, closed dialog and page focus.
Frames and DOM events lack a synchronized clock. Frame 4 shows the
edited modal and frame 5 the return. A failure proof is postmortem only.
Summary wake triples are dispatch floor, observe status, latest worker
generation. The original GUARD log keeps at most 16 changes per step.
A change can be queued or arrive during the wait. These logs do not
establish whether the native loop blocked or how many internal scans
ran. Branch counts refer to worker observations.

controls.cpp exercises staged run_steps against scripted bridge replies
inside each guest, including missing and unrelated events, cancellation,
expiry, no delivery, uncertain dispatch, stale probe, lost authority,
nonadvancing generation, low budget, another key and late probe. These
are deterministic worker controls, not live cancellation or suppressed
browser events. Both consoles contain the full controls and PNGs.
test.py checks staging and rejects 16 mutations of successful evidence.

## Offline replay

From the pinned driver root, use Python 3.13 with Pillow 13, assertions
enabled, and private empty TMPDIR. Set w to this extracted folder.

    (cd "$w" && shasum -a 256 -c SHA256SUMS)
    python3 -B "$w/check.py" | diff - "$w/summary.txt"
    python3 -B "$w/test.py" | diff - "$w/tests.txt"
    python3 -B local/chromium-dialog-reliability/extract.py "$w/results/boot1/console" "$TMPDIR/frames1"
    python3 -B local/chromium-paired-holdout/check.py | diff - local/chromium-paired-holdout/summary.txt

## Independent fresh trial

Use a fresh copy of this fixture folder as w, export an empty absolute
private S, and predeclare new paired seeds in slots.txt. Keep every
outcome. Never resume or repeat a partial trial. Only dependency setup
uses networking. The disposable Debian builder disconnects before
receiving code. Guests have no NIC, host display or shared mounts.
Package versions can drift. Inspect session.log for each boot.

    set -eu
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    (cd "$w" && shasum -a 256 stage.py run.sh prepare.sh controls.cpp slots.txt > frozen.sha256)
    sh "$w/prepare.sh"
    sh "$w/run.sh"
    python3 -B "$w/check.py" "$S"
