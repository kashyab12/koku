# Local C++20 worker

One child process owns one v1 session at a time. The parent owns permission, target selection and reconciliation after uncertainty. No network endpoint, model, shell command, autofocus or input fallback is part of this worker. A trusted adapter is native code in the worker process. The parent must pin the absolute library path and keep both pipes private. Do not pass a model-supplied path or expose this protocol to an untrusted caller.

[worker.cpp](worker.cpp) owns request validation, binding state, observations, sequence execution and verification. [bridge.c](bridge.c) links the exact signatures from [md_driver.h](../include/md_driver.h) at startup. It handles C buffers, binary I/O, the monotonic clock and a reader thread for cancellation. Only that thread calls the cancel hook concurrently with the owner. The worker resolves all eight symbols before reading commands. The library and worker must have matching architecture and ABI. V1 has no version query.

[bridge.h](bridge.h) declares the private C interface used by both translation units. A RUN uses at most 32 steps on the stack with nine borrowed string slots per step. The reader owns a fixed 1 MiB request buffer. The owner maps one reusable reply buffer on demand, up to 64 MiB. Growing replaces the mapping without copying the last reply. Closing the binding returns those pages to the OS.

## Build and test

Run from the repository root with Clang, a C++20 standard library and Python 3.9+ for tests. Use a private output directory. The first command after setup builds just the executable. The checks build their own worker and [fake adapter](fake.c) and touch no desktop.

```sh
export MAKO_THREAD_SCRATCH_DIR=$(mktemp -d)
out="$MAKO_THREAD_SCRATCH_DIR"
sh engine/build.sh "$out"
export WORKER="$out/worker"
sh engine/check.sh "$out/release" release
sh engine/check.sh "$out/sanitize" sanitize
```

On macOS and Linux the release build uses -O3. The sanitizer build instruments the worker, bridge and fake with AddressSanitizer and UndefinedBehaviorSanitizer at -O1 with frame pointers and recovery disabled. These checks cover exercised paths only. The reader and adapter can still race in ways a fake cannot reproduce.

On Windows use MSYS2 CLANG64 with native Windows Python 3 on PATH. Run the same release commands above and use worker.exe. The fake DLL keeps the md_fake.so filename for the tests. Alternatively, from an x64 Developer PowerShell with LLVM Clang, the MSVC C++20 library and Windows SDK, build the worker directly.

```powershell
$out = Join-Path $PWD build
New-Item -ItemType Directory -Force $out | Out-Null
clang -std=gnu11 -O3 -c engine/bridge.c -o "$out/bridge.obj"
clang++ -std=c++20 -O3 engine/worker.cpp "$out/bridge.obj" -o "$out/worker.exe"
$env:WORKER = "$out/worker.exe"
```

### Test coverage and costs

Only use the fake for these tests.

- [test_worker.py](../local/tests/worker/test_worker.py) checks the reference client over real pipes, including cancellation on EOF. It times calls from prepared body through decoded reply, including scheduling, verification and fake work. Wait, tree and verified sends each use 200 warmups and 5,000 samples. The 1080p case fills and transfers 8,294,400 bytes per call with five warmups and 100 samples. On macOS and Linux the first child’s CPU and peak resident bytes include startup, correctness checks and warmups alongside timed calls. Executable size excludes linked libraries. These measurements exclude UI work and inference.
- [test_exact.py](../local/tests/worker/test_exact.py) checks both the v1-only fake and the exact fake, including revocation before and after dispatch.
- [test_bounds.py](../local/tests/worker/test_bounds.py) truncates the last string of a 32-step batch, checks zero sends, then checks exactly 32 sends for the valid batch.
- [test_parity.py](../local/tests/worker/test_parity.py) encodes requests independently of the client. It checks all reply fields and bytes for 483 replies, pins the SHA-256 of the full request and response stream, and checks ten isolated process exits including two pipelined replies. Coverage includes ID exhaustion, malformed bodies, capacity limits, stale generations, cancellation, partial delivery and refusal to replay. Deadline tests use a 30 ms fake delay against shorter budgets. Severe scheduling stalls before dispatch can change the expected prefix.

## Native adapters

Choose **one** native adapter. See the platform directories for dependencies, permissions and support. On macOS use

```sh
sh platform/macos/build.sh
export MD_ADAPTER="$MAKO_THREAD_SCRATCH_DIR/libmd_driver.dylib"
```

