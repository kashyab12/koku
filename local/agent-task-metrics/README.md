# Complete Pluma task pilot

Baseline 7f13555fe3006fa262dc2f18aa00b325d2fc559c on shared Linux arm64 Docker.
[Measurements](RESULTS.md) are nearest ranks over six independent fresh
desktops per arm per mode. p95 is the maximum. [Raw attempts](raw.jsonl)
include every scheduled row. No sustained 10× result. No production changes.

Both arms verified 12/12 sessions, 72/72 keys each. Each edited the same order,
saved, made a second edit, saved again and reopened it. Script p50 was
1.874 s Mako vs 1.624 s CUA. With offline inference it was 3.896 vs 3.693 s.
The script gate's 1.113× mean ratio includes a 2.232 s first CUA startup
(other CUA starts in that block took 58–62 ms). The shadow ratio was 0.987×.
We kept the outlier. One balanced block per mode, shared load, no negative
control campaign. Separate configurations ran sequentially, script first.

## What could get faster

Mako's existing two-burst wait consumed 1.085 s median scripted, inside
1.166 s observation. Removing all other observation work alone would save
little. Each session had two read retries on Mako and zero on CUA. No key
retries. Saving wait time safely requires handling late changes through the
last save. This benchmark retains the existing rules. Mako driver task CPU
was 90 ms median vs 220 ms CUA, with 17,842 vs 565,149 pipe bytes median.

For a driver-only change keeping the other serial segments fixed at measured
costs, sum policy startup, app launch and reopen, script planning, tokenizer,
optional inference, fresh preflight and post-action checks in each row.
Even dropping all other work gives Mako minima of 510.467 ms scripted and
2507.820 ms with inference. A tenth of the corresponding CUA means is
207.960 and 385.622 ms. These are conditional floors for this experiment.
Changes to launch reuse, audit design, overlap or inference invalidate them.
They say nothing about steady-state driver throughput.

## What ran

- The [editor client](../editor-task-cost/) runs inside a disconnected
  container. The [patch](meter.patch) generates a new disposable runner
  from its loop. Each attempt gets an unprivileged home, Xvfb, D-Bus,
  Openbox, Pluma, policy and either the delta client or CUA MCP and daemon.
  No host display or home mount. Only fixture input. The original startup
  policy sees task and visible first line. Both arms check an independent
  expected key. Immediately before sending, require a live process, unique
  original active window, expected title and focused text. Driver-specific
  checks still apply. Check buffer, title, file and decoy independently after
  every key and check reopen and disk again. Any unexpected outcome stops
  that attempt. Only stale TREE reads retry. Never resume a partial attempt.
- Script uses the real GPT-2 tokenizer without running a neural model.
  Shadow adds local GPT-2 (124,439,808 parameters, CPU, one Torch thread)
  inline before every dispatch. Fresh context, greedy decoding with KV reuse
  within the decision, one forward per generated token. The script supplies
  only the output length budget and decides the action. Both modes count
  the actual UTF-8 JSON packet including newline and the key string separately
  (91 prompt and 10 key tokens per session). Shadow generated 120 tokens,
  0/72 exact decisions. The model had no task instructions beyond the packet.
  This measures real inference cost under a fixed workload. It does not
  establish autonomous agent success. No model output can actuate the editor.
- [Setup record](installed.txt) includes checked archive, helper and weight
  pins, package versions and logical file bytes. Mako worker plus adapter
  occupy 153,056 bytes vs 34,083,936 for CUA. Separate resolved ldd dependency
  unions are 8,999,672 vs 5,015,624 bytes, potentially shared and excluding
  dynamic loads. Common Python wheel directory occupied 636,626,444 apparent
  bytes and the three model assets 549,461,092 bytes. Excludes the OS,
  interpreter, fixture, compiler and benchmark sources. No model assets shipped.
- [Prelaunch failure](prelaunch.jsonl) was a separate aborted setup. GNU patch
  created a root-only file. Python failed before the loop started. Redirecting
  patch stdout to a new file fixed creation. Full schedule then ran on new
  displays. No scheduled failures. Transformers emitted a legacy tuple cache
  warning under the pinned version. A future upgrade may require a new cache API.

## Reading the data

Raw durations are microseconds from monotonic clocks. Total starts after
Python imports and desktop setup, before fixture writes, and ends after
reopen and cleanup. No dependency setup, container or X server startup.
Gate startup is to_launch including policy/model_start, driver startup and
app launch. The CUA daemon readiness poll belongs to startup. Bind is separate.
Observe includes coalesce and retries. Retry time counts second and later
TREE calls. Encode reduces a tree to the packet. Plan is JSON parse plus
script. IPC is the policy round trip residual including serialization.
Inference includes tensor construction, forward passes and greedy selection.
Action includes native checks, verify is independent. Reopen excludes stop.
Rows include untimed overhead. Do not add nested metrics or sum percentiles.

CPU uses runner process time plus reaped child user and system time, including
startup and teardown. Excludes separately launched desktop services. Task CPU
subsets exclude startup and reopen and use 10 ms process ticks except runner.
A zero may be below resolution. Peak is Linux getrusage maximum of runner and
largest reaped child. Role figures are separate /proc VmHWM samples before
app shutdown, maximum individual process within role. These kernel counters
can differ slightly. Neither measures simultaneous group memory. Pipe counts
worker headers and payloads or consumed MCP lines after initialization,
excluding desktop traffic and policy IPC. Counts reflect different transports.

## Reproduce

From the pinned driver root with Docker arm64, curl, tar, uv and Python 3.10+.
Provide the local GPT-2 snapshot at revision 607a30d783dfa663caf39e06633721c8d4cfcd7e.
Only config.json, tokenizer.json and model.safetensors are copied. Public
package and CUA downloads happen during preparation. Debian packages may
drift. The captured run staged the steps separately, resolving wheels from
torch 2.8.0 and transformers 4.53.3. The wrapper pins those resolved versions.
The last two footprint lines were measured separately in the same container.

```sh
a=local/agent-task-metrics
out=$(mktemp -d)
sh "$a/run.sh" "$GPT2_SNAPSHOT" > "$out/raw.jsonl" 2> "$out/setup.log"
python3 -B "$a/report.py" "$out/raw.jsonl" "$out/gate" > "$out/results.md"
```

Offline verification of the archived run needs only Python. Keep failed or
interrupted output. Incomplete schedules cannot produce a gate report.
Export assumes the checked collector and pinned revision. Check setup logs
before trusting pin declarations. Exit zero can still mean blocked or pilot.

```sh
a=local/agent-task-metrics
out=$(mktemp -d)
python3 -B -O "$a/test_report.py"
python3 -B "$a/report.py" "$a/raw.jsonl" "$out/gate" > "$out/results.md"
diff -ru "$a/evidence" "$out/gate"
diff "$a/RESULTS.md" "$out/results.md"
for m in script shadow; do
    python3 -B local/cu-perf-gate/gate.py "$out/gate/$m.json" "$out/gate/$m.jsonl"
done
```
