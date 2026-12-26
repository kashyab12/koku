# Offline local scorecard

Recorded snapshot · comparator 0.86.1-nightly.20261225.51723782266

Manifest SHA-256 `cee4693a56af3b0da46e34613f922d15b402388d7673a21f05da2d14075ff68c`

**No universal result.** No suite measures full installed size or production replacement.
See local/scorecard/README.md to regenerate this file and the per-session score.json.

1. Require all effects and controls. Failed or unsupported attempts carry costs but get no ratio.
2. Screen each task at 10× on both p50 and p95 in every session. Require at least three sessions
   with 20 pairs each. Pilot gaps guide experiments only.
3. Measure end-to-end workflows, startup, CPU, resident memory and installed bytes separately.
   Each needs a Mako budget of CUA ÷ 10 on equivalent completed work for a tenfold result.

All pairs of costs read **Mako / CUA** in ms unless marked. Wall shows nearest-rank p50·p95
or means for sessions under 20 pairs. CPU shows mean driver cost. Win32 uses batch totals
divided by attempts. Matched means both succeeded. Ratios use the least favorable session per
rank, CUA divided by Mako. Need is the largest further divisor required to meet the wall target.
A dash means unavailable or ineligible. Tables never pool configurations or files from different suites.

## GTK applications

Driver call sums including bind. Launch, registration, external verification and relaunch are outside.
CPU through checks includes 10 ms ticks. RSS sums driver snapshots. No storage data.
The first run stops at failures. Each later file is a separate two-order pilot.
Matched app effects do not establish equivalent metadata or a full desktop workflow.

### real-apps results

No negative controls.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| edit | 0 / 2 of 2 | 0 | 100.301 / 332.393 | — | 55.000 / 100.000 | — | — | — | incomplete |
| calc | 0 / 2 of 2 | 0 | 75.422 / 512.684 | — | 40.000 / 170.000 | — | — | — | incomplete |
| dialog | 0 / 2 of 2 | 0 | 51.608 / 525.031 | — | 35.000 / 175.000 | — | — | — | incomplete |
| buttons | 0 / 2 of 2 | 0 | 25.035 / 594.485 | — | 15.000 / 105.000 | — | — | — | incomplete |

Max sampled RSS KiB across attempts 6128 / 82480.

| Matched task | Mean bind | Mean reads | Mean actions |
|---|---:|---:|---:|
| edit | — | — | — |
| calc | — | — | — |
| dialog | — | — | — |
| buttons | — | — | — |

### real-apps gtk-workflows

No negative controls.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| edit | 2 / 2 of 2 | 2 | 192.794 / 156.204 | 192.794 / 156.204 | 85.000 / 55.000 | 85.000 / 55.000 | 0.598 | 16.734× | pilot |
| calc | 2 / 2 of 2 | 2 | 1447.922 / 355.190 | 1447.922 / 355.190 | 255.000 / 85.000 | 255.000 / 85.000 | 0.237 | 42.274× | pilot |
| dialog | 2 / 2 of 2 | 2 | 657.117 / 363.936 | 657.117 / 363.936 | 130.000 / 90.000 | 130.000 / 90.000 | 0.549 | 18.216× | pilot |
| buttons | 2 / 2 of 2 | 2 | 1506.086 / 567.762 | 1506.086 / 567.762 | 310.000 / 85.000 | 310.000 / 85.000 | 0.362 | 27.594× | pilot |

Max sampled RSS KiB across attempts 7836 / 82228.

| Matched task | Mean bind | Mean reads | Mean actions |
|---|---:|---:|---:|
| edit | 53.807 / 5.600 | 48.392 / 128.194 | 90.594 / 22.410 |
| calc | 10.441 / 3.739 | 1179.130 / 333.551 | 258.351 / 17.900 |
| dialog | 14.616 / 5.959 | 519.604 / 254.681 | 122.897 / 103.296 |
| buttons | 6.518 / 5.090 | 1114.947 / 341.829 | 384.621 / 220.844 |

### real-apps gtk-workflows-repeat

No negative controls.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| edit | 2 / 2 of 2 | 2 | 181.483 / 192.183 | 181.483 / 192.183 | 60.000 / 60.000 | 60.000 / 60.000 | 0.906 | 11.034× | pilot |
| calc | 2 / 2 of 2 | 2 | 1452.821 / 360.654 | 1452.821 / 360.654 | 270.000 / 85.000 | 270.000 / 85.000 | 0.240 | 41.727× | pilot |
| dialog | 2 / 2 of 2 | 2 | 647.551 / 385.380 | 647.551 / 385.380 | 135.000 / 100.000 | 135.000 / 100.000 | 0.561 | 17.825× | pilot |
| buttons | 2 / 2 of 2 | 2 | 1642.660 / 588.137 | 1642.660 / 588.137 | 525.000 / 105.000 | 525.000 / 105.000 | 0.347 | 28.797× | pilot |