On Linux use

```sh
sh platform/linux/build.sh
export MD_ADAPTER="$PWD/platform/linux/libmd_linux.so"
```

On Windows continue in the Developer PowerShell above with CMake and a drive-absolute DLL path.

```powershell
cmake -S platform/windows -B "$out/native" -A x64
cmake --build "$out/native" --config Release --target md_driver
$env:MD_ADAPTER = "$out/native/Release/md_driver.dll"
```

Launch the worker directly with MD_ADAPTER set and stdin/stdout connected to binary pipes, or use [client.py](client.py). This example reads an authorized test window. Set FIXTURE_PID and FIXTURE_TITLE first.

```sh
PYTHONPATH=engine python3 -B - <<'PY'
import os
from client import Worker, TREE, words
with Worker(os.environ["WORKER"], os.environ["MD_ADAPTER"]) as w:
    opened = w.bind(int(os.environ["FIXTURE_PID"]), os.environ["FIXTURE_TITLE"])
    if opened.status != 1:
        raise SystemExit(f"bind failed {opened.status}")
    tree = w.call(TREE, words(1024 * 1024))
    print(tree.status, tree.generation, tree.used)
PY
```

For a fixture with a known Ready → Done transition, after inspecting a successful tree in the same session, a guarded press looks like

```python
from client import condition, step
press = step(tree.generation, 1, condition("label", "Status", "Ready"),
             condition("label", "Status", "Done"), role="button", name="Go")
result = w.run(press, budget=2000)
print(result.status, result.cause, result.verified)
```

## Pipe protocol v1

All fields are little endian, packed without alignment. Numbers default to unsigned 32-bit. A string is a byte count followed by that many bytes of UTF-8 including one final NUL. Zero count means NULL. Empty text has count one. Embedded NUL is invalid. A condition is three strings in order, role, name and expected value. NULL expected checks presence. An observation generation is an unsigned **64-bit** number. Preserve all bits, including in JavaScript.

Send one request at a time. Write body length in bytes (1 to 1,048,576), then a nonzero strictly increasing request ID, then the body. The length excludes both header fields. IDs never wrap within a process. The body starts with command, budget in milliseconds and binding ID. Both open commands use binding zero. Other requests use the successful OPEN request ID. Keep stdin open until the last reply arrives. Truncation, invalid framing, pipelining or EOF can end the worker and cancel work. Treat any lost reply to RUN as uncertain.

| Command | Remaining body | Successful result |
| --- | --- | --- |
| 1 OPEN | PID, flags, exact title string | Bind once and observe current generation. Flags 0 by default, 1 permits foreground operations if supported. |
| 2 WAIT | after (u64) | Current generation if after is zero, otherwise first available generation greater than after. Notifications may coalesce. Zero budget polls. |
| 3 TREE | capacity in bytes, at most 4 MiB | UTF-8 JSON array. |
| 4 FRAME | capacity in bytes, at most 64 MiB | Window-local, tightly packed BGRA8 from the top left. |
| 5 PROBE | condition | Current match. |
| 6 RUN | count 1–32, then exactly that many steps | All steps verified in order. |
| 7 CLOSE | none | Release session. V1 OPEN may bind again with a new ID. |
| 8 OPEN_EXACT_V1 | PID, zero flags, native ID (u64), process birth (u64), lifetime (u64), exact title string | Bind one authorized instance. See below. |

For cancellation, write **zero length and the outstanding request ID** instead of a request. No separate response. Cancel is sticky on the adapter until CLOSE. A late cancel may lose the race to completion. Use Worker.start, Worker.cancel and Worker.receive for split calls. Keep draining stdout. A wedged process requires an external supervisor. Termination cannot establish whether input was delivered.

Each reply starts with **36 bytes** in Python struct format `<IiiIQIII`. Fields are request ID, signed status, signed cause, verified prefix length, latest generation (u64), used bytes, width and height. Read exactly used bytes **only on status 1**. Only TREE and FRAME return bytes. Capacity zero is a size query. For insufficient capacity, status 0 reports required TREE bytes or FRAME width and height. Never infer data from failed reads. Reads bracket the result with generation checks. A change returns stale without payload. Only use a successful observation to plan input.

A step is generation (u64), operation, four signed 32-bit coordinates x, y, x2, y2, then three strings role, name, value, then the before and after conditions. Unused strings must be NULL and unused numbers zero.

