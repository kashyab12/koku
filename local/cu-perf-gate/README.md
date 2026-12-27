# Offline paired performance gate v1

Compare one declared configuration at a time. Python 3.10+ and standard library
only. No desktop, driver, network, models or CI. This extends the
[scorecard rules](../scorecard/README.md) without changing any historical file.

From the driver root, use a fresh directory for regeneration.

```sh
cd local/cu-perf-gate
OUT="$(mktemp -d)/evidence"
python3 -B -O test_gate.py -v
python3 -B archive.py "$OUT"
diff -ru evidence "$OUT"
python3 -B gate.py evidence/results.json evidence/results.jsonl
python3 -B gate.py evidence/gtk-workflows-repeat.json evidence/gtk-workflows-repeat.jsonl
```

The last two commands write JSON to stdout. Exit zero means a structurally
valid report, including blocked or missed targets. Read each task separately.
Malformed evidence exits nonzero without a report.

## Collecting new evidence

Use [the repeat plan](evidence/gtk-workflows-repeat.json) as a template.
Fix the plan before collecting. Fill in rows_sha256 afterwards with the
lowercase SHA-256 of the exact JSONL bytes. Keep original sanitized logs,
their checksums, and the mapping available for review. Never infer planned
counts from surviving rows. A digest binds a file but cannot attest the run.

- Give every independent task a distinct name. The same sessions apply to
  each task in this file. Use separate files for different configurations,
  platforms, variants, plans, warm versus cold, or real versus synthetic.
- Record source, revision including flags, fixture and method. Describe the
  clock boundaries, independent checks, control results, session isolation,
  load and process coverage. Declare kind real or synthetic, scope end_to_end
  (launch through verified completion) or component, load isolated, shared
  or unknown, controls passed, failed or absent. Set independent true only
  for independently initialized sessions and equivalent true only for the
  same verified endpoint, fixture, timing boundaries and requested semantics.
  With differing equivalence or controls, split the file.
- Set cua_version to the observed release and cua_sha256 to the checked
  artifact digest. Name the artifact in method. Set pin_verified true only
  after checking both against trusted values. The tool checks the exact
  version 0.86.1-nightly.20261225.51723782266 and digest syntax. It relies
  on the collector for platform-specific hash verification and all semantic
  declarations. Set it false for uncertain provenance.
- Give each session a unique id, positive integer pairs and first arm
  (cua or mako). Alternate arms within the schedule, e.g. AB BA AB BA.
  Record actual order in each row. Row file order is immaterial. Keep both
  rows even if one arm never started. Never replay an uncertain action.
  Missing, duplicate, unexpected or misordered attempts invalidate the file.

One JSON object per planned arm, UTF-8. Example for the first CUA attempt

```json
{"v":1,"task":"edit","session":"AB","pair":1,"arm":"cua","order":1,"status":"verified","wall_ms":190.808,"cpu_ms":50,"final_rss_bytes":77967360}
```

Pair numbers start at 1 within task and session. Order is 1 or 2 in that pair.
Status is verified, failed, unsupported, refused, unknown or skipped. A stale
positive action is a failure. Never mark a refusal as a verified completion.
Verified rows require positive wall_ms. Include elapsed costs for failed
attempts where known. Omit unavailable metrics. In units describe wall_ms
and every other supplied metric, with the same meaning for both arms.

- cpu_ms covers all work in the declared process scope. CPU, wall and bytes
  per verified completion divide **all** recorded work by verified successes.
  Missing costs or zero successes yield null. Enter a measured zero explicitly.
- peak_bytes is measured peak memory. final_rss_bytes is an end sample.
  Each reports its largest observed value and coverage count. Neither is
  summed. Do not assign session totals to individual trials.
- bytes counts additive work such as transferred payload. Specify what was
  counted. startup_ms is the measured startup portion. Do not count an
  installed footprint or a shared startup once per trial.
- Use finite nonnegative numbers up to 2^53, integer bytes, positive memory
  sizes and at least 1e-12 for nonzero values. Decimal literals must round
  trip through Python float without changing decimal value.

## Interpreting a task

Each session gives matched counts and per-arm outcomes and costs. Descriptive
nearest ranks use recorded verified observations only. Inspect n, especially
for optional metrics. A failed control, mismatched endpoint, wrong or
unverified pin or **any** unverified row blocks all ratios for that task
across sessions. No other task contributes. No pooling or pair-ratio averages.

For complete comparisons, divide CUA by Mako at corresponding nearest ranks
within each session. Below 20 pairs use only a mean ratio. Fewer than three
sessions, any session below 20 pairs, or dependent sessions give a pilot.
Otherwise wall_screen requires at least 10× at both p50 and p95 in **every**
session. The minimum for each rank can come from a different session. Thresholds
use the recorded decimal ranks before output rounding. A shared-load or
synthetic wall_screen can describe a local timing result. Only isolated real
end-to-end runs with passing controls and a met screen get
sustained_workflow_10x. That field covers wall time for this task alone.
The minimums provide no statistical guarantee. CPU, memory, installed size,
holdouts, physical hardware and production readiness need separate proof.

## Archived check

[Original GTK](../real-apps/README.md) and the repeat each contain four real
application tasks with one AB and one BA pair per task. archive.py checks
the immutable file hashes, order and effect evidence before mapping. CUA's
digest is the Linux ARM64 cua.gz checked by real-apps/session.sh. Pin verification
comes from the recorded method. The logs alone cannot prove executable identity.
Equivalence here covers app effects only. The worker exposes less metadata.
Wall sums instrumented driver calls and excludes launch, registration,
independent checks and relaunch. CPU includes checks at 10 ms resolution.
The final RSS sample cannot establish peak memory. No startup, payload,
negative controls or host load evidence is assigned.

Original CUA completed 8/8 and Mako 0/8. All four comparisons are blocked.
Repeat completed 8/8 for each arm. All four are pilots. Session mean call
times in ms follow, with each cell showing CUA / Mako.

| Task | AB | BA |
| --- | --- | --- |
| edit | 190.808 / 210.547 | 193.558 / 152.419 |
| calc | 343.248 / 1432.275 | 378.060 / 1473.366 |
| dialog | 359.396 / 640.623 | 411.363 / 654.478 |
| buttons | 567.417 / 1531.998 | 608.857 / 1753.323 |

No sustained 10× evidence. Edit changed direction with order. Mako was
slower in both observations of each other task.
