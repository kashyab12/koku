# Editor session cost on Linux ARM64

Local experiment against driver 28f988db79b68a6a6a5c1a3ceba4ceea1eda4fde.
The [report](RESULTS.md) uses [all scheduled attempts](raw.jsonl).
Keep this experiment in disposable, single-editor sessions only.

## Outcome

The two-burst client verified 24/24 sessions per editor. No 10× gain.
On Pluma, median complete time was 1.811 s vs CUA 1.360 s and stock
2.930 s. Median matched CUA/client was 0.752× (24 pairs), stock/client
1.612× (12 pairs). Stock had ten stale fifth actions, one stale fourth
and one unknown initial TREE. The client reduced median tree calls
from 14 to 8 but increased WAIT calls from 36.5 to 100. Its two
post-save hints arrived at medians 234 and 582 ms. Both fired in all
24 sessions. This trades time for fewer invalidations in this fixture.

FeatherPad took 0.647 s median vs stock 1.168 s (1.762× on 23 matched
pairs). One stock window was inaccessible. All 24 CUA first keys failed
with foreground_unavailable. No FeatherPad CUA speed comparison.

The [earlier single-burst report](single/RESULTS.md) and [all 144
rows](single/raw.jsonl) are separate. That client passed 23/24 Pluma
sessions. It cleared the fifth action but one final save went stale,
after a slow fifth action. Its median matched CUA/client was 0.951×.
That failure prompted the two-burst run on fresh desktops with new
controls. Both schedules ran within the reserved window on a shared
host. Neither proves general reliability.

## Reproduce

From the driver root with Python 3.9+, curl, tar and Docker on ARM64.
The report exits 1 if any attempt failed. An incomplete or reordered
schedule raises an error. Keep partial output if interrupted. Never
resume an interrupted desktop or replay a key.

```sh
python3 -B local/editor-task-cost/test_client.py
out=$(mktemp -d)
sh local/editor-task-cost/run.sh probe >"$out/probe.jsonl" 2>"$out/probe.log"
sh local/editor-task-cost/run.sh single >"$out/single.jsonl" 2>"$out/single.log"
sh local/editor-task-cost/run.sh >"$out/raw.jsonl" 2>"$out/setup.log"
python3 -B local/editor-task-cost/summary.py <"$out/raw.jsonl" >"$out/report.md"
```

The script downloads pinned CUA and its smoke helper, installs packages
from Bookworm on the pinned base image, disconnects Docker networking,
checks loopback only, verifies both hashes and the binary version, then
builds. No host display, desktop mount or human data. Each attempt starts
a fresh unprivileged home, Xvfb, D-Bus, Openbox, policy, driver and editor.
The captured runs used separate setup and execution steps in one such
container. Installation alone uses libeatmydata. No preload during runs.
Observed at-spi2-core 2.46.0-5, FeatherPad 1.3.5-1, Qt GUI
5.15.8+dfsg-11+deb12u3, Pluma 1.26.0-1+deb12u1, Python 3.11.2-1+b1,
Xvfb 2:21.1.7-3+deb12u13. Live package repositories may change.

## What the arms do

The runner follows [task-loop](../task-loop/) and [task-startup](../task-startup/).
It imports the startup policy and stock observation routine unchanged.
Every turn reads a fresh tree, requires one matching editor line, supplies
the task and line to the same scripted child over pipes and independently
checks its choice. Two routing letters, save, two priority letters, save.
Every key must pass driver checks plus checks of the focused buffer, exact
title, hidden decoy buffer and both files. Close, reopen both documents,
check both buffers and disk. Audits cannot see transient changes between
checks. No live model or simulated inference delay.

* CUA 0.86.1-nightly.20261225.51723782266 uses its embedded daemon,
  MCP list_windows, get_window_state and foreground press_key.
* Stock (mako) and client use the same worker, exact PID and title binding,
  generation, focused textbox precondition, postcondition and receipt
  checks. Stock waits 80 ms after each successful tree and again for
  quiet before repeating an invalidated read.
