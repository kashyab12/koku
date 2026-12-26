# C++20 worker candidate

This opt-in executable implements the dispatch and verification logic of
`engine/worker.blood`. It links the same `engine/bridge.c` as a C object and
uses the result and operation constants in `include/md_driver.h`. Keep the
relative layout when copying the source. The executable loads the adapter at
runtime through the bridge. No change to the default worker is required.

## Build and test

From the repository root on macOS or Linux with Clang, a C++20 standard
library and Python 3, use separate output directories outside the tree.

```sh
out=$(mktemp -d)
sh local/duel/cpp/check.sh "$out/release" release
sh local/duel/cpp/check.sh "$out/sanitize" sanitize
```

Both commands compile the bridge, fake and worker, run the entire unmodified
`engine/test_worker.py`, then check the final string slot and exact dispatch
count with `test_bounds.py`. Only run these tests with the fake. The release
worker remains at `$out/release/worker`. To build only that executable for
a separate native adapter harness, use these commands in a fresh shell.

```sh
out=$(mktemp -d)
clang -std=gnu11 -O3 -c engine/bridge.c -o "$out/bridge.o"
clang++ -std=c++20 -O3 local/duel/cpp/worker.cpp "$out/bridge.o" -o "$out/worker" -pthread -ldl
```

On macOS omit `-pthread -ldl`. On Windows use LLVM Clang with the Windows SDK
and MSVC C++20 library in a Developer PowerShell. For example, with an
existing output directory in `$out`, build a console executable as follows.

```powershell
clang -std=gnu11 -O3 -c engine/bridge.c -o "$out/bridge.obj"
clang++ -std=c++20 -O3 local/duel/cpp/worker.cpp "$out/bridge.obj" -o "$out/worker.exe"
```

For cross builds use the same target triple and matching SDK or sysroot for
both compilers and the linker. The bridge requires little endian and an
absolute MD_ADAPTER path (drive-absolute on Windows). Use an adapter built
for the same architecture and run tests on the destination OS. The fake's
stderr marker in the shared test expects LF. Windows text-mode stderr may
emit CRLF, so check the raw marker before interpreting a failure there.

## Safety and evidence

The worker uses one fixed 32-element stack array. It bounds the span before
writing and initializes every accepted step before execution. Each step
consumes nine slots in the bridge. The worker keeps no borrowed pointer and
makes no explicit heap allocations. The unchanged bridge owns the 1 MiB
request buffer and grows a reusable output buffer up to the 64 MiB frame
limit. Tree requests are capped at 4 MiB. An uncertain send or failed
verification blocks further sends on that binding. No action is retried.

Release uses -O3 with default compiler protections, no LTO and no CPU
specialization. Sanitizer builds use -O1, debug info, frame pointers,
AddressSanitizer and UndefinedBehaviorSanitizer with recovery disabled across
all three translation units. These checks cover exercised paths only. They
do not prove race freedom or memory safety across the C ABI.

[Release](release.txt) and [sanitized](sanitize.txt) are raw test stdout
from one run each on macOS 26.6.2 arm64 with Apple Clang 21.0.0 and
Python 3.15.2 at revision 38d957f8e020e6785bec1126c88c8f4f488ba38c.
Both exited zero. Timings include Python, pipe scheduling and fake work.
These unpaired smoke runs cannot rank languages. No native OS adapter,
Linux or Windows execution is claimed here. See [SHA256SUMS](SHA256SUMS)
for source hashes. Run `shasum -a 256 -c local/duel/cpp/SHA256SUMS`
from that revision with this directory installed.
