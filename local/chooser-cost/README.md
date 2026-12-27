# Mousepad chooser cost

Linux client experiment on d9ea07fb4741201c66011af18b1d758b7ea87df0.
Keep this opt-in. It reduces CPU and wasted scans, but it misses the
10× wall-time goal and even trails the existing path at the median.

## Full workflow

Nearest-rank p50/p95, in milliseconds except peak memory (MiB). Each arm
had 12 independent sessions at each length. Only complete triples contribute
to percentiles. p95 is the maximum at these sample sizes.

| Cycles | Arm | Passed | Matched | Wall | Cancel | Driver CPU | App CPU | Driver peak | Stale |
|---|---|---|---|---|---|---|---|---|---|
| 1 | baseline | 12 | 12 | 426.94/510.55 | 321.26/379.70 | 200/220 | 150/230 | 7.66/7.68 | 9/9 |
| 1 | fresh | 12 | 12 | 440.64/709.13 | 341.96/517.18 | 60/210 | 100/280 | 7.61/7.66 | 1/1 |
| 1 | CUA | 12 | 12 | 156.96/266.84 | 65.75/93.53 | 30/50 | 60/140 | 59.73/59.91 | — |
| 2 | baseline | 12 | 10 | 836.99/1112.46 | 661.78/677.21 | 430/460 | 290/510 | 7.67/7.69 | 19/21 |
| 2 | fresh | 12 | 10 | 859.16/1060.91 | 669.03/844.33 | 140/280 | 170/340 | 7.64/7.94 | 2/2 |
| 2 | CUA | 10 | 10 | 283.92/545.54 | 130.16/135.04 | 30/100 | 100/260 | 60.10/66.42 | — |

All 72 attempts are in results.jsonl. In blocks 2 and 5 CUA returned
press_key failed during the second Control+o. Delivery was uncertain.
Each session stopped there. Nothing retried those actions. The harness
records these tool errors as failed. It cannot establish their cause.
See summary.txt for startup, RSS, load, remaining phases, and request
counts. WAIT, PROBE, RUN and stale counts are Linux worker metrics only.
Stale counts include invalidated observations as well as stale RUNs.

Each arm starts a new home, Xvfb, D-Bus, Openbox, Mousepad, empty file
and driver. One cycle binds the editor, opens the chooser, independently
checks its accessible role and title, saves a screenshot, binds the
chooser, sends Escape and checks that only the original window remains.
The second cycle repeats everything including editor binding in the
same session. All arms use the same flows.dialog and empty read hooks
as gtk-workflow-cost. Mako also requires live preconditions, negative
effects before dispatch and verified transitions. CUA uses foreground
press_key on the selected window. Internal checks differ.

Wall time starts before first bind and ends after the last independent
check. It includes screenshots while open, all replans, transitions and
rebindings. Final scrot, launch, a common one-second app startup allowance
and driver construction are outside. CUA initializes MCP during startup.
Mako's first handshake is in bind. Driver and app CPU are process tick
deltas. Driver peak sums process lifetime VmHWM at the endpoint, so
process peaks can be asynchronous. Observer, desktop and bus resource
use are excluded. Two rounds of all six arm permutations interleave
one and two cycles in each block. One shared ARM64 Docker VM, no CPU
isolation, one-minute Linux load 0.32–1.04 at session starts. These
results cannot establish sustained throughput or a reliable tail.

## Why the work repeats

The separate diagnostic run in trace.txt and trace.jsonl counted ten
Cancel scans for baseline and two for fresh. Each visited 153 nodes.
Cache.GetItems returned 400 application rows, but did not cover the
chooser subtree. The missing-row branch of walk in platform/linux/driver.c
submits role, state, name and children for one node at a time. The 427
async calls per scan comprise 106 such groups and three for the final
exact hit recheck in resolve. The first scan also made 27 synchronous
child enumerations, later scans six. The snapshot itself took about
4–5 ms of a typical 27–35 ms scan. BoundsChanged and PropertyChange
bursts roughly one frame apart repeatedly invalidated the generation.
Baseline issued a stale RUN, seven stale PROBEs, a successful PROBE and
the final RUN with another fresh scan. Skipping the external PROBE
alone cannot make one full scan fit between those notifications.

The first 20 ms post-stale drain still needed four scans in pilot.jsonl.
An exploratory 25 ms drain *before* the first scan also lost time.
StateChanged and PropertyChange arrived during that first lookup even
after layout went quiet (early-drain.txt and early-drain.jsonl).
The selected path starts immediately, then waits for a 25 ms gap only
after a stale plan. This is a scheduling heuristic specific to this
display and fixture. It trades scans for many cheap WAITs (median 205
in one cycle) and does not remove the layout delay. At 156.96 ms for
CUA, a 10× target is under 16 ms for the entire cycle. Even Mako's
opening step alone exceeded that budget.

## Opt in and verify

Use checked_step(..., chooser=True) from platform/linux/targeted.py
only with the fixed English selectors in trial.py on trusted GTK
fixtures. Keep the same binding for a step. Rebind explicitly between
editor and chooser. MD_LINUX_DELTA=1 reads application-wide metadata,
as described in local/linux-delta. Both Mako arms also set
MD_LINUX_TRANSITIONS=1. The default client behavior is unchanged.

Only an unverified stale RUN with zero cause can be replanned after
a dispatch request. The Linux key path can return that receipt only
before emission. A quiet period grants nothing. WAIT(0) refreshes the
generation. RUN still checks the exact positive precondition, negative
postcondition, binding, generation, foreground and verified effect.
All attempts share one deadline. The existing non-atomic foreground
validation gap remains. There is no change to the native adapter,
command 8, worker, ABI or wire. The fixture patch passed git apply
--check in the extracted source. No native rollout or Wayland test.

From the driver root with ARM64 Docker, use

```sh
sh local/chooser-cost/run.sh 2 1 2 > trials.jsonl
python3 local/chooser-cost/check.py check 2 1 2 < trials.jsonl
sh local/chooser-cost/run.sh trace > diagnostic.jsonl 2> diagnostic.log
grep -E '^(event|scan) ' diagnostic.log
```

The runner provisions before disconnecting. It checks both SHA256
digests from gtk-workflow-cost and the extracted CUA version
0.86.1-nightly.20261225.51723782266. Debian packages can change.
We reused a disconnected disposable container across diagnostic and
timed runs, rebuilding the uninstrumented adapter before measurements.
Only trace mode compiles the instrumented source. The measured run
used Mousepad 0.5.10-2 and libatk-bridge2.0-0 2.46.0-5.

The five existing and five new scripted tests cover stale receipts,
cancellation, deadlines, incorrect selectors and no replay. The live
fixture checks denied foreground, stale generation, duplicate Cancel,
competing modal, sticky revocation and zero delivered keys. After the
timed run we isolated the competing-modal check by removing the duplicate
and proving uniqueness first. guards.txt and proof.jsonl record that
final guard run and an additional two-cycle session outside the schedule.
