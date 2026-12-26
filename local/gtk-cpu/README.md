# GTK press CPU experiment

Set `MD_LINUX_PIPELINE=1 MD_LINUX_ROLE_HINTS=1` before opening the Linux
adapter. Both defaults remain off. For the X11 measurement also set
`MD_LINUX_LAYOUT=1` on **both** builds to retain the existing bounded wait
for label layout. Weston has no X11 binding. No wire or ABI changes.

The plan stores a coarse role per path (at most 15 static string pointers).
Only button and label lookups use these hints. When a path previously had
a different role, skip the eager Name request. Always request its live role,
state and children. If the live role qualifies, fetch Name synchronously,
including when a role changed in place. Every matching node still counts
toward ambiguity. Trees and window validation always request names. The
second resolution before dispatch, path comparisons, action count and ID,
enabled/sensitive checks, generation guard and worker verification remain.
No target, name, text or state is reused. No send is retried.

Tradeoffs include an extra round trip for an unexpected candidate and
no validation of irrelevant Name properties on the filtered path. A broken
unrelated Name could previously fail a scan. A tree read still validates
it. Large trees without a plan get no query savings. The native role-twin
case changes an observed label into a second Add button at the same path.
The old generation must fail, then a fresh probe and press must reject
ambiguity without incrementing Count.

## Reproduction

From the driver root on ARM64 Docker with the baseline commit, curl and
Python 3 available, use a fresh directory. Keep assertions enabled.

```sh
sh local/gtk-cpu/run.sh /tmp/gtk-cpu-results
python3 -B local/gtk-cpu/summary.py local/gtk-cpu/raw
python3 -B local/conformance/compare.py local/gtk-cpu/raw/smoke.jsonl
```

The launcher installs Debian packages in a disposable container, disconnects
the bridge and checks the pinned CUA Linux ARM64 archive and CLI version
0.86.1-nightly.20261225.51723782266. The conformance session also checks
the upstream fixture and smoke source hashes. No host mounts or user display.
Before uses driver.c from bbc4f63da9436ee5bcc4afcead56aa49c8d2fb52
with the same build scripts, internal header and integrated C++ worker.
Candidate uses the revised adapter. See [linux-cpp](../linux-cpp/) for
the shared fixture, driver-specific checks and API differences.

Trace builds log synchronous and async adapter submissions to stderr.
Each BEGIN through END spans one Mako observation, press and verification
on X11. Compare like traversals. Extra observation work varies with events.
Run zero is instrumented and excluded from timing.

Three uninstrumented sessions per display and build reverse build order in
round two. Within each session each driver gets 40 presses in alternating
order on one private GTK3 window after capture, read and edit tasks.
Both observe first. Mako also tests preconditions, rejects an already true
postcondition and verifies the effect. Both require an independent GTK
audit. Wall includes observation through final audit. CPU uses Linux process
clocks across all threads, including both D-Bus daemons. Bus sampling wraps
the other clocks. CPU excludes compositor, X server, registry, other processes
and work outside the measurement interval. Wall percentiles use successful
attempts. CPU sums all attempts divided by completions. Failed observations
before a send are included. Separate sessions, scheduler noise and asynchronous
rendering limit attribution.

For a closer CPU comparison, the crossover runs both workers bound to one
fixture with alternating first position, three sessions of 60 pairs.
The CUA server is idle. Include idle worker CPU as well. The additional
Weston series enables MD_LINUX_LAYOUT on the candidate, which now accepts
that existing label hint without X11 only when both pipeline and role hints
are explicitly enabled. The original adapter ignores layout without X11.
Use all three settings for rapid semantic presses. No frame or physical
input capability is added. No event is suppressed.

## Integrated results

Four traced X11 successes used 156/179/179/179 submissions before and
138/161/138/161 after. At equal observation count this saves 18 Name
requests across six filtered scans. The first press kept 35 roles, 35
states, 42 child lists, six text reads and one each of GetActions,
GetName and DoAction. Another tree costs 23 calls. The main CPU consumers
are the worker doing request and reply handling, GTK serving queries,
and D-Bus routing them. Process clocks cannot isolate individual functions.

Crossover milliseconds per successful press, including failed work in CPU.
All incomplete presses were stale with unchanged independent count.

| Session | Completed | Wall p50/p95 | Worker | GTK | Buses | Client + idle | Total CPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| X11 before |180/180|16.689/21.318|4.704|2.187|2.119|0.319|9.329|
| X11 candidate |180/180|16.241/20.117|4.368|1.928|1.929|0.297|8.523|
| Weston before |159/180|6.104/11.667|4.474|1.800|2.027|0.234|8.535|
| Weston hints only |164/180|5.682/8.165|3.763|1.564|1.747|0.216|7.291|
| Weston layout series before |178/180|5.760/7.338|3.627|1.353|1.641|0.154|6.775|
| Weston hints and layout |180/180|17.212/24.679|4.046|1.746|1.828|0.287|7.907|

X11 saved 8.6% total CPU. Weston hints alone saved 14.6% per completion
(7.54 to 6.64 ms per attempt) but still refused 16 valid presses. The
layout series discarded 189 candidate observations and completed all
presses at 16.7% higher CPU than its control. Frame timing and order can
affect both workers. A preliminary layout crossover had 150/180 versus
180/180 and lower candidate CPU per completion. The sign changed on rerun.
Keep this experimental.

In the slower alternating CUA sessions every press and edit completed
(120/120 per arm in each group). Each cell below is Mako / CUA in ms.

| Session | Wall p50 | Wall p95 | Total CPU |
|---|---:|---:|---:|
| X11 before |13.968 / 15.219|26.147 / 29.216|10.852 / 9.304|
| X11 candidate |14.518 / 16.389|27.465 / 32.003|11.805 / 10.869|
| Weston before |13.390 / 88.665|23.965 / 110.813|16.032 / 16.229|
| Weston hints |12.618 / 91.814|31.521 / 134.518|17.160 / 20.370|
| Weston hints and layout |12.796 / 90.070|19.468 / 101.943|14.746 / 16.421|

Separate sessions showed higher CPU for both drivers in the first two
candidate comparisons. No general CPU win follows. The X11 label hint
discarded 59 candidate trees. Weston with CUA discarded none during presses.
Both drivers rejected stale and disabled cases and declined Weston capture.
The native suite passed 538 checks in 27 cases, including changed roles,
duplicate targets, replacement and late modals. The pinned X11 smoke passed
in both orders, 21 effects apiece. See raw/native.txt and raw/smoke.jsonl.
This small GTK fixture does not establish parity on other applications.
