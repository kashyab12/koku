# Read-only Windows discovery experiment

This prototype stays outside the SDK export. Never use a token to authorize
input or capture. Windows can reuse a handle before an event is delivered.

Header-only C++17, separate from the driver. Use one discovery object per dedicated
message-pumping thread on the intended desktop. Serialize all calls, including close
and destruction, on that thread. Supply trusted real handles for one authorized
foreign process and one authorized UI thread, with limited query and synchronize
rights. Keep both alive through open. Authorize the whole thread's visible top-level
windows and captions before scanning. Never grant from an untrusted PID or HWND.
For another thread use another scope. Close immediately on revocation.

Open duplicates the handles and filters an out-of-context WinEvent hook by both IDs.
Scan uses EnumThreadWindows, never a desktop sweep. It returns an optional vector of
visible top-level windows, including owned popups. An empty optional means unavailable
(including enumeration failure or no thread windows). More than 512 visible rows or
a caption over 4096 UTF-16 units fails the scan. Captions are untrusted, can be
empty, stale or indistinguishable from a failed read, and never select a window.
The handle is for local disambiguation only. Retain the opaque token for validation.
A new scan retires all prior tokens even on failure. A delivered window create or
destroy retires all siblings conservatively, including on child window churn.
Revalidate after pumping. A live mismatch also retires the snapshot. Tokens cannot
be upgraded by substituting a new handle, reused across grants or serialized.

This is evidence of observations only. Matching live process and thread objects
rule out reuse of their numeric IDs after exit under the stated grant assumptions.
Windows gives this observer no atomic HWND birth identifier. Same-value reuse on
the same living thread before a callback, or with lost events, can pass. Delayed
events can invalidate fresh tokens. Enumeration is not atomic and a window can
change or die immediately after validation. There is no proof of modal state,
integrity, provenance of a newly discovered window, or safety for dispatch.

## Isolated test

From the repository root in a Visual Studio x64 developer shell, set OUT
to an empty private build directory and run

    cl /nologo /W4 /WX /EHsc /std:c++17 /O2 /Icomponents\windows-identity /Fo"%OUT%\test.obj" /Fe"%OUT%\test.exe" local\tests\windows-identity\test.cpp user32.lib ole32.lib
    "%OUT%\test.exe"

Run without arguments. The test creates a GUID-named desktop without switching
the interactive desktop. A new thread joins it and starts two copies of the
fixture there. Each child verifies its desktop name before creating any windows.
Only synthetic static windows and named synchronization events are used.
