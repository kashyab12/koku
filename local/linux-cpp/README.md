# Linux worker and GTK3

Run manually on native Linux ARM64 Docker from the repository root. Use
Python 3 with assertions enabled, curl and a checkout containing the
baseline commit. Pick a new output directory.

```sh
sh local/linux-cpp/run.sh /tmp/gtk-worker-new
python3 local/linux-cpp/report.py local/linux-cpp/raw
python3 -B local/linux-cpp/test_report.py
```

The launcher installs Debian packages in a disposable container, detaches
networking, verifies the [CUA release](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266)
Linux ARM64 archive SHA-256
`b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790`
and checks the CLI version. It runs Xvfb with Openbox, or Weston nested
on Xvfb with DISPLAY unset for Wayland clients. No host display, mounts,
global input or model. The launcher also runs the [native tests](../../platform/linux/run.sh)
with both switches off and on.

## Comparison

All arms run the same C++20 worker over the v1 pipes. **Before** uses
the Linux adapter at f803dcee07f77670885789136c55a82be4f05cb3.
**Pipeline** enables the [bounded request plan](../../platform/linux/README.md#optional-observation-experiments).
**Layout** adds the X11 label event hint. Each arm has three fresh sessions
with rotating arm order. Each session runs both Mako and CUA in alternating
order on one changing GTK window, reversing the initial order in round two.

The independent GTK cases follow the upstream nightly's
[window and token lookup](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_gtk3_test.rs#L59-L116),
[semantic edit and press](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_gtk3_test.rs#L1105-L1165)
and [stale and disabled cases](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/cua-driver-e2e/tests/harness_gtk3_test.rs#L518-L636).
This exercises their scenarios with a shared oracle. The upstream Rust
test runner and broader compatibility matrix remain untested here.

* Capture compares all decoded 640 × 360 RGB bytes against GDK on X11.
  Mako transfers raw BGRA. CUA returns encoded PNG and richer metadata.
  Weston must decline for both. No hardware GPU conclusions follow.
* Read changes Input before every pair, then checks its exact value and
  a unique Add. Edit and press require a fresh tree and an exact outcome
  from the GTK audit pipe. CUA uses a fresh snapshot token. Mako also checks
  Count, verifies preconditions and the postcondition through the worker,
  and may discard up to four stale trees before planning. No send repeats.
* Each session checks a superseded observation after mutating Input and
  rereading, then a disabled Add. Both must refuse without mutation.
  Disabling waits for GTK after-paint before the test begins. An earlier
  baseline pilot received stale instead of disabled after the preceding
  layout change. It stopped there. The frame barrier applies only to
  disabled setup. Timed actions have no fixture pacing.

Report times span the fresh lookup, local transport, result conversion,
all discarded preparations and final audit. Initial audit, fixture setup,
binding and reference byte comparison are outside. No warmups discarded.
Nearest-rank p50 and p95 use only pairs with both outcomes successful.
CPU uses the Linux process scheduler clock for all threads in each named
process. Divide total attempted CPU by that driver's successful outcomes,
including work spent on stale actions. This excludes child processes,
desktop services, D-Bus and other shared infrastructure. GTK may do
asynchronous work across measurement boundaries. Peak RSS uses VmHWM.
Mapped bytes sum file lengths for unique mapped paths in the final sample,
including shared libraries. Neither measures exclusive disk or memory
ownership. Client, server and worker provide different functionality.

## Observed 2026-12-26

Debian ARM64, GTK 3.24.38, G++ 12, C++20 at -O3 with the C bridge at
-O3 and the adapter at -O2. See [build hashes](raw/build.txt) and
[native results](raw/native.txt). Times and average process CPU per
success are in microseconds. Each row starts with 120 pairs. CUA
completed all supported tasks. The X11 layout arm includes pipelining.

| Desktop | Arm | Task | Pairs passed | Mako p50 / p95 | CUA p50 / p95 | Mako / CUA CPU |
|---|---|---|---:|---:|---:|---:|
| X11 | Before | Capture | 120 | 1420 / 4493 | 3690 / 11079 | 612 / 1447 |
| X11 | Pipeline | Capture | 120 | 1424 / 1971 | 3841 / 4609 | 486 / 1133 |
| X11 | Layout | Capture | 120 | 1386 / 1934 | 3690 / 4725 | 467 / 1108 |
| X11 | Before | Read | 120 | 1212 / 8520 | 3032 / 22018 | 1086 / 2212 |
| X11 | Pipeline | Read | 120 | 1037 / 1482 | 3196 / 4519 | 585 / 1239 |
| X11 | Layout | Read | 120 | 999 / 1797 | 2914 / 3920 | 579 / 1105 |
| X11 | Before | Edit | 120 | 6386 / 25575 | 5551 / 32195 | 5083 / 5010 |
| X11 | Pipeline | Edit | 120 | 5393 / 6500 | 5419 / 6759 | 2863 / 2683 |
| X11 | Layout | Edit | 120 | 5188 / 5850 | 4971 / 8530 | 2860 / 2605 |
| X11 | Before | Press | 103 | 7997 / 30887 | 17073 / 34036 | 7472 / 5232 |
| X11 | Pipeline | Press | 116 | 6262 / 8416 | 15313 / 22298 | 3576 / 3043 |
| X11 | Layout | Press | 120 | 13156 / 18263 | 12639 / 18164 | 4000 / 2727 |
| Weston | Before | Read | 120 | 1312 / 2859 | 15740 / 21217 | 848 / 2089 |
| Weston | Pipeline | Read | 120 | 1150 / 2150 | 15639 / 18178 | 720 / 1823 |
| Weston | Before | Edit | 120 | 5951 / 7626 | 30177 / 33335 | 3637 / 3431 |
| Weston | Pipeline | Edit | 120 | 5040 / 6770 | 30487 / 35348 | 3263 / 3590 |
| Weston | Before | Press | 120 | 15454 / 21245 | 89090 / 103093 | 9134 / 7331 |
| Weston | Pipeline | Press | 120 | 12255 / 18981 | 90269 / 98215 | 7812 / 6582 |

Only the Weston read met the 10× latency goal here. The CUA to pipeline
p50 ratios were 14.20, 13.42 and 13.28 by session. The pooled baseline
already led by 12×. X11 baseline press refusals were 7, 9 and 1. Pipeline
had 0, 0 and 4. Layout had none, discarding 79 preparation trees in the
120 presses and roughly doubling median latency compared with pipeline.
All stale presses left the GTK counter and entry unchanged. The two
negative tests passed for both drivers in all 15 sessions. Both declined
all 240 Weston captures per driver.

Peak process RSS across candidate sessions was 7,708 KiB versus 56,632
on X11 and 5,852 versus 36,788 on Weston. The worker plus adapter took
151,032 bytes versus 34,083,936 for the released CUA executable. The
corresponding mapped file totals were 9,150,704 and 39,099,560 bytes.
The compact worker requires a client and system dependencies. These
numbers do not establish a 10× installed footprint or CPU advantage.
CUA used less process CPU for presses on both desktops.

Keep the experiments opt-in. Three sessions on one tiny tree constrain
generalization. The arms used separate sessions and the baseline X11
tails were also long for CUA. Scheduling and shared load can explain
part of the differences. The faster pipeline still refused current-looking
presses. The extra observation cost of layout tracking bought stronger
completion here, with no proof it will do so across applications.

## Integrated C++20 rerun

The full launcher at 2b782cc completed all 15 sessions and native checks
with the switches off and on. [Build hashes](integrated/build.txt) identify
the final worker and bridge. Reproduce the following medians in milliseconds
with `python3 -B local/linux-cpp/report.py local/linux-cpp/integrated`.

| Display and mode | Task | Matched successes | Mako | CUA |
|---|---|---:|---:|---:|
| Weston before | Read | 120/120 | 1.432 | 16.944 |
| Weston pipeline | Read | 120/120 | 1.899 | 19.305 |
| Weston pipeline | Edit | 120/120 | 7.195 | 34.996 |
| Weston pipeline | Press | 120/120 | 14.087 | 90.843 |
| X11 before | Press | 100/120 | 10.233 | 16.820 |
| X11 pipeline | Press | 112/120 | 7.015 | 17.054 |
| X11 pipeline with layout | Press | 120/120 | 14.374 | 16.067 |

CUA passed all presses. Mako refused 20 and 8 stale X11 presses in the
first two modes respectively. Layout observation discarded 62 trees during
presses and completed all 120. The median driver CPU time per matched press
was still higher with layout (6.255 versus 5.047 ms) and on Weston with
pipelining (9.249 versus 7.796 ms). Both drivers declined Weston capture.

The Weston read advantage exceeded 10× even before pipelining. The pipeline
had a higher read median in this run. Separate sessions and changing CUA
times limit attribution. Keep both options disabled by default.
