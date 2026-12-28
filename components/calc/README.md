# Cooperative Calc access

This optional Linux C++20 static library requires a private LibreOffice
instance with an explicitly enabled UNO pipe, GTK3, X11 and AT-SPI.
It adds no stock worker capability or command. Exact command 8 stays
disabled. There is no key injection, file opening, close or process
management in the library.

From an opted-in CMake project use `add_subdirectory(components/calc)`
and link `mako::calc`. Include `calc.hpp`. The tested layout is Debian
bookworm with LibreOffice and libreoffice-dev under /usr/lib/libreoffice,
libatspi2.0-dev and pkg-config. Configure the consuming process with
`URE_BOOTSTRAP=vnd.sun.star.pathname:/usr/lib/libreoffice/program/fundamentalrc`.
Initialize AT-SPI before observation. Serialize use on that thread.
The component has no Python dependency.

## Ownership and observations

Use only on a private generated document whose full contents and editing
history you control. An accept pipe grants broad authority. Create a random
name starting with calc followed by 32 lowercase hex digits, one listener,
profile and process group per document. Independently verify the owner,
listener inode, URL, title, process, XID, foreground and accessible window.
Supply the verified PID and AT-SPI path in Window. RuntimeUID can collide.

Construct Session with the pipe name, Region and Window. identity() pins
and checks the unique UNO component, controller, frame and window links.
read() returns the committed Book, including dirty state, active sheet
index and selection. Sheet cells are row-major. Cell::formula contains
the expression including the equals sign. Cell::number holds the current
numeric result for numbers and numeric formulas. observe() brackets a
GTK read with two matching model reads. Editor::pending is present only
when the focused cell editor and toolbar agree. Read errors throw, including
UNO exceptions. Stop on ambiguity. Never infer pending text from the model.

The rectangle starts at the first cell and covers up to 26 columns and 256
rows per sheet on up to 32 sheets. The selection must be one cell inside it.
The tested GTK layout uses English labels, ASCII fields up to 128 bytes
and digit-only pending text. Errors, text formula results and ambiguous
displays are unsupported. Sequential observations cannot exclude intervening
changes or replacement followed by restoration.

## Explicit store

Pass an independently reviewed dirty Observation from this same session to
storeOnce. The caller's Guard must check independent ownership, target bytes,
locks and any sibling invariants twice, including immediately before dispatch.
A false or throwing guard refuses the operation. The SDK requires no pending
editor, two matching observations and the same writable file location.
Store writes the entire workbook. A rectangle cannot attest to changes
outside it, styling, macros or other unobserved data. Never use a partial
snapshot to authorize an uncontrolled document.

- refused means this call did not dispatch.
- stored means XStorable::store returned and two matching clean observations
  followed. Persistence needs separate package and fresh reopen checks.
- unknown covers dispatch exceptions and missing or mismatched postconditions.
  The session consumes its single attempt before dispatch. Treat a lost
  process or reply as unknown too. Keep that result outside the process and
  never retry it through another session.
