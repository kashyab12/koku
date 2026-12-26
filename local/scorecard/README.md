# Offline CUA comparison

[Read the measured scorecard](SCORE.md). It covers selected private trials recorded by
driver revision f9ba8a76639e4ddc5efb17778b07a8a7b840b18c and earlier revisions.
The snapshot contains runs from different builds. Nothing here executes a driver.

From the driver root with Python 3.10+ and a fresh output path, run

```sh
python3 -B local/scorecard/test_score.py
python3 -B local/scorecard/score.py --out "$OUT"
cmp local/scorecard/SCORE.md "$OUT/SCORE.md"
```

The output directory must not already exist. It receives SCORE.md and score.json.
The command validates the full matrix before writing. Exit zero means valid evidence.
Inspect task status for failures or gaps. Python optimization does not remove checks.

## Where work would pay off

* **GTK applications.** [Original](../real-apps/README.md) completion was 0/8 against
  CUA 8/8. Both later files independently reached 8/8 per arm across Mousepad and
  Galculator. Repeat calculator calls averaged 1,452.8 ms against 360.7 ms.
  To reach a 36.1 ms mean, investigate both fresh reads (1,148.5 ms) and actions
  (290.2 ms). Preserve the toggle release and independent effect checks.
  Two orders per file do not measure tails.
* **GTK fixture.** [Integrated](../linux-cpp/README.md) X11 press completion went
  from 100/120 before to 112/120 with pipeline and 120/120 with layout. Only the
  last can support a full comparison. In the separate [CPU experiment](../gtk-cpu/README.md)
  the Wayland candidate with layout had 12.816× minimum session median read ratio,
  but 8.690× minimum p95. That tail needs another 13.1% reduction at fixed CUA.
  Mean driver CPU was 0.779 ms against 2.141 ms, above a 0.214 ms budget.
  Wayland capture remains unsupported. The instrumented zero runs and worker-only
  crossover cannot supply matching CUA measurements.
* **[Conformance](../conformance/README.md).** Integrated smoke needs a further
  7.83-fold reduction at its weakest rank. Driver CPU exceeded CUA in both
  orders despite smaller RSS. This is a scoped helper with translated tokens.
* **[Win32](../windows-cache/README.md).** Standard batch edit median was
  20.680 ms against 11.576 ms for the same two sessions. The median budget is
  1.158 ms. Inspect validation and traversal. The source report pools additional
  CUA sessions. This scorecard pairs within each variant only.
* **[AX](../ax-cost/README.md).** Grouped 96 warm rich reads had a 61.051 ms p95
  against compact 92.600 ms. Values lowered the median but raised that tail to
  79.554 ms and drops action hints. Measure equivalent metadata before adoption.
  The [startup](../native-startup/README.md) series uses the historical worker.
  It cannot size current startup or the production agent path.

## Method

The target comparator is 0.86.1-nightly.20261225.51723782266. The linked
collectors describe version and checksum checks. These raw records do not
independently attest which executable ran. The manifest binds 77 consumed files
by SHA-256. The aggregate hashes the UTF-8 encoding of Python
`json.dumps(sha256, sort_keys=True)`. Keep original line endings. Logs and
measurements can establish internal consistency only. AX rows rely on the
collector writing after a successful private audit. Its metadata flag describes
CUA tree completeness, separate from the verified ledger answer.

Each task has independent sessions in collection order. Workflow and smoke
blocks are CUA then Mako, followed by Mako then CUA. Linux uses sessions 1–3,
Windows 1–2 and AX seeds 47 and 193. Startup is one historical series.
Matched means the same task, configuration, session and trial index passed on
both arms. The ratios divide corresponding nearest ranks within a session.
They are neither averages of pairwise ratios nor ratios of pooled ranks.
Markdown shows pooled descriptive costs within a row. The screen uses unrounded
session values. The weakest p50 and p95 may come from different sessions.

1. Validate the schedule, outcomes and recorded controls. Bad controls or
   missing evidence invalidate the report. Recorded failure, stale positive
   action or unsupported capture blocks the entire task ratio, even when
   surviving pairs look strong. Refusals in controls earn no speed credit.
2. Use the wall screen as a local engineering threshold. Require complete
   paired success and 10× at both ranks in every session, with at least three
   sessions of 20 or more pairs. These minimums are a proposed screen. They
   give no statistical assurance. Smaller series are pilots. Below 20 pairs
   per session the comparison uses session means only.
3. Before claiming broad progress, repeat on independent application holdouts
   with matching semantics and negative controls. Time launch through verified
   completion and separate steady state. Include both execution orders,
   multiple machines and failure accounting. Test CPU, peak resident memory
   and installed bytes including dependencies independently at one tenth of
   the corresponding CUA cost. Require coverage of each supported environment.
   No overall ratio, current deployment decision or replacement follows here.

### Reading score.json

* `suites[].cards[]` holds the task summary and `runs[]` holds each session.
  Arm fields contain outcome counts, `all_attempts`, `matched` and
  `per_completion`. The last divides total time spent on **all** attempts
  by that arm's successes, including unsuccessful work in the numerator.
  With no successes this is null. Discarded preparations stay in elapsed
  costs. Their count is available separately. CPU clocks can overlap wall time.
* `runs[].wall` contains absolute budgets and excess milliseconds for
  completed comparisons. `target` records the minimum ratio and further
  divisor per endpoint. `resource_goals` uses mean driver and app CPU and
  maximum sampled RSS where available per trial. A zero comparator gives no
  resource goal. Read and action subtotals include repeated calls.
* `resources` keeps Linux session peaks and bytes, smoke loop totals and
  post-loop RSS, and Windows task-batch CPU and cumulative working-set peaks
  in collection order. They cannot be assigned to individual matched trials.
  No session peak is added across trials. Unavailable fields are absent or
  null. Binary lengths, mapped files and resident memory answer different
  questions. Shared pages can be counted twice. No installed storage was measured.

## Adding evidence

1. Keep original files immutable. Use a fresh private fixture directory and
   the linked suite's procedure. Record revision, flags, version and checksum,
   platform, sampling plan, setup exclusions and independent correctness
   checks. Include all orders, failures, refusals and unsupported attempts.
   Sanitize outputs. Never repeat an uncertain action.
2. For a same-format replacement preview, point `--root` at a separate full
   local evidence tree with the new files in the same relative paths and pass
   `--review --out "$OUT"`. This relaxes only the digest check. A changed
   digest marks the comparator unverified. Confirm provenance independently.
3. For a permanent addition, give the run a distinct directory or filename.
   Register it explicitly in `collect` with its own suite name and scope.
   For example, append a new four-task ABBA filename stem to the workflow
   list. For a new schedule add an adapter that validates the exact matrix,
   controls and measurement scope before building cards. Never discover
   expected counts from the observations. Unknown files are ignored.
4. Review the manifest diff, inspect the raw evidence and update SNAPSHOT
   only after verifying the pin. Update the expected file and group counts,
   add failure tests, regenerate SCORE.md and run both commands above.
   Keep score.json as a generated artifact. No CI or network is needed.
