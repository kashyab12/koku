# Linux driver

Run `sh platform/linux/build.sh` at the repository root to build
`platform/linux/libmd_linux.so` against [the v1 ABI](../../include/md_driver.h).
Dependencies include a C11 compiler, pkg-config, GLib/GIO, JSON-GLib, AT-SPI headers
and XCB with Composite, Res and Keysyms. The desktop must expose its accessibility
bus and the app must publish a visible accessible window.

## Binding and observation

Each handle keeps a private accessibility bus connection. The registry supplies
the application's unique bus name and D-Bus supplies its Unix PID. Binding requires
one matching application and one visible frame or window with the exact title.
Each probe, tree, capture and dispatch checks the bound accessible path. A top-level modal,
duplicate, missing target or foreign accessibility subtree stops the operation.
Reopen explicitly after losing the binding.

GTK can mark an unmapped toggle popover as modal. The live scan ignores
only an unnamed, empty panel with the collapsed GTK state, an unchecked
toggle parent and the unmapped 1×1 bounds sentinel. Active dialogs still block
access to the underlying window.

A focused editable paragraph can expose text through the tree and the
`focused-paragraph` predicate. This grants no text replacement or insertion.
On X11, `button-pixels` compares the named button region against a lowercase
SHA-256 digest after an explicit frame capture. A matching rendering does
not establish that a document reached disk. The [Writer study](https://github.com/kashyab12/mako-cu/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/office-matrix/README.md)
also checks the saved file, reopens it and checks a second document for unintended changes.

Object and window events from the application wake `md_wait`. The owning thread
drains its private GLib context during calls. Generations include dispatches and
can change for other windows of the application. They cannot detect unreported
changes such as canvas redraws. Verify results with a fresh probe or frame.
Never replay a dispatch with a lost or negative receipt automatically.

Tree reads pipeline requests for up to 16 siblings. The flat JSON array includes
visible, showing descendants. Textboxes require exact Text reads. For a label,
a missing method, interface or object triggers a live GetInterfaces check on
the same path. Only a reply advertising Accessible without Text permits a
name-only label. Explicit value probes still require Text. Password roles
and their descendants are omitted. Redaction depends on accurate toolkit roles.
Treat both trees and pixels as sensitive.

Bounds include 256 top-level objects, 2,048 descendants, 48 nested levels, 64 KiB
per string, 1 MiB of tree name and value data, 1.5 seconds per D-Bus method and a
five-second scan budget. Connection setup and synchronous XCB calls can block
outside that budget. A supervisor should bound the worker lifetime. Cancellation
wakes waits and interrupts GIO work but cannot retract input or interrupt a
blocked X server call.

## Input and pixels

- Both backends support exact button presses and textbox replacement through
  AT-SPI without activation. The driver resolves twice and checks paths, state
  and generation before dispatch. Insertion requires foreground permission,
  an active window, one focused editable textbox and no selection.
- X11 additionally requires a unique local X window found at the root or one
  reparenting level down. XRes must corroborate the PID hint. The driver checks
  title, map state, visual and destruction events. XComposite names the bound
  window's own pixmap. Capture accepts little-endian 24/32-bit TrueColor in
  32-bit pixels up to 33,554,432 pixels. There is no screen capture fallback.
- X11 keys and pointer events require `MD_ALLOW_FOREGROUND`, AT-SPI active state
  and exact X input focus. Capture a frame before pointer use and after resizing.
  Core X events go directly to the owner of the target window without propagation.
  They cannot move the physical cursor. Drag sends one held motion between press
  and release. Scroll accepts up to 64 steps per axis. Keys include ASCII letters
  and digits, common navigation and editing keys, Control, Shift, Alt (Mod1) and
  Meta (Mod4) on conventional layouts. Some toolkits ignore synthetic input or
  require child-window events. Dispatch only confirms the X request. The fixture
  checks receipt in a GDK native event filter.
- Wayland uses the accessibility bridge only. A Wayland display, socket or session
  marker disables the X path even if DISPLAY exists. The ABI carries neither a
  compositor-authorized window stream nor a verifiable association between such
  a stream and the selected accessible window. Capture, pointer and raw key
  operations fail closed. No portal prompt, global remote desktop injection,
  XTest or input device is used.

Identity checks and dispatch are separate calls. They cannot form an atomic
transaction with the application or compositor. Use trusted local desktops and
applications. X11 and toolkit metadata cannot isolate hostile clients. A toolkit
reusing an accessible path without events can invalidate assumptions about identity.

## Reproduce in isolation

Run `sh platform/linux/isolated.sh` with Docker. It creates a disposable Debian
container, copies the ABI and Linux sources and runs `sh platform/linux/run.sh`
there. There are no desktop, bus or filesystem mounts. The harness uses Xvfb,
a separate session bus per case and native GTK Wayland clients under Weston nested
on Xvfb. Wayland clients have DISPLAY unset. The test writes a fixture-only
`window.png` inside the container. For sanitizers set
`CFLAGS="-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer"`.

Each benchmark prints nearest-rank p50 and p95 for 30 operations. The verified edit
timer starts before reading the current generation and ends after a fresh exact
value probe. It excludes the preceding fixture quiet interval. The frame timer
includes eligibility checks, capture and pixel copy into an existing buffer.
The measurements exclude inference, encoding and worker transport.

To reproduce the historical [paired GTK3 suite](https://github.com/kashyab12/mako-cu/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/linux/README.md), run
`sh local/linux/run.sh /tmp/linux-matched-new` from the [pinned checkout](https://github.com/kashyab12/mako-cu/tree/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/) root on
ARM64 with Docker. It compares the previous lookup sequence with a caller
that brackets the tree with generation reads. Discard an inconsistent tree
before choosing a target. Keep the generation that preceded the accepted tree
for the single send. Never advance a stale observation to a newer generation.

## Optional observation experiments

Both switches default off and are read when opening a handle. The ABI and
worker protocol stay the same. See the [manual comparison](https://github.com/kashyab12/mako-cu/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/linux-cpp/README.md)
for the measurements and limitations.

* `MD_LINUX_PIPELINE=1` overlaps single-window enumeration with the bound
  window's role, state and name. If the fresh list differs, inspect the entire
  list as usual. A successful small descendant scan records up to 15 object
  paths and their depths. The next scan submits fresh metadata and children
  calls in traversal order alongside the bound window's child enumeration.
  This costs the same number of calls on a match and fewer round trips.
  Each edge must still match its owner, path, position and depth. A different
  traversal discards the plan, advances the generation and returns stale.
  Larger trees keep sibling batches. Speculation may query metadata for
  an old path on the same bus owner. Text is requested only for freshly
  inspected visible textboxes and labels. No action is speculative.
* `MD_LINUX_LAYOUT=1` on a bound X11 window remembers the latest object path
  reporting a text change. A bounds event on that path clears the hint.
  If a stable tree finds that object as a visible label, spend at most
  the remainder of 25 ms since event processing waiting for a notification.
  Any generation advance during that wait rejects the tree. A timeout only
  expires the hint. This limit bounds extra latency when no layout follows,
  independently of the display refresh rate. The hint can miss changes,
  and neither expiry nor a notification proves layout is complete.

Every AT-SPI event still counts, including repeated bounds reports. Bracket
the read with generation checks. A caller may discard an inconsistent tree
and start a new observation before planning. Never repeat a send. Recheck
the outcome independently. The native suite exercises resizing, same-name
replacement, duplicates and late modal windows with a live binding. Run the
comparison launcher to test both default and experimental settings.

## GTK transitions through the v1 worker

The Linux adapter adds probe roles. The C++ worker already submits both
predicates through md_probe, rejects an already satisfied postcondition,
requires a stable generation after the match and blocks further sends on an
uncertain outcome. The ABI, flags, opcodes, client, worker and wire stay the
same. Use these roles only with this adapter revision. Older adapters can
report an unknown role as unmet, which is unsafe as a capability test.

* A toggle button now has role `togglebutton` and value `checked`, `unchecked`
  or `mixed`. Press by exact nonempty name with the usual two live resolutions,
  state checks and single click or press action. For a momentary control,
  `toggle-cycle` with the same name and null expectation requires both checked
  and unchecked events from the pressed accessible path and a fresh unchecked
  match. This proves the control cycled. Check downstream effects separately.
  A later dispatch clears the event record. Use a state predicate for a
  persistent switch.
* With foreground permission, `window-title` takes the exact desired title
  as name and null expectation. It checks the original accessible path. A
  changed title still invalidates normal operations. Close and explicitly
  bind the new title before sending further input.
* `active-dialog` takes the exact dialog title and null expectation. It checks
  the bound frame and a single visible active modal dialog or file chooser in
  the same application. The original binding cannot act through the modal.
  Close it and bind the dialog by PID and exact title with foreground
  permission. The dialog binding requires the same two accessible paths and
  titles on subsequent reads. Only unmodified Escape is permitted for input.
  `dialog-closed` takes the bound dialog title and null expectation and
  requires that only the original active frame remains. These probes rely on
  AT-SPI window identity and state, not a filesystem or compositor event.
* X11 binding excludes unmapped and override-redirect windows, including
  group leaders and tooltips. Foreground validation accepts focus on the bound
  window or a viewable, direct input-only child whose XRes client and PID
  match. Input still targets the bound window alone. No global input,
  focus change, activation or fallback to another window occurs.

The checks and dispatch are separate calls. Toolkit events can arrive late,
and an application can change state after validation. A stale result ends
the action. Never infer success from generation movement or replay uncertain
input. See the [disposable comparison](https://github.com/kashyab12/mako-cu/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/real-apps/README.md).

## Exact text reads and keyboard preconditions

A nonempty bounded GetText reply needs no interface query. An empty reply
requires CharacterCount because some bridges return empty when the requested
end exceeds the document length. For a positive count within the limit, read
that exact range, check the UTF-8 byte bound and character count, and verify
the count again. A changed count invalidates the observation. Bridges that
count UTF-16 units differently from Unicode code points can fail this check.
These reads cannot detect every same-length concurrent edit.

The Linux focused-textbox probe requires foreground permission, an active
window and a non-null expected value. It requires exactly one focused
visible textbox, checks its exact accessible name and enabled, sensitive
and editable states, then compares its complete text. This lets a caller
guard a key when several controls have the same name. It never changes
focus. The ordinary textbox probe and input selectors remain unchanged.


### In-page web dialogs

With foreground permission, a live scan can observe one visible, showing,
enabled and sensitive modal dialog directly under a web document. The tree
returns only that dialog and its descendants. Focus outside the dialog,
another modal, a foreign owner or a non-web modal still stops the scan.
The focused-textbox predicate discards a web traversal invalidated by an
event and can read once more under the same deadline. The caller's input
generation stays unchanged.

After observing such a dialog, tree output alone cannot authorize a key.
A matching focused-textbox predicate must identify the editor at the
requested generation. The key path scans again for the same dialog and
focused editable textbox paths, then applies the usual generation and X11
checks. No selector, pointer or editable-text dispatch through the modal.
This protection starts when the driver observes the embedded dialog.
Top-level window validation alone cannot detect an unobserved page change.
