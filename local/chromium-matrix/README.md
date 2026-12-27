# Offline Chromium and Electron holdout

Opt in from the driver root on a Linux ARM64 Docker host with curl, tar,
Python 3 and room for a 4 GiB guest plus its initramfs and package install.
The first command only needs Python and Pillow. The runner downloads Debian
Bookworm packages, Electron 39.2.7, and the same pinned Linux ARM64 CUA
release and smoke helper as local/app-holdout. It disconnects Docker before
unpacking the two release archives or building Mako. No browser, profile,
driver binary or third-party helper is included here.

```sh
python3 -B local/chromium-matrix/test_matrix.py
sh local/chromium-matrix/run.sh > /tmp/browser-trials.jsonl
python3 -B local/chromium-matrix/check.py < /tmp/browser-trials.jsonl
```

The Docker default seccomp profile can deny Linux user namespaces.
QEMU TCG runs a Debian ARM64 kernel in the disconnected container with
no network interface or host filesystem sharing. This keeps the browser
sandbox on without changing Docker permissions. A new unprivileged home,
profile, session bus, Xvfb and Openbox are used per trial. No host input,
CDP, extension, injected script, WebDriver or browser automation interface.
The fixture runs the same static form in Chromium app mode and a stock
Electron shell with renderer sandboxing, context isolation and no Node
integration. The form's submit handler opens a modal HTML dialog.

Each arm gets the same seed and initial focus. Prefix the target with x,
press Enter to open review, prefix the modal note with y, and dismiss
with Escape. Keep the similar second order unchanged throughout. Read
the tree before each key, then independently check the displayed text
against reference slips in the X11 framebuffer. The pixel oracle finds
colored panels and compares thresholded glyph masks at fixed offsets.
It checks seeded visible values, not hidden application state, persistence,
or transient changes between checks. It assumes the trusted fixture and
1x display geometry. A changed layout may fail closed.

The disconnected guest sets IsEnabled on its temporary accessibility
bus before browser startup. Without it, a diagnostic with forced renderer
accessibility alone reached the initial pixel check in both applications,
but Mako reported bind unmet and CUA did not find the text. With it,
Chromium registered its frame and Mako could read the textbox. A CUA
diagnostic still returned a frame with nested panels and a disabled
address entry, missing the seeded editor. The comparison therefore
separates visible correctness from semantic coverage.

The harness reuses the pinned local/app-holdout transport. Mako binds
the active X11 PID and title, waits for an 80 ms quiet interval, reads
a fresh TREE, and sends MD_KEY with the current generation. Both the
order field and modal note have the accessible name Reference. Each key
requires an exact focused-textbox precondition and a different exact
focused-textbox postcondition. The expected values progress from A4172
to xA4172 to memo to ymemo and back to xA4172 for the first seed.
An unchanged window title cannot serve as the worker's postcondition
because it rejects an already satisfied goal before sending input.
It may repeat a stale read up to four times. CUA uses list_windows,
get_window_state with full output and foreground press_key on the matched
window. Neither arm retries input. tree_match records a textbox value
match in Mako JSON, or a text/entry row containing the expected value
in CUA markdown. This is diagnostic. Neither proves focus or uniqueness.
The separate pixel checks require the focused field's gold outline,
the expected content of both editors and the correct modal state.
On failure after binding starts, after_failure is a separate snapshot.
An AT-SPI query for the named frame's ACTIVE flag follows timing and
cannot establish its state at the precise instant of a refusal.

workflow_us runs from bind through the final audit or failure snapshot.
driver_cpu_ms uses guest process ticks during that interval, including
the Mako worker or the CUA MCP and embedded daemon. It excludes browser,
observer, X server, D-Bus and emulator CPU. total_us includes driver and
browser startup, initial audit, workflow, postmortem and teardown.
It excludes package setup, kernel boot, desktop startup and Python
imports. steps_us splits out each call. These are guest clock times
under software emulation, sensitive to host load. No inference is
included. The checker exits 1 on a failed task and only compares an
application when all four of its trials pass. The paired seeds and
reversed order are a small smoke test, not a tail estimate.

