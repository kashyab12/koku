# GTK3 on Linux ARM64 against CUA nightly, 2026-12-26

Mako e1148d4 and CUA 0.86.1-nightly.20261225.51723782266 both passed
every read and edit. With lookup included, Mako's median read and edit
were 2.53× and 1.53× faster on X11, 13.29× and 10.33× faster on Weston.
CUA had lower medians for prepared X11 edits and static X11 capture.

**Press reliability favored CUA.** Mako rejected 8/120 on X11 and 5/120
on Weston as stale. GTK confirmed no change on each rejection. CUA
passed all 240 presses. Successful press latencies exclude these failures.
On Weston both declined every window capture, 120 per driver. Mako
returned MD_UNSUPPORTED and CUA reported surface_identity_unproven.
The [stable release comparison](../linux-cua/README.md) is a separate run.

Each driver attempted 120 per row. Times are p50 / p95 milliseconds,
nearest rank across pairs where both passed. Pass counts show Mako then CUA.

| Session | Task | Mako / CUA passes | Matched | Mako ms | CUA ms | Mako prepared ms | CUA prepared ms |
|---|---|---:|---:|---:|---:|---:|---:|
| x11 | read | 120 / 120 | 120 | 1.149 / 1.810 | 2.910 / 5.999 | — | — |
| x11 | edit | 120 / 120 | 120 | 3.159 / 3.743 | 4.844 / 6.871 | 1.910 / 2.403 | 1.696 / 2.359 |
| x11 | press | 112 / 120 | 112 | 3.243 / 4.224 | 11.217 / 20.119 | 2.024 / 2.538 | 8.578 / 16.447 |
| x11 | capture | 120 / 120 | 120 | 4.298 / 5.272 | 3.920 / 4.844 | — | — |
| wayland | read | 120 / 120 | 120 | 1.205 / 2.644 | 16.016 / 19.858 | — | — |
| wayland | edit | 120 / 120 | 120 | 2.945 / 6.271 | 30.433 / 35.688 | 1.796 / 3.647 | 14.753 / 17.217 |
| wayland | press | 115 / 120 | 115 | 7.312 / 13.316 | 90.941 / 97.193 | 4.501 / 7.112 | 70.463 / 75.227 |
| wayland | capture | 0 / 0 | 0 | — | — | — | — |

[samples.csv](samples.csv) records each measured attempt. Position 0 ran
first. Total microseconds include preparation and audit. Failed attempts
have blank durations. Mako's X11 stale presses split 4 first and 4 second.
All five Weston refusals came when Mako ran first. From pair 2 onward,
Mako going first follows its own previous press. Second follows CUA.
The pattern alone cannot identify the trigger.

## Why a fresh press can be stale

