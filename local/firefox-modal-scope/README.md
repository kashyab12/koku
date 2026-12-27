# Firefox modal scope

2026-12-27. Driver c2cfaa1fcf30d5e7286e61771fe239d0016264f5.
One verified worker completion in six workflows across three variants.
Four of six CUA workflows passed. Keep disabled. Exact command 8 stays
off. No worker, ABI, protocol or production changes.

## Separate observer first

One autonomous fixture, seed 4172. No driver, keystrokes or worker
completion. The original orders page with a marker-driven script called
showModal and close. At each phase the observer checked the original
pixel references, title, PID and frame, queried focused and modal paths
twice and read parent and child edges directly via Gio. See observer.jsonl.

| Phase | Entry to document | Document to frame | Pixel state |
|---|---|---|---|
| Before | 2, 3, 6 | 8, 11, 12, 13, 1 | first, intact, closed |
| Open | 43, 44, 42 | 8, 11, 12, 13, 1 | first, intact, memo |
| Returned | 47, 48, 51 | 8, 11, 12, 13, 1 | first, intact, closed |

Old entries still answered GetRoleName here. A role response does not
prove live attachment. This run used no worker subscription and cannot
establish notification timing or explain why object lifetimes differed.

## Decision and boundaries

Stage P9b and lifetime instrumentation, then apply scope.diff in scratch.
Enter consumes the outgoing authorization. The old page path is forbidden
even in silence. Losing that path after Enter no longer destroys the
document observation. Losing the document or an ancestor still revokes
the scope. New focus requires live Collection reads, same-owner reciprocal
edges, visibility, role, state, name and text, the original document-to-frame
suffix and X foreground guards. Each subsequent TREE must match the
verified chain and value digest. A sent step without a verified observation
blocks the next TREE. The harness stops on any unsuccessful receipt.

The harness independently queries the registry by PID, exact frame,
unique focused and modal set, every parent and reverse edge and the
fixture's role sequence. It pins the page and then the newly observed
Order review dialog under that same document. Each key needs its own
exclusive decision file matching key, generation, owner, modal and full
path. The adapter consumes it before its final live read. Escape can
only observe a new page path. The harness requires a disjoint remounted
subtree and grants no sixth key. Original TREE, focus, title, pixel and
decoy audits remain. No RUN retry, even for stale or unknown outcomes.

Approval is scripted in a trusted fixture home. No security boundary
against malicious local processes. A convincing same-document impostor
already present at the first observation of a dialog, or silent reuse
of every provider path and fact, cannot be distinguished without extra
authority. Exact approved paths catch later substitutions. No atomicity
across AT-SPI and X11. The return is a verified UI state, never proof
of DOM identity. P9b's off-chain notification policy and window-targeted
foreground transport remain experimental. No global injection.

## Balanced trials

Order was CUA 4172, worker 4172, worker 8236, CUA 8236 in each fresh
guest. Workflow seconds include independent checks. Failures are time
to stop. No speed ratio. JSONL, trace and summary per variant.

| Variant | CUA 4172 | Worker 4172 | Worker 8236 | CUA 8236 |
|---|---|---|---|---|
| paired | pass 18.809 | stale x 11.017 | stale Escape 20.001 | pass 17.529 |
| early | pass 19.036 | bind timeout 1.713 | stale y 21.471 | press_key failed x 10.349 |
| refresh | press_key failed Escape 30.697 | pass 26.866 | stale y 27.587 | pass 21.903 |

Paired runs the independent path read after TREE. Early moves it
before TREE and confirms the live set again after TREE. Refresh also
checks generation after the original preflight audit before granting
approval. Up to three observations are allowed before one RUN. Neither
refresh trial exercised a discard there. The original TREE read itself
still saw stale generations. No causal or reliability inference.

In refresh.txt lines 77–215, Enter at generation 122 preceded removal
of page 85 from owner :1.1. The worker and independent observer verified
dialog chain 104, 102, 101. Separate approvals for y and Escape used
generations 195 and 198. The returned subtree was 160, 157, 155.
The document suffix stayed 65, 84, 83, 82, 2. Page 85 gave UnknownObject.
Final pixels were edited, intact, closed. Successful screenshots show
the earlier y audit. All twelve paired image hashes matched guest output
and tasks.inspect agreed with all twelve states and three observer
images. Images are separate from the source archive.

For 8236 two PropertyChange events followed approval at 195 before
the stale y result without a send. Their exact detail is unknown.
Other stale rows also stopped before the failing key was delivered.
CUA failures remain unexplained and were never replayed. Investigate
event identity and timing before considering any broader policy.

## Reproduction

From the driver root with Python 3.10+, Git, curl and ARM64 Docker per
../desktop-matrix. The wrapper provisions the pinned Debian builder,
omits VS Code, disconnects before staging, checks both pinned hashes
and uses the original 5 GiB QEMU launcher without NIC, desktop mounts
or devices. Each row has fresh Xvfb, session bus, home and unprivileged
Firefox. Firefox ESR 153.9.0, QEMU 7.2, CUA 0.86.1-nightly.20261225.51723782266.

    l=local/firefox-modal-scope
    python3 -B "$l/test_policy.py"
    python3 -B "$l/test_refresh.py"
    out=$(mktemp -d)
    for mode in observer paired early refresh; do
        python3 -B "$l/run.py" "$mode" >"$out/$mode.jsonl" 2>"$out/$mode.txt" || exit 1
    done
    for mode in paired early refresh; do
        python3 -B local/firefox-continuity/report.py <"$out/$mode.jsonl"
    done

The checker returned 1 for each group containing failures. Actual runs
reused a disconnected builder, staged each variant separately and saved
guest console proofs before cleanup. The wrapper combines those steps
for reproduction and was not run end to end. All four final staging
modes and generated Python syntax were checked. Observer code was
factored for reuse after its run. Final staging refuses optimized Python.

The disconnected build ran test.py with the staged paired driver and
../firefox-continuity/fake.c. It compiles actual probe, event and send
logic with scripted reads and delivery. See tests.txt for results
including Python scope and refresh tests. Scripted cases cover replacement,
duplicate focus, detached edges, foreign dialog, navigation, missed hints,
stale decisions, cancellation, no replay after unknown and the retired path.
No live attacks, broader runtime suites or production validation.
