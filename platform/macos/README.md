# macOS driver

Build on macOS 14.2 or later with a current Apple SDK. Use a private output directory.

```sh
export MAKO_THREAD_SCRATCH_DIR="$(mktemp -d)"
platform/macos/build.sh
platform/macos/test.sh
```

The first script writes `libmd_driver.dylib` to the scratch directory. The second rebuilds it, runs offline event tests, then uses Python 3 and an offscreen AppKit child. The driver uses Objective-C with ARC for the OS objects and exports only the C functions from [the ABI](../../include/md_driver.h). It has no language runtime dependency beyond the system frameworks. A separate engine can own policy and verification through the C interface.

The caller needs existing Accessibility access. Capture requires existing screen recording access. Input posting requires existing event access. No code requests these grants, activates an app, raises a window, warps the pointer, changes the clipboard or posts to the global event stream. A target app can itself respond to an AX action by opening UI or taking focus. Use a serialized worker and join it before closing. Only cancellation may race a call. Cancellation wakes waits and stops subsequent operations. A synchronous OS request already in progress can still finish.

## Binding and observation

- Bind by PID, kernel process start time, exact nonempty title and retained AX window identity. Fresh checks reject another same-title window, replacement, minimization, an unknown modal state, a modal window, system dialog or a competing dialog. AppKit may report a non-key window as a nonmodal AXDialog. Only the explicitly named one qualifies.
- An AX observer runs on a dedicated run loop. App-wide notifications can wake other windows' sessions. A process exit source and a lazily opened screen stream also advance the generation. Dispatch attempts invalidate the old generation even on uncertain completion. Changes may coalesce or go unreported by the app.
- Read the generation around an observation. If it changes, discard the observation and read again. A first frame or geometry change commonly advances it. For pointer input use the generation of a successfully copied frame. Always verify the effect independently. An AX field can display a new value while a bound application model remains unchanged.
- Probe, tree and input traversal reject AX sheets, nested windows, ambiguous action targets and foreign-process descendants. The traversal limit is 4,096 elements, 128 top-level windows and one million UTF-16 units of tree fields. Input strings are limited to 65,536 UTF-8 bytes. AXDescription takes precedence over AXTitle, then AXValue for unnamed labels. Standard roles have aliases in Driver.m. Other roles retain their AX spelling. AXSecureTextField names, values and descendants are skipped. Apps must correctly identify protected controls. Unmarked secrets and visible pixels cannot be reliably redacted.
- Press requires an enabled element offering AXPress. Set requires an enabled, writable textbox. Both require membership in the bound window. There is no fallback to clicking. Calls into a remote app and generation checks cannot be made atomic.

## Capture and coordinates

First capture correlates AX geometry, title and PID with one normal-layer WindowServer entry and pins its ID. A desktop-independent ScreenCaptureKit filter captures just that window, including its title bar, excluding shadows, child windows and cursor. Offscreen or protected windows may be unavailable. Discovery reads window metadata. No display image is captured.

The stream requests up to 60 Hz and retains its latest complete BGRA buffer. Warm reads can repeat a frame or precede a pending repaint. Measure time to an observed change separately from copy latency. The first sample wait is bounded to two seconds after discovery. A stream error, missing frame, unexpected format or size fails the call. The caller owns the output bytes. Capacity must cover four bytes per pixel, tightly packed from the top left. The limit is 64 megapixels (2²⁶ pixels).

The stream uses the filter's point-to-pixel scale at setup. A changed AX rectangle rebuilds the stream on capture and invalidates the prior pointer mapping. The output width and height define the coordinate space even on a Retina display. Global Quartz points equal the AX origin plus the pixel center times the corresponding point extent divided by the pixel extent. Negative monitor origins are valid. A display scale change without a geometry change can leave the original requested resolution in use.

## Foreground events

All event operations require `MD_ALLOW_FOREGROUND`, the already frontmost process, the focused AX window and no secure event input. Pointer operations also require a delivered frame and a topmost WindowServer hit on that window for every planned point. Conservative occlusion checks may refuse transparent overlays. A canvas needs an AX window even when the controls themselves have no AX nodes. Keyboard events require stable focus on an accessible element in the window or the window itself.

- Click uses the left button. Drag emits a bounded straight path with up to 32 intermediate drag events. Move posts a mouse-moved event. Scroll accepts signed line steps up to 100 per axis, positive right and down. Natural scrolling and app event interpretation can vary.
- Key accepts physical ANSI positions with uppercase names and Control, Shift, Alt or Meta flags, plus the named keys in Input.m. Modifier flags accompany the event pair. No separate modifier transitions are posted. Text sends a single Unicode key pair of up to 20 UTF-16 units without control characters. Layout-specific translations, IME composition and longer text are unsupported.
- Events are prebuilt and posted to the PID only. The OS offers no delivery receipt or atomic window-targeted sequence. Focus, cancellation or occlusion changes after the first post return MD_UNKNOWN and can leave a partial gesture. Never replay an uncertain operation. A successful dispatch still needs an app-level check. Apps can ignore synthetic events.

