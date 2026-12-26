# Headless tile comparison

Run from the repository root with a C++20 compiler. The last two commands
need an Apple Silicon Mac with the Metal SDK. A missing or failed accelerator
fails these checks so CPU fallback cannot be recorded as GPU performance.

```sh
sh local/gpu-cpp/run.sh cpu
sh local/gpu-cpp/run.sh metal
sh local/gpu-cpp/run.sh bench > /tmp/tiles.csv
```

The test uses a byte-by-byte oracle, changing inputs in the same workspace,
including alpha-only changes and the last pixel of clipped tiles. It checks
odd strides with unequal poisoned padding, short spans, overflow, output
guards, invalid sizes, reuse, and CPU recovery from a synthetic backend
that writes a partial map and fails. The driver itself is never loaded.

## 2026-12-26 sample

Darwin arm64, Apple Clang 21, optimized build. [All measurements](apple.csv)
include nearest-rank p50 and p95 for elapsed and process CPU microseconds.
For sparse changes, elapsed p50 / p95 in microseconds were

| Pixels | CPU | Metal shared | Metal with both copies |
|---|---:|---:|---:|
| 127×97 | 1.50 / 1.58 | 233.83 / 563.83 | 222.58 / 360.75 |
| 1920×1080 | 342 / 460 | 281 / 619 | 612 / 1367 |
| 3840×2160 | 1852 / 2469 | 481 / 808 | 1968 / 2561 |

At sparse 4K, process CPU p50 / p95 was 1852 / 2322 µs for CPU,
81 / 135 µs direct and 1392 / 1790 µs with copies. Peak RSS was
72.3 MB, 148.0 MB and 148.0 MB respectively. Metal retained 66,387,968
buffer bytes including allocation rounding. Dense 4K favored early exit on
CPU at 15.58 µs median versus 220.33 µs direct. Keep acceleration opt-in.
The first sparse 4K call including workspace creation and filling took
1.98 ms CPU, 123.88 ms direct and 95.44 ms copy. These are single
observations. The benchmark executable was 55,896 bytes. No frames were
written to disk. Shader cache size and energy use were unmeasured.

Each size and mode runs in a fresh process. Each density gets one warm-up
then 24 comparisons reusing a fixed seeded pair. Density 10 flips one alpha
bit at the last pixel of every tenth tile starting with tile zero. Density
0 leaves both images equal and 100 flips that bit in every pixel. Every
output is checked outside timing. Direct assumes both images are already
in workspace buffers. Copy includes two host memcpy calls per comparison.
Both include submission, waiting and map readback. CPU uses packed images.

Process CPU from getrusage includes sampling overhead and has microsecond
resolution. Peak RSS includes fixture arrays even in direct mode and carries
over between densities. It does not measure total GPU memory. Fixed order,
warm caches, system load and small samples limit inference. These are
synthetic kernel measurements only. No capture, accessibility, agent,
end-to-end or upstream suite comparison was run.
