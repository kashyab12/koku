# Keep the Pluma generation waits

2026-12-28. Staging only. Native and pinned CUA completed all six workflows each. Direct TREE completed one. The two coalescing phases averaged 450.4 ms at launch and 556.8 ms after the first save. Together they cost 40% of native time and exceed the 782.2 ms mean native minus CUA gap on these six common tasks. The waits also protect completion. This experiment gives no basis for shipping immediate reads.

|Order|Native ms|Direct ms or stop|CUA ms|
|---|---:|---:|---:|
|26|2324.2|1675.4|1810.9|
|75|2535.3|stale key 2|1697.2|
|43|2468.7|stale key 2|1629.2|
|92|2723.4|stale key 2|1885.5|
|36|2356.6|stale key 2|1661.4|
|81|2624.5|five stale initial reads|1654.9|

Only 26 is a complete triplet. Direct used five refreshes there. One survivor cannot establish a speedup. In four stops the dirty-title rebind yielded TREE OK generation 1, then RUN returned stale with cause 0 and verified 0. Snapshots show only key one in memory. Order 81 sent nothing. No retries, unknown receipts or replacements. The exact event invalidating a generation is unobserved. A fresh TREE alone does not ensure a stable generation through dispatch.

## Mean wall time in ms across the six complete baseline pairs

|Part|Native|CUA|
|---|---:|---:|
|Initial WAIT|0.2|0|
|Quiet-window WAIT calls|256.5|0|
|Next-change WAIT calls|750.5|0|
|First TREE per step or CUA read|388.7|1534.9|
|Additional TREE calls|107.3|0|
|Bind including rebind|27.2|5.4|
|Intervening close|1.8|0|
|RUN or CUA key|951.1|73.2|
|Independent live and disk audits|20.3|109.1|
|Residual|1.8|0.7|
|Total|2505.5|1723.2|

Medians 2502.0 and 1679.3 ms. These fresh runs were slower than the archived paired study. No historical timing decomposition is possible from its totals. The native worker checks generation around TREE and can mark the first read stale. Here that happened after both coalescing phases in every baseline. Refresh is the subsequent call, so the stale call itself is in first TREE. RUN includes native verification. CUA key success is a non-error response, independently audited. CUA retains its window ID. Both use AT-SPI for audits. Each positive CUA workflow emitted 324 critical messages, preserved in stderr.

Timeline spans are sequential steady-clock nanoseconds from first bind stage through final post-key audit. Residual includes parsing, local checks, stage logging and timing overhead. Launch, driver creation, final close and new PID reopen are outside. Native first bind may include worker startup. Partial spans end on exception and never enter comparisons. Analysis checks nonoverlap and uses the paired log verifier on every successful row. The strict verify.sh results command deliberately fails on any nonzero status.

All arms require generated target and sibling tabs, active PID, title, focus, full buffers and disk bytes before and after each key, then a new PID reopen. Each complete positive has six keys including two saves and 14 audits. Five separate control desktops passed, including default refusal x, stale z and unmet q on both native schedules and a synthetic stale CUA token. Failed tasks stop immediately without reopen. No model or host input. One disconnected Debian ARM64 container with fresh Xvfb, bus and home per trial. Shared kernel and variable load limit comparisons.

## Recheck and reproduce

From local/pluma-native-waits run

    shasum -a256 -c preregister
    python3 analyze.py | diff - analysis.txt

From a fresh private scratch root containing only this local/pluma-native-waits directory, set DRIVER to the public mako-driver repo and run

    DRIVER="$DRIVER" sh local/pluma-native-waits/reproduce.sh

Use cached pinned Debian ARM64 Docker image and the paired fixture prerequisites. Only dependency provisioning needs network. No mounts. The wrapper builds the archived pair before compiling the staged client over out/pair. The measured setup compiled the staged client directly instead. The wrapper was syntax checked, not rerun. Use fresh generated desktops only. Preserve failed output. Never resend an uncertain action.

Paired source comes from 5b0f0239fae00a0de2269ad16da706b7a6d63e25 evidence/run.cpp and bridge.inc. Worker and native support come from the same f222a9f pin plus the existing opt-in patch specified by that fixture. CUA binary and smoke hashes checked by its setup. No worker, wire, deadline, policy, default or exact 8 changes. Direct skips only the two coalesce calls. The original 48 ms and 1100 ms budgets remain in the baseline. All arms keep existing observation and audit limits.

Pilot 32 separately measured 2259.6 ms including 933.7 ms WAIT and 115.9 ms refresh, motivating the direct test. See pilot/source.cpp, pilot/timing.hpp and pilot/session.sh with the common bridge. Before that pilot the host awk rejected the old generator syntax and early staging attempts were blocked while dependency installation was still running. Used the archived generated C++ directly once disconnected. No desktop had started. The fixed plan and protocol were hashed before the triplets. Analysis was written separately. All attempts are included.
