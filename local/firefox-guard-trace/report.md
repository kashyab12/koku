# First action failures, 2026-12-27

The two unknowns have different first failed predicates. Preserve both.
Neither result supports replay or relaxation of validation. These are new
observations only. No causal attribution to earlier schedules.

| Stage | Completed or independently audited | Attempted |
|---|---:|---:|
| Launch | 6 | 6 |
| Bind | 6 | 6 |
| End | 6 | 6 |
| x | 4 | 6 |
| Enter | 2 | 4 |
| y | 2 | 2 |
| Escape | 2 | 2 |
| Final | 2 | 6 |

Use results/rows.jsonl in order and one-based results/trace lines below.
Quiet wait expiry and the expected negative probe are normal.

| Row | Seed | Action and outcome | First failure | Trace lines |
|---|---|---|---|---|
| 1 | 8763 | x unknown | verify 2, 118 → 121, invalidated | 38, 86–90 |
| 2 | 2459 | Enter unknown | verify 2, 136 → 137, confirm.count | 146, 233 |
| 3 | 7146 | Enter stale before input | send, 123 → 166, final.guard guard.generation | 281, 347–389 |
| 4 | 4938 | all five audited | discarded one y read before RUN | block starting 392 |
| 5 | 3629 | x stale before input | send, 116 → 119, final.guard guard.generation | 737, 784–788 |
| 6 | 5814 | all five audited | discarded one Enter read before RUN | block starting 791 |

* 8763 matched at 116 → 118. The next probe saw ChildrenChanged at 118 on
  issued, verified and validating chains (111), setting the invalidation
  flag. Two off-chain PropertyChange events followed. The retirement check
  passed. The equality check was short-circuited. Exit showed the edit.
* 2459 matched at 123 → 136. Probe two saw a single PropertyChange with
  membership 000. Retirement and invalidation checks passed. The original
  and confirmation focus/modal sets differed in cardinality. No inference
  about which row changed or whether that event caused it. Exit showed the
  memo dialog. Pixels do not prove identity or continuity.
* 7146 observed 43 PropertyChange events with membership 000. The final
  generation guard failed before dispatch. Zero membership does not prove
  those events safe to ignore.
* 3629 saw ChildrenChanged with membership 111 and two PropertyChange
  events with 000. The generation guard returned before the invalidation
  flag could be checked. The two x failures thus share an event pattern
  with different stop points.

20 action calls, 18 successful adapter sends, 36 verification probes,
16 independent action audits. No repeated action or continuation after
failure. Six intact exit decoys. 356 adapter samples and 692 notices,
six complete footers with zero drops. All 22 distinct PNGs checked,
six distinct reference strips. See audit.txt and parity.txt.

The disconnected builder compiled both libraries with warnings as errors.
All 22 exported symbol names and types matched. Synthetic status, scans,
sends and generations matched across 48 probes and 17 send calls including
three additional modal controls run after guest launch. The original
modal, renewal, and worker tests and scripted match-then-stale test passed.
The staged hashes matched a fresh restaging. No automated verification of
all possible provider errors or timing invariance. No performance claim.

Provisioning used the prior Debian builder recipe without CUA or VS Code
binaries. The first initramfs assembly failed because a filter dropped
part of the find command. No QEMU console was created and no input ran.
After narrowing the filter the single guest completed. run.py consolidates
the commands for future fresh inputs. Only its staging and component
commands were exercised, without a second guest run.
