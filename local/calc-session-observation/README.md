# Calc observations with a persistent binding

Public mako-driver b038dd5578b8f5040fc75c8861192c26738db012.
Disposable Linux ARM64 diagnostic only. Keep exact 8 disabled. No worker
input or save. No stock code, ABI, wire or default changes.

## Method

Four generated two-sheet workbooks each have a single persistent reader
and a separate one-shot control for each request. Both use the same native
binary. The session goes first in cold and warm2, fresh first in warm1 and
warm3. Both pause after pass one for interleave. A second series (solo)
uses separate identical workbooks per reader to remove cross-reader effects.
Each workbook gets a fresh Calc profile, Xvfb, Openbox and private bus in
the disconnected Debian guest. Cold omits two GTK reverse-parent probes.
The fixtures use GTK3, English Calc 4:7.4.7-1+deb12u14.

Only fixture.py generates files and sends setup keys on that private X
display. It checks X window mapping and live AT-SPI setup conditions.
It sends neither observed values nor expected answers to the reader. No
UNO, disk reads of the workbook by the observer, feedback from screenshots,
sleep, retry or automatic rebind. The extra same probe is scheduled after
idle regardless of outcome. It is never counted toward the seven stages.
The historical 22/28 used a different startup and key timing. Do not treat
it as a simultaneous control.

observe.c keeps md_open's owner, owner watch, window path, title and X
binding. It pins the first validated document path and URI even if a
subsequent predicate fails. Request lines carry sheet, address, fixture
fault and URI. The process never accepts an implicit target. Only Order or
Other and the nine exact A1:C3 addresses are supported. The C++ boundary
unwinds GLib cleanups on refused requests. Only the session stays alive.

Every request drains pending events before using a grid path retained from
a successful read. An increment or refusal discards the path. Its only use
is to reject silent grid replacement. No cached value can satisfy a read.
Each pass rechecks the active frame, live owner and edges including both
single-child GTK bridges, unique scroll/document/toolbar branches, URI,
sheet, dimensions, grid focus, Name Box, selection count, toolbar mode,
nine exact addresses and parents, live states, unique cell focus, selection
flags, bounded text, formulas and any focused editor paragraph. The
defunct Input line is never used. Both passes must agree including grid
identity. Final generation, current foreground, X focus and generation
again must pass within the original five-second read budget. No callback
silence counts as validation. Same-path replacement and events delivered
after the last guard remain limitations. This cannot authorize dispatch.

In results each TEST line ends with previous, start and end generation,
whether a dependency remained at start and elapsed microseconds excluding
bind. First previous is post-bind. check.py counts pre-read changes from
generation 1 on each new binding. Otherwise they are increments delivered
between the previous finish and current start. During counts increments
delivered from start through completion or refusal drain. Both can occur
on one request. These are callback delivery windows, not timestamps of
underlying mutations. The fresh dialog fails at bind with no generation
sample. The real modal takes focus from the frame. Interleave delivers a
single Down after both first passes in paired mode. Duplicate focus, stale
token, absent property, defunct state, changed document identity and
second-pass mismatch are injected negatives. Real wrong row, URI, sheet,
range and modal probes complement them. No actual document swap tested.

## Reproduce

From the pinned driver root with this directory extracted, Python 3.10+
without optimization, Docker with the Writer base image already local,
curl and tar, use a new absolute scratch path. The host downloads only
checksum-pinned Debian packages. No guest mounts or network. Never run the
setup keys outside the private fixture.

    f=local/calc-session-observation
    python3 -B "$f/test_check.py"
    python3 -B "$f/check.py"
    python3 -B "$f/check.py" "$f/results/solo"
    sh "$f/run.sh" "$MAKO_THREAD_SCRATCH_DIR/new-run"

The checker intentionally exits 1 for any missed positive. Unexpected
negatives, missing stages or incorrect values fail assertions. The mutation
test targets the supplied logs. The wrapper stages were executed separately,
with the solo option added after paired setup. The combined wrapper was
syntax checked. Only TEST lines are retained for measured runs. Guest
screenshots are from paired warm1 editing and warm3 commit.

Pilot history in results/pilots is excluded from both comparisons.
An early build ran before the compiler was installed, then a helper collided
with the private request function. The unprivileged setup could not read
a copied script, corrected by using stdin. An initial desktop lookup timed
out. Dispatching the fixture's GLib context during startup yielded an
ambiguous reverse frame (12 children in diagnostic runs). pilot2, pilot3,
diag and diag2 aborted at the first-pass barrier. Final setup waits for the
active X title before direct GTK lookups without pumping that fixture
context. No change to the native event drain or bridge predicate. diag3
is the first complete warm pilot. The first offline checker incorrectly
assumed md_open always returns generation 1. Real bind-time increments are
now counted separately from in-read callbacks.

## Results and decision

Persistence gave no observed reliability gain. Each column counts successful
full reads out of four. Every missed primary read was stale. No arm returned
all seven stages in one workbook. Only the shared series observed a Tab
commit, once with the persistent reader. The edit showed buffer 7 while
A1/B1 remained 4/8. The successful commit showed B1 focus, A1/B1 at 7/14
and formula A1*2. Those two persistent observations came from different
workbooks. Do not use them to claim one verified edit sequence.

| Stage | Shared session | Shared fresh | Solo session | Solo fresh |
| --- | ---: | ---: | ---: | ---: |
| Idle A1 | 2 | 2 | 3 | 4 |
| Editing A1 | 1 | 2 | 0 | 4 |
| Tab B1 | 1 | 0 | 0 | 0 |
| C1 Count | 1 | 3 | 0 | 1 |
| C2 Count | 3 | 1 | 3 | 2 |
| Home A1 | 1 | 2 | 0 | 1 |
| Other A1 | 3 | 2 | 2 | 0 |
| Total out of 28 | 12 | 12 | 8 | 12 |
| Additional same A1 | 2 | 2 | 1 | 1 |
| Expected refusals out of 88 | 88 | 88 | 88 | 88 |

See both summary.txt files for delivery windows and per-run outcomes.
On separate workbooks all four session edits, commits, C1 and Home probes
had increments both before and during validation. Even the two solo same
probes starting with a retained grid dependency went stale during validation.
In the shared series the session obtained 5/14 going first and 7/14 going
second. The sample is small, with cold startup in the first group. No
causal inference about ordering or event sources follows. Keep this a
read-only experiment.
