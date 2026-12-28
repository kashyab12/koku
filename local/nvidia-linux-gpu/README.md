# NVIDIA Vulkan on Linux

On 2026-12-28 UTC one disposable g4dn.xlarge ran the C++20 fixtures from
kashyab12/mako-cu at b038dd5578b8f5040fc75c8861192c26738db012.
The Amazon Ubuntu 24.04 Deep Learning Base OSS NVIDIA driver image dated
20261225 used GCC 13.3 and driver 620.70.10. Device creation selected a
discrete Tesla T4 (10de). The Intel Xeon Platinum 8259CL is the CPU
baseline. The Intel GPU check skipped with code 77.

## Comparison alone

Median wall time in microseconds for 200 checked calls per cell after a
separate first call. Each row reuses the same generated pair. Sparse changes
touch the final pixel of every tenth tile. Dense changes touch every pixel,
so the CPU can quit each tile on its first row.

| Size | Changed tiles | Xeon CPU | T4 resident | T4 upload both |
|---|---:|---:|---:|---:|
| 3840×2160 | 0% | 11927.9 | 275.5 | 13231.5 |
| 3840×2160 | 10% | 12081.6 | 275.6 | 13236.4 |
| 3840×2160 | 100% | 79.5 | 275.7 | 13236.6 |
| 320×192 | 0% | 11.3 | 28.4 | 123.1 |
| 320×192 | 10% | 11.4 | 28.9 | 124.4 |
| 320×192 | 100% | 0.4 | 28.1 | 123.4 |

The 43.8× sparse 4K result requires both images already on the GPU. First
GPU calls including setup and initial upload cost 189–233 ms. Uploading
both frames lost to CPU in every row. Keep CPU for small host images.
The next useful experiment is a scoped GPU capture that avoids those uploads.

## Window capture

Xvfb served generated X11 windows over XCB. The rolling path uploads a new
host frame to the physical GPU. At 1920×1080 (40 draws), CPU vs T4 draw
p50 was 6.375 vs 6.230 ms, p95 6.707 vs 7.573 ms, and setup 12.1 vs
151.8 ms. At 321×193 (200 draws), p50 was 167 vs 240 µs. Missing Vulkan
drivers, injected failure, rejected depth, changing grants and rolling
maps passed the fixture. No consistent capture win. One fixed-order run
cannot establish repeatability, production latency or agent performance.
No physical display capture, Wayland, PipeWire DMA-BUF or Intel GPU proof.

## Repeat

Use a fresh disposable Linux tree at the revision above with this directory
added. Use one NVIDIA GPU with working Vulkan ICD and no Intel GPU. Install
g++, cmake, make, libxcb-composite0-dev, libxcb-damage0-dev, libvulkan-dev,
glslang-tools, xvfb and xauth. From the root run

```sh
bash local/nvidia-linux-gpu/check.sh > run.txt
```

The script checks the source hashes, builds the existing tests in a temporary
directory and derives the small benchmark by changing only the extent. The
X11 fixture may write window.ppm in the disposable tree. Require exit zero,
the NVIDIA device line, 48 verified maps and 480 comparisons. A missing GPU
can still produce CPU diagnostics. See results.txt for console stdout with
stage markers and exit code. Build progress and temporary paths are omitted.
Cycles of -1 mean unavailable. See local/linux-gpu for capture methodology.
