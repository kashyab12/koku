# Firefox focus continuity pilot

2026-12-27. Base cb637a9d2153323cedfafa433eb82bc5f63b11e0.
This is a constrained, opt-in foreground key experiment. Leave it off
outside this study. No engine, protocol or command 8 change. No speed claim.

## Why a focused read

The previous desktop-verification study saw 0/6 verified paired Firefox
workflows. After x the web traversal sometimes lost two successive global
generations to document and browser changes. A quiet interval neither
proves field identity nor protects the dispatch that follows it.

MD_LINUX_FOCUS=1 on a foreground binding requires Gecko and X11. Keep the
ordinary full TREE before every key. Its one focused textbox supplies a
candidate chain, accessible name, document, dialog and value digest. Bind
to the existing unique AT-SPI owner, exact title, PID and X window. A
fresh Collection.GetMatches on that frame finds focused, modal, stale
and defunct objects, with a three-row cutoff. Require one focused entry
and optionally its enclosing dialog. Check live children from the window
down, role and state on every node, and current name and text at the leaf.
The tree paths only schedule requests. A new modal path must also lead
back up through Accessible.Parent. Compare another fresh Collection
after the text read and recheck X foreground, cancellation and freshness.

A positive and then a negative focused probe must both observe the same
candidate at the original generation. Repeat the read at dispatch. Any
generation change through the final X guard still fails. No probe can
authorize a second key. For same-field postconditions, start observation
on a target text notification. For Enter opening and Escape closing a
modal, use a state or caret notification elsewhere to schedule the read.
Missing hints consume at most the existing native deadline and fail closed.
Hints never count as receipt evidence. On return require the original
page path. Carry the first successful postcondition chain, modal and
value digest into the next TREE. Removals of pinned objects invalidate
the binding. In p9, after a successful TREE, the opt-in handle only accepts
focused-textbox predicates and a single key. During this interval it
coalesces a limited set of well-formed notifications from paths outside
the pinned chain. These are non-focus state hints, name/description/value
changes, and child add/remove references to other objects on the same
owner. Every probe and the final dispatch still read the entire live
focus/modal set and revalidate each edge. A new duplicate or detached
target fails even in complete silence. Root, ancestor, field, focus,
modal, unrecognized and window changes still advance generation.
Coalescing ends before the final Collection search. Any event in that
search or at the X guard again advances generation. No generation is
rewritten. During TREE and post-send observation the full stream applies.
This narrower generation scope is an experimental behavior change.
The worker independently requires a generation-stable positive result.
A stale or failed verification after dispatch remains unknown.

Limits include a single top-level window, a path of at most 16 descendants,
one document and a single direct modal. A bridge that silently reuses
every path and fact cannot be distinguished from the original provider
object. No atomic AT-SPI/X11 delivery guarantee. No support here for a
general focus-changing shortcut or for a document navigation. A full
TREE can still lose its generation and the preflight audit can still
race a notification. A missing notification may cost a verification even
when the independent screenshot shows an edit.

## Reproduce from the driver root

Use the prerequisites from ../desktop-matrix/README.md. The focused
transport test uses Linux, Python 3, GCC, pkg-config and the driver
development headers. Run it in a disconnected build container.
Both scripts require Git and apply `experiment.diff` only in a temporary directory.
The guest runner needs ARM64 Docker, curl and Python 3.10+ on the host.

    f=local/firefox-continuity
    python3 -B "$f/test.py"
    python3 -B local/desktop-matrix/test_tasks.py
    out=$(mktemp -d)
    python3 -B "$f/run.py" > "$out/current.jsonl" 2> "$out/current.log"
    python3 -B "$f/report.py" < "$out/current.jsonl"

The checker uses the original Firefox cases in order and exits 1 for a
failed trial. Tests substitute transport replies in a temporary translation
unit. They cover missing notifications, focus switch, duplicate focus,
silent detach and replacement, changed text, mismatched focus sets,
cancellation, deadline, generation and a stale post-send read with only
one dispatch. Further controls exercise the event scope, a missing hint,
a wrong modal, modal replacement and return to a different field. These are scripted controls. The real guest uses unmodified
tasks.py, fresh profiles, Xvfb, an unprivileged account and no guest NIC
or host mounts. No model or remote debugging. The first build verified
all three desktop-matrix hashes and the CUA executable version
0.86.1-nightly.20261225.51723782266. Firefox ESR 153.9.0esr-1~deb12u1,
linux-image-cloud-arm64 6.1.195-1, qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3.
The unused VS Code archive was checked and omitted from the initramfs.
Live trials staged the same source allowlist and appended each rebuilt
library and trial script to the base initramfs for a fresh boot. The
combined wrapper was staged and syntax checked separately.

