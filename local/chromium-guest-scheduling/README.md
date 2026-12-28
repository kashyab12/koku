# Guest CPU crossover in disconnected Chromium

Neither setting reproduced the readiness stalls. The 4-vCPU control
also had no failures, so these data cannot establish a fix or explain
the earlier stalls. Leave the launcher unchanged.

|Boot|vCPUs|Seed|Driver started|Title ready|Network / storage timeouts|Network restarts|DOM start|Bound|Complete|
|---|---|---|---|---|---|---|---|---|---|
|1|4|6283|3/3|3/3|0 / 0|0|3/3|3/3|3/3|
|2|2|6283|3/3|3/3|0 / 0|0|3/3|3/3|3/3|
|3|2|9174|3/3|3/3|0 / 0|0|3/3|3/3|3/3|
|4|4|9174|3/3|3/3|0 / 0|0|3/3|3/3|3/3|

Each setting completed 6/6 with no missing rows, unknowns or retries.
All 12 passed initial pixels and five audited keys with five trusted
keydown events. Each boot passed pin, plan and 13 controls. The original
worker hashes matched. No sampled OOM kills. No startup JSON trace
survived. Counts refer to explicit 15-second child termination and
network restart messages in captured logs. Role samples do not time
the handshake. DOM logging can lag the title.

Median launch took 9.537 s at four CPUs and 11.292 s at two. Two CPUs
were slower in five of six matched slots. Event 6283 took 30.021 s
versus 11.383 s, with no logged child timeout. The other five differences
ranged from −0.324 to +2.233 s. See table.txt for constructor, launch
and bind durations and summary.txt for the original diagnostics.
Two boot pairs, variable host contention and diagnostics overhead limit
interpretation. CPU count also changes visible parallelism. There is
no scheduler trace or direct measurement of run queue delays.

## Reproduction

From mako-driver c2cccf5660aeb2ca87a75c68ed7f42da282e3b28,
set w to the absolute extracted local/chromium-guest-scheduling path.
The main checkout advanced to 5b0554b during observation with unrelated
Calc additions. The stager checked original fixture digests before
changing slots, printing online CPUs and setting -smp. The only paired
file difference was session.sh. The archived session logs record
Chromium 156.0.8078.159, QEMU 7.2 and kernel 6.1.195.

Offline verification uses Python 3.13 with assertions and Pillow 13.0.0
on PATH and a private TMPDIR. check.sh uses the unmodified readiness
checker, including its archive-specific observations. It checks these
results only. Extract the slowest slot's screenshots into a new directory
with the third command.

    (cd "$w" && shasum -a 256 -c SHA256SUMS)
    sh "$w/check.sh" | diff - "$w/table.txt"
    python3 -B local/chromium-dialog-reliability/extract.py "$w/results/boot2/console" "$TMPDIR/frames"

For an independent experiment use a fresh private directory with only
run.sh, stage.py, plan.txt and slots.txt. Select two unused four-digit
seeds preserving the paired order. Export S as a separate empty scratch
directory. From the driver root with w pointing to the new directory run

    (cd "$w" && shasum -a 256 plan.txt slots.txt stage.py run.sh > frozen.sha256)
    sh "$w/run.sh"

The stock Docker dependency preparation downloads packages and pinned
inputs before disconnecting the disposable builder. Package versions
may drift. Guests are isolated ARM64 TCG Cortex-A72, 4096 MiB, no NIC,
display or shares. Original 1800 s session, 180 s slot and 120 s title
limits apply. Each slot has a new generated home. Keep all failures
and never resume an interrupted action. For new observations copy
local/chromium-form-readiness/check.py into the new directory and run
python3 -B "$w/check.py" without archive assumptions. Inspect raw logs
for any partial output. Exact 8 remains disabled.
