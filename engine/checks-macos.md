# Local worker checks on 2026-12-26

macOS 26.6.2 arm64, Apple Clang 21.0.0, Python 3.15.2. One run per mode
with the fake only. Reproduce with the two check commands in [README](README.md).
Both exited zero. The instrumented worker, bridge object and fake all referenced
ASan and UBSan runtime symbols. These samples exercise the local pipe and
verification path. They give no native adapter, GPU, cross-platform or
competing system measurements.

The promoted worker starts from the C++20 candidate in f803dcee07f77670885789136c55a82be4f05cb3
(source SHA-256 99a88d5b2d4a826d46a2c15b5f51dd87179f2f5ab5cc3301e26653b247288851).
The introductory comment was removed, the driver include path shortened,
the private function declarations moved to bridge.h and the step and slot
bounds named there. The C bridge now includes that header, uses the same
bounds and drops a stale compiler comment. No change to the public header,
wire, dispatch policy or fake. The original candidate with its original
bridge and the new standalone and check builds produced byte-identical -O3
executables on this host (SHA-256
9b3adcb2c2dbd15165477455ac87728d156917eda78857c8c12803a4cc0b95be).

## Release

```text
PASS guards, all ops, sequences, observations, bounds, faults, deadlines, cancellation
wait n=5000 p50=9.54 p95=20.88 p99=22.83 us
tree n=5000 p50=9.75 p95=17.96 p99=22.79 us
verified n=5000 p50=10.92 p95=18.33 p99=24.67 us
1080p n=100 p50=1778.69 p95=2155.67 p99=2266.62 us
worker user_s=0.025988 system_s=0.161133 peak_rss_bytes=9912320 executable_bytes=52104
PASS EOF interrupts active wait
PASS 32-step batch, malformed last slot, exact sends
worker isolated exit checks (includes 2 extra replies) 10
worker boundaries [(-6, 3), (-1, 29), (0, 4), (1, 13)]
worker malformed [(-1, 330), (0, 2), (1, 6)]
worker operations [(-1, 1), (1, 5)]
worker fences [(-4, 1), (-3, 6), (-2, 2), (-1, 3), (0, 1), (1, 9)]
worker delivery [(-6, 2), (-2, 6), (-1, 6), (1, 31)]
worker cancellation [(-5, 3), (-2, 1), (-1, 1), (1, 7)]
worker replay [(-1, 5), (1, 6)]
worker replies 483 wire sha256 e46208f44a6c88e6188e35fc7bf56cc264eddfa697a5951b7a9d2a6433aefdbf
PASS independent v1 transcript and exits
```

## ASan and UBSan

```text
PASS guards, all ops, sequences, observations, bounds, faults, deadlines, cancellation
wait n=5000 p50=10.00 p95=21.29 p99=23.29 us
tree n=5000 p50=10.38 p95=22.58 p99=29.71 us
verified n=5000 p50=17.25 p95=24.25 p99=28.71 us
1080p n=100 p50=2170.33 p95=2759.69 p99=2893.50 us
worker user_s=0.045300 system_s=0.234799 peak_rss_bytes=26181632 executable_bytes=62168
PASS EOF interrupts active wait
PASS 32-step batch, malformed last slot, exact sends
worker isolated exit checks (includes 2 extra replies) 10
worker boundaries [(-6, 3), (-1, 29), (0, 4), (1, 13)]
worker malformed [(-1, 330), (0, 2), (1, 6)]
worker operations [(-1, 1), (1, 5)]
worker fences [(-4, 1), (-3, 6), (-2, 2), (-1, 3), (0, 1), (1, 9)]
worker delivery [(-6, 2), (-2, 6), (-1, 6), (1, 31)]
worker cancellation [(-5, 3), (-2, 1), (-1, 1), (1, 7)]
worker replay [(-1, 5), (1, 6)]
worker replies 483 wire sha256 e46208f44a6c88e6188e35fc7bf56cc264eddfa697a5951b7a9d2a6433aefdbf
PASS independent v1 transcript and exits
```
