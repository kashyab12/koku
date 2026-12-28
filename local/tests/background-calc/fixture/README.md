# Private headless Calc jobs

This Linux test fixture accepts only its own generated two-cell workbook.
Follow the [disposable regression instructions](../README.md). The fixture
is excluded from SDK exports and never uses desktop input to edit Calc.

## Host contract

Use a disposable, isolated Linux environment. Generate the file with
generated(n) in a new mode 0700 directory on a local filesystem. Use a
canonical absolute ASCII path ending in .fods, an unpredictable calc pipe
as described in the parent README and a new profile per instance. Keep the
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
It opens hidden with macros and external updates disabled. Only one
generated sheet is supported. A1 is a positive integer up to 999999 and
B1 must be the numeric formula =A1*2. No expressions or arbitrary files
are accepted. The checks are sequential. They cannot protect against a
host that misstates ownership, concurrent replacement, unrelated changes
outside the checked cells or an attacker with the same user privileges.

## Outcomes

Construct Job(instance, initial, guard) and read the clean Values.
Construction can throw after loading, so the host still owns cleanup.
replaceOnce(next) edits A1, calculates and checks both cells and dirty
state before issuing one whole-file store. A refusal means that call
did not dispatch an edit. Acknowledged storage requires matching clean
reads and stable changed file bytes. An exception or failed check once
editing starts is terminal unknown, including a lost store reply. Record
an in-flight attempt durably outside the client before calling. Keep it
unknown on process loss. The in-memory outcome() retains a dispatched
result across subsequent refused calls. Never replay through a new job or another route.

After stored, the host closes the clean document and retires its instance.
Call reopen(fresh, guard) once with a different empty process, profile
and pipe and the same path. It checks the saved bytes and reads both clean
values again. This proves a fresh read, not crash durability. The host
closes that instance too. If verification fails, retain the original
receipt and mark persistence unverified. Never use a failed check to
authorize another write. Bound blocking UNO calls in the supervising host.