* Client schedules reads via public WAIT and TREE. No action retry,
  cached target or synthesized generation. On Pluma it waits through
  launch allocations until a 48 ms gap, then for the next generation.
  After the first save it waits for a new generation, another 48 ms
  gap and the next change before observing priority. The earlier
  single variant stops at the first change. Either scheduling gate expires at 1.1 s.
  An event or expiry only schedules a fresh tree. Only stale TREE may
  repeat, up to five total attempts. The worker brackets every tree with
  generation checks. RUN rechecks that exact generation, precondition,
  unmet postcondition and target authority before dispatch. The client
  drops the unconditional post-tree quiet delay. An unexpected change
  can still fail the session. A stale or unknown RUN is terminal.
* The client sets the existing [MD_LINUX_DELTA](../linux-delta/) switch
  for its worker. This can fetch application-wide GTK metadata. The
  isolated editor with both fixture documents is trusted for that scope.
  Qt uses ordinary scans. For FeatherPad, the fixture also primes the
  accessibility registry before launch as in task-startup, inside timing.
  No registry content enters the client decisions. No command 8.
  These changes are measured together. No isolated attribution.

## Diagnostic evidence

The [probe](probe.jsonl) records worker WAIT changes for 1.25 s on each
first task observation before running the stock read. Each event pair
is elapsed µs and generation increment. On three Pluma starts the early
allocations stopped by 216 ms. A later burst came at 412–458 ms.
After save the first burst came at 219–548 ms and a second at 569–800 ms.
That leaves gaps longer than the stock quiet check. WAIT reveals no
event type, so the exact source of a stale dispatch remains uncertain.

[Pilots](pilots/) are separate from timed comparisons. Some pilots may overlap other VM work. Each file contains
all its attempts in order, without resubmission.

| File | Variant | Verified | Failure |
|---|---|---:|---|
| pilot1 | Pluma pipeline, delayed launch event and 14 generation advances after save | 5/6 | fourth TREE unknown |
| pilot2 | Pluma pipeline, first key after gap, later gate before second key, two bursts after save | 5/6 | first RUN stale |
| pilot3 | Pluma delta, delayed launch event and both post-save bursts | 6/6 | |
| pilot4 | Pluma delta, delayed launch event and first post-save burst | 6/6 | |
| pilot5 | FeatherPad without registry priming | 4/6 | two launch failures |
| pilot6 | FeatherPad with registry priming | 6/6 | |
| pilot7 | Pluma CUA tool byte instrumentation | 1/1 | |

The fourth Pluma pilot removed the second post-save wait while retaining
a fresh tree for every key. It cannot guarantee that the later event
will always arrive outside dispatch. The Qt pilots alone cannot establish
causation. The final schedule uses the third and sixth variants.

## Measurement limits

Four blocks per editor, six different orders and all six arm permutations
in each block. CUA and client alternate first place relative to each
other. Match verified endpoints by app, block and order number and check
key and prompt lengths. Report failed attempts separately. Ratios on a
subset of survivors can be biased. No comparison without a matched pair.
At 24 successes nearest-rank p95 is the second largest observation.
Below 20 successes it is the maximum. Shared VM load, filesystem latency and cold starts vary.
This is below a three-session, 20-pairs-per-session sustained screen.

* Wall time spans fixture creation through teardown including driver and
  policy startup, launch, binding, all six turns, close and reopen.
  Excludes installation, builds, desktop startup and runner imports.
  First observation excludes bind. Through first observation includes
  setup and bind. Stage rows are sums per session.
* CPU includes runner and reaped children. Setup and per-task child
  estimates use process ticks. Driver RSS is the larger of two task-end
  sums of resident pages, which can double count shared pages and miss
  peaks. No accounting for external services or GPU.
* Tree bytes count accepted tree payloads. Prompt bytes include the
  newline. Pipe bytes count worker requests and replies including headers
  or UTF-8 MCP lines written and consumed after initialization. Excludes
  internal D-Bus, daemon traffic, policy and audit IPC. Calls count public
  worker commands or MCP tools. More WAIT calls can trade extra small
  pipe messages for fewer stale tree traversals.

For the offline gate run
`python3 -B local/editor-task-cost/export_gate.py < local/editor-task-cost/raw.jsonl`.
The export compares CUA with client only, mapping client to mako.
Session denotes a block of six pairs with CUA first on odd pairs.
Each arm in every pair has its own desktop. Startup spans fixture
creation through launch. Bytes count tool pipe traffic. Peak memory
is omitted because the benchmark samples RSS. A foreground refusal
remains an unsuccessful attempt.