| Op | Fields |
| --- | --- |
| 1 PRESS | role, name |
| 2 SET | role, name, value (may be empty) |
| 3 CLICK, 8 MOVE | x, y |
| 4 DRAG | x, y, x2, y2 |
| 5 SCROLL | x, y, signed horizontal and vertical steps in x2, y2 (positive right and down) |
| 6 KEY, 7 TEXT | nonempty chord or text in value |

All steps are parsed before any input. Each generation must equal both the worker’s last observation and a fresh immediate read. The adapter gets that exact supplied generation for its own final check. No generation wildcard or increment assumption exists. Later steps must match the generation observed at the preceding verification. When a successor generation is unpredictable, issue one step, inspect the result, then plan the next.

Before sending, the before condition must match and the after condition must be unmet. A single dispatch is followed by a fresh probe. An unmet probe waits for generation changes within the same budget. A match must remain in one generation across the probe. This checks observable state, not causality or durability. V1 cannot verify a purely visual effect without an accessible postcondition. Do not issue input when the desired effect cannot be checked. A changed generation alone never verifies a step.

Statuses follow the header. 1 means success, 0 unmet, -1 refused, -2 unknown, -3 stale, -4 unsupported, -5 cancelled and -6 timed out. RUN reports the number of verified steps even on failure. A preflight failure or explicit adapter refusal, stale or unsupported send stops before that step takes effect under the ABI. An uncertain send or incomplete verification returns -2 with the underlying result in cause and blocks more sends until close. Read state to reconcile first. No automatic replay, rollback or cross-process deduplication exists. A failed sequence can have a committed prefix.

Budget is 1–60,000 ms for the entire request, starting when its body is received, except immediate WAIT. CLOSE always performs cleanup. The clock limits admission and verification, not response transfer. V1 only takes a timeout on wait. Blocking native calls can exceed the budget, including bind before a cancellable handle exists. A late dispatch cannot be reported as verified. A parent needing a hard wall-clock limit must cancel and supervise the process independently.

## Offscreen macOS integration check

With the macOS adapter and fixture sources present, build the release worker and native library as above. Run from an existing accessibility-authorized test environment. The fixture exits on activation. The worker receives no foreground permission.

```sh
clang -fobjc-arc -Wall -Werror -framework AppKit platform/macos/Fixture.m -o "$MAKO_THREAD_SCRATCH_DIR/lab"
env PYTHONPATH=engine python3 -B local/tests/worker/test_macos.py "$MAKO_THREAD_SCRATCH_DIR"
```

The test alternates press and field entry for 20 measured rounds after one warmup. Each interval starts before the generation read and ends with the worker's verified reply. A separate pipe checks the application state after timing. The final duplicate button must leave the counter unchanged. This measures one small AppKit application and excludes model inference, picture capture and application startup.

## Frame memory after close

On macOS, run `env PYTHONPATH=engine python3 -B local/tests/worker/check_residency.py "$out"` after
`sh engine/check.sh "$out"`. Use only a private test build with the fake
adapter. The test samples worker RSS after binding, after a synthetic 1080p
frame and after closing the binding while the worker is still running.
It reports eight launches and sets no performance threshold.

On one arm64 Mac, eight launches per revision in alternating order gave
median RSS of 1,504 / 9,648 / 9,648 KiB before the change (86d2f21) and
1,488 / 9,600 / 1,488 KiB with explicit mappings. This measures release of
one frame buffer. Other allocations and OS capture surfaces are outside
this test.

## Optional exact binding v1

Use a fresh, privately piped child per authorized window. A trusted parent
pins both binaries and supplies the identity from its own authorization
record. Never accept these fields from the model. Command 8 uses the v1
header, binding zero, 1–60,000 ms budget and the usual 36-byte reply. Its
remaining body is Python `<IIQQQ` followed by the v1 title string. PID must
be 1–2147483647, flags zero, all three u64 fields nonzero and title nonempty.
Use BigInt for every u64. On success use the request ID as the binding for
commands 2–7. A legacy worker refuses command 8. A current worker requires
both optional symbols in [md_exact.h](../include/md_exact.h) or returns
unsupported (-4). On any failed bind discard the child. Never fall back to
PID/title OPEN. Even malformed command 8 disables later legacy OPEN in an
unbound child. Entering exact adapter admission consumes the child even on
failure. CLOSE retires an exact session permanently.

