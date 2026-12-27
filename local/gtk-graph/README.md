# GTK window graph pilot

Set MD_LINUX_GRAPH=1 only in a disposable GTK test process. This enables
the existing GTK delta and transition paths plus a graph per bound handle.
Closing or rebinding drops it. No engine, command, wire or public ABI change.

The provider's unique bus owner, window object and node path identify a
vertex. Parent and ordinal are separate dependencies. A full traversal
stages changes, keeps unaffected vertices and selector buckets, and
retires unreachable nodes after success. An object event marks a vertex,
a children event marks its subtree, and cache or window events request
full repair. Repeated notifications set the same bits. Generation and
authority checks still apply on every action. The graph stores at most
2,048 vertices with paths up to 1,024 bytes each plus a bounded staging
set during repair. The original child-list and snapshot caps still apply.
The index hashes role/name pairs. A foreground key dependency retains
one caller-supplied selector, path and optional value digest. No editable
text is retained. Digests are sensitive and stay in memory.

For exact chooser buttons or editor textboxes, a previous unique hit
predicts a path. A cold chooser can seed just its ancestry from GTK rows.
A fresh canonical Collection.GetMatches asks for all showing, visible
candidates including those outside the cache. The adapter reads each
candidate and compares exact names, rejects ambiguity, checks each live
edge and ancestor back to the bound window, queries unsafe states
separately, and rechecks the exact hit. Text values are read separately.
A missing prediction, mismatched path, unsupported query or more than
16 candidates triggers ordinary traversal. A full traversal also runs
after 16 hits to reconcile unrelated changes. Missing GTK rows use
batched siblings and defer irrelevant names. A key following a positive
button or textbox probe at this generation rechecks that dependency
after the worker's negative effect check. The existing worker keeps its
deadline, binding, revocation, generation and verified effect checks.

The bulk query assumes GTK returns complete, correctly mapped matches.
The provider may walk a much larger hidden tree than the reply limit.
A dishonest provider, reuse of the identical object path with identical
metadata, and changes between the final check and delivery remain outside
the guarantee. No atomic dispatch or real-desktop support is claimed.
Cold GTK snapshots still expose app-wide metadata to the adapter.
The opt-in is unsuitable for a general backend.

## Reproduce

From the driver root with ARM64 Docker, run these commands separately.

```sh
sh local/gtk-graph/run.sh check
sh local/gtk-graph/run.sh trace > trace.jsonl 2> trace.log
grep '^scan ' trace.log
sh local/gtk-graph/run.sh bench > trials.jsonl
python3 local/gtk-graph/report.py < trials.jsonl
git apply --check engine/linux_fixture.patch
```

The runner reuses the chooser-cost image recipe and checks both pinned
digests before the benchmark. Provisioning needs network access. Tests
run disconnected under Xvfb with fresh homes and private session buses.
For the recorded pilot the same disconnected container was reused, with
release and instrumented builds compiled separately. The trace counts
synchronous and asynchronous calls inside resolve only. Bytes are the
sum of reply GVariant sizes, excluding headers, requests and signals.
A zero visited count indicates the indexed path bypassed walk.

## Measurements on 7f13555 plus this patch

Two pilots on one shared ARM64 Docker VM used Mousepad 0.5.10-2 and
libatk-bridge2.0-0 2.46.0-5. Each used six balanced permutations per task,
one trial per arm in each permutation. Fresh uses the existing
MD_LINUX_DELTA=1 and checked_step chooser client. Graph uses the same
client with MD_LINUX_GRAPH=1. Both use the same worker. The third arm uses
the digest-verified 0.86.1-nightly.20261225.51723782266 CUA binary.
CUA uses foreground press_key. Mako requires extra predicates and a
verified receipt. No unknown delivery is retried.

A separate observer checks the chooser role, captures its open state
and confirms only the original window remains after Escape. In the editor,
the observer checks each of four typed letters against the whole buffer.
After the first edit both clients rebind to the changed title. No disk
persistence is claimed. Timing includes bind through the final independent
check, including the open screenshot, rebindings and replans. Construction
is separate. CUA initializes MCP there and Mako first handshakes at bind.
The final screenshot and the common one-second GTK allowance are outside.
CPU uses process tick deltas. Peak is summed VmHWM, so process peaks may
be asynchronous. Observer, bus and desktop resources are excluded.

The diagnostic chooser comparison in trace.txt found 427 async calls
per existing scan versus 36 with the graph. Synchronous calls fell from
28 to 7 cold and 7 to 6 warm. Cold reply bytes fell from 127,168 to
120,248 and warm bytes from 125,876 to 896. There were two existing
scans versus three graph scans including a final predispatch check.
Total resolver calls fell from 889 to 127. This is a single trace.
The editor traded more calls for smaller replies. A warm resolve used
18 async and seven synchronous calls for 564 reply bytes versus three
async and eight synchronous calls for 101,531 bytes.

Early prototypes aborted during GTK lazy child creation and exhausted
the client's 12 attempts. Completing the initial traversal fixed that
case with the chooser client. A faster loop without the chooser client's
event drain also exhausted its retries in development. Use the specified
client. The final cold chooser path verifies GTK candidates directly.
These tests do not establish sustained speed, portability or a release
gate. No Wayland, live desktop, general command 8 or production test.

## Outcomes

All 72 timed attempts verified. Graph was faster in nine of twelve paired
chooser blocks and six of twelve editor blocks. The one-minute guest load
at trial start ranged from 3.60 to 5.06. These are nearest-rank p50/p95
milliseconds. At twelve samples the p95 is the maximum.

| Task | Arm | Wall | Driver CPU | App CPU |
| --- | --- | --- | --- | --- |
| Chooser | Fresh | 432.58/773.22 | 60/320 | 90/330 |
| Chooser | Graph | 414.84/759.80 | 40/200 | 80/370 |
| Chooser | CUA | 157.04/476.94 | 30/180 | 60/320 |
| Editor | Fresh | 118.46/264.69 | 30/90 | 40/100 |
| Editor | Graph | 100.05/396.39 | 20/130 | 50/150 |
| Editor | CUA | 56.51/246.44 | 20/130 | 20/50 |

The Cancel median fell from 334.51 to 309.72 ms. CUA reached 64.41 ms.
GTK layout and the client drain dominate this task even after shrinking
the scan. Editor wall time was inconsistent. In the first pilot graph
lost at the median, 217.06 versus 134.97 ms. The combined editor tail
also worsened. Keep this experimental. See summary.txt for both runs,
startup and memory. Reproduce the combined table with

```sh
cd local/gtk-graph
cat first.jsonl repeat.jsonl | python3 report.py
```

Both native X11 runs passed 330 checks across 16 modes plus label and
web-dialog unit tests. The dropped-event fixture unsubscribed from
provider events and checked value changes, silent duplicate renames,
sensitivity, same-slot replacement, modality, cancellation, redaction,
bounded refresh and preservation of a clean sibling's index. A second
fixture introduced a duplicate between the chooser probe and Escape.
No incorrect writes or keys reached the fixtures. The exact fixture
patch passed git apply --check. No exact engine build was run.
