# Form readiness in disconnected Chromium ARM64 guests

Both fresh title stalls showed a child connection timeout. Chromium
child_thread_impl.cc:931 logged termination after 15 seconds without
a connection for both network and storage processes. This is an internal
child connection. It says nothing about internet access. C++20 guest
samples identify the emitting PIDs. Base 4062 network/storage 235/254
were followed by 366/365 and event 4062 796/816 by 933/921 before timeout.

|Slot|First renderer sandbox|URL scan|Network termination|Storage termination|File loader start|Network restart log|First context|DOM start|Launch result|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|base 4062|33838|34707|38209|38485|41254|42708|–|–|timeout 120464|
|event 4062|30700|31052|32709|33456|37808|40016|–|–|timeout 120606|
|CUA 4062|25567|25995|–|–|30506|–|35329|41022|ready 40398|
|CUA 7951|19419|20063|–|–|24936|–|27731|31996|ready 31763|
|event 7951|20729|20783|–|–|25694|–|27562|30682|ready 29780|
|base 7951|19611|19958|–|–|23981|–|26516|30773|ready 30160|

Milliseconds from guest spawn UTC for browser messages. Launch is the
original monotonic step duration. Probe offsets use steady time. Console
logging can lag the title. Dashes indicate no matching log. Two renderers
logged sandbox activation per slot. Script contexts lack URL attribution.
All four ready rows logged the original form witness start and pageshow.
Neither stalled row showed a context creation, DOM event or title beyond
the orders.html path. Matching active PIDs appeared at 39107 and 37206 ms.
Neither reached binding or input.

FileURLLoader::Start proves only that loading began. No requested startup
trace JSON survived in any slot. There is no direct commit observation.
The service timeouts are explicit. Why they missed their connections,
whether that prevented commit or a common delay explains both remain
open. Both stalls clustered on boot one. Extra diagnostics can perturb
timing. No sampled OOM kills. The window-startup archive replay matched
its summary. Those two 3726 stalls share the restart symptom but lack
child termination reasons and navigation records. Their cause remains
unproven. No demonstrated fixture defect justified a correction trial.

All six constructors returned. All four ready slots passed initial pixels
and binding. Both CUA slots and base 7951 completed six frames and five
trusted keys. Event 7951 stopped on x after End. Only End had an ack
and pixel audit. The DOM recorded trusted x and value xA7951. The RUN
timeout stays unknown. No retries. Both boots passed pin, plan and 13
controls. Worker hashes and original DOM and pixel checks passed for the
recorded outcomes. Exact 8 stays disabled. No policy or deadline changes.

## Replay

From mako-driver a8868f3f168ac080b997d39e1861bb569d26cb9d with w the
absolute extracted directory, private TMPDIR, Python 3.13, Pillow 13.0.0
and assertions. Checkout 496035a had unrelated additions. Staging checked
three-way hashes. Tar ignored provenance metadata. The wait shell lacked
uv after both boot exits were zero. Offline verification ran separately.

    (cd "$w" && shasum -a 256 -c SHA256SUMS)
    python3 -B "$w/check.py" --archive | diff - "$w/summary.txt"
    python3 -B local/chromium-window-startup/check.py --archive | diff - local/chromium-window-startup/summary.txt
    python3 -B local/chromium-dialog-reliability/extract.py "$w/results/boot2/console" "$TMPDIR/frames"

Pass an empty directory before --archive to extract full gzip task logs
from LOG_GZIP blocks. ROLE shows sampled changes at existing probe calls
every two seconds or phase boundaries. Read the first token after PID
as role. Chromium sometimes appends flattened arguments. main? means no
role readable, including teardown. A missing sample cannot prove exit.

## Independent observation

Use an empty private w with stage.py, run.sh, events.py, probe.cpp,
plan.txt, slots.txt and check.py. Choose two new four-digit seeds,
one triplet per line before freezing. Export S as a separate empty private
scratch directory. Stock dependency preparation downloads inputs before
disconnecting the disposable builder. Package versions can drift. Only
run trials disconnected under QEMU TCG without NIC, host display or
shares. Preserve interruptions and never resume an unknown action.
Remove the owned disposable builder on exit using its recorded ID.

    set -eu
    (cd "$w" && shasum -a 256 plan.txt slots.txt probe.cpp stage.py events.py run.sh > frozen.sha256)
    sh local/chromium-dialog-reliability/prepare.sh
    sh "$w/run.sh"
    python3 -B "$w/check.py"
