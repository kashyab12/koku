# Cooperative Calc persistence, 2026-12-27

Public mako-driver 496035aebba0383c60c1fbb36692df2be13af1b4.
**Continuous sequence incomplete.** One explicit store returned. Separate
same-path fresh-process verification passed. Ten planned refusals passed.
Fixture only. Exact 8 stays disabled. No worker dispatch.

One disconnected ARM64 Debian bookworm-slim container without mounts,
Calc GTK3 and python3-uno 4:7.4.7-1+deb12u14. Plan and measured sources
in results/declaration.sha256. One attempt in results/run.log with random
listener name redacted.

| Phase | Order A1/B1 | Selection | Editor | Dirty | XML A1/B1 |
|---|---|---|---|---|---|
| Initial | 4/8 | A1 | absent | no | 4/8 |
| Pending | 4/8 | A1 | 7 | no | 4/8 |
| Tab | 7/14 | B1 | absent | yes | 4/8 |
| Right | 7/14 | C1 | absent | yes | 4/8 |
| Left | 7/14 | B1 | absent | yes | 4/8 |
| Stored | 7/14 | B1 | absent | no | 7/14 |
| Separate reopen | 7/14 | B1 | absent | no | 7/14 |

Both sheets kept B1 =A1*2 and B2 =A2+6. Other and the independent
sibling retained 4/8. Sibling clean at Order A1 through the stored pair.
Compare both retained files with results/final.sha256 after observation.

After close(True) returned, launcher wait exceeded 15 seconds. Cause
unknown. After session teardown both Calc PIDs were absent, both launchers
were zombies and only the sibling lock remained. No second close, edit
or store. Later forensic.sh used a new X server, bus, profiles and pipes.
It checked original hashes and opened the same path (PID 8846 instead of
7233). Live background comparison used a new byte copy of the sibling.
Original sibling checked on disk. See results/forensic.log and reopen.png.
No explicit clean exit test there. AT-SPI document path recurred across
processes and cannot identify an instance by itself.

stage.sh reuses pinned launcher, model.py, Writer-derived binding,
generator and READ parser. Check listener inode ownership, process group,
URL/model/controller/frame and handles, XID and PID, foreground, unique
accessible window, toolbar, editor, selection and grid. gate.cc compares
paired samples. audit.py reads both ODS content.xml files and checks
types, formula references, numeric office:value and text. C++ compares
four grids to independent expectations. Fresh pair, original bytes and
writable pinned binding precede store. No atomic revision, concurrency,
power loss, modal, general workbook or worker safety claim.

Real pending and C1 pairs refused as committed. Sibling and substituted
URL, handles, listener inode and XID refused. Synthetic stale B1 and
equal-result formula refused. Synthetic stale normalized XML cache
refused after store. These mutations test the comparator only.

## Reproduce

Extract under pinned driver root. Requires local pinned Docker image from
local/writer-reliability/setup.sh, Python 3.10+, shasum and curl. Host
downloads 404 pinned Debian archives. Only disposable private guests.
Never expose UNO. New absolute work directory per new experiment.

    f=local/calc-save-reopen
    w="$MAKO_THREAD_SCRATCH_DIR/new-calc"
    sh "$f/setup.sh" "$w" && sh "$f/measure.sh" "$w"

Retain failures. Never repeat a failed operation. Separate unplanned
observation via sh "$f/forensic.sh" "$w" only for observed exit failure
after one confirmed store, original processes gone, saved hashes intact
and target lock absent. Dispose owned container with docker stop on its
ID in "$w/id" after evidence collection. Container uses automatic removal.

Offline check from pinned root. Expect twelve matching gate decisions and
final incomplete log error because clean exits and continuous PASS are
missing. See results/recheck.txt.

    f=local/calc-save-reopen
    d=$(mktemp -d "$MAKO_THREAD_SCRATCH_DIR/check.XXXXXX")
    sed '/^enum class Result/,$d; /^struct Request {/,/^};/d' local/calc-model-check/check.cc >"$d/records.hh"
    g++ -I"$d" -std=c++20 -Wall -Wextra -Werror -pedantic "$f/gate.cc" -o "$d/gate"
    cat "$f/results/run.log" "$f/results/forensic.log" | python3 "$f/recheck.py" "$d/gate" /dev/stdin
