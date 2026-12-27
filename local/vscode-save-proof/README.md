# VS Code Save under generation drift

2026-12-27, driver 865e8f5b43979c2c61b79ec97f4ad85b5789e894. Disposable
ARM64 fixture only. No changes to installed code, ABI, wire or exact access.
Keep general command 8 disabled. Do not apply these diffs to a live build.

## Findings

The previous vscode-continuity/direct.jsonl 4172 receipt was stale with no
cause and zero verified steps. In this Linux key path a stale return can
come from observation, predicates or a guard before X11 emission. Once
key emission starts, partial delivery returns unknown. A verification
failure after delivery blocks the binding and returns unknown with the
cause. The original receipt cannot identify the specific stale check.

All seven fresh sessions are retained. The initial trace-only 4172 run
verified one x dispatch and dirty title. Its independent edit audit
failed after two scan errors. The guest screenshot showed xA4172.
Save was never attempted. The subsequent harness clears desktop,
application and window caches for both drivers, counts focused editable
matches and retains the existing three-scan limit on missing children
and GLib errors. A mismatched audit still stops the task. The reason
for that first audit failure remains unresolved.

| Paired order | Seed | Workflow seconds | Verified |
|---|---|---:|---|
| CUA | 4172 | 63.459 | both keys |
| Mako | 4172 | 46.469 | both keys |
| Mako | 8236 | 48.580 | both keys |
| CUA | 8236 | 50.794 | both keys |

Both arms passed 2/2. Each observed the exact dirty then clean title,
the focused first line, the complete 2,129,927-byte saved target and the
unchanged 2,129,926-byte sibling. The worker saw 32,441 and 32,442 bytes
of virtual text. Mako 4172 discarded a stale TREE at generation 17 and
used generation 21. Neither paired RUN needed recovery. Each worker
recorded exactly one X11 press/release dispatch per command. CUA recorded
one foreground press_key call per key. Its internal delivery count is
unobserved. CUA tree_match was false, so the independent editor audit
and disk comparison matter. Workflow covers binding through final audit.
See the matrix README for cost fields. No speed or reliability inference.

## Controlled 4172 diagnostic

Two more fresh profiles used proof.diff plus drift.diff. The stop arm
disabled worker refresh. Both injected one off-chain ChildrenChanged
callback immediately before the final focused-read guard. Both already
saw four real off-chain ChildrenChanged events during that Save probe.
Event numbers are generations before callbacks. The trailing flag
indicates whether the signal path was in the pinned chain. Cache removal
payloads are checked separately. The injected marker records the sample
generation. This isolates a plausible failure mechanism without claiming
the same event sequence in the historical trial.

- Stop began at 29, advanced to 33 before injection and returned stale
  from pre. There was no Save emission. Original target and sibling intact.
- Refresh began at 17, reached 21 before injection and resampled at 22.
  Fresh pre matched, clean title was absent, one Save emitted at 22,
  delivery and verification passed. Both files matched exactly.

## Bounds

The private worker helper restricts refresh to a single Control+s step
on the two dirty fixture titles with matching prefix and clean title.
The caller must still supply the binding's last generation. At most four
samples fit inside the original 20-second budget. A fresh observation
must advance for another sample. Only a completed, matching page check
invalidated by generation drift can report retryable precondition stale.
Every sample uses the same owner, frame, editor path, role, ancestry,
reverse edges, unique focused set, label and full page. The dirty
binding pins the page digest. Chain events, focus state changes, malformed
removals or removal of a pinned object deny Save. Only off-chain object
children, property, text and bounds changes qualify for event drift.
The worker checks negative postcondition, generation, authority and
budget before one send. The adapter consumes readiness before its final
guards. No dispatch return, timeout or uncertain result triggers replay.

The binding changes after x. No object lifetime proof spans that change.
Silent replacement, provider omissions and changes between samples remain
possible. Disk and PID/title checks precede RUN, with full disk comparison
afterwards. No atomic disk lock. AT-SPI audits share the provider. The
test wrapper, private worker and adapter belong together.

## Reproduction

From the driver root use the prerequisites of local/desktop-matrix.
The wrapper stages only its allowlist with vscode-continuity's bundled
firefox-next.diff and after-firefox.diff, then the selected study diff.
Leave other experimental flags unset. Use a fresh scratch directory.
Each invocation creates a disposable container. Downloads and package
setup precede disconnection. QEMU TCG uses 5 GiB, four cores, no NIC
or host shares. Each arm gets a fresh unprivileged home, Xvfb, bus and
profile. Guest PNGs appear in order as base64 between PROOF and PROOFEND
in stderr. A failed trial can still yield a successful boot.

    v=local/vscode-save-proof
    python3 -B local/vscode-continuity/test.py
    python3 -B local/desktop-matrix/test_tasks.py
    out=$(mktemp -d)
    for mode in trace proof drift; do
        python3 -B "$v/study.py" "$mode" >"$out/$mode.jsonl" 2>"$out/$mode.log" || exit 1
    done
    python3 -B "$v/validate.py" <"$out/proof.jsonl"
    python3 -B "$v/validate.py" drift <"$out/drift.jsonl"

The measured boots reused a disconnected Debian Bookworm build container,
rebuilding the initramfs each time. Staged inputs compared byte-for-byte
with the wrapper. The combined download wrapper was syntax checked only.
All three hashes passed for VS Code 1.151.1, CUA
0.86.1-nightly.20261225.51723782266 and its pinned smoke helper.
linux-image-cloud-arm64 6.1.195-1, qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3.

Both proof and drift require WORKER_OK and EDITOR_OK in guest output.
The 15 worker cases use stubbed bridge replies with the real step parser
and execution loop. They cover stale input, bounded churn, changed focus,
duplicate, decoy, cancellation, revocation, delivery uncertainty and failed
verification. The C test exercises actual event classification, removal
payloads, duplicate and missing edges, spent Save and sticky cancellation.
These negative cases are synthetic. No hostile live editor was used.
Both guest suites and the 8 continuity and 6 matrix Python tests passed.
