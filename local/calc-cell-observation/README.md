# Calc cell observation on Linux ARM64

Pinned public driver 54a5caef0e09274aba4a08c9797303479faae980.
This directory is the entire additive patch. No stock paths change.
One disconnected Debian ARM64 container, LibreOffice Calc and GTK3
4:7.4.7-1+deb12u14, English GTK3, private Xvfb, Openbox and session bus
per generated two-sheet workbook. No host input, network in guest, UNO,
worker action, save, reopen, exact 8, production flags or protocol changes.

## Decision

The live document branch plus positive toolbar states distinguish these
particular idle, editing and committed observations. They support testing
a read-only predicate. Do not enable edits. This experiment does not
establish safe dispatch, stable observations across time or causal proof
of a commit. The native observer returned no data on six stale observations.
A stale or missing read before input must prevent dispatch. After input,
an unknown outcome must stay unknown and must never trigger a replay.

| Final series | idle A1 | editing A1 | commit B1 | C1 | C2 | home A1 | Other A1 | expected blocks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cold | stale | yes | stale | yes | yes | yes | stale | 19/19 |
| warm1 | yes | yes | yes | yes | yes | yes | stale | 19/19 |
| warm2 | yes | yes | stale | yes | yes | yes | stale | 19/19 |
| warm3 | yes | yes | yes | yes | yes | yes | yes | 19/19 |

22/28 observations, 76/76 negative cases blocked. Two of four sessions
gave all three primary states. One gave all seven. Small diagnostic sample
only. Each warm setup inspected two GTK parents before the first probe.
All sessions launched a fresh Calc process, home, display and profile.
The application stayed open during a session. Each observation bound anew.
No retries. The fixture always advances independently of the probe result,
except for a synchronization barrier used to force a mid-read change.

## What was observed

The virtual table reports 2^31-1 children. observe.c includes the pinned
private implementation in a one-shot executable. It uses md_open, foreground
and X validation and checks the generation around two agreeing reads. It
does not walk the virtual table. Table.GetAccessibleAt reads nine zero-based
coordinates. Each cell must resolve on the bound bus to the right table,
address, live role and state. Text uses the exact CharacterCount. The
Formula accessibility attribute is required even for a literal (empty).
The process prints no positive snapshot until the final guard passes.

The active frame, exact document URI, direct document child structure,
sheet label, grid focus, single focus within A1:C3, Name Box text, explicit
selection count and cell selection flags must agree. A cursor alone has
zero explicit selections. Shift+Left from C2 showed B2:C2 and two selected
children. C1 and C2 both say Count. Other!A1 and initial Order!A1 have
identical contents. A wrong address or sheet cannot substitute for either.
The other sheet is exposed by a different grid under the same document.
A live connected branch is required. The two GTK embedding boundaries
(root pane and embedded Name Box panel) have distinct reverse parents.
At just those crossings the observer validates the reverse frame or
viewport, its state, owner and sole child pointing back to the exact
forward object. Document, grid, cell and editor links require direct
parent identity. The scroll pane, spreadsheet and toolbar are each unique
within their immediate containers. No whole-desktop uniqueness claim.

For this generated document a candidate precondition is an idle Order!A1,
value 4, B1 value 8 and formula A1*2, and matching remaining guard cells.
Idle requires one document child (grid), Formula enabled and showing and
Accept and Cancel live but disabled and hidden. During editing A1 still
reports 4, B1 still reports 8, and the grid and A1 remain focused. A second
document child named Cell A1 has one active focused editable paragraph
holding 7. Formula and Accept/Cancel states reverse. A candidate post-Tab
condition requires the idle toolbar and document shape again, B1 focused,
A1=7, B1=14, the same formula and unchanged guards. The offline checker
tests all values. The native observer receives only the target identity
and address, never expected values, file bytes or diagnostic feedback.

