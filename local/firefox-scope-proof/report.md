# Firefox scope proof, 2026-12-27

Keep all serial checks active and exact command 8 disabled.
No worker variant or fresh guest. This offline scope model found a gap
before the live comparison gate. No keys, retries or behavioral changes.

## Reproduction

From mako-driver f16b204ce5871f884d3f4f81c2041f7b4acabe71 or a later checkout with unchanged study inputs, run `sh local/firefox-scope-proof/reproduce.sh` with a private
MAKO_THREAD_SCRATCH_DIR, Python 3.10+ without optimization, Git and shasum.
Tested on Python 3.15.2. It stages the guard-trace serial inputs, checks
all seven manifest hashes, applies scope.diff in scratch and compares
all four JSONL results byte for byte. The patch adds three offline Python
files beside the matrix scripts. No worker loads them. The staged Linux
driver hash begins bb53ce5fb9c7. See collection at line 1660, focus_read
at 2073 and confirmation at 2260. The first combined search refuses
more than two rows. The second must equal the first.

## Safety experiment

The model splits frame focus/modal (limit three), pinned descendants
stale/defunct (stop at one), frame stale/defunct (limit two) and combined
cross-check (limit four). Every cap fails. The extra slot models overflow
detection only. No existing limit changes. Two sweeps enumerate a bounded
complete frame from scratch, compare canonical matches, check owners,
reciprocal parents and child lists, uniqueness, roles and pinned paths,
then repeat node reads including both state words. The second sweep puts
queries after traversal. Exactly the expected focus and modal set must
remain. The modal must belong directly to the document and contain the
target. All defunct nodes fail. Only a stale web document on a distinct
internal-frame and scroll-pane branch sharing panel and frame can fit.
Every other stale node including pinned root, ancestors and descendants
fails. The model assumes immutable responses, trusted pin and external
guard for authority, protection, cancellation, generation and removal.
It cannot replace serial identity, text, digest, visibility, X11, deadline
or other checks. Full traversal is an offline oracle. No latency claim.

420 controls include three consistent shapes under an assumed complete
mutation epoch and 417 refusals. Cancellation, generation change, removal
error and epoch change were injected separately at each of 80 reads.
Other cases include isolated stale and defunct nodes, additional dialogs
and focus, protection loss, wrong owner, ancestry, aliasing, truncation,
malformed replies and changing state. No result authorizes input.

**Counterexample.** Compare unfenced-stable and unfenced-torn. Node 12
beneath the pin gains MODAL before read 2 and loses it before read 4.
Read 1 already searched focus/modal. Reads 2 and 3 only search liveness.
The union at read 4 misses the change. All 80 replies compare equal
including the reverse sweep. Both refuse. In detected-aba the simulated
epoch increments twice, also forcing refusal. This is a deterministic
model of delayed or absent notification. No claim this occurred in
Firefox. Repeated reads and equal local generations cannot establish
continuous stability without evidence of synchronous mutation coverage.
The serial fixture demonstrates no such fence across state, ownership,
edge and lifetime changes. Require a provider transaction or equivalent
complete mutation barrier through verification before worker comparison.

## Recorded observations

observations.jsonl joins local/firefox-row-identity and timed records
by case, seed and seq. Only that reply's bits, reverse counts, paths
and fixture pin inform the projection. Of 1,887 replies, 1,833 lack
inspection, 32 have ordinary shape, six changed or lost state, six
violate uniqueness, five show stale pinned documents, two lack the web
target and three fit the sibling shape (timer 482, submit 357, delayed
313). Of eight capped triples, six violate uniqueness, nested 14 changes
and submit 357 fits the sibling shape. Delayed 214 has the same numerical
hits as submit 357 but two modals. IDs are local to each case. The cap
cannot rule out further matches. Even below it the records lack a full
fresh tree and epoch. Every result remains insufficient.

guards.jsonl preserves 888 G lines from firefox-guard-trace and
firefox-focus-membership including detail and edges. trials.jsonl
retains all 18 workflow rows with failures and audit references.
Four confirm.count and one focus.ambiguous samples cannot prove the
extra object's state and reciprocal scope across both searches.
No inference from other runs, pixels or past membership. See original
study directories for events, images and audits. No audit was rerun or
credited to this model.
