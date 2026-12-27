# VS Code continuity pilot

2026-12-27 on cb637a9d2153323cedfafa433eb82bc5f63b11e0. Disposable offline
study only. Never apply either native diff to a live build. The projection
intentionally changes what TREE reports for one fixture. No general
discovery, editor integration or performance claim.

## Diagnosis

All six VS Code worker bindings in desktop-verification/{paired,final,stable}
succeeded. Two workflows lost freshness on x. Four stopped at TREE
(timeout, unknown or stale). The earlier desktop-matrix diagnostic did
save 8236 after four stale save reads. A bind failure is distinct from
a slow independent preflight labelled with the last measured stage.
The wrapper gives OPEN the adapter's five-second budget instead of the
client's one-second default. No failed bind is repeated.

The fixture has 2,129,926 bytes, but the initial focused text page here
has 32,441 bytes. The aggregate TREE payload in the stock pilot was
69,061 bytes. Asking for unrelated labels costs time across several
waves of child events. Increasing quiet waits in the prior experiment
did not reliably protect the next input.

- pilot.jsonl used the stock library with acquisition and a separate
  focused probe. One stale x and one exhausted read budget.
- narrow.jsonl and trace.jsonl used a 16-node ancestry limit. One
  independent preflight exception and three refusals. Both traced runs
  found one editable focused object (role 79) then reached the depth
  cap before the bound window.
- deep.jsonl raised the cap to 48. Both x audits passed. One independent
  preflight raised GLib.Error enumerating children and one TREE was
  unknown before save. These four diagnostic files are earlier variants.
- paired.jsonl used the combined build with an additional candidate
  confirmation, separate PROBE and bounded GLib.Error recovery. Mako
  0/2, stale save and an AttributeError after x. CUA 1/2, one title
  mismatch despite edited bytes. The exception's precise cause is
  unconfirmed. No further keys on any failure.
- direct.jsonl uses the current harness. It discards a missing audit
  child or GLib.Error and starts the independent scan from scratch up
  to three scans total on either arm. A mismatching state fails. RUN
  already checks the focused page, so the redundant PROBE is removed.

## Bounds and failure semantics

Collection.GetMatches looks for focused, modal, defunct and stale
objects under the bound window. Require one match from the same owner.
Discover the ancestry via Parent, up to 48 levels. Use paths solely to
schedule requests. Verify live reverse edges, owner, visibility, focus,
role and editability, a web document ancestor and the entire exposed
page. Confirm the set again and check generation. Pin path and role
within the binding. A fresh binding follows the dirty title. Silent
same-path replacement, provider omissions and changes between checks
remain possible. No proof of object lifetime across rebind.

At most 16 read attempts within 45 seconds per key, each with up to
five seconds. Only a read-only TREE can be reacquired after unknown,
stale or timeout. Require exact candidate equality across successful
reads in an acquisition and unchanged generation through disk and
foreground checks. No reissue of any RUN, even stale. The worker still
checks focused-textbox and the negative title predicate, authority,
cancellation, generation and foreground before input, then verifies
the title effect under the original 20-second command budget. No
protocol or command 8 changes. No added sleeps. File writes are only
for setup. The exact target and sibling bytes, focused first line,
active PID, clean and dirty titles remain mandatory. The independent
focus audit uses the same OS accessibility source.

## Reproduce from driver root

Use desktop-matrix prerequisites plus patch. The scripts copy only
the matrix allowlist to temporary storage. A fresh output directory
keeps serial proof images separate from prior runs. The combined
mode uses the included firefox-next.diff. Its original SHA-256 was
f8b1d14a9eb0fd667350313be19b0d9e012b5200c75097ec1a88ad15ba9457d1.
Only blank patch context lines were normalized. Set
`export FIREFOX_PATCH="$PWD/local/vscode-continuity/firefox-next.diff"` to reproduce the
measured combination. Unset it to stage the standalone variant.
The two diffs are alternatives. after-firefox.diff shares collection
and edge checks and rejects enabling both modes. Leave MD_LINUX_FOCUS
unset for VS Code. Newer Firefox changes require a fresh integration
review. Only VS Code exercised the combined build here.

    v=local/vscode-continuity
    python3 -B "$v/test.py"
    python3 -B local/desktop-matrix/test_tasks.py
    out=$(mktemp -d)
    python3 -B "$v/run.py" > "$out/rows.jsonl" 2> "$out/proofs.log"
    python3 -B "$v/report.py" < "$out/rows.jsonl"

Optional run.py pilot uses worker-only order with the current build.
Use report.py pilot for those rows. A failed trial gives exit 1.
The observed runs staged download, build and boot separately and
appended replacement files into the disposable initramfs between boots.
The combined wrapper was staging and syntax tested. No host shares,
network or remote debugging in the guest. VS Code 1.151.1 ARM64 and
CUA 0.86.1-nightly.20261225.51723782266 plus smoke helper passed all
three pinned SHA-256 checks. Debian Bookworm, linux-image-cloud-arm64
6.1.195-1, qemu-system-arm 1:7.2+dfsg-7+deb12u18+b3, TCG, 5 GiB.
Fresh unprivileged profiles per arm. See desktop-matrix for settings.

The summary files give nearest-rank [p50,p95] per outcome. Workflow
covers bind through audit or failure. Total includes launch, proof and
teardown. Startup is the driver alone. CPU and endpoint RSS cover worker
or CUA daemon and MCP, excluding the application, emulator and Python
audit. RSS may double count shared pages. Bytes are response payloads
or CUA markdown, excluding transport and screenshots. reads records
[command, status, generation]. Small shared-host pilots, no gate result.

## Direct paired results

One full save per arm, on different seeds. No paired completion on the
same seed. Mako 4172 verified x then stopped stale on Control+s with
clean original bytes. One audit scan was discarded. Mako 8236 verified
both keys and saved exact bytes with sibling intact after three stale
TREEs and a generation change on a successful read. CUA 4172 saved and
8236 stopped on focus changed before save with original bytes. All four
sibling checks passed. Successful workflow times were 47.922 s Mako and
58.359 s CUA. Failures took 28.455 s and 53.729 s respectively. The
screenshots in the serial output are ordered by temporary home name.
Identify the final frames by seed and dirty marker, never by row index.
Remaining blocker is the stale save window. Do not promote this build.