Max sampled RSS KiB across attempts 7816 / 84472.

| Matched task | Mean bind | Mean reads | Mean actions |
|---|---:|---:|---:|
| edit | 11.654 / 7.296 | 40.929 / 141.133 | 128.900 / 43.753 |
| calc | 14.097 / 3.799 | 1148.499 / 335.322 | 290.226 / 21.533 |
| dialog | 10.114 / 6.817 | 509.452 / 268.837 | 127.984 / 109.725 |
| buttons | 6.540 / 5.544 | 959.777 / 356.913 | 676.344 / 225.680 |

## GTK conformance smoke

Twenty warm helper calls per order after setup. Iterations align by index within opposite-order
blocks. CPU includes extra reads outside the timer. RSS sums driver processes after the loop.
The Mako token check includes test translation. No client CPU, fixture CPU or storage.

### conformance/results

4/4 sequential and token checks including unknown token.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| click | 40 / 40 of 40 | 40 | 42.638·53.567 / 254.868·278.293 | 42.638·53.567 / 254.868·278.293 | — | — | 5.641·4.918 | 2.033× | pilot |

Order 1 CPU ms 820.000 / 1200.000, RSS KiB 6148.000 / 88912.000

Order 2 CPU ms 870.000 / 1210.000, RSS KiB 6144.000 / 92040.000

### conformance/integrated

4/4 sequential and token checks including unknown token.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| click | 40 / 40 of 40 | 40 | 94.592·267.350 / 294.839·341.455 | 94.592·267.350 / 294.839·341.455 | — | — | 2.898·1.277 | 7.830× | pilot |

Order 1 CPU ms 2010.000 / 1770.000, RSS KiB 6176.000 / 86700.000

Order 2 CPU ms 2070.000 / 1600.000, RSS KiB 6148.000 / 72704.000

### gtk-cpu/raw/smoke

4/4 sequential and token checks including unknown token.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| click | 40 / 40 of 40 | 40 | 42.037·60.617 / 258.259·277.704 | 42.037·60.617 / 258.259·277.704 | — | — | 5.879·4.581 | 2.183× | pilot |

Order 1 CPU ms 840.000 / 1270.000, RSS KiB 6220.000 / 89172.000

Order 2 CPU ms 750.000 / 1260.000, RSS KiB 6176.000 / 73700.000

## Linux GTK fixture

Fresh lookup through final audit including discarded preparations. Binding, setup and reference
byte comparison are outside. Driver CPU excludes client and GTK. JSON separates those clocks and
includes buses for gtk-cpu only. Session peak RSS spans every task and refusal. Mapped file lengths
and worker plus adapter versus driver binary bytes exclude installation overhead and shared costs.
Wayland capture records unsupported attempts. Modes and revisions are separate experiments.

### linux-cpp/integrated before x11

6/6 stale and 6/6 disabled refused.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| capture | 120 / 120 of 120 | 120 | 2.199·4.809 / 5.896·10.541 | 2.199·4.809 / 5.896·10.541 | 0.885 / 1.975 | 0.885 / 1.975 | 2.534·1.815 | 5.509× | gap |
| read | 120 / 120 of 120 | 120 | 1.613·6.546 / 4.838·18.971 | 1.613·6.546 / 4.838·18.971 | 1.220 / 2.771 | 1.220 / 2.771 | 2.683·3.587 | 3.727× | gap |
| edit | 120 / 120 of 120 | 120 | 7.403·20.879 / 7.311·22.524 | 7.403·20.879 / 7.311·22.524 | 5.032 / 5.150 | 5.032 / 5.150 | 0.945·1.168 | 10.579× | gap |
| press | 100 / 120 of 120 | 100 | 9.607·30.041 / 16.820·23.747 | 10.233·30.927 / 16.820·24.376 | 7.351 / 6.098 | 8.145 / 6.496 | — | — | incomplete |

Session maxima. Peak KiB 7676 / 56716, mapped bytes 9150616 / 39099560, binary bytes 150944 / 34083936.

### linux-cpp/integrated before wayland

6/6 stale and 6/6 disabled refused.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| capture | 0 / 0 of 120 | 0 | 0.531·1.152 / 14.018·20.440 | — | 0.296 / 1.739 | — | — | — | unsupported |
| read | 120 / 120 of 120 | 120 | 1.432·2.976 / 16.944·21.832 | 1.432·2.976 / 16.944·21.832 | 0.889 / 2.517 | 0.889 / 2.517 | 9.353·6.901 | 1.449× | gap |
| edit | 120 / 120 of 120 | 120 | 7.885·14.398 / 33.202·44.937 | 7.885·14.398 / 33.202·44.937 | 5.090 / 5.139 | 5.090 / 5.139 | 3.525·2.701 | 3.702× | gap |
| press | 120 / 120 of 120 | 120 | 14.798·24.441 / 89.150·103.690 | 14.798·24.441 / 89.150·103.690 | 9.604 / 7.306 | 9.604 / 7.306 | 5.623·4.142 | 2.414× | gap |

