# Linux GTK3 local suite

On native ARM64 with Docker, Python 3 and curl, from the repository root:

```sh
sh local/linux/run.sh /tmp/linux-matched-new
```

Choose a fresh directory. The [installer and launcher](../../experiments/linux-latest-benchmark/isolated.sh)
use a pinned Debian image, install dependencies, disconnect the network and verify
the release archive SHA-256 and CLI version before execution. The
[CUA nightly](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266)
Linux ARM64 archive digest is
`b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790`.
No desktop mounts, host input, accounts or models. The output includes per-session
JSONL, three comparable CSVs and a GTK reference screenshot. To rebuild the
CSVs from those logs, run `python3 local/linux/convert.py /tmp/linux-matched-new`.
Use Python with assertions enabled. Run manually only.

## Scope and oracles

Independent exercises based on upstream's GTK3 tests at the release revision:

* [Window and token lookup](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_gtk3_test.rs#L59-L116).
  Bind one fixture window. Change Input through GTK before each read pair.
  Require its exact value and a unique Add in each fresh tree.
* [Semantic click and set_value](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_gtk3_test.rs#L1105-L1165).
  An independent pipe to GTK verifies the exact entry value and counter
  after each operation, including non-mutation on a stale response.
* [Superseded token](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_gtk3_test.rs#L518-L550).
  Between lookup and press, mutate Input and read again. A reread alone
  supersedes CUA's snapshot but need not change Mako's event generation.
  Require stale and unchanged GTK state after the attempted press.
* [Disabled writer](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_gtk3_test.rs#L557-L636).
  Disable Add in GTK, look it up again, require refusal and no mutation.
  Covers a button press only. Mako's compact tree omits enabled metadata.
* Capture separately checks every decoded 640 × 360 RGB byte against GDK
  on X11. Weston lacks attested capture here. Require both explicit declines.
  See [upstream's handling of unavailable geometry](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_gtk3_test.rs#L1169-L1176).

## Measurement

Three fresh private sessions per mode and backend, rotating mode order.
Xvfb with Openbox or Weston nested on Xvfb with DISPLAY unset for clients.
After binding, no discarded warmups. Capture, read, edit and press each have
40 pairs per session with alternating first driver. The two negative cases
run once per session per driver, Mako first. Their expected statuses are
stale and refused respectively. An unexpected reply or failed oracle aborts
the suite. Refusals have no speed score.

Total starts after reading the initial GTK state. It includes local JSON
socket transport, fresh lookup for actions, execution and the final GTK
audit. Image decode is included, reference comparison is outside the timer.
Preparation is the action lookup portion. Mako uses Python ctypes over C,
GDBus and XCB with Pillow PNG encoding. CUA runs its embedded Rust server
and returns richer state and snapshot tokens. The common oracle measures
useful outcomes across these stacks. It cannot isolate language costs.

* **before.csv** runs the existing separate generation and tree RPCs.
* **samples.csv** combines them in the adapter. Bracket each preparation
  tree with generation reads, discarding at most three inconsistent trees
  before declining. Validate the returned tree in the client before the
  sole send. No new generation is substituted for an old observation.
  An event after lookup still invalidates the action. This is an opt-in
  caller change only. The underlying C ABI and shipping callers are unchanged.
* **serial.csv** keeps that adapter and makes each asynchronous sibling
  request wait immediately in a throwaway build of driver.c. This isolates
  overlap of metadata calls including role, state, name and children.
  It does not imply CUA makes the same calls serially.

## Where time can go

The [Linux driver](../../platform/linux/driver.c) binds a unique bus owner
and window path once. Every read still checks all top-level titles, roles
and states, walks the bound subtree and fetches visible text. For this
one-window GTK layout (box, button, entry, label), a tree involves 23
AT-SPI requests: one root enumeration, three window fields, one child
enumeration, four fields for each of four descendants and two text reads.
Grouping independent calls reduces waits even when it saves no requests.
A prepared press also resolves twice and checks action metadata before
dispatch. Each of these checks protects against a changed target.

CUA's [window validation](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-linux/src/tools/get_window_state.rs#L710-L753)
opens X11 or enumerates Wayland windows for the observation before
[walking AT-SPI](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-linux/src/tools/get_window_state.rs#L812-L829).
Its [semantic click path](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-linux/src/tools/click.rs#L1375-L1415)
can additionally guard X11 focus. Mako's narrower semantic route goes
straight to the bound accessibility bus even on Weston. These differences
are plausible costs. The binary was not instrumented to assign milliseconds
to individual CUA branches. Neither toolkit choice nor changing compiler
language predicts the observed ratios.

[Discarded observations](discarded.csv) identifies each measured action
whose preparation dropped at least one inconsistent tree. Join by mode,
platform, task, run and pair. These are Mako-only diagnostic counts.
Their time is included in preparation for completed pairs.

## Observed 2026-12-26

Docker ARM64, Debian 12.15, GTK 3.24.38, Mako C driver at 75dfbeb.
Each row has 120 pairs. Times are nearest-rank medians in microseconds,
restricted to pairs where both succeeded. Last column divides the serial
Mako median by the stable Mako median across separate sessions.

| Session | Task | Before Mako | Stable Mako | Stable CUA | CUA / Mako | Serial Mako | Serial / stable |
|---|---|---:|---:|---:|---:|---:|---:|
| X11 | read | 1623 | 1698 | 4789 | 2.82× | 3088 | 1.82× |
| X11 | edit | 5797 | 5647 | 11072 | 1.96× | 12847 | 2.27× |
| X11 | press | 5811 | 5459 | 17904 | 3.28× | 13036 | 2.39× |
| X11 | capture | 5955 | 6143 | 5881 | 0.96× | 6530 | 1.06× |
| Weston | read | 2787 | 2447 | 20514 | 8.38× | 3794 | 1.55× |
| Weston | edit | 7074 | 6813 | 40274 | 5.91× | 18670 | 2.74× |
| Weston | press | 10052 | 8846 | 94733 | 10.71× | 18030 | 2.04× |

Only Weston press reached 10× in this run. Both drivers declined all
Weston captures. CUA won median X11 capture. All reads and edits passed.
Mako stale presses went from 19 to 12 on X11 and 4 to 0 on Weston.
CUA completed all presses. Serial Mako refused 17 X11 and 0 Weston presses.
Both negative checks passed for both drivers in all 18 sessions.

Stable preparation discarded seven X11 trees and two Weston trees.
An event after preparation can still invalidate dispatch. Earlier
[signal traces](../../experiments/linux-latest-benchmark/README.md#why-a-fresh-press-can-be-stale)
often saw bounds changes. These runs do not identify the triggering
signals. Modes ran in separate sessions with substantial scheduling noise,
so the differences in refusal counts are descriptive. Even the CUA X11
read median moved from 4789 to 7902 µs between stable and serial runs.
On Weston the CUA edit medians stayed closer (40274 and 42250 µs) while
serializing Mako raised its edit median from 6813 to 18670 µs. Overlap
matters here. A language rewrite alone has no measured benefit in this test.
