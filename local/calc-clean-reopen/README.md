# Calc clean reopen, 2026-12-27

Two continuous passes on public mako-driver 5b0554ba86af649e5e452d278e153d124ed50ca2.
Private disconnected Debian ARM64 Docker guest, no mounts, Calc GTK3 and
python3-uno 4:7.4.7-1+deb12u14. Original timeout in results/earlier-timeout.log.
Separate forensic observation remains at local/calc-save-reopen/results.

No-edit probe saw document unlocked after close(True), no components or frames,
live owned listener and profile lock. Waiting on launcher alone is unreliable.
Earlier process state throughout its timeout remains unknown. Adapted Writer's
local/writer-clean-reopen/lifecycle.py to Calc profile paths and dirty flag.
Check profile and accept arguments, process group, listener inode and PID,
clean sole model and locks. Recheck ownership and emptiness after close before
one Desktop.terminate(). Require true, zero launcher status, disappearance of
both PIDs, socket path and kernel listener inode, document and profile locks.
15 s includes verification through residue check. Blocking UNO calls have no
separate cancellation guarantee. Probe bytes unchanged, 151.60 ms.

| Run | Order A2/B2 | PID before → fresh | Same sibling PID | Exit ms before / fresh / sibling |
|---|---|---|---|---|
| first | 71/77 | 8704 → 9549 | 7968 | 155.71 / 194.47 / 138.24 |
| second | 104/110 | 11149 → 11957 | 10415 | 146.92 / 157.67 / 145.51 |

Pending 7 left model and disk at Order A1/B1 4/8. Tab committed 7/14 at B1,
Right and Left changed selection, one store returned, dirty cleared. Same path
reopened with new PID, pipe, inode and profile at B1, 7/14. Paired UNO reads,
target accessibility checks, XML formula and numeric/display cache for B1 =A1*2
and B2 =A2+6 on both sheets in both files. Other and sibling retained 4/8.
Original sibling verified live after both exits and bytes through last shutdown.

Ten refusals each include pending editor, sibling, substituted URL, handles,
inode, XID, C1 selection, synthetic stale model result, equal-result wrong
formula and stale normalized XML cache. Last three test C++ comparator only.
Accessible paths and runtime IDs alone can recur. Generated grids only. No
concurrency, modal, general workbook or durability claim. Exact 8 disabled,
no worker dispatch.

## Reproduction

Extract alongside pinned local/ sources. Requires pinned Docker ARM64 Debian
image in local/writer-reliability/setup.sh, curl, Python 3.10+, shasum.
Host fetches checksum-pinned packages. New experiments only. Stop on failure,
retain logs, never retry an operation. Never expose UNO.

    f=local/calc-clean-reopen
    w="$MAKO_THREAD_SCRATCH_DIR/new-calc-clean"
    sh local/calc-save-reopen/setup.sh "$w" && sh "$f/run.sh" "$w" probe
    cat "$w/probe/run.log"

After stable bytes, emptyListening, accepted, exit zero and gone under budget

    sh "$f/run.sh" "$w" first && sh "$f/run.sh" "$w" second

Dispose only the owned auto-removing container after evidence collection

    docker stop "$(cat "$w/id")"

Offline with C++20, Python and shasum

    sh local/calc-clean-reopen/offline "$MAKO_THREAD_SCRATCH_DIR/new-check"

Checks included positive logs, gate decisions, shutdown order and retained file
hashes. Two expected shutdown errors are synthetic nonzero-exit controls.