Session maxima. Peak KiB 5848 / 36728, mapped bytes 9150616 / 39099560, binary bytes 150944 / 34083936.

### linux-cpp/integrated pipeline x11

6/6 stale and 6/6 disabled refused.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| capture | 120 / 120 of 120 | 120 | 1.711·3.116 / 4.554·7.459 | 1.711·3.116 / 4.554·7.459 | 0.613 / 1.501 | 0.613 / 1.501 | 2.405·2.291 | 4.365× | gap |
| read | 120 / 120 of 120 | 120 | 1.390·3.022 / 4.517·10.146 | 1.390·3.022 / 4.517·10.146 | 1.023 / 2.282 | 1.023 / 2.282 | 2.948·2.328 | 4.295× | gap |
| edit | 120 / 120 of 120 | 120 | 6.084·21.921 / 6.686·28.201 | 6.084·21.921 / 6.686·28.201 | 4.324 / 4.651 | 4.324 / 4.651 | 1.074·1.041 | 9.606× | gap |
| press | 112 / 120 of 120 | 112 | 6.991·13.537 / 17.054·21.978 | 7.015·13.599 / 17.054·22.726 | 4.293 / 4.160 | 4.340 / 4.098 | — | — | incomplete |

Session maxima. Peak KiB 7700 / 56564, mapped bytes 9150752 / 39099560, binary bytes 151080 / 34083936.

### linux-cpp/integrated pipeline wayland

6/6 stale and 6/6 disabled refused.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| capture | 0 / 0 of 120 | 0 | 0.440·0.904 / 14.098·17.033 | — | 0.272 / 1.582 | — | — | — | unsupported |
| read | 120 / 120 of 120 | 120 | 1.899·3.972 / 19.305·25.430 | 1.899·3.972 / 19.305·25.430 | 1.227 / 3.629 | 1.227 / 3.629 | 8.960·7.377 | 1.356× | gap |
| edit | 120 / 120 of 120 | 120 | 7.195·15.800 / 34.996·45.115 | 7.195·15.800 / 34.996·45.115 | 5.312 / 6.041 | 5.312 / 6.041 | 3.932·2.841 | 3.520× | gap |
| press | 120 / 120 of 120 | 120 | 14.087·21.806 / 90.843·102.056 | 14.087·21.806 / 90.843·102.056 | 9.249 / 7.796 | 9.249 / 7.796 | 6.359·4.103 | 2.437× | gap |

Session maxima. Peak KiB 5840 / 36572, mapped bytes 9150752 / 39099560, binary bytes 151080 / 34083936.

### linux-cpp/integrated layout x11

6/6 stale and 6/6 disabled refused.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| capture | 120 / 120 of 120 | 120 | 2.001·3.564 / 5.455·9.622 | 2.001·3.564 / 5.455·9.622 | 0.758 / 1.879 | 0.758 / 1.879 | 2.608·2.329 | 4.293× | gap |
| read | 120 / 120 of 120 | 120 | 1.368·4.260 / 4.431·13.363 | 1.368·4.260 / 4.431·13.363 | 1.007 / 2.343 | 1.007 / 2.343 | 2.974·2.440 | 4.098× | gap |
| edit | 120 / 120 of 120 | 120 | 6.760·29.211 / 7.593·33.555 | 6.760·29.211 / 7.593·33.555 | 5.610 / 6.184 | 5.610 / 6.184 | 1.042·1.025 | 9.755× | gap |
| press | 120 / 120 of 120 | 120 | 14.374·23.766 / 16.067·24.680 | 14.374·23.766 / 16.067·24.680 | 6.255 / 5.047 | 6.255 / 5.047 | 0.875·0.919 | 11.428× | gap |

Session maxima. Peak KiB 7684 / 56672, mapped bytes 9150752 / 39099560, binary bytes 151080 / 34083936.

### gtk-cpu/raw before x11

6/6 stale and 6/6 disabled refused.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| capture | 120 / 120 of 120 | 120 | 1.526·2.480 / 4.221·5.578 | 1.526·2.480 / 4.221·5.578 | 0.542 / 1.283 | 0.542 / 1.283 | 2.700·2.201 | 4.543× | gap |
| read | 120 / 120 of 120 | 120 | 1.094·1.985 / 3.504·6.626 | 1.094·1.985 / 3.504·6.626 | 0.658 / 1.506 | 0.658 / 1.506 | 2.939·2.564 | 3.900× | gap |
| edit | 120 / 120 of 120 | 120 | 5.453·10.871 / 5.778·11.457 | 5.453·10.871 / 5.778·11.457 | 3.253 / 3.196 | 3.253 / 3.196 | 1.056·0.855 | 11.699× | gap |
| press | 120 / 120 of 120 | 120 | 13.968·26.147 / 15.219·29.216 | 13.968·26.147 / 15.219·29.216 | 5.729 / 4.732 | 5.729 / 4.732 | 0.909·0.974 | 11.000× | gap |

