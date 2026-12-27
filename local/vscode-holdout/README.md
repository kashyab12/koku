# VS Code holdout on ARM64 Linux

2026-12-27. Disposable experiment on c2cfaa1fcf30d5e7286e61771fe239d0016264f5.
Do not install this patch or apply it to a checkout. No public protocol,
ABI or default changes. Keep general exact command 8 disabled.

## Fresh sessions without injection

| Driver | File | Original bytes | Workflow seconds | Result |
|---|---|---:|---:|---|
| Mako | River notes.txt | 23 | 45.242 | saved |
| CUA | River notes.txt | 23 | 43.871 | saved |
| CUA | coast-archive.log | 1,935,061 | 52.762 | saved |
| Mako | coast-archive.log | 1,935,061 | 40.530 | saved |

Both arms passed 2/2. One spontaneous Save refresh in two Mako sessions.
The note had a stale TREE at generation 5 before editing. Separately,
during Save, four off-chain ChildrenChanged callbacks advanced generation
17 to 21. The matched sample ended stale before dispatch. A fresh sample
at 21 passed and Save emitted once. The log needed no Save refresh.
The two bindings have separate generation counters.

Each pass required the expected active PID and title, a unique focused
editable first line, dirty then clean titles, complete saved bytes with
one leading x and unchanged sibling bytes. Siblings had near-identical
names and the same original contents followed by a protected tail.
Mako saw pages of 23 then 24 bytes and 22,471 then 22,472 bytes.
Each Mako key had one emission, successful send and verified outcome.
CUA made one foreground call per key. Its internal delivery count is
unknown. Its tree match was false for every read. The separate audits
checked the outcome for both drivers. Workflow runs from binding through
final audit. See normal.jsonl for all trial costs. These four sessions
cannot establish relative speed or reliability.

## Scope and limits

The disposable caller supplies the expected basename and exact clean and
dirty accessibility pages through the worker environment before launch.
The private bridge compares the bound dirty title, focused textbox label,
page and clean postcondition. A mismatched Save request fails even at a
stable generation. The adapter independently compares both the live
editor label and page with those expectations on acquisition and probe.
It retains the pinned path, role, owner, ancestry, reverse edges, focus,
single window, event invalidation and dirty page digest checks from
vscode-save-proof. Refresh stays inside the original four-sample and
20-second limits. No retry follows dispatch or uncertain delivery.

Only isolated files, short ASCII lines, LF and the pinned top-of-file
500-line accessibility page were exercised. The page formula is specific
to this setup. Environment size is bounded. No arbitrary editor support,
trusted path proof, same-basename distinction or continuity across the
post-edit rebind is implied. Focus audits share AT-SPI. Disk checks are
outside RUN and cannot prevent concurrent replacement or detect an
unsaved invisible buffer change before Save. Synthetic negatives cover
wrong title, wrong label, wrong postcondition, truncated or changed
page, hidden tail, sibling, focus loss, ambiguity, stale generation,
churn, cancellation, revocation and uncertain delivery. No adversarial
live editor was used.

## Reproduction

From the pinned root with the desktop-matrix prerequisites and a fresh
temporary output folder, run the following. Setup fetches pinned assets
and installs Debian dependencies before disconnection. The wrapper stages
the vscode-save-proof drift experiment, then applies holdout.diff only to
its private inputs. Fresh unprivileged homes, buses, Xvfb displays and
profiles run in an ARM64 QEMU TCG guest with no NIC or host shares.
Guest screenshots are base64 between PROOF and PROOFEND in stderr.

    v=local/vscode-holdout
    python3 -B local/vscode-continuity/test.py
    python3 -B local/desktop-matrix/test_tasks.py
    python3 -B "$v/test.py"
    out=$(mktemp -d)
    for mode in normal injected brief; do
        python3 -B "$v/experiment.py" "$mode" >"$out/$mode.jsonl" 2>"$out/$mode.log" || exit 1
        python3 -B "$v/receipts.py" "$mode" <"$out/$mode.jsonl" || echo "Inspect $mode failures"
    done

Inspect pass and failure counts even on successful exit. A spontaneous
generation advance is optional. The diagnostic validator requires both
the intended stale stop and a verified refresh. Keep failed rows.

Measured boots reused a disconnected Bookworm build container and rebuilt
the initramfs. VS Code 1.151.1, CUA 0.86.1-nightly.20261225.51723782266
and its smoke helper passed the matrix hashes. Kernel package 6.1.195-1,
qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3. The combined download wrapper
was syntax checked and staged inputs compared. The normal boot preceded
the addition of the standalone bridge test and its compile, invocation
and marker checks. The third boot added CONTROL_CASE selection for
the short note. No change to driver or audit logic between boots.

## Diagnostic attempts

Both fresh ledger sessions failed before injection. Labels in the
injection field denote planned conditions. Only an injected trace marker
establishes that the callback ran. In the stop session x emitted and
verified, but the independent post-edit scan found zero focused editors.
Save was never requested. In the refresh session x verified and the
dirty page was acquired. Save returned refused at pre with no emission.
The trace records event churn but cannot determine the failed guard.
Neither target nor sibling changed on disk. These are application failures,
not successful drift controls. The strict injected validator fails for
this pair. To verify the archived failures specifically, run

    python3 -B "$v/receipts.py" retained <"$v/injected.jsonl"

The separate brief pair uses fresh homes and documents after the ledger
failures. No command was replayed on either failed binding.

Both short-note controls reached one injected off-chain callback each.
Stop returned stale at pre after injection at 13, with no Save emission
and both files unchanged. Refresh sampled at 21, encountered the injected
change plus real churn, resampled at 26 and saw a second stale pre with
no new injection. At 30 the exact pre and negative post passed. One Save
emitted and verified. Both disk checks passed. This entire session counts
as injected. The first receipt checker assumed exactly one resample and
rejected this trace. The final checker accepts up to three resamples,
requiring strict generation advancement and a stale pre on each discarded
sample. This change affected only offline validation.

All eight sessions are retained. The six holdout Python tests, eight
continuity tests and six desktop-matrix tests passed. WORKER_OK and
EDITOR_OK appeared on all three boots and IDENTITY_OK on both diagnostics.
