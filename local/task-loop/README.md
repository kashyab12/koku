# Two saved decisions per desktop session

Manual Linux ARM64 control, with CUA 0.86.1-nightly.20261225.51723782266
and Mako CU at d334dfffa3c7af3ca7ab241e8b064b7808a2372b. No hosted
model, network inference, tokens, cost extrapolation or injected delays.
This measures a scripted agent on two native editors. It cannot predict
a language model's latency, accuracy or accelerator costs.

From the driver root with Docker, curl, tar and Python 3.9+ installed,
use a fresh output directory for each run.

```sh
python3 -B local/task-loop/test_loop.py
out=$(mktemp -d)
sh local/task-loop/run.sh >"$out/raw.jsonl" 2>"$out/setup.log"
python3 -B local/task-loop/report.py <"$out/raw.jsonl" >"$out/report.md"
python3 -B local/task-loop/report.py <local/task-loop/raw.jsonl | diff - local/task-loop/RESULTS.md
```

The last line checks the published report. The report command exits 1
if any session fails, even when one app qualifies for ratios. The runner fetches the same
hash-checked upstream smoke helper and release as [app-holdout](../app-holdout/README.md).
It installs Debian packages from the live Bookworm repositories and logs
versions. The base image is pinned. No desktop mounts. After disconnecting
the network and confirming loopback alone, it builds the release worker
and Linux adapter. Each trial starts a new unprivileged home, Xvfb,
Openbox, D-Bus, editor, driver and scripted process. No input is sent
outside that container. A session timeout aborts the run. Discard an
interrupted desktop, never resume or replay uncertain input.

## Work and evidence

Six paired orders per app, alternating which driver goes first.
Pluma (GTK) and FeatherPad (Qt) each open a UTF-8 order and a similar
guard document. First derive two routing letters from the parity of the
two digits and save. Then add two priority letters from the threshold
and divisibility rules in policy.py and save again in the same session.
This repeat has a longer prefix and different rules, so differences
between tasks cannot isolate cache effects.

Each turn requests a fresh driver accessibility tree, selects the order
line and serializes that line and task as JSON. A separate Python process
reads that packet and decides one key from observed progress. It never
gets an expected key or step number. An independent oracle refuses
unexpected decisions. CUA uses the upstream embedded daemon, MCP,
get_window_state and foreground press_key. Mako uses the native worker
pipe, TREE and MD_KEY with a focused-textbox check and window-title
postcondition when the title changes. On the second letter the title
is already dirty, so the worker checks the resulting textbox instead. It rebinds when the exact title changes. Observation requires a stable generation for 80 ms after TREE.
A stale or changing read waits for a quiet interval before another
observation, up to five reads. This cost counts in full. CUA selects
the text row with screen bounds because Pluma also emits an unbounded
copy. Both arms check the actual extracted line before sending it. Both drivers must pass the same
external checks after every key. Read the focused buffer and title via
AT-SPI, the hidden guard buffer, and both files byte for byte. Finally
stop and reopen the editor and check both documents. Transient changes
between checks can escape detection.

The raw stream records timings and sizes, never trees, paths, window IDs
or process IDs. A failed step stops the session. No partial ratios.
Ratios require the 24 planned records in order and all 12 sessions
for the compared app to pass with matching key and prompt-length traces
and successful final reopening.

- Monotonic wall times in microseconds. Stage distributions pool up to 18
  turns per app, arm and task. Absent binds contribute zero. Startup
  measures client construction including any handshake, not symmetric
  readiness. Model startup waits for a ready message.
- Observe includes driver round trip and retrieval of markdown or JSON.
  Tree bytes are UTF-8 input to normalization, not transport traffic.
  Encode includes extraction, precondition construction where needed and
  JSON serialization. Infer measures packet decoding and scripted choice
  inside the child. IPC is the remaining policy round trip including
  scheduling and reply framing. Action includes driver protocol, delivery
  and any internal checks. Verify is the common external audit.
- Task costs use up to six samples. CPU uses process time for the runner and
  Linux process ticks for child groups (10 ms here). Zero ticks can hide short work.
  Driver includes CUA MCP plus daemon or Mako worker. RSS is resident
  KiB at task end summed within each group, including shared pages. No
  system services, compositor costs, peak memory or GPU accounting.
- Small samples make p95 the maximum here. Ratios above one favor Mako.
  Use the paired task and whole-session distributions, never a selected
  stage, to assess the 10× target.

## Recorded run

[All distributions](RESULTS.md) and [24 session traces](raw.jsonl)
come from Debian Bookworm ARM64, at-spi2-core 2.46.0-5,
FeatherPad 1.3.5-1, Qt GUI 5.15.8+dfsg-11+deb12u3, Pluma 1.26.0-1+deb12u1,
Python 3.11.2-1+b1 and Xvfb 2:21.1.7-3+deb12u13. The host was shared.
Setup and execution ran separately with scratch sources and a pilot
in the disconnected container before measurement. Pilots are excluded.
During development, an already-satisfied title postcondition caused
a refusal, and probing a textbox across a title change returned an
unknown result. Those desktops ended without replay.

The 10× goal was missed. Pluma passed 6/6 per arm. Median paired
CUA/Mako was 0.408× for route, 1.127× for priority and 0.818× overall.
Mako's first observation took 730–874 ms and four or five TREE calls
in every Pluma session. The other two route observations took one
call each. Median action time including driver checks was 101 ms for
Mako and 11 ms for CUA on route. The scripted process spent well below
a millisecond on the median decision. These results point to startup
layout churn and checked delivery as places to measure next.

FeatherPad passed 4/6 for Mako. Two launches lacked an accessible
window within four seconds. CUA passed 0/6, refusing foreground input
at the first key in all six. No comparative timing claim for FeatherPad.
