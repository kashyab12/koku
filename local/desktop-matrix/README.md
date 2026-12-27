# VS Code and Firefox on an offline Linux desktop

Shared-host ARM64 smoke measurements on 2026-12-27, driver revision
7f13555fe3006fa262dc2f18aa00b325d2fc559c. The paired run completed
3 of 4 CUA tasks and 0 of 4 worker tasks. A separate worker diagnostic
verified one VS Code save. Neither paired task qualifies for a speed ratio.

## Reproduce from the driver root

Use Python 3.10+ for the tests and report. Live runs require curl, tar,
Linux ARM64 Docker, several GiB of disk space and room for a 5 GiB QEMU
guest. Use fresh output files. Both archived reports exit 1 for failed
trials. A missing or reordered row raises an error.

```sh
m=local/desktop-matrix
python3 -B "$m/test_tasks.py"
python3 -B "$m/check.py" < "$m/results.jsonl"
python3 -B "$m/check.py" --diagnostic < "$m/diagnostic.jsonl"

out=$(mktemp -d)
sh "$m/run.sh" > "$out/paired.jsonl"
python3 -B "$m/check.py" < "$out/paired.jsonl"
DIAGNOSTIC=1 sh "$m/run.sh" > "$out/diagnostic.jsonl"
python3 -B "$m/check.py" --diagnostic < "$out/diagnostic.jsonl"
```

The setup downloads the official VS Code 1.151.1 ARM64 archive, CUA
0.86.1-nightly.20261225.51723782266 and its smoke helper at
6d0ed90e7ed372a47125dd87e5144eb5b814a46c. session.sh verifies each
SHA-256 after Docker disconnects. Debian packages float within the pinned
Bookworm base. This run used firefox-esr 153.9.0esr-1~deb12u1,
linux-image-cloud-arm64 6.1.195-1 and qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3.
The source allowlist builds the stock Linux library and C++ worker.
The measured runs staged setup, build and boot separately, appending
updated fixture scripts to the same initramfs before fresh boots.
The combined wrapper was syntax checked, not rerun end to end.

QEMU TCG has no NIC or shared directories. Each trial has an unprivileged
home, fresh profile, Xvfb, Openbox and session bus. Both apps use their
normal sandbox settings. No remote debugging or host desktop input.
VS Code extensions and GPU acceleration are off. Its chrome is reduced,
screen reader support is on and auto-save is off. Firefox loads a local
file. Neither run uses a model. The runner discards its container on exit.

## Tasks and verification

Each app runs CUA then Mako on 4172 and the reverse on 8236.
Both bind the active PID and exact title. Each key gets a full read.
Mako waits for an 80 ms quiet interval and accepts up to five TREE
attempts on stale reads. One MD_KEY per RUN uses the latest generation,
a focused-textbox precondition and a distinct postcondition. The command
budget is 20 seconds with unchanged native probe limits. No action is
replayed. CUA uses foreground press_key on the bound window via the
app-holdout MCP session. A receipt alone cannot pass either task.

- VS Code opens a 2,129,926-byte text file. Prefix its first line with
  x, verify dirty title and focus, rebind, press Control+s and require a
  clean title, correct focused line prefix and exact saved bytes. Compare
  every byte of a similar unopened sibling file before and after actions.
  The focus witness uses Python AT-SPI and shares the OS accessibility
  source with the drivers. The disk audit is independent.
- Firefox starts with nine mounted rows in a virtual list of 100,000.
  End replaces them with the last nine and reuses the focused editor.
  The colored edge records the fixture's row count and endpoint checks.
  Type x, open review with Enter, type y into the identically named
  dialog field and dismiss with Escape. Reuse the Chromium matrix pixel
  oracle with an extra static slip for the first page. Check visible
  glyphs, decoy, focus outline, modal and closed-page marker. The test
  covers a scripted jump and local form, not general scrolling, hidden
  state or persistence. The reference panel partly covers the unused
  submit button. Only keyboard submission is tested.

tree_match is diagnostic. Mako looks for a unique textbox value or first
line. CUA uses the smoke entry matcher on markdown. CUA matched 0/14
paired reads despite completing three workflows. Mako matched all four
successful paired reads. This does not establish autonomous discovery.

## Outcomes

Paired workflow times in milliseconds, rounded. A failure time ends at
the failed step. See results.jsonl for each receipt outcome and audit.

| App and driver | 4172 | 8236 |
| --- | --- | --- |
| VS Code CUA | 53985 save title mismatch | 35508 saved |
| VS Code Mako | 6722 stale on x | 12086 stale on x |
| Firefox CUA | 17849 complete | 17345 complete |
| Firefox Mako | 10339 End verified, stale on x | 1494 TREE refused |

CUA 4172 still displayed the dirty indicator after its save request.
The target sampled outside both expected byte strings. The decoy was
intact. The sample does not distinguish an in-progress write from an
incorrect final file. Both paired worker editor failures left clean
files. The Firefox refusal preceded input.

The worker-only diagnostic moves the independent preflight before the
fresh tree and waits for 800 ms of quiet before each read. All native
guards remain. See diagnostic.jsonl. VS Code 4172 again returned stale
on x. On 8236 the worker verified both x and Control+s and the exact
disk audit passed in 39102 ms of workflow time. Four stale TREE reads
preceded the successful save read. Both Firefox trials verified End,
then returned unknown with cause stale and zero verified steps on x.
Both independent snapshots showed the edited target and intact decoy.
The worker maps a stale verification after successful dispatch to
unknown in engine/worker.cpp. Trace generation changes between dispatch
and the focused-textbox probe before considering any recovery. The
specific event was not isolated. Worker modal handling remains untested
here. These four rows are separate from the paired comparison.

Earlier setup and pilots are also retained. A 4 GiB boot exhausted
memory unpacking the combined guest. At 5 GiB, a read-only launch probe
saw the VS Code title before editor content and hit the five-second
teardown limit. Firefox exposed both fields. The runner now waits for
the focused editor and limits cleanup to the owned process. pilots.jsonl
records the two initial worker tasks before reducing editor chrome,
adding the list marker and raising the aggregate RUN budget from five
seconds. VS Code timed out on TREE. Firefox showed the final page after
End but verification timed out. No further keys were sent.

## Measurement boundaries

check.py reports nearest-rank [p50, p95] by task, arm and outcome.
With one or two samples these are observations only. Driver startup
covers worker construction or daemon and MCP initialization. Launch
ends at the active title. Initial readiness is separate. Workflow
includes binding, reads, independent checks, actions and audits until
completion or failure. Total adds startup, proof capture and teardown,
excluding desktop setup, VM boot and Python imports. CPU uses guest
process ticks for the worker or daemon plus MCP during the workflow.
RSS sums their resident KiB at the endpoints and may double-count shared
pages. It is not peak memory. Tree bytes count worker response payloads
or UTF-8 CUA tree markdown, excluding protocol overhead and screenshots.
The app, guest services and emulator are outside driver resource counts.
Timing under emulation and the incomplete pairs cannot support the
cu-perf-gate or a sustained performance claim.
