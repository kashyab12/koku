# Writer reliability, 2026-12-27

Based on public mako-driver 44412b96a2c5a30be559384c77148c12743fd5f3.
Six held-out pairs. The schedule and document generator were hashed before
trials, then the trial and session scripts were hashed before execution.
See declaration.sha256. Environment A and B are two fresh disconnected
ARM64 containers on one Docker host with identical package versions.
Both run Writer and GTK3 4:7.4.7-1+deb12u14. CUA is
0.86.1-nightly.20261225.51723782266 with smoke.py from
6d0ed90e7ed372a47125dd87e5144eb5b814a46c. Each arm leads once per layout.
Every trial has a new random suffix, home, private Xvfb, D-Bus, Openbox,
driver and Writer profiles. No model, host display, mounts or network.
Stock adapter, worker and client. No exact opcode 8 or optional modes.

| Layout | Mako verified | CUA verified |
| --- | ---: | ---: |
| Invoice note | 2/2 | 2/2 |
| Dispatch line with inline bold span | 2/2 | 2/2 |
| Long flowing paragraph | 0/2 | 0/2 |
| All scheduled | 4/6 | 4/6 |

The first failure was A long Mako at observe stale. Its TREE paragraph
differed from the expected full text. Both CUA failures were at preflight
stale because the full text was absent. B reproduced both outcomes.
All four stopped before even the synthetic stale request. Both original
files were intact at teardown. These rows have no successful buffer audit
and give no evidence of long-document editing or persistence. All successful
rows passed eight independent checkpoints. No speed or general parity claim.

After the schedule, separate input-free probes in A used fresh fixtures and
profiles. Twice per arm, both the driver and the independent focused AT-SPI
paragraph matched the first 3,787 characters. The entire independent value
was exactly that prefix. Writer reported 961 words and 5,847 characters.
See diagnostic.jsonl. This is consistent with a layout fragment. The exact
cause was not isolated. No evidence supported another stale-read correction.
Accepting a prefix, counting characters alone or changing document layout
would weaken or change the task. No correction or action replay was made.

## Contract

Each generated FODT has one paragraph. An editable order-01 sibling is
protected by exact audits in its own Writer process. It is deliberately
writable so a mistargeted edit can be detected. Only order-10 is targeted.
Use office-matrix's process, title, active XID, driver observations, full
text requirement and stale refusal. Mako can discard at most four stale
pre-dispatch reads per observation. Its edit requires the focused paragraph
transition, and save requires the changed Save crop to return to the
previously probed clean pixels. CUA uses the pinned foreground key path.
Receipt failure or uncertainty stops the row, even if disk later matches.

Independent checks combine exact focused text, Undo, full word and character
counts derived from generated ASCII, and sibling text and bytes. Require
original files until Ctrl+S, then parse the entire saved body via office.saved
including formatting spans. Checkpoints record SHA256 in order of target
text, target bytes, sibling text, sibling bytes. The checker reconstructs
generated values, demands changed and stable saved bytes, and validates
step order and receipts. It cannot independently reconstruct Writer's XML
metadata from hashes or exclude transient changes. Styling is a layout
variation, not a formatting preservation assertion.

After save the fixture requests Openbox close on the rechecked XID. Neither
driver quits Writer. Require normal exit, lock removal, old PID disappearance,
a new process and profile, fresh focus and clean Undo, and exact disk and
buffer audits of both documents. The wrapper records a missing trial result
as uncertain. A missing batch or malformed evidence must fail closed.

## Setup history

Before scheduling, base-only offline package resolution failed on versions
of perl-base and libpcre2-8-0. Adding Debian security metadata resolved both.
Two preparatory containers then failed before Writer startup with apt
--no-download rejecting a relative bsdutils archive name. Both were removed.
Fresh A and B used local absolute package paths without that flag and no
network. No other trial batches or discarded rows. The package list pins
389 archives verified against SHA256 from Debian's signed Bookworm and
security indexes. The CUA assets were verified from local cache.
The fetch helper rechecks cached files and can stage missing ones from
the host. Its fresh network path was not run end to end. Mirror rotation
may require cached archives of the same digest.

## Reproduce

Extract at the indicated driver revision. Python 3.10+, sh, curl, tar and
local Docker ARM64 are required. Start in the driver root. The recorded
checker intentionally exits 1. The tests exit 0. Only use disposable
containers created here. Cache dependencies on the host before the run.
Use a new empty scratch directory for each independent experiment.
Never resume an interrupted schedule. Retain partial logs and rows.

~~~sh
set -eu
h=local/writer-reliability
(cd "$h" && shasum -a 256 -c declaration.sha256)
python3 -B "$h/test_check.py"
python3 -B "$h/check.py" <"$h/results.jsonl" || test "$?" = 1
work=$(mktemp -d)
echo "$work"
python3 "$h/fetch.py" "$work/cache"
docker pull --platform linux/arm64 debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
cleanup() {
    for env in A B; do
        if test -s "$work/$env"; then docker rm -f "$(cat "$work/$env")" >/dev/null; fi
    done
}
trap cleanup EXIT
for env in A B; do
    sh "$h/setup.sh" "$work/cache" "$work/$env" >"$work/$env.log" 2>&1
done
sh "$h/run.sh" "$work/run" "$work"
id=$(cat "$work/A")
docker cp "$h/inspect.sh" "$id:/work/$h/"
docker cp "$h/inspect_long.py" "$id:/work/$h/"
docker exec "$id" sh "$h/inspect.sh" >"$work/diagnostic.log"
grep '^{' "$work/diagnostic.log" >"$work/diagnostic.jsonl"
python3 -B "$h/check.py" <"$work/run/results.jsonl"
~~~