Session maxima. Peak KiB 7724 / 56608, mapped bytes 9150752 / 39099560, binary bytes 151080 / 34083936.

### gtk-cpu/raw before wayland

6/6 stale and 6/6 disabled refused.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| capture | 0 / 0 of 120 | 0 | 0.452·1.646 / 14.532·19.590 | — | 0.325 / 1.890 | — | — | — | unsupported |
| read | 120 / 120 of 120 | 120 | 1.155·3.352 / 16.224·24.446 | 1.155·3.352 / 16.224·24.446 | 0.872 / 2.398 | 0.872 / 2.398 | 11.779·6.580 | 1.520× | gap |
| edit | 120 / 120 of 120 | 120 | 5.460·14.480 / 31.721·47.680 | 5.460·14.480 / 31.721·47.680 | 4.170 / 4.874 | 4.170 / 4.874 | 5.609·2.833 | 3.530× | gap |
| press | 120 / 120 of 120 | 120 | 13.390·23.965 / 88.665·110.813 | 13.390·23.965 / 88.665·110.813 | 8.825 / 7.905 | 8.825 / 7.905 | 6.312·4.359 | 2.294× | gap |

Session maxima. Peak KiB 5852 / 35864, mapped bytes 9150752 / 39099560, binary bytes 151080 / 34083936.

### gtk-cpu/raw candidate x11

6/6 stale and 6/6 disabled refused.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| capture | 120 / 120 of 120 | 120 | 1.690·5.763 / 4.205·14.453 | 1.690·5.763 / 4.205·14.453 | 0.836 / 1.801 | 0.836 / 1.801 | 2.228·2.073 | 4.824× | gap |
| read | 120 / 120 of 120 | 120 | 1.179·5.226 / 3.764·22.531 | 1.179·5.226 / 3.764·22.531 | 1.018 / 2.505 | 1.018 / 2.505 | 3.096·2.224 | 4.497× | gap |
| edit | 120 / 120 of 120 | 120 | 5.741·31.395 / 6.196·38.046 | 5.741·31.395 / 6.196·38.046 | 5.073 / 5.292 | 5.073 / 5.292 | 1.036·1.093 | 9.650× | gap |
| press | 120 / 120 of 120 | 120 | 14.518·27.465 / 16.389·32.003 | 14.518·27.465 / 16.389·32.003 | 6.139 / 5.650 | 6.139 / 5.650 | 1.026·0.867 | 11.539× | gap |

Session maxima. Peak KiB 7692 / 55028, mapped bytes 9150808 / 39099560, binary bytes 151136 / 34083936.

### gtk-cpu/raw candidate wayland

6/6 stale and 6/6 disabled refused.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| capture | 0 / 0 of 120 | 0 | 0.507·1.557 / 14.440·23.076 | — | 0.345 / 2.130 | — | — | — | unsupported |
| read | 120 / 120 of 120 | 120 | 1.361·5.869 / 17.445·34.006 | 1.361·5.869 / 17.445·34.006 | 1.218 / 3.334 | 1.218 / 3.334 | 8.267·5.415 | 1.847× | gap |
| edit | 120 / 120 of 120 | 120 | 5.738·22.144 / 32.427·60.382 | 5.738·22.144 / 32.427·60.382 | 5.492 / 6.541 | 5.492 / 6.541 | 5.041·2.443 | 4.093× | gap |
| press | 120 / 120 of 120 | 120 | 12.618·31.521 / 91.814·134.518 | 12.618·31.521 / 91.814·134.518 | 9.352 / 9.703 | 9.352 / 9.703 | 6.434·4.037 | 2.477× | gap |

Session maxima. Peak KiB 5836 / 35736, mapped bytes 9150808 / 39099560, binary bytes 151136 / 34083936.

### gtk-cpu/raw/layout candidate wayland

6/6 stale and 6/6 disabled refused.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| capture | 0 / 0 of 120 | 0 | 0.447·1.060 / 13.886·19.123 | — | 0.279 / 1.751 | — | — | — | unsupported |
| read | 120 / 120 of 120 | 120 | 1.142·2.252 / 16.025·20.490 | 1.142·2.252 / 16.025·20.490 | 0.779 / 2.141 | 0.779 / 2.141 | 12.816·8.690 | 1.151× | gap |
| edit | 120 / 120 of 120 | 120 | 5.170·12.888 / 30.142·44.722 | 5.170·12.888 / 30.142·44.722 | 3.905 / 4.282 | 3.905 / 4.282 | 5.643·2.689 | 3.718× | gap |
| press | 120 / 120 of 120 | 120 | 12.796·19.468 / 90.070·101.943 | 12.796·19.468 / 90.070·101.943 | 8.048 / 8.115 | 8.048 / 8.115 | 6.692·4.917 | 2.034× | gap |

