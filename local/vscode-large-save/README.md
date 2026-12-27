# VS Code large Save, 2026-12-27

Experiment against 1614d627e965de8e00302e748b1e0eafdebaef25.
Stage probe.diff only over disposable holdout inputs. Exact 8 remains
disabled. No ABI, protocol or shipped changes.

## First failed predicates

In local/vscode-holdout/injected.jsonl stop verified x and the dirty
title. The independent scan failed found == [expected] with zero
focused editable descendants. The walk prunes non-showing ancestors.
The archive cannot distinguish a virtual omission from lost focus.

Refresh passed this scan, rebound and obtained the exact dirty page.
After observe 5 5 1 the first definitive disqualifying signal visible
is event 15 TextAttributesChanged 1. The staged driver's event() sets
editor_changed irreversibly for an on-chain object event. editor_read
checks this at entry to the Save checks and again after guard. Removal
payloads and individual read exits were absent in the old trace. An
earlier invalidation or different first return remains possible.
Neither historical session reached injection or emitted Save.
New invalidated and deny lines isolate sticky transitions and native
read exits. An invalidation after send differs from one during pre.
Keep the on-chain veto even for attribute changes.

## Bounded observation

Pin the independent AT-SPI proxy before x. Check its PID, name, states,
full page and first line during the workflow. Recheck the pinned dirty
page before each post-x walk. Only there can a zero walk consume another
of the three existing scan slots after live corroboration. Missing
children and GLib errors still cost slots. A different proxy or competing
focus vetoes the walk. A unique complete traversal is still required.
No input retry or deadline changes. The native owner, ancestry, edges,
visibility, unique focus, generation, title, page digest, send and
verification checks are unchanged. Disk audits compare both full files.

Both observers share AT-SPI. Proxy identity across rebind cannot rule
out silent path reuse or prove provider completeness. No atomic disk
lock. ASCII LF fixture, 500-line top page, one filename pair only.

## Results

PLAN.md preceded comparison. Workflow seconds cover binding through
final audit. Each comparison row verified both keys once, dirty then
clean title, pages 22471 and 22472 bytes, 1935061 target bytes plus
one leading x and unchanged 1935076-byte sibling.

| Order | Seconds | Outcome |
| --- | ---: | --- |
| Holdout | 54.330 | saved |
| Candidate | 44.673 | saved |
| Candidate | 50.737 | saved |
| Holdout | 43.730 | saved |

Neither failure recurred. No candidate needed zero-scan recovery.
Readiness zeros preceded the workflow. Recovery has synthetic proof
only. No measured reliability gain or basis for promotion.

Separate controls.jsonl records two actual injections. Stop at 14
returned stale before Save with both files unchanged (34.582 s).
Refresh advanced 18 to 19 and verified one Save (40.221 s).

Separate baseline.jsonl retains staging. Mako brief refused x pre
(9.364 s), CUA brief saved (60.854 s), CUA ledger missed the title
after x (34.748 s), Mako ledger saved (40.548 s). Both failures had
unchanged disk. CUA internal delivery remains unknown.

## Reproduction

Use Python 3.11+, Docker and desktop-matrix prerequisites at the pinned
root. Leave study flags unset. Setup retrieves assets and packages before
disconnection. Fresh profiles, homes, Xvfb and buses in ARM64 TCG with
no NIC or shares. Measured comparison and controls reused downloads
and one disconnected Bookworm builder, recreating initramfs and guest.
large.py stages the same inputs with a new builder per invocation.
Combined wrapper syntax checked. Measured boots used its staged tar and
session steps. All three hashes and WORKER_OK, EDITOR_OK and IDENTITY_OK
passed on each boot. Linux cloud ARM64 6.1.195-1, QEMU
1:7.2+dfsg-7+deb12u18+b3, VS Code 1.151.1.

    v=local/vscode-large-save
    out=$(mktemp -d)
    python3 -B local/vscode-continuity/test.py
    python3 -B local/desktop-matrix/test_tasks.py
    python3 -B local/vscode-holdout/test.py
    python3 -B "$v/test.py"
    python3 -B "$v/check.py"
    python3 -B local/vscode-holdout/experiment.py normal >"$out/baseline.jsonl" 2>"$out/baseline.log"
    for mode in comparison controls; do
        python3 -B "$v/large.py" "$mode" >"$out/$mode.jsonl" 2>"$out/$mode.log" || exit 1
    done

All 28 Python tests passed. Guest worker controls include stale,
duplicate, revoked, uncertain Save and failed verification. Eight new
tests cover correlated zero, exhaustion, competing focus, lookalike
proxy, truncated page, state veto, pre-Save zero and shared error budget.
No hostile live editor. check.py checks archived order and holdout
witnesses after separating additional native trace labels. Retain all
new rows even on successful boot. PNGs appear in stderr between PROOF
and PROOFEND.
