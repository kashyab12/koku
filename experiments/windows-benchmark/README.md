# Windows UI Automation comparison, 2026-12-26

On a small native Win32 window, Mako had the lower median read latency
(1.15× ratio). CUA had lower median edit (3.57×) and press (3.30×) latency
including lookup and verification. All three sessions agreed on direction.
A borderless popup exposed a separate compatibility gap.

| Window and task | Mako passes | CUA passes | Mako p50 / p95 ms | CUA p50 / p95 ms | Mako prepared p50 / p95 ms | CUA prepared p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| Standard read | 180/180 | 180/180 | 8.986 / 9.713 | 10.332 / 11.159 | — | — |
| Standard edit | 180/180 | 180/180 | 41.038 / 42.569 | 11.500 / 12.277 | 31.896 / 33.285 | 0.873 / 1.202 |
| Standard press | 180/180 | 180/180 | 40.983 / 43.483 | 12.405 / 13.528 | 31.805 / 33.781 | 1.735 / 2.146 |
| Popup read | 60/60 | 60/60 | 7.252 / 7.778 | 7.821 / 8.549 | — | — |
| Popup edit | 0/60 | 60/60 | — | — | — | — |
| Popup press | 0/60 | 60/60 | — | — | — | — |

Nearest rank over matched successes, pooled within each window style.
The popup returned MD_REFUSED for every Mako action, with no change to text
or count. CUA described the popup root as a Pane in a pilot. Mako's action
path requires WindowPattern on the root. The precise refusal branch was
not instrumented. Keep the refusal rows out of latency comparisons.

## Scope and method

One x64 machine, Windows build 26300, Node 24.22.3. Each launch creates a
private Windows desktop without switching to it. A job object bounds child
lifetimes to 90 seconds. The fixture uses SW_SHOWNOACTIVATE, WS_EX_NOACTIVATE
and standard static, edit and button controls. Three WS_OVERLAPPEDWINDOW
sessions and one WS_POPUP session ran in that order. Each task runs six
unscored warmup pairs followed by 60 pairs, alternating the first driver.
Task order is read, edit, press. Pilot sessions are excluded.

* A single Node client talks to a persistent C++ adapter over stdio and
  CUA's embedded daemon over a private named pipe with JSON lines. Process
  creation, binding and initial fixture state checks are outside timing.
  Adapter, transport, serialization, policy and result parsing costs are included.
* Start the monotonic clock before a fresh tree read. Verify one named Edit
  and Button and the exact current text. For actions the prepared clock starts
  after this lookup. Mako obtains its generation just before reading and
  re-resolves the selector during dispatch. CUA uses the snapshot element
  token from that read. These different checks limit attribution to any
  particular API or language.
* End both clocks after a common out-of-band Win32 check through the adapter.
  WM_GETTEXT reads the Edit directly. WM_APP reads the fixture's BN_CLICKED
  counter. Each successful edit must set a new value and each press must add
  exactly one. Only the count check can repeat while awaiting asynchronous
  invocation. No action is replayed. Unknown outcomes abort a session.
* No live models, foreground input, screen recording or capture tests.
  CUA's [capture path](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-windows/src/capture.rs)
  includes a screen-region fallback. Results cover only these controls on
  an inactive desktop. They do not establish performance in other apps.

## Implementations

[Mako Windows](https://github.com/Verbiflow/mako-driver/blob/40f8290a4779dc168a17c8c631c967e006feb126/platform/windows/driver.cpp)
implements the [C ABI](../../include/md_driver.h) in C++17 using Win32,
WRL ComPtr and COM IUIAutomation on an MTA worker. The adapter opens with
PID, title and zero flags. md_tree uses a UIA cache request. md_send
checks generation, modal state and identity before ValuePattern.SetValue
or InvokePattern.Invoke. Tested driver.cpp SHA-256
`d37818ad8ccd69b8a0f7699eebf8442908805c7be933d4263431195bdb25b569`.

[CUA nightly](https://github.com/trycua/cua/releases/tag/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266)
was the newest driver release found on GitHub on December 26, including
prereleases. The x86_64 binary ZIP matched the GitHub asset SHA-256
`a39a7f9ed0336af5813d475959ac2c71a5756041e7bb87065214eb6449655ee4`.
Rust uses the windows crate for Win32 and COM UIA.
[get_window_state](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-windows/src/tools/get_window_state.rs)
returns indexed Markdown with screenshots disabled. The client requires the
expected PID, HWND, complete tree and advertised actions. It requests background
[set_value](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-windows/src/tools/set_value.rs)
and [click](https://github.com/trycua/cua/blob/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/libs/cua-driver/rust/crates/platform-windows/src/tools/click.rs).
These paths support ValuePattern and InvokePattern respectively. The
benchmark verifies effects without tracing internal transport selection.

## Reproduction

Run `python3 summary.py` here to check the CSV pair structure and recompute
the table. Each CSV contains one session, with pair index, zero-based
position, driver, outcome and elapsed nanoseconds. Use Python without -O.

From this directory, with [LLVM-MinGW UCRT 20261215](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261215)
on PATH, build outside the checkout using the matching Windows sources.

```sh
root=$(cd ../.. && pwd)
out=$(mktemp -d)
cp build.sh bench.cpp run.mjs measure.cmd summary.py "$out/"
cd "$out"
sh build.sh "$root"
```

Transfer bench.exe, md_driver.dll, run.mjs, measure.cmd and summary.py
to a fresh private folder on x64 Windows with Node 24, curl.exe and Windows
PowerShell. From cmd.exe in that folder run the following commands.

```bat
.\measure.cmd
python summary.py
```

The script downloads the pinned archive if missing, verifies it before
extraction, and produces four CSVs. The measured run used a pre-downloaded
archive from the same URL. Python can also run separately on the four CSVs.
On failure inspect result.log and stderr.log locally. Use a new folder for
each run. Remove disposable folders after saving the CSVs.