Session maxima. Peak KiB 5844 / 36768, mapped bytes 9150808 / 39099560, binary bytes 151136 / 34083936.

## Private Win32 adapter

Tree through native audit. Usage is coarse process CPU per task batch excluding Node and fixture.
Peak working set accumulates across tasks. No storage. Each variant uses only its own CUA trials.
Three injected races refused. Worker, WPF and phase traces have no matched CUA workflow here.

### windows-cache legacy standard

16/16 stale, 16/16 minimized, 2/2 audit logs.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| read | 40 / 40 of 40 | 40 | 9.262·12.207 / 10.738·11.843 | 9.262·12.207 / 10.738·11.843 | 2.734 / 6.641 | 2.734 / 6.641 | 1.137·0.952 | 10.507× | pilot |
| edit | 40 / 40 of 40 | 40 | 27.981·31.281 / 11.688·12.140 | 27.981·31.281 / 11.688·12.140 | 10.938 / 5.078 | 10.938 / 5.078 | 0.415·0.371 | 26.924× | pilot |
| press | 40 / 40 of 40 | 40 | 28.228·29.746 / 12.437·13.380 | 28.228·29.746 / 12.437·13.380 | 7.422 / 6.250 | 7.422 / 6.250 | 0.437·0.441 | 22.868× | pilot |

Peak bytes through controls 16994304 / 69222400.

### windows-cache legacy popup

16/16 stale, 16/16 minimized, 2/2 audit logs.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| read | 40 / 40 of 40 | 40 | 7.436·8.679 / 7.802·8.501 | 7.436·8.679 / 7.802·8.501 | 1.953 / 2.734 | 1.953 / 2.734 | 1.049·0.979 | 10.210× | pilot |
| edit | 40 / 40 of 40 | 40 | 23.820·25.916 / 8.812·9.551 | 23.820·25.916 / 8.812·9.551 | 6.250 / 3.516 | 6.250 / 3.516 | 0.366·0.369 | 27.317× | pilot |
| press | 40 / 40 of 40 | 40 | 23.866·24.962 / 9.501·10.476 | 23.866·24.962 / 9.501·10.476 | 7.812 / 5.859 | 7.812 / 5.859 | 0.389·0.401 | 25.738× | pilot |

Peak bytes through controls 16478208 / 68608000.

### windows-cache modern standard

16/16 stale, 16/16 minimized, 2/2 audit logs.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| read | 40 / 40 of 40 | 40 | 7.385·10.065 / 10.810·13.237 | 7.385·10.065 / 10.810·13.237 | 3.906 / 3.516 | 3.906 / 3.516 | 1.473·1.315 | 7.604× | pilot |
| edit | 40 / 40 of 40 | 40 | 21.661·23.365 / 11.720·12.303 | 21.661·23.365 / 11.720·12.303 | 8.203 / 7.031 | 8.203 / 7.031 | 0.536·0.519 | 19.264× | pilot |
| press | 40 / 40 of 40 | 40 | 21.979·22.808 / 12.458·13.508 | 21.979·22.808 / 12.458·13.508 | 7.812 / 7.422 | 7.812 / 7.422 | 0.562·0.586 | 17.807× | pilot |

Peak bytes through controls 17039360 / 69267456.

### windows-cache modern popup

16/16 stale, 16/16 minimized, 2/2 audit logs.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| read | 40 / 40 of 40 | 40 | 5.779·6.381 / 7.706·8.775 | 5.779·6.381 / 7.706·8.775 | 2.344 / 3.516 | 2.344 / 3.516 | 1.335·1.316 | 7.600× | pilot |
| edit | 40 / 40 of 40 | 40 | 18.887·21.270 / 8.851·9.477 | 18.887·21.270 / 8.851·9.477 | 4.688 / 2.734 | 4.688 / 2.734 | 0.461·0.446 | 22.443× | pilot |
| press | 40 / 40 of 40 | 40 | 18.908·20.077 / 9.710·10.872 | 18.908·20.077 / 9.710·10.872 | 5.859 / 4.688 | 5.859 / 4.688 | 0.510·0.509 | 19.644× | pilot |

Peak bytes through controls 16461824 / 68775936.

### windows-cache batch standard

16/16 stale, 16/16 minimized, 2/2 audit logs.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| read | 40 / 40 of 40 | 40 | 7.096·8.229 / 10.643·11.666 | 7.096·8.229 / 10.643·11.666 | 3.125 / 2.344 | 3.125 / 2.344 | 1.466·1.418 | 7.054× | pilot |
| edit | 40 / 40 of 40 | 40 | 20.680·22.227 / 11.576·12.195 | 20.680·22.227 / 11.576·12.195 | 5.859 / 6.250 | 5.859 / 6.250 | 0.554·0.549 | 18.226× | pilot |
| press | 40 / 40 of 40 | 40 | 20.794·21.538 / 12.546·13.604 | 20.794·21.538 / 12.546·13.604 | 8.594 / 5.859 | 8.594 / 5.859 | 0.601·0.613 | 16.627× | pilot |

