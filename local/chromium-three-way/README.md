# Three-way Chromium order form holdout

Event and base each completed 5/12 scheduled slots. CUA completed 7/12.
All 36 rows were retained. Setup stopped 17 slots, including all nine
on boot 3. Only five triplets reached a key attempt in every arm.
Four of those completed on all three, and only base completed 8975.
No result here establishes a timing, causal or production advantage.

|Arm|Startup error|Window unavailable|Bind timeout|Stopped on key|Complete|
|---|---:|---:|---:|---:|---:|
|Event|0|5|1|1|5|
|Base|0|4|3|0|5|
|CUA|1|3|0|1|7|

## Disagreements

Each order lists the actual first, second and third arm. summary.txt
gives every slot and both comparisons by order, including agreements.

* Event versus base had four joint completions and six joint failures.
  Event alone completed 6294 (event, CUA, base). Base timed out binding.
  Base alone completed 8975 (base, event, CUA).
* Event versus CUA had four joint completions and four joint failures.
  Event alone completed 6294, where CUA had no window. CUA alone
  completed 9648 (event, CUA, base), 7690 (base, event, CUA) and
  6054 (CUA, base, event). Event had no window on all three.

On 8975 the event worker returned stale [3,-3,0,0,4] on End.
Exit 136 is the generation mismatch before send in staged event.cpp.
There was no certified discard, dispatch, trusted keydown or wake.
The failure image still shows the initial form. CUA acknowledged End
and x with matching pixels and trusted keys. Enter returned press_key
failed. No Enter keydown was witnessed and the failure image shows
the edited form closed. Internal delivery is unresolved. There were
zero explicit RUN unknown receipts. The unknown counter in summary.txt
counts explicit labels only. No action was replayed.

All five dispatched event Ends observed a generation above the floor.
No timeout fallback or wait error was observed. A change alone proves
neither delivery nor that the native call blocked. Event renewed on
1742 and 6205, base on 8975 and 6205. Each certified discard had zero
send entries followed by one renewal TREE and one new RUN. All four
completed. There was no injected drift or additional renewal read.

## Design and evidence

At e3c45dfb3bf112ca3edaffbe0def0d7ffb9b80ea, plan.txt, slots.txt,
stage.py and run.sh were hashed before launch. Twelve distinct generated
seeds were assigned to adjacent triplets on four disconnected ARM64
TCG boots. Every arm occupied each position once per boot. Each order
occurred twice. Each slot used a fresh home, Chromium profile, Xvfb and
bus. No substitutions, resumption, shared mounts, NIC or host display.

stage.py combines verification-start with the paired-holdout CUA files,
pin checks and routing. Only session packaging and trial routing change
from the verification fixture plus the three CUA runner files. Worker
hashes match verification-start. All four boots passed the original 13
scripted controls. The transfer warned about ignored macOS provenance
metadata. Chromium was 156.0.8078.159 and CUA was pinned to
0.86.1-nightly.20261225.51723782266. No policy, deadline, logging,
ABI, protocol or default changes. Exact 8 remains disabled.

The original checks require initial and five action frames, trusted End,
x, Enter, y and Escape, intact B, original connected fields, final orders
99992–100000, xA reference, ymemo, closed dialog and returned page focus.
DOM and pixels have no shared clock. CUA uses foreground targeting and
opaque sends. Acknowledgments differ between policies. Failure proofs
are postmortem only. Launch failures have no frames. CUA 9620 failed
during driver startup before launch. The original validator expects an
initial frame outside launch failures, so the offline checker separately
requires startup alone with no actions, events or frames for this error.
No setup failure counts as a completed action or form.

See REPLAY.md for extraction and replication. tests.txt covers all four
staged manifests, shared workflow and oracle, and 31 rejected mutations.
Raw consoles include PNGs. Event 6205 frames 4 and 5 show the edited
modal and return after Escape following a real renewal.