The worker validates after each successful wait, including the reads bracketing
observations, and again after the two input probes before dispatch. A failed
identity check retires the grant. The adapter still owns its final generation
and target checks. No worker check is atomic with a native application call.
A loss during postflight causes unknown delivery, with the verified prefix
preserved. Reconcile separately and never replay an uncertain operation.

Write two zero u32 words to revoke the child permanently, even while idle.
There is no acknowledgement. The existing zero-length frame with active
request ID cancels that request and retires an exact binding. EOF also
cancels active work. The reader invokes sticky cancellation on a published
session. Before publication it records cancellation for the owner. A
cancelled wait reports -5. Cancellation while verifying a dispatch reports
-2 with cause -5. A late cancellation can lose to a committed reply.
Stop issuing requests and discard any racing output on revocation. Close
stdin, drain stdout and supervise exit. Neither a native call nor a blocked
pipe write has a hard deadline. Killing a worker cannot establish delivery.

### Linux X11

**Keep command 8 disabled for general Linux applications.** The ordinary
Linux adapter lacks the two optional symbols. Even with a lifetime marker,
a matching PID, native title and XID cannot prove which accessible window
belongs to that XID. GTK can assign two unique accessible names that swap
the native titles. The general build below returns unsupported (-4) from
exact bind, so no semantic read or input can be admitted. Never fall back
to v1. Existing v1 callers can still use a separate legacy session.

Keep `MD_LINUX_DELTA` and `MD_LINUX_GRAPH` unset for window-only work. The Linux worker
rejects command 8 with unsupported (-4) when `MD_LINUX_DELTA=1` or `MD_LINUX_GRAPH=1` before
calling the adapter. The direct fixture ABI rejects it too. GTK's
AT-SPI Cache.GetItems returns application-wide metadata even when the
caller plans to filter to one window. Legacy-only sessions are unchanged.

The only Linux positive case is a cooperating test fixture. Do not ship
`md_fixture_only.so` or set fixture variables in a host. The fixture
publishes the authorized widget's native XID and a per-instance marker
over a private pipe. The parent independently resolves that marker on
the same widget's AT-SPI description, checks the application PID and
records the unique bus owner and object path. This mapping never uses
the title. The test parent passes one `MD_FIXTURE_GRANT` string of the
form `pid/xid/birth/lifetime/owner|path` to the child. Numeric fields
are decimal. Birth is field 22 of /proc/PID/stat. The X property
`_MAKO_CU_LIFETIME_V1` is CARDINAL, format 32, two words low then high.
Only a private test server with a trusted cooperating application is in
scope. Other X clients can forge properties and other applications can
misrepresent accessibility objects. This is no production attestation.

The test adapter compares the grant with the actual pinned native and
accessible targets and stores it for validation. [linux_fixture.patch](linux_fixture.patch)
is applied **only** to a generated driver in the output directory. The
test driver admits PRESS alone and checks the generation, identity,
lifetime and cancellation after the last lookup before dispatch. Loss
before dispatch prevents the click. Loss detected after delivery yields
unknown. Changes between checks can be missed and no native check is
atomic with a remote action. Revocation still requires the private pipe.

Inside a disposable Debian bookworm container with only the relevant
sources, install the [Linux test dependencies](../platform/linux/isolated.sh)
plus python3, python3-pyatspi, patch and x11-utils. Do not mount a desktop.
From the repository root run

```sh
out=$(mktemp -d)
CC=gcc CXX=g++ sh engine/build.sh "$out" release --with-fake
sh engine/build_linux_exact.sh "$out" --fixture
env PYTHONPATH=engine python3 -B local/tests/worker/test_exact.py "$out/worker" "$out/md_fake.so" "$out/md_fake_exact.so"
NO_AT_BRIDGE=0 GTK_A11Y=always GDK_BACKEND=x11 timeout 30 xvfb-run -a \
  dbus-run-session -- env PYTHONPATH=engine python3 -B local/tests/worker/test_linux_exact.py "$out"
```

The second command also builds the general v1-only adapter as
`md_linux_exact.so` for the rejection tests. Omitting `--fixture`
builds just that library. The GTK fixture reports its click count over
the private pipe independently of worker replies. Tests cover swapped
names, missing or wrong mapping, deletion with XSync on the third Add
name lookup, loss after a click, sticky loss on restoration, same-title
replacement and one verified press. These are correctness checks with
no model inference or comparative throughput claim.