Peak bytes through controls 16982016 / 82726912.

### windows-cache batch popup

16/16 stale, 16/16 minimized, 2/2 audit logs.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| read | 40 / 40 of 40 | 40 | 5.846·6.857 / 7.773·9.544 | 5.846·6.857 / 7.773·9.544 | 2.344 / 3.906 | 2.344 / 3.906 | 1.297·1.298 | 7.713× | pilot |
| edit | 40 / 40 of 40 | 40 | 18.155·19.497 / 8.749·9.575 | 18.155·19.497 / 8.749·9.575 | 3.906 / 4.688 | 3.906 / 4.688 | 0.480·0.483 | 20.837× | pilot |
| press | 40 / 40 of 40 | 40 | 18.201·19.017 / 9.648·10.567 | 18.201·19.017 / 9.648·10.567 | 4.688 / 3.906 | 4.688 / 3.906 | 0.525·0.541 | 19.051× | pilot |

Peak bytes through controls 16429056 / 68755456.

## macOS AX ledger

Post-bind observation through decision and audit, excluding reset and client CPU. First reads are
separate. Values omits action hints. Only the ledger answer matches. CUA metadata completeness
is a separate flag. Each CUA mode reuses the same worker rows. No RSS or storage.

### ax-cost flat8 vs compact

Ledger audit required by writer. No separate negative rows. CUA marked 0/62 metadata sets complete.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base first | 2 / 2 of 2 | 2 | 10.490 / 157.038 | 10.490 / 157.038 | 0.882 / 12.757 | 0.882 / 12.757 | 14.128 | 1.000× | pilot |
| base warm | 60 / 60 of 60 | 60 | 3.260·26.851 / 6.518·57.131 | 3.260·26.851 / 6.518·57.131 | 0.523 / 1.626 | 0.523 / 1.626 | 2.184·1.491 | 6.707× | pilot |
| rich first | 2 / 2 of 2 | 2 | 13.350 / 157.038 | 13.350 / 157.038 | 0.816 / 12.757 | 0.816 / 12.757 | 7.078 | 1.413× | pilot |
| rich warm | 60 / 60 of 60 | 60 | 2.524·38.362 / 6.518·57.131 | 2.524·38.362 / 6.518·57.131 | 0.515 / 1.626 | 0.515 / 1.626 | 2.850·0.671 | 14.901× | pilot |
| values first | 2 / 2 of 2 | 2 | 9.315 / 157.038 | 9.315 / 157.038 | 0.600 / 12.757 | 0.600 / 12.757 | 12.370 | 1.000× | pilot |
| values warm | 60 / 60 of 60 | 60 | 1.976·25.362 / 6.518·57.131 | 1.976·25.362 / 6.518·57.131 | 0.351 / 1.626 | 0.351 / 1.626 | 3.927·1.602 | 6.243× | pilot |

### ax-cost flat8 vs full

Ledger audit required by writer. No separate negative rows. CUA marked 0/62 metadata sets complete.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base first | 2 / 2 of 2 | 2 | 10.490 / 146.283 | 10.490 / 146.283 | 0.882 / 14.128 | 0.882 / 14.128 | 10.302 | 1.000× | pilot |
| base warm | 60 / 60 of 60 | 60 | 3.260·26.851 / 8.705·49.853 | 3.260·26.851 / 8.705·49.853 | 0.523 / 2.129 | 0.523 / 2.129 | 3.013·1.157 | 8.646× | pilot |
| rich first | 2 / 2 of 2 | 2 | 13.350 / 146.283 | 13.350 / 146.283 | 0.816 / 14.128 | 0.816 / 14.128 | 8.233 | 1.215× | pilot |
| rich warm | 60 / 60 of 60 | 60 | 2.524·38.362 / 8.705·49.853 | 2.524·38.362 / 8.705·49.853 | 0.515 / 2.129 | 0.515 / 2.129 | 3.125·1.048 | 9.541× | pilot |
| values first | 2 / 2 of 2 | 2 | 9.315 / 146.283 | 9.315 / 146.283 | 0.600 / 14.128 | 0.600 / 14.128 | 9.020 | 1.109× | pilot |
| values warm | 60 / 60 of 60 | 60 | 1.976·25.362 / 8.705·49.853 | 1.976·25.362 / 8.705·49.853 | 0.351 / 2.129 | 0.351 / 2.129 | 4.306·1.724 | 5.800× | pilot |

### ax-cost flat40 vs compact