## Reading the evidence

Each stem has the full trial JSONL and a filtered trace. Event tags
describe the TREE candidate at the time of delivery. Other means outside
those three named paths and does not establish irrelevance. Probe gives
generation, whether dispatch has happened and native status. Dispatch
gives resulting generation and status. Only 1 indicates a successful
send. END marks a trial. Probe 0 means unmet. A proof digest identifies
the guest screenshot taken after y on success or during failure cleanup.
No text or provider identifiers are logged by the trace.

- discovery added a read-only Collection diagnostic to the stock driver.
  It found a seven-node chain to the frame. x was refused as stale.
- p1 required a stable generation across the full verification read.
  The 32 events after End cost the receipt.
- p2 moved the generation check closer to the text read. End and x
  verified. Enter was refused before delivery.
- p3 added refusal tracing. First profile TREE refused. The other
  profile hit the pre-send guard after ChildrenChanged and PropertyChange
  (stop 1804).
- p4 batched the pinned chain. The first profile reached the dialog.
  Three notifications crossed the final text guard (stop 1891) during
  verification. The other profile failed before End. Stop 1907 was a
  normal unmet condition on the old field.
- p5 used a chain-specific invalidation check during post-send text
  validation. CUA passed both. The first worker negative probe went
  stale after StateChanged. The second stopped after End with unknown.
  Stop 1900 denotes failure in the final read, X validation or guard.
- p6 added verified chain continuity and revocation checks in scripted
  tests only. p7 also gates observation on a notification. Earlier
  iterations are evidence only.

Paired summaries use nearest rank [p50, p95] by arm and outcome.
Two profiles on a shared host are a pilot. CPU is driver process CPU,
RSS is at workflow endpoints, and bytes count returned trees only.
CUA's tree match is diagnostic. The independent final image, intact
decoy, active PID and title, and all five audit steps are required.

On p7 the worker passed 4/5 and 2/5 audits. The first profile stopped
before Escape at 138→139 on PropertyChange. The second stopped before
Enter at 118→119 on ChildrenChanged. Both left the decoy intact. CUA
passed both workflows. The staging script printed each p7 worker stderr
trace twice. The two blocks per profile are identical and preserved
here as recorded. There was one invocation and one JSON row per trial.


p8 pipelined top-level inspection and reused the verified chain for
scheduling subsequent postcondition probes. The duplicated trace output
from p7 was removed. Both profiles lost freshness before End, with
StateChanged outside the pinned target, dialog and document.
CUA passed both. Saved images for p7 and p8 matched the recorded state
on independent re-inspection with the original detector.

## Scoped results and release decision

p9 grouped a StateChanged hint outside the chain, but the text validator
had already marked the read invalid. The 4172 precondition failed before
End. The 8236 trial verified End and x, dispatched Enter and went stale.
p9b applies the scope decision first. The new regression injects an
off-chain state change during validation. Both fresh profiles verified
End and x and then stopped with unknown immediately after Enter. No y
or Escape dispatch followed. The two modal screenshots showed the
edited page, intact decoy, and initial review memo.

In p9b the event callback logged a pinned-object loss in both trials
during the dialog transition. The worker's successful Enter send was
followed by a stale postcondition at 132 or 134. This trace flags the
Cache.RemoveAccessible guard. It does not distinguish a malformed payload
from a matching removal, or say which identity was removed. In particular
p8 began protecting the original return field while it is hidden by the
modal. A page that loses that identity cannot currently be proved to
restore the same object. Do not treat a matching label and value as
sufficient to relax that guard.

All five balanced matrices together produced 0/10 worker completions
and 10/10 CUA completions. p9b is the delivered implementation. Its
two worker times to failure were 13.368 and 14.063 seconds. CUA's
successful workflows took 17.055 and 19.538 seconds. See the individual
summary files for p50/p95 startup, CPU, endpoint RSS, read and tree bytes.
These are different outcomes and cannot support a speed ratio.
Keep the experiment disabled. No workflow met the replacement goal.

The p9 and p9b saved frames also matched the recorded states on
re-inspection. The scripted controls, the six original desktop task
tests, and both Linux shared-library builds passed. The cooperating
fixture patch applied with fuzz zero. The exact symbol was present only
in the cooperating library. The full exact-window runtime suite was
not run.
