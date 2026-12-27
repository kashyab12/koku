# Firefox paired event scheduling, 2026-12-27

Keep this experimental. Both arms completed one of six workflows. Only
4527 and 3186 bound in both arms, with one win each. Four pairs completed
in neither arm. Binding occurs before the scheduling sites. Neither the
unequal bind counts nor the smaller number of unknowns supports a causal
claim. Both event-arm action failures happened before dispatch.

| Stage | Serial passed / attempted | Event passed / attempted |
|---|---:|---:|
| Launch | 6/6 | 6/6 |
| Bind | 5/6 | 3/6 |
| End | 5/5 | 3/3 |
| x | 1/5 | 2/3 |
| Enter | 1/1 | 1/2 |
| y | 1/1 | 1/1 |
| Escape | 1/1 | 1/1 |
| Final | 1/6 | 1/6 |

The key numerator requires the independent audit. Every exit decoy was
intact. All twelve rows are retained in schedule order. G numbers below
are local to each fresh worker in results/trace. See audit.txt for counts
and original generation discards.

| Row | Arm | Seed | First failure or completion | Scheduler µs |
|---:|---|---:|---|---:|
| 1 | serial | 9274 | x unknown, G36 verify 2 confirm.count 121→164 | 40 |
| 2 | event | 9274 | bind timeout | 0 |
| 3 | event | 6381 | x stale, G33 send final.guard generation 117→120 | 102820 |
| 4 | serial | 6381 | bind timeout | 0 |
| 5 | serial | 4527 | five audited | 95 |
| 6 | event | 4527 | Enter stale, G45 pre before.batch generation 126→127 | 252262 |
| 7 | event | 7952 | bind timeout | 0 |
| 8 | serial | 7952 | x stale, G27 pre before.text generation 114→117 | 37 |
| 9 | serial | 3186 | x unknown, G31 verify 1 invalidated 115→120 | 55 |
| 10 | event | 3186 | five audited | 725056 |
| 11 | event | 8642 | bind timeout | 0 |
| 12 | serial | 8642 | x stale, G33 negative final.guard generation 118→121 | 37 |

Serial had 13 RUN attempts, 11 successful sends, 21 verification probes
and 9 independent key audits. Event had 10 attempts, 8 successful sends,
16 verification probes and 8 audits. Neither unknown was retried. No
action followed an action failure. Twelve zero-drop footers, 393 G samples,
782 E callbacks, 76 S decisions, 32 distinct PNGs and six distinct slips
passed the serial and offline checks.

## What the scheduler did

| Arm and site | Decisions | Waited | Context iterations | Callbacks inside | Elapsed µs |
|---|---:|---:|---:|---:|---:|
| Serial TREE | 24 | 0 | 0 | 0 | 228 |
| Serial verify | 21 | 0 | 0 | 0 | 36 |
| Event TREE | 15 | 3 | 4 | 1 | 147227 |
| Event verify | 16 | 8 | 17 | 9 | 932911 |

All event sites exited quiet, 20 immediately. The only callback during
TREE scheduling was a StateChanged before End on 3186. Verification
scheduling took in three TextChanged and six TextCaretMoved callbacks.
For 6381, the x TREE saw activity already 1.62 s old and did not wait.
A ChildrenChanged and two PropertyChange events still advanced generation
during final validation. On 4527 a PropertyChange during Enter preflight
still invalidated the generation. Silence before a read cannot exclude
later notifications. The 3186 x verification wait included a caret event,
which does not establish why the serial arm failed.

Measured time inside schedule_read totaled 1,080,138 µs in the event arm
and 264 µs in serial over different paths. Median bind-through-stop times
including bind failures were 6.981 s event and 14.171 s serial. These are
not estimates of speedup. Only one profile in each arm completed. Callback
clock sampling and record keeping can affect both arms.

## Execution record

Manifest SHA256 fa5efac42c9a79232a5cd32c5adae7e11578c79b49cdca091cecf1bbad53b484
was fixed after deterministic controls and before the single guest run.
No repeated values from prior local JSONL seed fields were found. No
tuning runs. Builder controls passed before freezing and on the final
stage. The original builder setup also downloaded editor and CUA archives
during provisioning. Both were removed before source transfer and neither
entered the guest. run.py omits both downloads. Its archived-input refusal
and independent restaging were checked. The consolidated launcher was
not run end to end again. Versions are at the top of results/trace.
Neither desktop software on the host nor a live service was tested.
