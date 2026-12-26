# Full Zig worker

This opt-in port follows `engine/worker.blood` at `38d957f8e020e6785bec1126c88c8f4f488ba38c`.
It exports C `main` and calls the unchanged `engine/bridge.c` through 15 C functions.
The bridge still owns framing, UTF-8 checks, output limits, dynamic loading, the reader
thread and sticky cancellation. Zig handles all seven commands and all eight input
operations. Each RUN decodes into a fixed array of 32 steps before dispatch. Strings
stay borrowed in the bridge's 288 slots. The Zig code allocates no heap memory.

A request spends one budget across all its steps. A matching postcondition must
survive a second generation observation. An uncertain send or verification failure
blocks later sends until close. The receipt keeps the cause and verified prefix.

## Native check on macOS or Linux

Run from the driver root with Zig 0.15.2, Clang and Python 3. Supply a fresh
output directory outside the checkout. The script builds a separate C object,
links with Clang, builds the fake and runs the entire existing test and benchmark,
then runs the extra boundary checks against the fake in a fresh process.

```sh
out=$(mktemp -d)
sh local/duel/zig/check.sh "$out/fast" . ReleaseFast
sh local/duel/zig/check.sh "$out/safe" . ReleaseSafe
```

Set `ZIG` or `CC` for alternate executable paths. Set `ZIG_TARGET` to match the
native Clang deployment target if needed. The recorded runs used
`ZIG_TARGET=aarch64-macos.26.0`. Use the same bridge object and linker settings
for both competitors in a comparison. To reuse an existing bridge object:

```sh
zig build-obj -j1 -O ReleaseFast -lc local/duel/zig/worker.zig -femit-bin=worker.o
clang worker.o bridge.o -o worker  # add -ldl -pthread on Linux
```

ReleaseFast disables default Zig runtime safety checks. All protocol guards
are explicit in either mode. ReleaseSafe retains Zig safety checks and traps
on invariant failure. The check script also enables ASan and nonrecovering
UBSan on the C bridge and fake in that mode. These sanitizers cover C code
only. Keep instrumented timings out of performance comparisons.

## Windows x64

In a Visual Studio developer command prompt with Clang on PATH, use the
MSVC target and an output directory outside the checkout. Replace DRIVER
with the driver root. The fake needs all eight exports for dynamic loading.

```bat
zig build-obj -j1 -O ReleaseFast -lc -target x86_64-windows-msvc "%DRIVER%\local\duel\zig\worker.zig" -femit-bin=worker.obj
clang -std=gnu11 -O3 -c "%DRIVER%\engine\bridge.c" -o bridge.obj
clang worker.obj bridge.obj -o worker.exe
clang -std=gnu11 -O3 -shared "%DRIVER%\engine\fake.c" -o fake.dll -Wl,/export:md_open,/export:md_close,/export:md_cancel,/export:md_wait,/export:md_probe,/export:md_tree,/export:md_frame,/export:md_send
python -B "%DRIVER%\engine\test_worker.py" .\worker.exe .\fake.dll
set "PYTHONPATH=%DRIVER%\engine"
python -B "%DRIVER%\local\duel\zig\test_bounds.py" .\worker.exe .\fake.dll
```

Use `x86_64-windows-gnu` with a MinGW linker and CRT instead if that is how
the bridge was built. The GNU object expects MinGW's `__main`.

## Cross-build checks

With DRIVER set to the absolute driver root, run in a separate output folder.
These commands exercise object generation and GNU linkage only. Use a native
runner to test the adapter and measure timings.

```sh
for t in x86_64-linux-gnu x86_64-windows-gnu x86_64-windows-msvc; do
    zig build-obj -target "$t" -lc -j1 -O ReleaseFast "$DRIVER/local/duel/zig/worker.zig" -femit-bin="$t.o"
done
zig build-exe -j1 -target x86_64-linux-gnu -lc -O ReleaseFast x86_64-linux-gnu.o "$DRIVER/engine/bridge.c" -ldl -lpthread -femit-bin=linux-worker
zig build-exe -j1 -target x86_64-windows-gnu -lc -O ReleaseFast x86_64-windows-gnu.o "$DRIVER/engine/bridge.c" -femit-bin=win-worker.exe
```

## Evidence

`ReleaseFast.txt` and `ReleaseSafe.txt` contain stdout from the unchanged suite
and the separate boundary test on macOS 26.6.2 arm64, Apple Clang 21.0.0,
Python 3.15.2. Both workers exited successfully. Timings include Python,
pipes and scheduling on a shared machine. These single runs establish
functionality with the fake only. No desktop adapter ran in these checks.

SHA-256 values:

```text
7636ae17a671a38cff23770353bf4ee44304fb797db7168b2162c2a5dd4ad60a  worker.zig
d68aadf8523eed209d341511c58850ebe2830f8206f305ae0474ac40ec009e2d  engine/worker.blood
76af130151d2a78bf8e440de534a5b87839ac88850ab6b7be73eaaa17f7fae02  engine/bridge.c
1fc122c5c9dba019ec61674b709aff69eca1183d63648befd3430d4e22643a36  engine/test_worker.py
3cc2bab367e185cdfb27501c4b30b1b0653c28d9f73df8dc91488e66ece5fa6b  zig-aarch64-macos-0.15.2.tar.xz
```

The temporary compiler archive was verified against the SHA-256 in the
[official Zig download index](https://ziglang.org/download/index.json).

Cross-build results from macOS with Zig 0.15.2 follow. Neither target ran here. The MSVC object was compiled only.

```text
x86_64-windows-msvc.o: Intel amd64 COFF object file, not stripped, 8 sections, symbol offset=0x4a88, 35 symbols, 1st section name ".text"
linux-worker:          ELF 64-bit LSB executable, x86-64, version 1 (SYSV), dynamically linked, interpreter /lib64/ld-linux-x86-64.so.2, for GNU/Linux 2.0.0, with debug_info, not stripped
win-worker.exe:        PE32+ executable (console) x86-64, for MS Windows
```
