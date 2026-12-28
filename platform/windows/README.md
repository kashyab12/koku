# Windows desktop driver

This experimental DLL implements [the C ABI](../../include/md_driver.h) for Windows 10 version 1703 or later. Run it in a supervised process on the same interactive desktop as the authorized application. Serialize operations per session. A second thread may call `md_cancel`. Join callers before `md_close` and close all handles before unloading the DLL.

## Build and check

From this directory in a Visual Studio 2022 developer shell with the Windows SDK, use the target architecture of the process loading the DLL. Replace x64 with ARM64 as needed.

```powershell
$out = Join-Path $env:TEMP "driver-$PID"
cmake -S . -B $out -A x64
cmake --build $out --config Release
ctest --test-dir $out -C Release --output-on-failure
```

The default test covers coordinate normalization, overflow, wheel bounds and JSON escaping. The same test builds on non-Windows C++17 hosts. With LLVM-MinGW UCRT on PATH, cross-build and inspect both architectures with `sh cross-build.sh "$out"` using an absolute scratch directory. Each architecture gets md_driver.dll, an import library, fixture.exe and policy_test.exe.

**Use a disposable, unlocked Windows test desktop for the following commands.** The fixture starts a visible child process. UI Automation providers may activate their windows. The second command deliberately brings the child forward and injects real keyboard and mouse input. Keep all unrelated apps closed.

```powershell
& "$out/Release/fixture.exe"
& "$out/Release/fixture.exe" --foreground
```

The first fixture also registers with CTest when configured with `-DMD_INTERACTIVE_TESTS=ON`. It checks exact matching, duplicate titles and controls, observation, stale generations, cancellation, disabled and read-only controls, password omission, owned popup refusal, frame dimensions, edit readback, invocation counts and process exit. The foreground extension checks actual child messages and text. Run it at multiple display scales and negative monitor offsets before relying on pixel accuracy. The fixture assumes a visible unobstructed client area at least 331 pixels wide. Use an external deadline when running interactive tests.

## Behavior and limits

- Binding holds a process handle and records the HWND and thread ID. It rejects self-targets, missing titles and ambiguous matches. Visible owned, disabled or standard dialog windows in the process conservatively block operations. A caption change or minimization invalidates reads and dispatch until restored. Observed destruction permanently retires the handle. Native identity checks cannot exclude all handle reuse races.
- A dedicated message pump receives out-of-context WinEvents for the process and foreground changes. A separate per-monitor-aware MTA worker owns the UIA client and reusable capture surface. A wakeup is a hint. Events can lag, unrelated changes can invalidate an action and pixel-only redraws can go unreported. Re-read the expected state even after a timeout. Compare generations across observation and send only against the observed generation.
- UIA lookup compares role and name exactly. Value expectations use ValuePattern for textboxes and Name for other roles. Only buttons support PRESS and only editable textboxes support SET. Writes resolve twice and compare identity. The tree is a flat control-view projection of recognized roles. It omits reported passwords and foreign-process controls. Providers must accurately identify sensitive fields. UIA builds the cache before the driver enforces 4,096 nodes, 65,536 UTF-16 units per string and 4 MiB of JSON. Limit worker memory separately.
- PrintWindow draws the whole bound window into a top-down opaque BGRA buffer up to 64 megapixels. No screen capture fallback exists. Uniform frames are rejected. Protected, accelerated or uncooperative windows may yield stale or incomplete images even on a successful call. Treat frames and accessibility output as sensitive.
- Only explicit foreground mode enables SendInput. The driver never requests activation. It checks active window, focus, menus, capture and held modifiers/buttons, and tests client-area ownership at each injected pointer location. Coordinates include the window border, but non-client input is refused. Swapped buttons disable clicks and drags. Wheel steps are limited to ±273 per axis. Drag uses 16 interpolated moves in a single batch.
- KEY accepts uppercase letters, digits, navigation and editing keys, with Control, Shift and Alt modifiers. Meta and selected system chords are unsupported. TEXT uses Unicode packets with at most 1,024 UTF-16 units and excludes ASCII control characters. Global shortcuts, custom password controls and focus or overlay changes during delivery cannot be reliably isolated. Use foreground mode only on a dedicated desktop.
- Cancellation is sticky and wakes waits. It cannot interrupt a blocked COM call or PrintWindow, or retract queued input. Supervise deadlines outside the DLL. A short SendInput count or failed provider dispatch returns MD_UNKNOWN. Treat interruption during dispatch the same way. Never automatically replay. MD_OK for a send means dispatch only. Verify effects independently.

## Validation scope

LLVM-MinGW 20261215 UCRT cross-compiled and linked the driver and both tests for x64 and ARM64 with warnings as errors. Both DLLs exported all eight ABI functions. The portable test passed under AddressSanitizer and UndefinedBehaviorSanitizer on macOS, including 267,603 coordinate round trips. Windows runtime, MSVC, CMake, mixed-DPI behavior, capture fidelity, event coverage, foreground safety and end-to-end latency remain unverified.

## Standalone panes

Some borderless Win32 popups expose a Pane with no UIA WindowPattern.
A successful null pattern lookup can use the native fallback only on the
sole visible top-level window of the process. It must be an enabled,
on-screen, unowned WS_POPUP with WS_EX_NOACTIVATE, no caption or modal
frame, and a matching native handle. Visible owned surfaces, a busy GUI
thread with active flags or capture, and conflicting UIA pattern, modal or
interaction properties veto this path. Other pattern failures still fail
closed. Unsupported properties can return default values. Custom modal
state that a provider hides from both Win32 and UIA cannot be detected.

The [private desktop tests](https://github.com/kashyab12/mako-cu/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/windows-targeting/README.md)
exercise this case without foreground input. Use those tests for the current
driver. The older local Windows suite asserts historical popup refusals.

## Opt-in UIA client

Configure with `-DMD_UIA8=ON` in CMake or define `MD_UIA8=1` when compiling
driver.cpp directly to create CUIAutomation8 instead of CUIAutomation. The
same worker owns the client. Every write still resolves twice, checks for
modal or duplicate matches on both passes, compares identity and validates
the generation before dispatch. A failed operation never switches clients.
The default stays unchanged pending broader provider tests. See the
[Windows comparison](https://github.com/kashyab12/mako-cu/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/windows-cpp/README.md) for measured costs
and private desktop checks.

## Batched validation

Add `-DMD_UIA_CACHE=ON` in CMake or define `MD_UIA_CACHE=1` when compiling
driver.cpp to request fresh root and target properties together on each
resolution. The flag defaults off. The [comparison](https://github.com/kashyab12/mako-cu/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/windows-cache/README.md)
measured this option with UIA8. It leaves the tree, ABI, dispatch patterns,
two independent searches and final live checks in place.

## Filtered subtree and automatic focus experiments

With batched validation, add `-DMD_UIA_SUBTREE=ON` to request the bound
root and all descendants matching the selector or modal condition in
one fresh cache. A second filtered child anywhere below the sole hit
also vetoes dispatch. The driver checks the cached native root handle.
The full tree and final live checks are unchanged.

With UIA8, add `-DMD_UIA_NO_AUTOFOCUS=ON` to turn off UIA's automatic
focus step. A provider can still change focus itself. Apps that rely
on focus events may behave differently. Both options default off.
For direct builds define the corresponding macros as 1. See the
[private desktop measurements](https://github.com/kashyab12/mako-cu/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/windows-query/README.md).
