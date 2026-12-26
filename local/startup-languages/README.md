# What does changing the worker language buy on startup?

Keep the existing worker for now. On this shared Mac the four minimal workers
reached the first checked tree within **0.10 ms of one another by median**
in the first run and **0.28 ms** in the second. Each implementation moved
more between runs than that. Zig had the lowest median both times but also
the highest p95 in the repeat. There is no clear case here for a rewrite.

A more promising integration experiment is to keep a private worker bound
for the authorized session. The full worker took 3.56 and 4.33 ms to launch,
open and read. A further read averaged about 18 and 19 µs in the median
batch. Reuse avoids process launch and binding, and retains memory and
authority. Measure that trade on real targets before choosing an idle
limit. Drop the session on permission or target change, and never retry an
uncertain input. This test measures no host discovery, model, network,
permissions, desktop or other product. Sharing a language with another tool
tells us little about the cost of those steps.

## Reproduce

From this directory on Apple silicon macOS with Xcode command line tools,
Python 3.10+, rustc, Zig and Anomaly Blood installed, run

```sh
python3 -B run.py
python3 -B -c 'import run; run.summary(run.HERE / "repeat.csv")'
export RUSTC="$(rustup which rustc)"  # when using rustup
export BLOOD="$HOME/.blood/bin/blood"  # or absolute compiler on PATH
python3 -B run.py --measure /tmp/new-worker-sample.csv
```

Choose a fresh output path. For compiler managers, set RUSTC, ZIG and
BLOOD to actual compiler paths because the build uses an empty home.
Temporary builds use MAKO_THREAD_SCRATCH_DIR when set. The script builds its
own fake and pins its path. **Never run the minimal programs with a real
adapter.** They implement only this fixture, with a fixed budget field,
PID, flags and capacity, constant generation, simplified failure handling
and EOF cleanup. They omit deadline enforcement, recovery, actions and
other commands. The full reference uses the unchanged
[worker](../../engine/worker.blood) and package.

## Measurements

Apple M3 Max, macOS 26.6.2 arm64, Python 3.15.2, Apple Clang 21.0.0,
rustc 1.93.1, Blood 0.0.19 and Zig 0.15.2. Base a362ea8.
[First run](raw.csv) and [repeat after rebuild](repeat.csv) are shown in
that order. Each cell gives medians except the nearest-rank p95 and file
length. Both runs used the same worker sources. The repeat added timeout
cleanup in the parent and used a temporary build directory.

| Worker | OPEN ms | First TREE ms | First TREE p95 ms | More TREE µs/read | Child CPU ms short | Child CPU ms long | Idle RSS KiB | File bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C++ | 3.297 / 4.128 | 3.334 / 4.163 | 13.376 / 16.041 | 15.08 / 19.07 | 2.31 / 2.51 | 6.44 / 7.15 | 1520 | 51888 |
| Rust | 3.376 / 4.066 | 3.404 / 4.096 | 14.916 / 13.944 | 16.72 / 17.80 | 2.38 / 2.81 | 6.87 / 7.27 | 1616 | 440248 |
| Zig | 3.231 / 3.972 | 3.313 / 3.995 | 9.325 / 18.154 | 15.19 / 18.53 | 2.36 / 2.91 | 6.58 / 7.27 | 1520 | 52560 |
| Blood | 3.351 / 4.144 | 3.375 / 4.269 | 14.960 / 17.036 | 15.91 / 26.97 | 2.29 / 2.82 | 6.92 / 7.91 | 1568 | 137122 |
| Full Blood | 3.534 / 4.309 | 3.557 / 4.327 | 10.813 / 17.554 | 18.41 / 19.49 | 2.38 / 2.87 | 7.14 / 7.32 | 1568 | 153985 |

- Each run warms and tests each program once, including duplicate ID,
  wrong binding, trailing data and a successful subsequent read. Then 40
  blocks each shuffle ten launches, one short and one long per worker.
  No outlier removal. Fresh processes with warmed caches exclude first
  install and cold disk behavior. Tail estimates have only 80 samples.
- Both startup columns start immediately before Python Popen. Both
  include pipe setup, loader, bridge reader thread, adapter loading,
  fake binding and byte validation through the named reply. TREE includes
  OPEN. Requests and expected replies are prebuilt. Every reply must match
  all 36 header bytes including generation 2^53 + 1 and exact payload.
  Short stops here. Long adds 512 sequential round trips with a 4096-byte
  capacity and generation checks before and after each read.
- CPU is per-process lifetime user plus system from child rusage deltas
  through exit, excluding the separate ps probe and Python parent. RSS
  uses ps while awaiting the next request after long batches, includes
  shared pages and says nothing about long-term leaks or private footprint.
  Bytes count only the executable as linked, with compiler defaults for
  symbols and runtime linkage. No post-build stripping. The common fake
  library and system libraries are excluded.
- All use [bridge.c](../../engine/bridge.c), the same binary protocol and
  a single [fake.c](../../engine/fake.c) library per build. C++, Rust and
  Zig link the same Clang -O3 bridge object. Blood compiles the bridge
  through its own package build for both variants. Compiler defaults,
  runtime, linker and scheduling differences remain. These are whole-path
  samples, unsuitable for attributing sub-millisecond differences to syntax.

## Keep the replaceable part small

Keep [md_driver.h](../../include/md_driver.h) as the adapter boundary and
the [pipe contract](../../engine/README.md) as the client boundary. A new
worker can replace the code between them, initially using the existing
bridge privately. Keep raw pointers, allocation ownership and the concurrent
cancel hook there. A host integration needs only a process supervisor and a
typed codec. A future port still owes the full worker tests, including
stale observations, cancellation, budget expiry, partial sequences and
uncertainty. Test adapter packaging on each OS. V1 lacks version discovery,
so ship matching pairs. Avoid maintaining four production workers.

- **Rust** would be my first choice for a new portable state machine if
  the team already ships Rust. Encode session states and handle lifetimes
  behind a narrow safe wrapper. The benchmark's unsafe FFI loop alone
  provides no such guarantee. A larger default executable here added
  little resident memory. Target libraries and native linkers remain
  build dependencies.
- **Zig** produced a compact executable and straightforward C calls.
  ReleaseFast requires careful manual lifetime and bounds review. Pin the
  toolchain. On this machine direct build-exe with libc left system symbols
  unresolved. Building an object and using Clang worked, with a warning
  about Zig targeting macOS 26.6.2 versus the linker's 26.0. Align minimum
  targets before distribution. Cross-compiling the core still leaves
  native SDKs, linking and platform verification.
- **C++** fits existing native build tools and had the smallest artifact.
  Use RAII and prevent exceptions crossing the ABI. Ownership and thread
  races still need manual review and sanitizer coverage.
- **Blood** already implements the complete behavior. Keeping it avoids
  porting that logic. Budget for a pinned compiler, native C build and
  verification of FFI declarations and supported target combinations.
  Its service declarations cannot enforce the adapter's lifetime rules.

Only macOS arm64 was built and measured. The POSIX runner includes a Linux
build branch, unverified here. Windows needs a native build and replacement
process accounting and watchdog. No cross-target results are implied.

Zig came from the [official release index](https://ziglang.org/download/index.json).
The aarch64-macos 0.15.2 archive was checked before extraction against SHA-256
`3cc2bab367e185cdfb27501c4b30b1b0653c28d9f73df8dc91488e66ece5fa6b`.
