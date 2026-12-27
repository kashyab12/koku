# Startup on Linux ARM64

Opt-in scripted experiment against driver 9fd45bca44db6ee9d3da92cb9b875fd5e01d6593.
Only this directory is new. It carries a standalone variant of the local
task-loop fixture (input ZIP SHA256
154ac18ec177160ff2193b05290ae4cb440a30463b9ec68fba8d6d625322869f).
The original numbers came from a different adapter revision. Compare
only the three arms run together here.

Run from the driver root with Docker, curl, tar and Python 3.9+.
Use a fresh output directory. The report exits 1 for any failed session.
A missing or reordered session invalidates the whole schedule.

```sh
python3 -B local/task-startup/test_startup.py
out=$(mktemp -d)
sh local/task-startup/run.sh >"$out/raw.jsonl" 2>"$out/setup.log"
python3 -B local/task-startup/report.py <"$out/raw.jsonl" >"$out/report.md"
```

The Debian image and upstream CUA release and smoke helper are pinned.
Bookworm packages come from the live repository. After installation the
container loses its network. The session script requires loopback alone
and checks both upstream hashes before building. Each session gets a new
unprivileged home, Xvfb, Openbox, D-Bus, driver, policy and editor.
No desktop mounts. An interrupted desktop ends the run. Never retry
an unknown input or reuse a desktop.

## What stays constant

All six permutations of the three arms, once per app across six orders.
Each turn gets a fresh tree, extracts a single line and sends the task
and line to the same scripted child. Its response must match the
independent oracle. Two routing letters, save, two priority letters,
save. Each key must pass driver checks and independent checks on the
focused buffer, exact title, hidden decoy text and both files. Close
the editor, reopen both documents and check buffers and disk again.
This does not detect transient changes between audits. No model service
or synthetic inference delay.

- CUA uses 0.86.1-nightly.20261225.51723782266, its embedded daemon and
  MCP session, list_windows, get_window_state and foreground press_key.
- Stock (mako) and ready use the same worker, adapter, exact PID and
  title binding, generation, focused textbox and postconditions. Both
  require a fresh successful TREE and a separate 80 ms worker WAIT for
  no new generation after it. Stale reads and post-read changes permit
  another observation only, up to five trees. Actions never retry.
  After startup the observation paths are identical.

## Reading the evidence

[Results](RESULTS.md) summarize [raw sessions](raw.jsonl). Durations
use monotonic microseconds. Setup starts before fixture creation and
includes policy and driver startup and opening both files. First observe
excludes binding, while through first observe includes all setup and
binding. Session total includes reopening and teardown. Excludes
provisioning, builds, X server and window manager startup and Python
imports. CPU sums runner process time and reaped child user and system
time. Setup CPU estimates direct children with Linux process ticks
(10 ms granularity) plus runner time. No accounting for external desktop
services or GPU. Driver calls count worker commands or MCP tool calls,
excluding initialization, responses, internal D-Bus traffic, oracle reads
and policy IPC. Failure costs include work up to termination.

Ratios require six verified matching pairs for that comparison with the
same order, decision keys and prompt lengths. A ratio above one favors
ready. Small shared-host samples make p95 the maximum. Scripted workload
only. No claims about live models or general desktop performance.

## What changed and what happened

Both ready arms connect to the AT-SPI registry before spawning the editor.
For Pluma, read-only diagnostics showed many bounds changes, followed by
two recent-document menu name changes around 770 ms after diagnostic
startup. The first experiment [bounds](bounds/RESULTS.md) coalesced
bounds events for 32 ms before attempting the first read. Across all
six Pluma starts its median observation took 907 ms vs 689 ms stock.
Only 2/6 completed vs 3/6 stock and 6/6 CUA. Keep that negative result.
To reproduce it use bounds/ready.py in place of ready.py in a disposable
source directory. All other session inputs are identical.

The second experiment uses a later signal. In this isolated single-editor
fixture the listener waits up to four seconds for two distinct menu item
names to change. This is a scheduling hint specific to clean Pluma homes.
It neither authenticates the source nor supplies target or policy data.
The first read was always stale even then. The second passed in all six
sessions. Initial trees fell from median 5 to 2 and worker requests from
24 to 5. Median first observation fell from 834 to 695 ms and elapsed
time including setup from 1033 to 883 ms (5/6 pairs improved). The latter
maximum rose from 1089 to 1280 ms. All six first observations count here,
even if later actions failed.

Stock and ready Pluma both finished 3/6 vs CUA 6/6. Each Mako failure in
this second run was a stale fifth action, after the first save and the
first priority letter. No action was replayed. The startup hint does not
address those later invalidations. No whole-task speedup established.
Do not make either gate a default.

FeatherPad had 6/6 successes per Mako arm in each experiment. CUA failed
11 first foreground actions across the experiments and had one inaccessible
launch (first experiment). The registry was empty after cleanup on that
failure, which cannot establish the cause. The extra [launch probes](probe.jsonl)
check only whether a showing window for the new PID appears within four
seconds, with fresh desktops and alternating registry-first order.
Both conditions passed 16/16, median 98 ms stock and 96 ms registry-first
including the registry call. No proof that registry timing caused or fixed
the two earlier Mako failures. In the second full run setup through first
observation actually took longer with registry priming (294 vs 241 ms).

```sh
sh local/task-startup/run.sh probe >"$out/probe.jsonl" 2>"$out/probe.log"
```

The recorded setup and execution ran in separate phases in one disposable
disconnected ARM64 Docker container after package installation. Install
alone used libeatmydata to avoid slow filesystem commits. No preload
during measurements. Debian at-spi2-core 2.46.0-5, FeatherPad 1.3.5-1,
Qt GUI 5.15.8+dfsg-11+deb12u3, Pluma 1.26.0-1+deb12u1, Python 3.11.2-1+b1,
Xvfb 2:21.1.7-3+deb12u13. Read-only pilots excluded. Shared machine load
varied across experiments. Compare arms within each run only.
