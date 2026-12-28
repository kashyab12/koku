# Koku

Koku is an experimental native desktop automation SDK for macOS, Windows and Linux. An agent harness can use its C++20 client to control a selected window through a dedicated worker. Koku runs independently of Mako.

Use a persistent worker for repeated operations. Link only the components you need. The graphics module automatically chooses between CPU and available Metal or Vulkan acceleration for frame comparisons. Calc and the offline inference adapter are optional. The SDK ships no standalone CLI or MCP server.

## Integrating a harness

A native host can use [Koku::client](client/README.md) directly. A host in another
language needs a binding or a bridge to the worker. The host owns permissions,
target selection, orchestration and the tools and instructions shown to agents.
It can use its existing scripting environment or expose its own MCP tools.
Neither the worker nor the graphics module requires MCP.

The [reference adapter](harness/README.md) is disabled by default.
It provides CLI and stdio MCP helpers for a host-supplied executable.
Its only MCP tool, `observe_tree`, reads an already authorized window.
It cannot send actions or change the target.

**Status** — The [C interface](include/md_driver.h) is a draft. Platform support and performance are under development. There is no production release yet.

## Native driver and local tests

For the worker, [C++20 client](client/README.md) and platform adapters, run the following
from a committed checkout. The [manifest](packaging/native.paths) lists
every included file. The archive contains no Python, fixtures, benchmark
runners or captured evidence. See the [CMake SDK guide](docs/sdk.md) for
automatic frame comparison and window capture.

```sh
sh packaging/native.sh > koku.tar
```

Extract into a fresh directory and build from its `koku/` root.
Run `sh engine/build.sh "$out"` with a private absolute output directory.
For the adapter use `MAKO_THREAD_SCRATCH_DIR="$out" sh platform/macos/build.sh`
on macOS or `sh platform/linux/build.sh` on Linux with the
[development packages](platform/linux/) installed. On Windows configure
`cmake -S platform/windows -B build -DBUILD_TESTING=OFF` and run
`cmake --build build --target md_driver`. Use the full checkout for tests.

| Area | Contents |
|---|---|
| [engine](engine/), [include](include/), [platform](platform/) | C++20 worker, C interface and OS adapters. The reference Python client and GTK helper are outside the package. |
| [graphics](graphics/) | Optional frame comparison and capture libraries, separate from the worker |
| [local/tests](local/tests/) | Worker, macOS, native client, package and SDK consumer checks |
| [local](https://github.com/kashyab12/koku/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/README.md), [bench](https://github.com/kashyab12/koku/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/bench/README.md), [experiments](https://github.com/kashyab12/koku/tree/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/experiments) | Local comparisons, prototypes and historical records. Some scripts replay pinned paths from older revisions. |
| [Skydive research](docs/skydive/) | Interface investigation and an offline contract test. No live inference integration. |

Use `sh local/tests/native-package.sh` with a private `MAKO_THREAD_SCRATCH_DIR`
to verify the archive and compile it on the current platform.

## Build the worker

From the repository root on macOS or Linux, use Clang and a C++20 standard
library. The [worker guide](engine/) covers the native adapter, Windows
builds, session protocol and local tests.

```sh
out=$(mktemp -d)
sh engine/build.sh "$out"
sh engine/check.sh "$out/check"
```

Building the worker does not start a session. The check uses a fake adapter.
Each real session requires a trusted, matching native library.

## Architecture

The [architecture](docs/architecture.md) separates the C++20 worker,
OS-specific libraries and [optional frame comparison](graphics/).
Mako Control integration remains separate. The worker does not link the
graphics module or initialize a GPU.

## Historical comparisons

The [manual suite](https://github.com/kashyab12/koku/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/README.md) records paired timings, failures and negative controls.
The [offline report](https://github.com/kashyab12/koku/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/report.py) needs the full [historical checkout](https://github.com/kashyab12/koku/tree/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/).
Run `python3 -B local/report.py` from that revision’s root.
The native client tests embed the [reference hashes](https://github.com/kashyab12/koku/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/native-cu-client/release.txt).
The live benchmarks are opt-in and have no CI job. The
[upstream GTK smoke comparison](https://github.com/kashyab12/koku/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/conformance/README.md) identifies the exact
upstream functions exercised and where the adapter translates requests.

## Implementation and measurements

The [C++20 worker](engine/) loads one native library and checks each action against the observed state. The reference client uses private local pipes. An accessible postcondition is required for worker actions, so purely visual tasks still need a verification path.

| Platform | Tested | Still open |
|---|---|---|
| [macOS](platform/macos/) | Offscreen AppKit reads and edits, press, ScreenCaptureKit repaint | Foreground event delivery and real modal transitions |
| [Linux](platform/linux/) | GTK on Xvfb and Weston, XComposite capture on X11 | Wayland capture and raw input, broader toolkit coverage |
| [Windows](platform/windows/) | x64 and ARM64 cross-builds, [x64 private desktop UI Automation](https://github.com/kashyab12/koku/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/experiments/windows-benchmark/README.md) | Popup compatibility, foreground delivery and capture |

See the [paired Mac comparison with CUA](https://github.com/kashyab12/koku/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/bench/RESULTS.md), [four-language experiments](https://github.com/kashyab12/koku/tree/f803dcee07f77670885789136c55a82be4f05cb3/experiments/languages) and [Skydive integration research](docs/skydive/). The Mac speedups cover reading and checking application state. Full visual task speed remains unmeasured.

## How a session works

1. Bind to a process and an exact window title. Refuse ambiguous matches.
2. Read accessible controls or capture the window's pixels. Keep the observation generation used to choose the target.
3. Send one action with that generation. Stop if the target has changed.
4. Check the expected effect. A successful dispatch alone cannot establish that the application saved an edit.

A caller must handle uncertain delivery without replaying the action. For example, if the driver loses its connection after a click, first check whether the operation took effect.

## Measuring performance

We measure time to a verified outcome. A useful comparison keeps permissions, output resolution, target selection and verification equivalent. We report failures and focus changes alongside latency so a missed action cannot count as a speedup.

## Check the interface

Run these checks from the repository root with a C and C++ compiler installed.

```sh
cc -std=c11 -x c -fsyntax-only include/md_driver.h
c++ -std=c++20 -x c++ -fsyntax-only include/md_driver.h
```
