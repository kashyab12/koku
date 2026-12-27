# Desktop verification investigation

2026-12-27, b35c516888398acb666eccc6d19f0d986fd02d29. Keep this
experiment isolated. No reliable repair emerged. Across three complete
balanced matrices the worker finished 0/12 workflows and CUA finished
12/12. A separate trace-only worker diagnostic completed Firefox once.
No verified worker save in this study. The earlier desktop-matrix evidence
remains separate and unchanged. No performance claim.

## What went stale

In trace2.txt the second successful native dispatch in each trial is x.
The first Firefox profile reports sent 119 1, TextChanged and
TextCaretMoved at 120 and 121, then child, text, state and property
events through 129. The web traversal discards 119→129. More child,
text and property events invalidate its one replacement at 129→136.
The second profile discards 124→131 and 131→133. The last two signals
are ChildrenChanged and TextChanged. Both end in a negative probe
(-3), unknown receipt and zero verified steps for x. The snapshots
showed the edit. Neither task continued. Event names alone cannot
establish which subtree changed or rule out target replacement.

In trace.txt the same key invalidates 134→136 once, followed by a
successful probe and another successful probe at stable generation
136. All five worker receipts and independent audits passed, including
the review dialog and return to the original page. Workflow 28.597 s.
Console logging may have altered timing. The VS Code precondition
instead lost 17→27→38 to ChildrenChanged before input.

OBS event gives generation and signal, web-invalid the start and end
generations, probe both generations and status, send the requested and
current generations on entry, sent the resulting generation and native
status. Entry alone never implies delivery. Continuity marks a successful
additional check. END separates trials. No text or object IDs are logged.

## Trials in order

Each stem has raw JSONL and a filtered event trace in the matching txt.
The three paired matrices follow desktop-matrix/check.py in full.
Each trial used fresh profiles and an unprivileged isolated Xvfb desktop
in ARM64 TCG with no NIC or host mounts. The stock independent audits,
title and foreground checks, RUN budget, native deadlines and stop on
uncertainty remain. See ../desktop-matrix/README.md for the tasks,
measurement boundaries and pinned inputs. Both setup runs verified all
three SHA-256 pins including CUA 0.86.1-nightly.20261225.51723782266.
The first guest reported the same Debian versions as desktop-matrix.

- trace ran the existing worker diagnostic with console tracing on 4172,
  Firefox then VS Code. Later traces buffered stderr in guest files.
- trace2 ran that diagnostic on both Firefox profiles.
- pilot used 8236, Firefox then VS Code. End reached the initial 32
  notification cap and stayed unknown. VS Code TREE timed out.
- paired raised the cap to 256 within four seconds. The editor waited
  for 2.4 s quiet before reading, then 1.6 s after TREE before audit.
  Three stale x refusals before dispatch and one Firefox bind timeout.
- A subsequent container disappeared before output was collected.
  Its cause and trial outcomes are unknown. No rows recovered. Further
  matrices used a new guest with serial output streamed to scratch.
- final moved the audit inside a bounded read loop. Both Firefox trials
  verified End with matching paths, then refused x before dispatch.
  VS Code TREE returned timeout and unknown.
- stable also requested four seconds of quiet during startup and
  after document changes, and invalidated TREE early. Both editors
  exhausted ten reads. Firefox refused End before dispatch and timed
  out binding the other profile.

summary.json gives nearest-rank p50/p95 by outcome, including startup,
workflow, total, CPU, endpoint RSS and tree bytes. The experiment's
read stage includes the worker preflight audit and quiet checks.
On stable the VS Code and Firefox CUA workflows took 30.33/35.94 and
17.29/18.33 seconds respectively. Worker time to failure was 33.76/34.80
and 1.34/12.01 seconds. Shared host, two observations per group.

## Reproduce

From the pinned driver root with Python 3.10+, patch, C++20 and the
desktop-matrix prerequisites. Use fresh files. Each archived paired
check prints the report and exits 1 for the failures.

    v=local/desktop-verification
    python3 -B "$v/test.py"
    python3 -B local/desktop-matrix/test_tasks.py
    python3 -B local/desktop-matrix/check.py < "$v/stable.jsonl"
    out=$(mktemp -d)
    python3 -B "$v/run.py" trace > "$out/trace2.jsonl" 2> "$out/trace2.stderr"
    python3 -B "$v/run.py" experiment > "$out/stable.jsonl" 2> "$out/stable.stderr"
    python3 -B local/desktop-matrix/check.py < "$out/stable.jsonl"

run.py stages only the original source allowlist plus quiet.h in a
temporary folder. It applies trace.diff there and additionally applies
experiment.diff only for experiment. Never apply either to a live build.
The wrapper stages trace2 and stable. Earlier iterations are evidence
only. Live measurements used staged builds and fresh boots with updated
files appended to the initramfs. The combined wrapper was staging and
syntax tested only.

The experiment waits on generation events before the first verification
probe, at most 256 waits with an 800 ms quiet interval and four-second
budget. No failed postcondition is retried by the experiment. The stock
worker still requires a fresh stable probe. Same-field Firefox matches
also require the prior focused path, matching dialog path, X validation
and current generation. Enter and Escape deliberately transition fields.
Editor title predicates retain the original binding checks. Matching
paths cannot prove object lifetime across silent reuse. No stale result
is promoted. Retain unknown on any failed verification.

The tests script the wait boundary, candidate changes, duplicate matches,
cancellation, deadlines, churn and a single dispatch followed by unknown.
They do not simulate native object lifetime or prove general continuity.
