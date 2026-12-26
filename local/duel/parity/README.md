# Worker protocol parity on Apple silicon

Blood, C++20, Zig ReleaseFast and Zig ReleaseSafe returned the same bytes
for all 483 request/reply pairs in the main stream. Each also passed 10
isolated process checks, including two extra replies during pipelining.
Across four builds that is 1,940 checked replies and 40 isolated exits with
zero unexpected outcomes. This is a correctness check with the fake adapter.
It measures no speed and exercises no desktop or platform adapter.

## Reproduce

From the driver root with Apple Clang, Blood 0.0.19, Python 3 and Zig 0.15.2
on PATH, run the following command. BLOOD and ZIG can also point at absolute
executable paths. Use a writable temporary directory outside the checkout.

```sh
sh local/duel/parity/check.sh
```

[Recorded stdout](mac-arm64.txt) lists tool versions, input hashes, unstripped
file sizes in bytes, (status, frequency) pairs and SHA-256 of each main stream
in wire order including cancellation requests, reply headers and payloads.
Compiler diagnostics go to stderr. The recorded driver revision was 20c6470
with engine and header unchanged from 38d957f. The official Zig archive
zig-aarch64-macos-0.15.2.tar.xz had SHA-256
3cc2bab367e185cdfb27501c4b30b1b0653c28d9f73df8dc91488e66ece5fa6b.

[Build script](check.sh) targets macOS 15 arm64, compiles one GNU C11 -O3
bridge object and one C11 -O3 fake dylib. A temporary Blood manifest links
that object from a static archive in place of compiling bridge.c again.
Blood uses --release. Clang links the C++20 -O3 and both Zig -lc -j1 objects
through the C driver with the same bridge and system runtime. No warmup or
discarded samples. File sizes include toolchain metadata and runtime choices.

## What the oracle checks

[The test](parity.py) encodes requests independently of the reference client.
Every build, including Blood, must satisfy explicit expectations for all nine
header fields and every payload byte before transcript hashes are compared.
The tests cover all seven commands and all eight operations.

- Boundary cases include 64-bit generations, high and exhausted IDs, binding
  rollover, budget and capacity limits, size queries, BGRA and a 1080p frame.
- Malformed bodies include every nonempty proper prefix of five requests,
  trailing bytes, invalid UTF-8 and NULs, and malformed steps after valid ones.
  A valid 1 MiB body and all 288 string slots also reach the adapter.
- The fake exposes send counts. Checks include stale generations before and
  during dispatch, torn reads, invalid dimensions, generation regression,
  an already satisfied postcondition, delayed and fleeting changes, refusal,
  partial completion, uncertainty, a blocked retry and recovery after close.
- A 15 ms budget against the fake's 30 ms delay checks late probes and sends.
  Extreme scheduling stalls before dispatch can fail the expected prefix.
  Cancellation and pipelining synchronize on the fake's waiting marker.
  Other isolated exits cover truncation, invalid framing, EOF, stray cancel,
  and relative and missing adapter paths.

## Review limits

No policy divergence found in the three sources. Both ports bound storage
before indexing, decode all steps before dispatch, preserve signed scroll
bits, and block later sends after uncertain delivery. Zig manually duplicates
ABI constants and signatures. C++ uses the driver header for adapter constants
but also manually declares bridge functions. Header changes need review in
both ports. ReleaseFast omits default Zig safety traps.

All builds share the reader, buffer validation and cancellation implementation.
A shared defect can survive differential testing. The fake only checks selected
argument values and cannot establish real adapter behavior, every cancellation
interleaving, or delivery following a lost reply. The wire checks do not prove
hard real-time deadlines or exactly-once delivery across processes.