The Input line is under child 7 of the Formula Tool Bar, separate from
the Name Box under child 0 and buttons 4 through 6. In the sampled traces
the same Input line panel was DEFUNCT from first inspection through typing,
Tab, navigation and sheet switch. One descendant paragraph remained
queryable. It mirrored 4, then 7, then =A1*2, and still advertised focus
after Tab and navigation. During editing there were two apparent focused
paragraphs including this untrustworthy mirror. The live Cell A1 editor
under the document appeared only while editing. See TRACE lines and
evidence/early/bar. This describes sampled states, not creation time,
destruction or an explanation of GTK internals. Only independent diagnostics
inspect the broken subtree. Nothing in the predicate requires that subtree
or uses a global absence test. A request for the Input line itself must
remain unsupported. Every required state goes through stock decode_state.
Missing properties and defunct dependencies block the observation.

The tests include nine invalid or out-of-scope inputs (A4 is valid in
Calc but outside this fixture), wrong document URI, wrong sheet, wrong row,
real range, real file dialog focus loss, and moving C1 to C2 between reads.
The dialog blocked at binding. Interleaving produced generation stale.
Fault injections cover duplicate focus, a required defunct state, missing
property and wrong generation. These are synthetic, not claims that Calc
naturally produced all four. BLOCK is a diagnostic refusal, never evidence
that a postcondition is unmet. Some blocks collapse unknown and refused
into exit 2. No worker result mapping was implemented.

## Limits and failures

A fixture-only fixed layout, short ASCII values and English labels are
assumed. This does not cover split panes, multiple windows or duplicate
documents, other editor modes, protected cells, localization, other builds,
nor atomicity between observation and dispatch. A future worker would need
a continuous identity and generation fence, comparison of every guard,
a demonstrably unmet postcondition, and live validation of the intended
edit surface. Same-path replacement between separate processes and delayed
events are not excluded here. No permission to edit follows from these runs.

Earlier evidence is separate from the table. evidence/early/diag was a
premature launch before Xvfb installation completed. discovery, details
and bar are diagnostic walks. native1 and native2 blocked all three reads
on direct reverse-parent equality. native3 logged mismatches for diagnosis
only and elicited getText warnings with oversized lengths. An intermediate
source edit failed compilation (v undeclared, unused p and missing return)
before native5 corrected the length query. native5 still logged rather than
enforced parent checks. The early cold and warm series then enforced both
bridge checks but used fixed branch indices (26/28, cold idle and warm3
commit stale, 76/76 negatives blocked). to-final.diff shows the subsequent
unique-role change. The cold setup omits the two bridge reads.

A first diagnostic print patch also matched md_send and failed compilation
(undeclared iface). The previous uninstrumented binary ran a separate cold
session, retained as evidence/uninstrumented. evidence/events is a separate
cold run with only event.diff applied to the guest source. Both missed idle,
commit and Other on stale generations. The trace records state/property
changes at startup and several state/text changes around Tab. Interleave
events are written directly before its TEST line. Do not attribute every
stale result to a particular object, or ignore these events. No event
filtering or bypass was used.

## Reproduction

From the pinned driver root, extract this folder. Use Python 3.10+ without
optimization, curl, tar, Docker and the local pinned Writer Debian ARM64
image. The wrapper prepares pinned Debian packages on the host and runs
only a disconnected disposable guest, without mounts. Use a new path.
The original run executed these preparation, build and batch stages
separately. The combined wrapper was syntax checked, not rerun end to end.

    f=local/calc-cell-observation
    python3 -B "$f/test_check.py"
    python3 -B "$f/check.py"
    sh "$f/run.sh" "$MAKO_THREAD_SCRATCH_DIR/cell-new"

check.py exits 1 for any stale positive, including supplied evidence.
Unexpected values or missing tests fail assertions. The four session logs
and 32 screenshots are in evidence/results. For the optional event trace
apply event.diff with patch -p1 to disposable guest sources only before
building, then execute one cold session with COLD=1. Never run fixture.py
outside session.sh. The observer has no key path. Only fixture.py sets up
states with private Xvfb keys. Screenshots are taken by guest scrot.
