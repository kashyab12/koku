# Linux GTK comparison, 2026-12-25

Mako's median fresh read was 2.64× faster on X11 and 11.85× faster on Weston.
Edits including lookup were 1.67× and 9.03× faster respectively. Prepared X11
edits and X11 PNG capture were close. Weston presses were 11.69× faster.
**X11 presses lost reliability.** Mako rejected 20/120 as stale versus 0/120
for CUA. GTK confirmed no increment on each rejection. Do not project the
successful press timings onto all attempts. Neither provided Weston window pixels.

Each cell with times gives p50 / p95 in milliseconds, nearest rank over pairs
where both passed. Each driver attempted 120 per row. Ratios divide CUA p50 by
Mako p50 only for fully successful tasks.

| Session | Task | Mako / CUA passes | Matched | Mako ms | CUA ms | Mako prepared ms | CUA prepared ms |
|---|---|---:|---:|---:|---:|---:|---:|
| x11 | read | 120 / 120 | 120 | 1.254 / 1.792 | 3.316 / 4.758 | — | — |
| x11 | edit | 120 / 120 | 120 | 3.415 / 4.345 | 5.710 / 6.738 | 2.099 / 2.814 | 2.119 / 2.654 |
| x11 | press | 100 / 120 | 100 | 3.610 / 4.231 | 10.774 / 17.638 | 2.227 / 2.711 | 7.329 / 13.662 |
| x11 | capture | 120 / 120 | 120 | 4.647 / 5.477 | 4.691 / 6.220 | — | — |
| wayland | read | 120 / 120 | 120 | 1.384 / 3.121 | 16.398 / 22.328 | — | — |
| wayland | edit | 120 / 120 | 120 | 3.496 / 4.952 | 31.575 / 34.956 | 2.163 / 3.239 | 14.902 / 17.282 |
| wayland | press | 120 / 120 | 120 | 7.818 / 11.768 | 91.419 / 98.177 | 4.823 / 7.357 | 70.408 / 74.857 |
| wayland | capture | 0 / 0 | 0 | — | — | — | — |

## What was timed

* Three new sessions per backend, each with four unscored warmup pairs then
  40 measured pairs per task. Order alternates within a task. Tasks run in
  capture, read, edit, press order on the same active undecorated GTK3 window.
  Sessions use Xvfb + Openbox or Weston nested on Xvfb with DISPLAY removed.
  The final runs left no desktop processes between sessions. Earlier pilots
  with lingering compositors are excluded.
* After binding by PID and title, a single Python client calls both private
  servers over persistent Unix sockets using line-delimited JSON. Mako uses
  a Python ctypes adapter and CUA its embedded daemon with default permissions.
  Results include serialization, tool policies, and driver-specific checks.
  CUA can perform its own edit readback. These are client times, not isolated
  C or Rust costs, agent latencies or measures of other desktops.
* Start at fresh lookup, end after an independent synchronous pipe query
  of GTK entry and counter values. The preflight query is outside timing.
  Each read pair has new text and both trees must identify Input, its exact
  text and Add. Edits replace text with distinct equal-length strings.
  Presses must increment once. Both check the other field stayed unchanged.
  The prepared columns remove the initial tree and target lookup, including
  Mako's pre-tree generation sample. Mako sends that generation plus role
  and name. CUA uses the fresh element token. No retries. Stale refusals
  occurred between sampling and dispatch. The specific event is unknown.
* X11 capture requires the same static 640×360 RGB pixels after PNG delivery,
  base64 and decode. The adapter encodes Mako BGRA via Pillow at level 1.
  CUA supplies PNG directly. This measures a static window, not frame freshness.
  Weston returned MD_UNSUPPORTED and surface_identity_unproven respectively.
* [samples.csv](samples.csv) contains measured attempts only. Timings are in
  microseconds. Total includes preparation and audit. Position zero ran first.
  Failed attempts have no timings. Unexpected errors abort the run.

## Reproduction

From the repository root run `python3 experiments/linux-cua/summary.py` for
the saved data or `sh experiments/linux-cua/isolated.sh /tmp/new-linux-results`
with a new output directory, Docker, curl and Python 3. Use native ARM64 for
comparison. The script installs Debian packages, disconnects the container
network and uses a private bus, home and sockets with telemetry disabled.
No host desktop or bind mounts. Package versions can drift.

Measured on Docker ARM64 on a Mac, Debian 12.15, GTK 3.24.38, Python 3.11.2,
Mako built with the Linux build script at -O2. The official
[CUA 0.86.0 release](https://github.com/trycua/cua/releases/tag/cua-driver-rs-v0.86.0)
was the latest stable driver observed. The newer 0.86.1 was nightly.
The script checks the published Linux ARM64 binary archive digest and CLI
version. SHA-256 of the tested sources follows.

```
bc4e67a02820b5ed3f6bca32139c2ea9719e797c3814776db5cf10b704ad0e3b  platform/linux/driver.c
9d6e4f25a014af14d3a42fbe939d6e62d4e3f4ac706970a56872414d1cfdf9c2  platform/linux/x11.c
2aa04ec53401350c7c81a55910730059275c0863e2cb01b1da2fe7d020c67a73  platform/linux/internal.h
e0a054052500528583f53b6ca82628a9148ea48a15714255d410ef9c501d33ba  platform/linux/build.sh
f3002bbf5db80909b14b59d0706ee8754f0d5133819633abe44d722c5b3ec408  include/md_driver.h
```