## Test scope

The fixture reports its own counter, field value, activation and sheet state through a pipe. Tests check an independent Unicode edit and press, duplicate controls and windows, disabled controls, same-title replacement, secure omission, stale generations, size negotiation, timeout, cancellation and a red-to-blue repaint. The sheet is a synthetic AX child so AppKit cannot place a real sheet on the desktop. Capture is skipped when screen recording is unavailable. Offline tests inspect actual CGEvent objects including Retina coordinates, scroll axes, drag, chord and Unicode data. They never post them. Foreground delivery, live modal transitions, protected content, scale changes across displays and performance relative to other drivers need a separate isolated interactive test.

## Tree metadata

The v1 JSON rows retain `role`, `name` and optional `value`. Readers should tolerate additional keys. For example, a button can change between these observations.

```jsonl
{"role":"button","name":"Advance","enabled":true,"actions":["press"]}
{"role":"button","name":"Advance","enabled":false,"actions":[]}
```

- A boolean `enabled` comes from AXEnabled in the metadata batch. Absence means unknown. Named controls with a known enabled state include `actions`. An empty list means no currently advertised driver operation. Disabled controls always get an empty list when named.
- Only `press` (AXPress) and `set` (writable textbox value) can appear. Custom action names stay private. Secure fields have an empty name and no value, enabled state or action list. AXValue remains a separate request after the protection check.
- These hints describe one observation. They do not resolve duplicate names, establish membership or authorize dispatch. The driver checks the target, generation, window and capabilities again on send. Each window validation reads modal state, subrole, title and minimized state together. Action capabilities and authorization are never cached.

Run `sh platform/macos/test.sh --ax-only` to exercise private AX controls and the offline event planner with foreground permission disabled in the session and without screen capture. The fixture simulates AXModal and a sheet without opening either. See the [read comparison](../../local/mac-cpp/README.md) for the measured cost of the additional metadata.

### Reads that do not need actions

Set `MD_AX_TREE_ACTIONS=0` in a dedicated worker's environment before launching it to skip action discovery on tree reads. Only the exact value `0` opts in. Named enabled controls then omit `actions` because support is unknown. Named disabled controls still have `actions: []`. The switch does not restrict what a client can send. Dispatch still checks the requested operation against the live target. Leave the variable unset for clients using hints to plan actions.

During traversal, validation of the already bound window now includes the root metadata in the same batch. Other windows receive only the usual validation queries. By default nothing is cached between calls. See [AX costs](../../local/ax-cost/README.md) for the read comparison and limitations.

### Repeated value checks on a known control

The macOS worker refuses RUN with MD_UNSUPPORTED in indexed mode. A [silent sibling rename](../../local/mac-verified-cost/README.md) can invalidate uniqueness without a notification. Use a separate default worker for actions. Direct ABI callers must also keep indexed probes out of action verification.

Set `MD_AX_INCREMENTAL=1` before opening a dedicated session to pin one exact textbox or label for repeated `md_probe` calls with a non-NULL expected value. Other settings keep the default. Use this only when the question is whether the same control has a given value. For fresh global uniqueness or discovery, keep the default or use presence probes. Window binding, `md_tree`, presence probes and every dispatch still use the normal live checks. Every send still scans for ambiguity. A different AX identity for the pinned selector returns MD_STALE, including on send. Reopen after reviewing a replacement. A successful discovery of a different value selector, even with an unmet value, replaces the single pin.

A first scan records branch membership. Every fast probe rereads all windows' safety metadata, all indexed branches' child identities in order, and the target's role, subrole, name and AXWindow before requesting AXValue separately. A changed branch forces another walk. AXObserver value, title and text selection events advance generation without discarding membership. Other watched events retire it. A structural event during verification can return MD_STALE. Generation bracketing remains the caller's responsibility.

The index holds at most 32 branches, 4,095 child references and one selector within the ABI string limits. It never stores returned values or capabilities. Larger branch sets use full scans. Refresh after 32 fast checks or five seconds, whichever comes first, on the next query. Textboxes, buttons and labels without children are treated as leaves. A silent sibling rename creating a duplicate, or an unrelated leaf silently becoming a container, can escape a targeted probe until refresh. AX cannot distinguish a provider reusing an identical AX identity. No check is atomic with the application. Use this option only in a dedicated reader that tolerates that ambiguity. Leave it disabled for workers executing RUN because both preconditions and postconditions call md_probe, even when the final send scans independently. See [private fixture results and reproduction](../../local/mac-delta/README.md).
