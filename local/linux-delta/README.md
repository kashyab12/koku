# Linux incremental observation experiment

Set `MD_LINUX_DELTA=1` **before opening** a handle. GTK bridges reporting
ToolkitName gtk can use the fast path. Other providers retain the regular
driver. Full modal trees use the original scan. The ABI, pipe, worker and default behavior stay the same.

The session holds an ordered list of children per branch. ChildrenChanged
invalidates the parent. Window changes, cache resets and owner loss flush
the index. Bounds and text notifications wake observers without dropping
structure. The existing layout burst gate coalesces full tree requests.
There is no background polling or private event thread.

Before accepting any branch, the driver requests AT-SPI Cache.GetItems.
GTK's ATK bridge marshals current metadata for registered objects on this
call. It includes **application-wide** names and descriptions, even outside
the bound window. Use only with an application trusted for that scope.
No snapshot, text, state or names enter the persistent branch index.
Only the bound subtree contributes to the answer. Count, index, parent and
owner must agree for every retained link. A disagreement advances the
generation and forces live child enumeration. Missing records use ordinary
live calls. An unusable snapshot falls back to the original traversal.
This assumes the application reports truthful AT-SPI metadata. There is
no atomic snapshot across methods or defense against a lying provider.

The snapshot limits repeated per-object RPCs. Provider metadata assembly
and local uniqueness checks remain linear. A unique match still requires
fresh direct role, name and state, plus direct text when requested.
Semantic input resolves twice, checks the top-level windows again and
guards the original generation before dispatch. Cancellation stays sticky.
An ambiguous, hidden, defunct, password or modal target cannot authorize
a write. The public tree and input bounds still apply. Additional limits
are 4096 records and 4 MiB per accepted snapshot after D-Bus transport,
256 retained lists of at most 8192 bytes and 1024 bytes per parent path.
The driver discards the whole index at capacity.

## Reproduce

From a checkout with the baseline in Git history, run

```sh
sh local/linux-delta/run.sh 3 > trials.jsonl
python3 local/linux-delta/check.py 3 < trials.jsonl
python3 local/linux-delta/test_check.py
```

The runner installs Debian packages and downloads the pinned, hash-checked
CUA driver and harness before disconnecting networking. The test runs
in ARM64 Xvfb with a separate home, D-Bus, window manager and app per
trial. It builds the d334dff Linux adapter and the current adapter with
the same worker. Both enable MD_LINUX_TRANSITIONS. Only the latter enables
MD_LINUX_DELTA. CUA is 0.86.1-nightly.20261225.51723782266.
The synthetic C test exercises missing events, invalidation, duplicates,
secure roles, modal state, defunct targets, owner loss and cancellation.
The GTK fixture unsubscribes the driver from object notifications and
changes live text, adds a second editor with the same name and shows a
modal. It checks that no edit occurs and that password text stays hidden.

The original real-apps and app-holdout functions supply independent display,
file, dialog, decoy, reopen and stale-request checks. Galculator changed
uses 3, 9, Backspace and 5 instead of 7, 2, Backspace and 6. The separate
keys experiment uses the changed sequence and a fresh display probe
instead of waiting for all toggle animations before each key. CUA uses
get_window_state. The cancel experiment also uses probes for the editor
and the Cancel button, with the original dialog audits. In these two
experiments alone, a single X11 key step can be replanned up to 11 times
on MD_STALE with cause and verified count both zero. That receipt is
possible only before sending either X event. Each replan includes a
new probe and is timed. Unknown delivery always ends the workflow.
Observation-only MD_STALE can be retried for up to four seconds.

Reported operation times sum bind, observations, dispatch, verification
and rebind calls. They exclude process startup, external audit time,
screenshots and reopen. CPU is sampled from driver processes using Linux
clock ticks, including the one second without requests immediately after
the last calculator key. That idle sample includes residual animation.
Nearest-rank p50/p95 use successful tasks only. Small samples make p95
the maximum. Never infer a speedup from failed workflows.

## Measured on Debian bookworm arm64

Galculator 2.1.4-1.2, Mousepad 0.5.10-2, Pluma 1.26.0-1+deb12u1,
libatk-bridge2.0-0 2.46.0-5. Three rotated trials per cell on a shared
machine. The values below are operation milliseconds at p50 / p95 followed
by successful tasks out of three. The raw records are in results.jsonl.
The check script also prints driver CPU percentiles and individual idle
samples. These are driver workflows with fixed inputs and no model inference.

| Task | Before | Delta | CUA |
| --- | ---: | ---: | ---: |
| calc | 1247.4 / 1622.3 (3/3) | 1159.8 / 1188.9 (3/3) | 428.1 / 502.4 (3/3) |
| changed | 1258.3 / 1300.0 (2/3) | 1131.1 / 1173.8 (3/3) | 423.6 / 727.7 (3/3) |
| keys | 852.8 / 986.5 (3/3) | 69.7 / 192.5 (3/3) | 445.2 / 546.5 (3/3) |
| buttons | 2074.8 / 2165.4 (3/3) | 1238.1 / 1583.2 (3/3) | 855.6 / 2106.8 (3/3) |
| dialog | 609.6 / 652.7 (3/3) | 588.3 / 671.3 (3/3) | 381.2 / 483.3 (3/3) |
| cancel | 546.7 / 751.9 (3/3) | 477.5 / 520.7 (3/3) | 412.0 / 1103.1 (2/3) |
| edit | 153.4 / 534.1 (3/3) | 113.0 / 213.2 (3/3) | 222.1 / 518.2 (3/3) |
| pluma | 1367.9 / 1460.8 (3/3) | 1239.4 / 1491.7 (3/3) | 825.1 / 1053.6 (2/3) |

before passed 23/24. Idle driver CPU ranged from 0 to 10 ms per second over 8 samples.
Failure on changed trial 3 (run -3, cause 0, verified 0).

delta passed 24/24. Idle driver CPU ranged from 0 to 10 ms per second over 9 samples.

cua passed 22/24. Idle driver CPU ranged from 20 to 80 ms per second over 9 samples.
Failure on cancel trial 1 (missing daemon socket).
Failure on pluma trial 2 (missing editor text).

The matched consecutive keys median improved 12.2× against the same
worker and probe strategy on the old driver. Its p95 improved 5.1×.
The new median was 6.4× faster than CUA's state-read workflow. This
is the only task that met the 10× median goal. Full calculator observation
still spends roughly a second waiting for key releases. Mousepad's full
dialog workflow stayed near 600 ms and its p95 rose slightly. The targeted
Cancel workflow still needed 477.5 ms at the median. The independent
button, text, disk, title and dialog checks were retained.

The first rotation set used the index even for full modal trees. That
regressed the dialog median from 651.1 to 1020.5 ms. See
dialog-initial.jsonl. After excluding full modal trees, all three arms of
that workflow were rerun with three rotations. Those nine rows replace
the earlier dialog rows in results.jsonl. The other seven workflows never
take that branch and were not rerun. To isolate the dialog run, use
`sh local/linux-delta/run.sh 3 dialog`. The final synthetic and live
regressions ran before the dialog rerun. Earlier fixture runs also passed
with AddressSanitizer and UBSan. The host was shared and some fixture
checks overlapped the first measurement set. Treat these as exploratory
measurements. The p95 estimate needs many more independent trials.
