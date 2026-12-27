# Firefox post-send evidence at 41f8cb7

Evidence only. No adapter patch, new branch, guest run, or schedule. The
two unknowns both had a second probe after a match. Neither trace identifies
a harmless read invalidation. A generation change by itself cannot explain
the negative status. Keep both unknowns and general exact 8 disabled.

## Archived coverage

The source is local/firefox-reliability-set/results. Each rows.jsonl record
indexes one original row by guest and one-based line. Probe pairs are
[generation, status]. Status 1 means OK and -3 means stale. The index retains
every outcome. CUA had no adapter probes. All 16 exit decoys were intact.

| Stage | Mako audited or completed / attempted | CUA |
|---|---|---|
| Launch | 8/8 | 8/8 |
| Bind | 6/8 | 8/8 |
| End | 6/6 | 8/8 |
| x | 4/6 | 8/8 |
| Enter | 3/4 | 8/8 |
| y | 3/3 | 8/8 |
| Escape | 3/3 | 8/8 |
| Final | 3/8 | 8/8 |

22 Mako dispatch records, one refusal and 21 successful sends. All 21
had two logged post-send probes. 19 ended in two matches and an audit,
two in match then stale. Zero new live trials. No candidate branch was
exercised. The 5931 and 2684 bind timeouts never reached dispatch.

* 0.txt lines 171–183, 7419 x. Generation 117 to 120 during final
  validation. The read already returned stale before x_send. No x verification.
* 1.txt lines 123–210, 3548 x. Match at 123, stale at 166. All 43
  increments between returns correspond to accessible-parent on paths
  102 through 144 outside the issued chain. No evidence of which guard
  failed. The nine earlier removals on 73 through 81 precede the match.
* 1.txt lines 361–372, 6827 Enter. Page field 85 and ancestors 71
  and 68 removed during modal transition. Match at 135, stale at 136.
  One accessible-parent on 107. The old page field subsequently returned
  UnknownObject. Removal below the document is allowed on Enter. This
  alone proves neither loss nor continuity of the new modal chain.
  The trace prints membership in the issued chain, omitting membership
  in the newly verified chain and the chain under validation.

## Why no retry is justified

Line numbers refer to the disposable reliability-set stage at 41f8cb7.
The staging inputs also match the original 9879fc8 revision.

* engine/worker.cpp 99–112 already loops inside one budget for a positive
  probe across a generation change. A negative probe exits immediately.
  Lines 156–163 block the binding on failed verification.
* platform/linux/driver.c 2139–2148 prints the status after focus_read.
  Both negative returns therefore follow successful begin_read. The sent
  path skips the pre-send generation equality test (1928) and passes zero
  to guard (2005, 2062, 2076). The walk invalidation at 1308 belongs to
  another path. The validation predicate at 597–602 already permits an
  Object PropertyChange outside the validating chain.
* A stale return can instead reflect a missing reverse edge (1921),
  changed role (2029), text length mismatch (1051 on the count path),
  retired object, event invalidation or changed focus set (2082–2083),
  among other guards. For example, a missing edge in the second probe
  requires no additional event to appear in the log. Reordered or dropped
  notifications make the event list insufficient even with consecutive
  local generations. Neither the guard result nor probe entry timing
  appears in these intervals. Pixels cannot supply that evidence.

A future diagnostic should record the first failing predicate, probe entry
generation, and membership in issued, verified and validating chains at
event delivery. Preserve every original return. No runtime controls for
replacement, duplicate focus, cancellation, revocation or delivery were
run here. The tests below exercise only the evidence reader.

## Recheck offline

From the driver root with Python 3 and Pillow, using the archived fixtures.

    l=local/firefox-verify-window
    python3 -B local/firefox-reliability-set/test.py
    python3 -B local/firefox-reliability-set/check.py
    python3 -B "$l/test.py"
    python3 -B "$l/evidence.py" | diff - "$l/rows.jsonl"

To inspect the same staged sources, set OUT to a new path in private
scratch and run the following from the driver root. No guest starts.

    python3 -B -c 'import sys, pathlib; sys.path.insert(0,"local/firefox-reliability-set"); import stage; stage.stage(pathlib.Path(sys.argv[1]).resolve())' "$OUT"