Ledger audit required by writer. No separate negative rows. CUA marked 0/62 metadata sets complete.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base first | 2 / 2 of 2 | 2 | 24.155 / 196.349 | 24.155 / 196.349 | 2.203 / 14.041 | 2.203 / 14.041 | 5.822 | 1.717× | pilot |
| base warm | 60 / 60 of 60 | 60 | 10.477·91.908 / 21.533·133.943 | 10.477·91.908 / 21.533·133.943 | 1.893 / 3.166 | 1.893 / 3.166 | 2.309·1.248 | 8.015× | pilot |
| rich first | 2 / 2 of 2 | 2 | 33.268 / 196.349 | 33.268 / 196.349 | 2.665 / 14.041 | 2.665 / 14.041 | 4.567 | 2.190× | pilot |
| rich warm | 60 / 60 of 60 | 60 | 11.467·79.858 / 21.533·133.943 | 11.467·79.858 / 21.533·133.943 | 1.923 / 3.166 | 1.923 / 3.166 | 2.207·1.584 | 6.312× | pilot |
| values first | 2 / 2 of 2 | 2 | 69.733 / 196.349 | 69.733 / 196.349 | 1.448 / 14.041 | 1.448 / 14.041 | 2.149 | 4.654× | pilot |
| values warm | 60 / 60 of 60 | 60 | 6.902·72.852 / 21.533·133.943 | 6.902·72.852 / 21.533·133.943 | 1.228 / 3.166 | 1.228 / 3.166 | 2.152·1.947 | 5.136× | pilot |

### ax-cost flat40 vs full

Ledger audit required by writer. No separate negative rows. CUA marked 0/62 metadata sets complete.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base first | 2 / 2 of 2 | 2 | 24.155 / 200.673 | 24.155 / 200.673 | 2.203 / 19.756 | 2.203 / 19.756 | 7.661 | 1.305× | pilot |
| base warm | 60 / 60 of 60 | 60 | 10.477·91.908 / 29.535·131.617 | 10.477·91.908 / 29.535·131.617 | 1.893 / 4.266 | 1.893 / 4.266 | 2.396·1.635 | 6.115× | pilot |
| rich first | 2 / 2 of 2 | 2 | 33.268 / 200.673 | 33.268 / 200.673 | 2.665 / 19.756 | 2.665 / 19.756 | 5.302 | 1.886× | pilot |
| rich warm | 60 / 60 of 60 | 60 | 11.467·79.858 / 29.535·131.617 | 11.467·79.858 / 29.535·131.617 | 1.923 / 4.266 | 1.923 / 4.266 | 2.374·1.432 | 6.981× | pilot |
| values first | 2 / 2 of 2 | 2 | 69.733 / 200.673 | 69.733 / 200.673 | 1.448 / 19.756 | 1.448 / 19.756 | 1.705 | 5.864× | pilot |
| values warm | 60 / 60 of 60 | 60 | 6.902·72.852 / 29.535·131.617 | 6.902·72.852 / 29.535·131.617 | 1.228 / 4.266 | 1.228 / 4.266 | 2.229·1.488 | 6.722× | pilot |

### ax-cost grouped40 vs compact

Ledger audit required by writer. No separate negative rows. CUA marked 0/62 metadata sets complete.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base first | 2 / 2 of 2 | 2 | 9.996 / 91.433 | 9.996 / 91.433 | 2.260 / 10.800 | 2.260 / 10.800 | 8.135 | 1.229× | pilot |
| base warm | 60 / 60 of 60 | 60 | 9.812·34.143 / 17.653·44.534 | 9.812·34.143 / 17.653·44.534 | 2.135 / 3.214 | 2.135 / 3.214 | 1.690·1.215 | 8.231× | pilot |
| rich first | 2 / 2 of 2 | 2 | 10.302 / 91.433 | 10.302 / 91.433 | 2.194 / 10.800 | 2.194 / 10.800 | 8.061 | 1.241× | pilot |
| rich warm | 60 / 60 of 60 | 60 | 9.918·30.395 / 17.653·44.534 | 9.918·30.395 / 17.653·44.534 | 2.144 / 3.214 | 2.144 / 3.214 | 1.693·1.281 | 7.804× | pilot |
| values first | 2 / 2 of 2 | 2 | 6.241 / 91.433 | 6.241 / 91.433 | 1.270 / 10.800 | 1.270 / 10.800 | 14.182 | 1.000× | pilot |
| values warm | 60 / 60 of 60 | 60 | 6.433·17.791 / 17.653·44.534 | 6.433·17.791 / 17.653·44.534 | 1.276 / 3.214 | 1.276 / 3.214 | 2.664·1.665 | 6.007× | pilot |

### ax-cost grouped40 vs full

