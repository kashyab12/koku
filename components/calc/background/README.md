# Private headless Calc jobs

On Linux with the LibreOffice UNO SDK, configure with
`-DKOKU_CALC_HEADLESS=ON`, link `Koku::calc_headless` and include
`<background/background.hpp>`. The target requires C++20 and uses no
graphical session. Set `-DMAKO_CU_ADAPTER=OFF` to omit the desktop adapter.
The disconnected test and workbook generator stay outside the SDK.

## Host contract

Use a disposable, isolated Linux environment. In a new mode 0700
directory on a local filesystem, write a private Flat XML spreadsheet
from your own trusted generator. Retain its exact bytes independently
in Plan.original. Never derive that field from the file being opened.
Both original and stored files must fit in 1 MiB. Restrict generation
to the declared grid and deterministic local arithmetic, without macros,
links, embedded objects or input from untrusted parties. The library
compares bytes before opening. It cannot establish their provenance or
sanitize XML. A Plan is privileged host configuration. Use a
canonical absolute ASCII path ending in .fods, a pipe name formed from calc
and 32 unpredictable lowercase hexadecimal digits and a new profile per instance. Keep the
client, files, directories and UNO listeners inaccessible to other actors.
Start an empty office with --headless --nodefault --norestore and
--accept=pipe,name=NAME;urp;StarOffice.ComponentContext as one quoted
argument. Remove DISPLAY, WAYLAND_DISPLAY and DBUS_SESSION_BUS_ADDRESS
from its environment. Set SAL_USE_VCLPLUGIN=svp. Keep the client off the
desktop too. Configure URE_BOOTSTRAP as for the visible adapter.

Only pass Ownership::exclusiveGenerated with an independent Guard. The
host must attest to its own launcher, exact process and profile, exclusive
control, generated path and history, lock provenance, sibling invariants
and continued authorization at each stage. Check these facts each time.
The guard can be called repeatedly. Serialize all calls without reentry.
A pipe is powerful enough to run arbitrary office operations. Neither a
PID nor file metadata establishes ownership. Never pass a live, shared,
synced or user workbook, even if it looks identical. No other client
may open or change anything in the instance.

The job checks the listener inode against the headless PID, an empty
desktop, local path, file metadata, absence then presence of the Calc lock,
exact initial bytes and a sole writable model at the specified URL.
It opens hidden with macros and external updates disabled.

## Plan

Supply exactly one sheet named with 1 to 31 ASCII letters, digits or
underscores. Declare a dense rectangle starting at A1, one to sixteen
columns and one to sixteen rows. Plan.cells has one Expected per cell
in row-major order. All values and formula results are exact integers
from -999999 through 999999 inclusive. Use an empty formula for a literal.
For a dependent cell supply its exact UNO formula and both results. The
comparison accepts up to 128 bytes starting with an equals sign, using
uppercase ASCII letters, digits and the characters in `=+-*/()`. The
library checks the alphabet without parsing the formula. The component never writes
a formula. The host is responsible for the actual dependencies.

Plan.edit names the sheet, zero-based column and row and both values of
the one literal that changes. Other literals must stay equal. Every
snapshot checks the sole model, sheet, declared cell types, values,
formula text, numeric results, errors and dirty state. Authorization,
listener, lock and exact file checks bracket the snapshot. The checks
are sequential and cannot defend against races, undeclared content or
another actor with the same privileges.

## Outcomes

Construct Job(instance, plan, guard) and call read() for clean row-major
Values. Construction can throw after loading, so the host owns cleanup.
The guard must permit emptyDesktop before loading and loaded for clean
initial reads in either instance. A denied read throws. Pass the approved
Edit to replaceOnce. A mismatch or failed beforeEdit preflight refuses
without dispatch. Once dispatched the job sets one number, calculates,
checks the dirty grid under beforeStore and issues one whole-file store.
afterStore requires changed stable bytes and the clean expected grid.
Public reads after storage also require afterStore and those bytes.

An exception or failed check once
editing starts is terminal unknown, including a lost store reply. Record
an in-flight attempt durably outside the client before calling. Keep it
unknown on process loss. The in-memory outcome() retains a dispatched
result across subsequent refused calls. Never replay through a new job or
another route. Unknown blocks further reads and reopening.

After stored, the host closes the clean document and retires its instance.
Call reopen(fresh, guard) once with a different empty process, profile
and pipe and the same path. It checks the saved bytes and the full
clean grid again. A fresh read does not establish crash durability. The host
closes that instance too. If verification fails, retain the original
receipt and mark persistence unverified. Never use a failed check to
authorize another write. Bound blocking UNO calls in the supervising host.
