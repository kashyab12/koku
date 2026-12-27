# Firefox event scheduling study

Disposable Linux fixture at 9d74ea96b5e4169cb0d67d17f647fdc6bdae9544.
See report.md for results and plan.md for the frozen comparison. Only
stage.py applies schedule.diff and installs burst.h into the prior
firefox-guard-trace stage. No changes to production, worker, ABI, exact
command 8 support, launch, binding, task code or approval policy.

## Observation policy

One worker, one adapter session. Both arms timestamp every delivered web
callback before the existing filter. Even a filtered callback updates
activity. This does not classify any new event as safe. The serial arm
records the same schedule sites and returns immediately. The event arm
uses the last callback time plus twice the largest gap in the current
burst, clamped to 100–200 ms. A gap above 200 ms starts another burst.
Without callbacks or when that interval already elapsed it proceeds
immediately. Otherwise the private GLib context wakes on activity,
cancellation or the absolute boundary. Only a callback moves the quiet
boundary. Every wake runs the original guard. Errors propagate directly.
The 400 ms cap from site entry permits only the original observation,
even under churn. The existing adapter deadline takes precedence. A
busy callback, drain or OS descheduling can overshoot a requested wake.
The worker still checks the original command budget on return.

TREE schedules after begin_read and before clearing the previous focus
and choosing any new candidate. The existing upstream quiet test and
generation snapshot still apply. If the generation advances the worker
can discard the traversal as stale. Only the original bounded pre-RUN
read renewal exists. No scheduler runs between approval and input.
After dispatch each postcondition search schedules after the existing
hint requirement. Worker generation checks, match confirmation, fresh
identity, retirement and modal checks stay intact. No extra verification
attempt, reapproval of a failed RUN or input replay. A stale guard still
fails. This can neither anticipate the first event after silence nor
prevent changes during validation.

## Records

Read local/firefox-guard-trace/README.md for OBS G, E, overflow and
renewals. OBS arm follows OBS fresh. Both arms retain the original
mako row schema. Join by line position against schedule and trace blocks.
OBS S is printed in decision order at adapter close, after G and E.
Fields after S are one-based key, tree or verify, cumulative callback
counts on entry and exit, age at entry in microseconds (-1 for none),
last requested quiet span in microseconds, blocking context iterations,
elapsed microseconds, decision and adapter status. Elapsed includes
scheduling and guard work inside schedule_read, excludes common callback
bookkeeping, environment lookup and flushing. A wake need not mean a
notification. Counters index the E array. A zero wake quiet decision
means the burst had aged out. Control means the arm never waited here.
Silence needs no callback. Cap proceeds to observation, deadline fails,
guard propagates the error. Schedule overflow increments the original
sample overflow counter. No per-notice logging to disk during input.

## Recheck

From the pinned driver root after extracting this directory, with Python 3,
Pillow, Git, shasum and a new private TMPDIR:

    l=local/firefox-event-schedule
    (cd "$l" && shasum -a 256 -c frozen.sha256)
    python3 -B "$l/audit.py"
    python3 -B "$l/stage.py" "$TMPDIR/stage"
    (cd "$TMPDIR/stage" && shasum -a 256 -c "$OLDPWD/$l/staged.sha256")

test.sh runs in the disconnected ARM64 Debian builder at /work from the
staged sources. controls.c uses virtual time for silence, inactivity,
delayed signals, churn and deadline. It injects cancellation and document
removal through real GLib sources on a private context. Existing fake
adapter, renewal and worker controls cover approval, invalidation, failed
guards, unknown and no replay. tests.txt contains the output.

## Separate experiment only

Never resume a partial experiment or repeat an uncertain input. In private
scratch use the study scripts without results. Choose six unused values,
preserve the alternating schedule format, and freeze the new plan and
source hashes first. From the pinned root, set l to the scratch study.
Use ARM64 Docker and curl. Only base image, pinned smoke.py and Debian
dependency provisioning use network. Versions may drift. Source transfer
and tests follow network disconnection. The guest runs QEMU TCG with four
CPUs, 5120 MiB RAM, no network, mounts or desktop access.

    python3 -B "$l/run.py" "$TMPDIR/new-run"
    python3 -B local/firefox-guard-trace/collect.py "$TMPDIR/new-run" "$l/results"
    python3 -B "$l/audit.py"

The launcher rejects archived values. Keep raw console and setup logs
private. Collection checks COMPLETE and equality with the guest serial
output before storing proof PNGs by SHA256.
