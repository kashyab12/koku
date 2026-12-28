# Cooperative Calc observation, 2026-12-27

Public mako-driver ef348408f822a1e7f0c416c16d67a9fd710f8aef.
Fixture evidence only. Keep worker edits unsupported and exact 8 disabled.
No dispatch, save, production behavior or protocol changes.

## Result

Three fresh sessions in one disconnected ARM64 Debian container. Each had
its own Xvfb, private bus, home, two profiles and two Calc processes.
Calc GTK3 and python3-uno 4:7.4.7-1+deb12u14, 1280 by 1024.
Three complete sequences, 21/21 positive pairs and 45/45 expected refusals.
No measured failures. Each row passed in each session on one continuous
binding. Editing and commit screenshots are from session 1.

| Phase | Selection | Buffer | Order A1/B1 | Modified |
| --- | --- | --- | --- | --- |
| Idle | Order A1 | absent | 4/8 | no |
| Editing | Order A1 | 7 | 4/8 | no |
| Tab commit | Order B1 | absent | 7/14 | yes |
| Right | Order C1 | absent | 7/14 | yes |
| Down | Order C2 | absent | 7/14 | yes |
| Ctrl Home | Order A1 | absent | 7/14 | yes |
| Ctrl PageDown | Other A1 | absent | 7/14 | yes |

B1 retained =A1*2. Other A1/B1 stayed 4/8. The separate byte-identical
sibling stayed clean at Order A1. Both files matched the original bytes at
final audit. Commit here means in memory. The sampled UNO fields alone
could not distinguish idle and editing. The visible 7 belonged to the
focused editor.

## Method

stage.sh adapts the pinned Writer process and identity checks and uses the
Calc session generator and private X setup. No worker code. Two random
guest-only UNO pipes. Each Linux socket inode must belong to the launched
process group member identified by the window PID. Require one component
at its exact URL, current model, controller and frame with reverse links,
retained handles and runtime UID, container window XID, title, PID, unique
accessibility window and correct foreground state. Both processes reported
UID 1 in every session. UID alone is insufficient.

The launcher uses setup barriers and sends each chord once. model.py takes
no expected answer or stage. Each pass checks the background binding,
reads its model, checks the target binding, reads its model and AT-SPI view,
then checks both bindings again. Single selections require SheetCell and
matching cell and range addresses. Check numeric display, numeric value,
type, error and formula. The UI read also checks the URI, toolbar mode
and focused editor paragraph. No edit is inferred from a key or screenshot.

check.cc checks two full passes per stage offline against independently
specified values, formulas, dirty state and choreography. It does not
consume the generator's expected() or learn truth from the initial grid.
The AT-SPI document path stays pinned. Grid paths must agree within a pair.
results/*.log retain BOUND (target then sibling PID, XID, UID), binding
controls, each READ (stage, target book, UI, sibling book) and disk audit.
Each book contains dirty, sheet, start, end and two row-major grids.
The UI contains document and grid paths, sheet label, Name Box, selection
count, focus, buffer and active grid. A formula follows its displayed
value after an equals sign.

Per session, four sibling substitutions (URL, handles, listener inode,
XID) failed. The checker rejected pending as committed or idle, wrong
address despite equal Count labels, wrong sheet at A1, a real B2:C2 range
with focus still on C2 and a real C1/Down/C2 interleaved pair whose endpoints
matched adjacent positive reads. Five synthetic controls changed the cache,
formula with equal result, sibling, inactive sheet or open editor.
A truncated pilot log also failed. No unknown outcome was retried.

## Reproduce

From the pinned driver root with this fixture extracted, supply a new
absolute work directory. Requires Python 3.10+, curl and Docker with the
pinned Debian bookworm-slim ARM64 image already local. Only the host
downloads the 404 checksum-pinned Debian archives. Network none, no mounts,
only loopback. Never expose the powerful UNO listeners or run setup outside
the private disposable guest.

    sh local/calc-model-check/run.sh "$MAKO_THREAD_SCRATCH_DIR/new-run"

Recheck records with a C++20 compiler:

    f=local/calc-model-check
    out="$MAKO_THREAD_SCRATCH_DIR/verify-calc"
    g++ -std=c++20 -Wall -Wextra -Werror -pedantic "$f/check.cc" -o "$out"
    for n in 1 2 3; do
        grep '^READ' "$f/results/$n.log" | "$out" | diff - "$f/results/$n.txt" || exit 1
    done

Install and measured batch ran separately. The combined wrapper was syntax
checked and its generated downloader compared with the one executed.
All three retained records reproduced the checker outputs in the guest.
An initial host sed edit omitted the package list, corrected before download.
A launch before installation completed lacked xvfb-run. The next stopped
on an unused Writer import. Two exploratory sequences then completed,
first single reads and then paired reads. Final checks also enforce cell
types and unambiguous formula serialization. The Java launcher warning
was nonfatal. No pilot counts toward results.

## Limits

Small generated English GTK3 layout only. Both channels share Calc and
lack an atomic revision. Equal reads can miss transient changes, stale
caches or replacement and restoration. No real reload, delayed callback
test, modal coverage, general workbook support or persistence proof.
Guards cover the generated cells and sampled identities only. The offline
checker assumes successful live binding and setup. Missing, inconsistent
or unresolved evidence remains unsupported. No input authorization.