CUA 0.86.1-nightly.20261225.51723782266 uses the smoke helper from
trycua/cua at 6d0ed90e7ed372a47125dd87e5144eb5b814a46c. session.sh
verifies SHA-256 for both downloads and the Electron archive. The
Bookworm packages float within the pinned base image. See run.sh for
all sources. No published upstream test is claimed.

## Measured 2026-12-26

Base d334dfffa3c7af3ca7ab241e8b064b7808a2372b with no experimental flags.
Chromium 156.0.8078.159-1~deb12u1, Electron 39.2.7, QEMU 7.2.22 and
linux-image-cloud-arm64 6.1.195-1. Setup, transfer and execution were
staged separately. The final disconnected session.sh ran all eight
trials. See results.jsonl. Each cell lists seeds 4172 and 8236 in order.
Times are milliseconds rounded to the nearest millisecond. For failed
trials these are costs through failure only.

| App | Driver | Complete | Workflow | Total | Driver CPU | Tree reads combined |
|---|---|---:|---:|---:|---:|---:|
| Chromium | CUA | 2/2 | 10722, 16033 | 23034, 52246 | 6130, 10500 | 8191, 10421 |
| Chromium | Mako | 0/2 | 4506, 4220 | 14906, 14289 | 4220, 3890 | 996, 1431 |
| Electron | CUA | 2/2 | 7411, 8064 | 21224, 33884 | 5060, 5490 | 5044, 5560 |
| Electron | Mako | 0/2 | 2337, 2398 | 17007, 14961 | 1640, 1660 | 506, 545 |

CUA completed all 16 key actions with the expected pixels. The upstream
entry matcher found the expected value on 0/16 full reads. This test
supplies a known key sequence. It does not show that a planner could
identify those editors from the CUA tree alone.

Mako found the value on 8/8 reads and verified the first edit in all
four trials. Enter returned RUN unknown with zero verified steps in each
case. The reported cause was refused on both Chromium trials and on
Electron 8236, and unknown on Electron 4172. Each independent failure
snapshot showed the edited order, intact decoy and open dialog with memo
focused. All four frames reported ACTIVE in the later AT-SPI check.
No key was replayed. Modal typing and dismissal remain unverified on
Mako. The checker exits 1 with no speed ratios.

The worker maps unsuccessful verification after sending to unknown in
engine/worker.cpp. The pixels are consistent with delivery followed by
a failed postcondition. The precise AT-SPI event or object responsible
was not isolated. A useful next diagnostic is to trace focused-textbox
resolution across the initial modal focus transfer in platform/linux/driver.c
and compare it with the generation checks in the worker.

## In-page focus follow-up, 2026-12-26

The original results above remain in results.jsonl. Four additional
instrumented Mako trials on edc7d08 with the staged Writer changes are
in focus-pilots.jsonl. All four stopped at Enter. The first Chromium
trace reached a visible modal dialog directly under the web document
and refused it in walk. The first Electron trial returned unknown.
Two further Electron traces showed UnknownObject replies for disappearing
children during a change from generation 7 to 11. All four postmortems
showed the edited order, intact decoy and focused memo. No action was
replayed.

The [Linux driver](../../platform/linux/README.md#in-page-web-dialogs)
now scopes observations to the embedded dialog and rechecks its focused
editor before key dispatch. This does not add a browser interface or
change the page, worker, actions, timing budgets or pixel oracle.

The uninstrumented paired run in focus-results.jsonl passed all eight
trials. Each arm completed both seeds in each app, including all 16
key actions with the expected pixels. Mako found the expected textbox
value on 16/16 reads. CUA's entry matcher found it on 0/16. The same
limitations on known actions and emulator timing apply.

| App | Driver | Workflow ms, 4172 | Workflow ms, 8236 |
|---|---|---:|---:|
| Chromium | CUA | 10257 | 12236 |
| Chromium | Mako | 8620 | 8639 |
| Electron | CUA | 5277 | 5963 |
| Electron | Mako | 7461 | 8821 |

Check only the complete paired run with
`python3 -B local/chromium-matrix/check.py < local/chromium-matrix/focus-results.jsonl`.
