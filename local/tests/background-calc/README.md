# Disposable Linux regression

Use a new disconnected Debian bookworm ARM64 container with no mounts
or host sockets, an empty /work and only loopback. Supply g++, the
LibreOffice Calc and development packages, procps, util-linux, xauth,
Xvfb, x11-utils, Openbox and development packages for X11, XTest and
Xfixes. Copy components/calc and this test directory into /work at
their repository-relative paths. From /work run

    sh local/tests/background-calc/build.sh
    for n in 0 1 2; do LAYOUT=$n sh local/tests/background-calc/run.sh || exit 1; done
    BAD_MODEL=1 LAYOUT=1 sh local/tests/background-calc/run.sh
    DROP_POSTCONDITION=1 LAYOUT=1 sh local/tests/background-calc/run.sh

Destroy the container on exit, including on failure. Never run on a
real desktop. The script starts a private Xvfb without TCP and drops
privileges. Only the simulated typist uses XTest. A small Xlib text
editor saves each actual keystroke. It compares the complete file and
buffer with the independent typing process, requires typing during
replaceOnce, watches focus, active-window and selection changes and
checks pointer coordinates and a generated clipboard payload repeatedly.
The editor owns and requests its own selection. Pointer checks can miss
transient motion outside its window. This is a synthetic editor test.

The [component](../../../components/calc/background/README.md) takes
a trusted plan. Only generated.hpp constructs workbook bytes and formula
text. The layouts exercise A1 in a two-cell grid, C2 in a 4 by 3 grid
and P16 in a 16 by 16 grid. BAD_MODEL checks an absent sheet and a
different formula with the same result in separate offices.

In each positive case two prestarted empty offices have distinct profiles and random pipes.
Only the first edits. The second loads the stored path after the first
document closes. A closed generated sibling is checked by bytes and
mtime. Controls cover ownership, wrong PID, missing guard, unexpected
bytes, preexisting lock, occupied instance, edit denial, invalid values,
wrong sheet, coordinates and old or new values, revoked reads before
and after storage, repeat dispatch and wrong-path or same-instance reopen. Synthetic exceptions and
failed verification exercise the shared one-shot primitive without
interrupting a real save. As a final disposable run only, set
DROP_POSTCONDITION=1 to inject failure immediately after a real store
returns. It checks that the original unknown survives a refused call.
The two offices are left untouched for immediate container disposal. Timings exclude office startup. Office CPU
and resident memory are process samples before close. The client reports
its own cumulative CPU and peak RSS. Do not sum RSS as private memory.
