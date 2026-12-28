# Chromium long form, split startup and open

Public driver 468ac0919268d57e6a6c71f8a0e7c6d00da13b15. Disposable Linux ARM64
QEMU TCG guest, no NIC or mounts from outside. Chromium 156.0.8078.159-1~deb12u1,
linux-image-cloud-arm64 6.1.195-1, qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3.
All rows use generated orders in new profiles, Xvfb displays and D-Bus sessions.
The two orders of execution each have one matched seed. All slots share one boot.

## Findings

All six windows met the live PID and title predicate. Both arms bound 2/2
and completed 1/2. Keep the experiment private to staging. There is no
demonstrated reliability gain from moving bus setup to startup.

|Seed and arm|Launch ms|Startup ms|Bind ms|Startup + bind ms|Total ms|Outcome|
|---|---:|---:|---:|---:|---:|---|
|3467 cold|8742|97|212|309|12719|End stale|
|3467 early|9578|302|245|547|13532|End stale|
|6218 early|8506|310|126|436|38549|Complete|
|6218 cold|21396|147|551|698|51184|Complete|

Cold transport cost 66 and 140 ms. Early transport cost 220 and 216 ms.
Early setup ran before Chromium could activate the bus itself. The timing
difference cannot be assigned solely to this change. On 6218, X11 binding
alone took 235 ms cold and 58 ms early. The launch disparity also suggests
substantial variation. The next diagnostic should split X11 discovery from
ownership revalidation and capture initialization while retaining all checks.
Neither historical launch failure nor late open reproduced. These fresh rows
cannot locate the prior failures or establish a speedup.

On 3467 both send calls returned stale (-3, worker exit 151), with zero
verified steps and no observed keydown. Both stopped there. On 6218 each
arm verified all five actions. Six screen states per arm and the page witness
confirmed the final order range, xA6218, unchanged B6218, the focused ymemo
and return to the page. See results/early-6218-frame-4.png and frame 5.

Wrong title 7342 used the correct PID and a nonexistent title. Live top
returned unmet before X11 binding. Cancel 8631 sent cancellation immediately
after OPEN. Raw open succeeded, checked open was cancelled (-5), elapsed
sentinel -1. Both clients retained binding zero with no verified steps,
attempts, send calls or observed keydowns. This tests title mismatch and
one cancellation race. It does not cover duplicate windows or every timing.

## Intervention

Both staged workers link the same Linux adapter objects into the executable,
resolve the existing API in that image and signal startup through a private
inherited descriptor before the client launches Chromium. Cold retains open_bus
inside md_open. Early (also wrong and cancel) prepares one private accessibility
connection in worker startup. This includes the session connection and GetAddress.
The readiness byte signals completion of setup even on failure. Failed or closed
preparation fails closed at open. No reconnection, second bind or cross-session
reuse. The unclaimed connection closes at exit. This only tests a stable private
bus. Production bus rollover, startup hangs and multi-bind lifecycle are untested.
The experiment does not create a public entry point or change the command wire.

The original worker reader starts after setup. There is no pending OPEN during
setup. Request cancellation and budget accounting after submission are unchanged.
Startup is synchronous here and cannot be cancelled via a request. Bind includes
live registry enumeration, PID verification, owner watch and signal subscription,
two event registrations, fresh role/state/name checks, X11 lookup and first
observation. The original 1000 ms worker check can discard late success. Do not
infer a hard wall-clock limit on a blocking adapter call. No exact command 8.

## Reading the evidence

summary.txt uses guest microseconds except the final field of each details
string, which is worker elapsed milliseconds (-1 on cancellation). Each string
gives operation, raw and checked status and elapsed sample. Results contain
steps_us and total_us through teardown including trace flush. Workflow starts
after startup, launch and initial pixels. launch_checks counts active-window
predicate observations, not time in each state. The PID bucket includes missing
properties. No access to page records during decisions.

spans stores [name, monotonic start us, duration us, result] in completion order.
Transport includes GetAddress. Locate includes registry and PID RPCs. Subscribe
includes both RegisterEvent calls. Top includes application children and
overlapping role, state and name calls. Xbind measures the complete X11 path.
RPC results are reply presence, phase results are native statuses except
transport and xbind (pointer present). Never add nested or overlapping durations.
counts records total traced spans. Only the first 512 per process are retained,
enough for binding but not full workflow attribution. No object names or payloads.
Recording, emulation and host scheduling can affect timing.

The long form and page witness come from local/chromium-dialog-reliability.
End changes the mounted order range, followed on success by x, Enter, y, Escape.
The harness allows stale TREE reads only. An action stops on any failed receipt.
Frame checks use the existing reference glyphs and guard, focus and list stripe.
The independent console witness checks object identity and trusted events after
teardown. Neither proves continuity of the business record. A dispatch entry is
a send return code, not proof of input. Historical 9285 remains unknown.

## Verify and reproduce

From the pinned driver root with Python 3.10+, Pillow and assertions enabled,
set w to this directory's absolute path. The test suite checks archived rows.

    (cd "$w" && shasum -a 256 -c SHA256SUMS)
    python3 -B "$w/check.py" | diff - "$w/summary.txt"
    python3 -B "$w/test.py"

For an independent run only, use local ARM64 Docker with room for a 4 GiB
guest and initramfs. Stock Debian packages float. prepare.sh installs packages
before disconnecting the empty builder. Only then does run.sh stage selected
sources. Never resume a partial run. Retain failures and the console if a slot
is missing. Use an empty disposable scratch directory and remove it after review.

    set -eu
    export S=$(mktemp -d)
    trap 'if test -f "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")" >/dev/null; fi' EXIT
    sh "$w/prepare.sh"
    sh "$w/run.sh"
    python3 -B "$w/check.py" "$S/results"