The [event callback and guard](https://github.com/Verbiflow/mako-driver/blob/e1148d4048759abdfeae37aae66159be546f474e/platform/linux/driver.c#L242-L270)
advance the generation for every delivered AT-SPI event from the bound
application. A fresh tree drains queued events but does not update the
caller's previously sampled generation. [md_send](https://github.com/Verbiflow/mako-driver/blob/e1148d4048759abdfeae37aae66159be546f474e/platform/linux/driver.c#L554-L628)
checks that generation on entry and again before dispatch. A late event
from a previous action can invalidate the next press even when Add is
unchanged. The pipe query confirms GTK state but does not flush AT-SPI.

In a separate diagnostic session per backend, [trace.c](trace.c) wraps
the adapter's GDBus callback with LD_PRELOAD and records only signals
that actually changed the generation between sampling and send completion.
The driver source and library stay unchanged. [diagnose.py](diagnose.py)
checks the generation delta against event count plus one for a successful
send. In [X11](x11-events.csv) and [Weston](wayland-events.csv) rows,
status 1 means success and -3 means stale. Events list signal, detail and
first integer. A digits marker means the text payload was numeric, as
expected from the count label. Each trace includes 40 edit and 120 press
pairs plus four warmups per task (negative indices). No trace timings
enter the comparison.

Including warmups, 15 of 16 stale X11 presses and all 3 stale Weston
presses coincided with BoundsChanged events. The other X11 rejection
coincided with VisibleDataChanged. Every stale generation delta was fully
accounted for by the recorded events. An [earlier X11 diagnostic](first-x11-events.csv)
with 40 scored press pairs and no payload classification caught one
stale press with TextChanged delete, TextChanged insert and VisibleDataChanged.
These observations establish a mechanism. They do not identify which
events caused each uninstrumented failure, the originating widget, or
whether a particular invalidation could safely be ignored.

## Measurement

Three fresh sessions per backend. Each task has four warmup pairs and 40
measured pairs per session. Mako goes first on even pairs, CUA on odd.
Run order is capture, read, edit, press. X11 uses Xvfb with Openbox.
Wayland uses a real Weston compositor nested on Xvfb. Clients run with
DISPLAY unset and GDK_BACKEND=wayland there. Neither environment measures a
physical display, GPU desktop, GNOME or KDE.

Both drivers bind to the same active undecorated GTK3 window by PID and title.
One Python client uses persistent private Unix sockets and line-delimited
JSON. Timing starts after the GTK preflight and includes lookup, tool
dispatch, serialization, driver checks and a final synchronous GTK pipe
query. Prepared times subtract initial lookup and generation sampling.
Policies and internal readbacks can differ. These are client costs for
these bindings on this fixture. They do not isolate language overhead or
measure full agent latency.

* **Read** changes the entry through GTK for each pair and requires both
  trees to identify Input, its exact new value and Add.
* **Edit** replaces the entry with distinct equal-length strings.
  **Press** must increment the GTK count by exactly one. The other field
  must stay unchanged. A rejected operation must leave both fields intact.
  A mismatched audit or unexpected error aborts the run. No retries.
* **Capture** compares every decoded 640×360 RGB frame with an independent
  GDK window snapshot taken before the block. The window is static.
  Mako BGRA is encoded by Pillow at PNG level 1, CUA returns PNG directly.
  Both include base64 and decoding. This does not test freshness.

## Native paths and bindings

* [Mako at e1148d4](https://github.com/Verbiflow/mako-driver/tree/e1148d4048759abdfeae37aae66159be546f474e/platform/linux)
  builds a C11 shared library at -O2. The [adapter](adapter.py) uses Python
  ctypes and the [C ABI](../../include/md_driver.h). The [driver](../../platform/linux/driver.c)
  calls AT-SPI over GLib GDBus, including EditableText.SetTextContents and
  Action.DoAction. It checks a generation sampled before tree lookup and
  resolves the role and name again. [XCB](../../platform/linux/x11.c)
  uses X-Resource for PID checks and XComposite and GetImage for pixels.
  Accessibility works independently of X11 on Weston.
* [CUA's Linux crate](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-linux/Cargo.toml)
  uses [native Rust AT-SPI via zbus](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-linux/src/atspi/native.rs),
  [x11rb](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-linux/src/x11/mod.rs)
  and [Wayland protocol bindings](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-linux/src/wayland/mod.rs).
  The client calls the released embedded server with get_window_state,
  then set_value or click with a fresh snapshot token for actions. No
  Python AT-SPI bridge or model is involved. We did not trace which
  internal fallback CUA selected for individual calls.

## Reproduce

Run from the repository root on native ARM64 with Docker, curl and Python 3.
Use a new output directory. To reproduce the driver revision, use the
experiment folder alongside the driver files from e1148d4. The script
downloads dependencies, disconnects the container network, then verifies
the binary and runs with private homes, sockets and D-Bus sessions.
No desktop mounts. Debian 12.15, GTK 3.24.38, Python 3.11.2 in Docker on
Apple silicon. Package revisions and host scheduling can vary.

```sh
python3 experiments/linux-latest-benchmark/summary.py
sh experiments/linux-latest-benchmark/isolated.sh /tmp/linux-nightly-results
```

The [nightly release](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266)
was the newest published cua-driver-rs nightly found on GitHub at the
time of testing. The release tag resolved to 6d0ed90e7ed372a47125dd87e5144eb5b814a46c.
The script checks the reported CLI version and the GitHub Linux ARM64
binary archive SHA-256. Archive and driver source hashes follow.

```
b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790  cua.gz
bc4e67a02820b5ed3f6bca32139c2ea9719e797c3814776db5cf10b704ad0e3b  platform/linux/driver.c
9d6e4f25a014af14d3a42fbe939d6e62d4e3f4ac706970a56872414d1cfdf9c2  platform/linux/x11.c
2aa04ec53401350c7c81a55910730059275c0863e2cb01b1da2fe7d020c67a73  platform/linux/internal.h
e0a054052500528583f53b6ca82628a9148ea48a15714255d410ef9c501d33ba  platform/linux/build.sh
f3002bbf5db80909b14b59d0706ee8754f0d5133819633abe44d722c5b3ec408  include/md_driver.h
```
