# Two open VS Code documents with the same basename

2026-12-27. Driver 4edb00833864ebc65199ad8e05a392aefc551b59.
Disposable experiment only. No worker, native, ABI, protocol, default
or general command 8 changes. See PLAN.md for the order and decisions.
Screenshots are guest captures, numbered by boot and one-based row.

## Evidence boundary

Use the focus-loss fixture over large-save, removing synthetic omissions
and Find. Both paths end in coast-archive.log. The files in A and B have
1,935,061 and 1,935,076 bytes. B adds a protected tail outside the
22,471-byte initial accessibility page. Files are generated ASCII LF.
A private guest extension loads both files in one group, displays B
then A without preview and keeps object references for both documents
and tabs. There is no other user extension. The generated extension
declares Restricted Mode support from boot 2. No trust changes.

The oracle array records ordered requests. Each answer samples
activeTextEditor.document and activeTab separately against those refs,
the number of tabs and groups, focus, exact file URI membership, open
status, document versions, dirty flags, full getText SHA256 values and
the content change, save and pinned close events since initialization.
Index 0 is A and 1 is B. The controller changes editors once with
showTextDocument(B). The extension and controller share one process.
The UI screenshots, X window title and fresh AT-SPI walks are separate
observations. disk compares all bytes of each file in Python outside
the editor. check.py regenerates the expected content independently.

Only a positive fixture check on A can admit a worker call. Transfers
always stop before the next call, even on failed injection. Only count
a veto with positive evidence of B active, coherent tab and document
pins and the expected hashes and events before and after. The fixture
does not measure worker response to the switched editor. Calls alone
do not establish input. Check emit, send and outcome separately.
Generalization would need an authoritative binding through dispatch.
Snapshots cannot close the race to delivery, prove event completeness,
detect every path reuse or establish safety against a malicious actor.
Unit-only ambiguity, replacement and tail mutations are not live trials.

## Reproduce

From that driver revision with Python 3.11+, patch, curl and ARM64
Docker as in local/desktop-matrix, use empty private OUT and TMPDIR.

    p=local/vscode-twin-editors
    python3 -B "$p/test.py"
    python3 -B "$p/check.py"
    for n in boot1 boot2 boot3 boot4 boot5; do
        python3 -B "$p/twin.py" "$n" >"$OUT/$n.jsonl" 2>"$OUT/$n.log"
    done

check.py verifies the retained outcomes, including early stops. New
timings may differ. Preserve all rows. PROOF to PROOFEND in each log
is a base64 PNG. The txt extracts omit those blocks and repeated tar
metadata warnings. Boot 5 uses fixture.diff. Earlier boots use original.js and patches named
after their boots. The measured runs reused one builder after downloads
and network removal. The wrapper creates a fresh builder per invocation.
Staged files and shell scripts compared byte for byte (apart from
trailing script whitespace). The guest runs TCG without NIC, host
mounts or desktop input, with new user home, Xvfb and bus per trial.
A staging shell redirection initially left an empty builder ID, so
docker exec failed before any guest. The disconnected builder was
identified by creation and copy events and used for boot 1.

## Observed results

All 16 rows retained. Three guest self-test markers per boot and four
Python gate tests passed. Outcomes in run order follow.

| Boot | Profile results |
| --- | --- |
| 1 | Control, Save and edit stopped without extension readiness. Only disk known. |
| 2 | Control verified x then worker refused Save. Save profile stale before x. Edit transfer veto. |
| 3 | Save and control stale before x. Save verified x then Error before recording the extra view. |
| 4 | Save refused before x. Control saved. Save and control refused before x. |
| 5 | Two Save transfer vetoes following verified worker x. One separate seeded transfer veto. |

Boot 2.1 records invalidated 21 ChildrenChanged 1 and deny invalidated
-1 before Save. Boot 3.3 lacks error detail and never requested the
switch. Boot 4 pre-x refusals show deny guard -3 and pre -1. Each is
a worker stop before emission. No retry. Boot 4.2 verified both actions
once in 30.242 workflow seconds. Only its A reached 1,935,062 bytes
on disk. Every B stayed byte-identical on disk. All 13 instrumented
profiles ended with B clean, version 1, original full hash and no B
change or save events.

Boot 2.3 switched between clean documents after acquisition. The title,
name and 22,471-byte page hash were identical but the focused proxy
changed. Neither document changed. Boot 5.1 and 5.2 switched after x,
before rebind, in workflows of 33.945 and 31.558 seconds. A remained
dirty with exactly one leading x, B became active and stayed clean,
and neither disk file changed. Boot 5.3 used a controller edit on A
only and made no RUN. The three Save transfers changed title, page
and proxy. They do not cover two dirty twins with identical dirty
pages. All four transfers are fixture stops. No claim of bypass or
worker rejection on transfer. The ordinary control succeeded once in
four instrumented trials. No reliability or promotion claim.