Ledger audit required by writer. No separate negative rows. CUA marked 0/62 metadata sets complete.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base first | 2 / 2 of 2 | 2 | 9.996 / 89.936 | 9.996 / 89.936 | 2.260 / 14.698 | 2.260 / 14.698 | 8.889 | 1.125× | pilot |
| base warm | 60 / 60 of 60 | 60 | 9.812·34.143 / 18.611·65.282 | 9.812·34.143 / 18.611·65.282 | 2.135 / 4.258 | 2.135 / 4.258 | 1.767·1.876 | 5.658× | pilot |
| rich first | 2 / 2 of 2 | 2 | 10.302 / 89.936 | 10.302 / 89.936 | 2.194 / 14.698 | 2.194 / 14.698 | 8.622 | 1.160× | pilot |
| rich warm | 60 / 60 of 60 | 60 | 9.918·30.395 / 18.611·65.282 | 9.918·30.395 / 18.611·65.282 | 2.144 / 4.258 | 2.144 / 4.258 | 1.770·1.605 | 6.229× | pilot |
| values first | 2 / 2 of 2 | 2 | 6.241 / 89.936 | 6.241 / 89.936 | 1.270 / 14.698 | 1.270 / 14.698 | 12.230 | 1.000× | pilot |
| values warm | 60 / 60 of 60 | 60 | 6.433·17.791 / 18.611·65.282 | 6.433·17.791 / 18.611·65.282 | 1.276 / 4.258 | 1.276 / 4.258 | 2.786·2.571 | 3.889× | pilot |

### ax-cost grouped96 vs compact

Ledger audit required by writer. No separate negative rows. CUA marked 0/62 metadata sets complete.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base first | 2 / 2 of 2 | 2 | 33.114 / 127.972 | 33.114 / 127.972 | 5.890 / 14.141 | 5.890 / 14.141 | 3.350 | 2.985× | pilot |
| base warm | 60 / 60 of 60 | 60 | 18.997·86.121 / 28.168·92.600 | 18.997·86.121 / 28.168·92.600 | 4.427 / 4.954 | 4.427 / 4.954 | 1.158·1.321 | 8.637× | pilot |
| rich first | 2 / 2 of 2 | 2 | 72.563 / 127.972 | 72.563 / 127.972 | 5.479 / 14.141 | 5.479 / 14.141 | 1.193 | 8.383× | pilot |
| rich warm | 60 / 60 of 60 | 60 | 17.729·61.051 / 28.168·92.600 | 17.729·61.051 / 28.168·92.600 | 4.157 / 4.954 | 4.157 / 4.954 | 1.586·1.042 | 9.594× | pilot |
| values first | 2 / 2 of 2 | 2 | 19.300 / 127.972 | 19.300 / 127.972 | 3.568 / 14.141 | 3.568 / 14.141 | 5.773 | 1.732× | pilot |
| values warm | 60 / 60 of 60 | 60 | 12.409·79.554 / 28.168·92.600 | 12.409·79.554 / 28.168·92.600 | 2.548 / 4.954 | 2.548 / 4.954 | 2.306·1.398 | 7.151× | pilot |

### ax-cost grouped96 vs full

Ledger audit required by writer. No separate negative rows. CUA marked 0/62 metadata sets complete.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| base first | 2 / 2 of 2 | 2 | 33.114 / 136.089 | 33.114 / 136.089 | 5.890 / 16.174 | 5.890 / 16.174 | 3.478 | 2.875× | pilot |
| base warm | 60 / 60 of 60 | 60 | 18.997·86.121 / 32.142·120.013 | 18.997·86.121 / 32.142·120.013 | 4.427 / 7.701 | 4.427 / 7.701 | 1.249·1.103 | 9.066× | pilot |
| rich first | 2 / 2 of 2 | 2 | 72.563 / 136.089 | 72.563 / 136.089 | 5.479 / 16.174 | 5.479 / 16.174 | 1.238 | 8.075× | pilot |
| rich warm | 60 / 60 of 60 | 60 | 17.729·61.051 / 32.142·120.013 | 17.729·61.051 / 32.142·120.013 | 4.157 / 7.701 | 4.157 / 7.701 | 1.833·1.244 | 8.041× | pilot |
| values first | 2 / 2 of 2 | 2 | 19.300 / 136.089 | 19.300 / 136.089 | 3.568 / 16.174 | 3.568 / 16.174 | 6.357 | 1.573× | pilot |
| values warm | 60 / 60 of 60 | 60 | 12.409·79.554 / 32.142·120.013 | 12.409·79.554 / 32.142·120.013 | 2.548 / 7.701 | 2.548 / 7.701 | 2.487·1.023 | 9.779× | pilot |

## Historical macOS startup

Fresh process through verified ledger answer, uncontrolled caches. CUA had a version preflight.
CPU and summed RSS span two reads. No storage. The older CUA pin is excluded.
The current C++ worker and production Control startup remain unmeasured here.

### native-startup historical worker

36/36 launch audits including excluded older pin. No negative rows.

| Task | OK M / C of N | Matched | All wall | Matched wall | CPU all | CPU matched | Min ratio | Need | Screen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| verified | 12 / 12 of 12 | 12 | 129.022 / 297.739 | 129.022 / 297.739 | 14.321 / 75.684 | 14.321 / 75.684 | 2.308 | 4.333× | pilot |

Max sampled RSS KiB across attempts 19696.0 / 93184.0.
