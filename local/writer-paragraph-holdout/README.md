# Writer paragraph holdout

Cooperative fixture only on driver 594bbff6561ba5c9de515e8eea6db4bb8dcc390d.
The patch follows the clean-reopen and layout patches in disposable staging.
No product code, native checks, worker, input backend or defaults change.
Native long remains refused and exact opcode 8 remains disabled. No timing or
native claim.

## What counts as a match

The private guest launcher retains the target process, pipe listener, model,
frame, controller, window, path, document and first focused node. The
inherited reader checks UNO's collapsed cursor against the first paragraph
and enumerates the entire body twice around two direct AT-SPI walks. The
only reader changes raise the paragraph bound from two to three in staging
and retain total-pages. The eight-node and 8192-character limits, reciprocal
flow edges, range checks, uniqueness, foreground and stability checks remain.

Each record keeps ordered model strings and complete flow strings independently.
The comparison consumes them in order, including duplicates. A logical end
must be a fragment end. For these plain single-column fixtures a fragment
ending inside a paragraph implies continuation on the next page. If total
pages require additional breaks, only the case where every remaining
fragment boundary also begins a page is unambiguous. Reject partial overlap,
missing text, empty segments and crossings. This depends on the generated
layout subset. It is not a general page-location API.

The replacement body parser takes only file bytes. It records text:p boundaries,
literal text, empty text:s spaces and empty text:soft-page-break positions in
reading order. It rejects spans, counts, nested content, ambiguous whitespace,
extra paragraphs and foreign markers. A soft break can coincide with a
paragraph boundary without adding another character. All offsets count ASCII
characters from zero without inserting separators. Initial files have no
pagination markers. Saved files must independently match every live page
break and paragraph, also on reopen. Records include reserialized XML bodies
without profile metadata. Offline verification parses them again before
checking the generated oracle. It cannot reconstruct file hashes, process
ownership or runtime observations after guest disposal.

Only the retained target gets an edit grant after all checks. It inserts
one ASCII x at body start. A separate one-shot Save grant rechecks the dirty
model, sibling and original disk stamp before store. The clean target and
fresh same-path reopen both close under the inherited lock, listener,
empty desktop, termination and exit checks. The sibling remains unchanged
and closes last. Negative cases stop at refusal and have no clean shutdown
claim. Observations cannot exclude races between checks or guarantee a
conditional write or durability.

## Aborted declaration

The first schedule digest was
a8f318adaff9c878aedbb5f1a89c7b2cac9e27ea571a2f4b8122f150ee377560.
Five controls refused as declared. Crossing edited and called store once.
Writer exported the first paragraph's explicit trailing space as a literal
space. The strict parser refused it. See failed/crossing.txt and the final
unknown record in failed/results.jsonl. No further operation on those
documents, no reopen and no successful close claim. Twins and voyage did
not start. The guest was destroyed.

A separate declaration with fresh nonce, wording and lengths ends positive
paragraphs at non-space characters and still requires explicit internal
spaces. The parser retains the trailing-space refusal. The new guest used
the same verified archives. Declaration SHA256 before any new case was
e8b940238d03eca133f541615ac67264502dc46a6a8ff43d2cf0638265318559.

## Reproduction

Use private staging with this directory, the six writer fixture directories
(reliability, fragments, logical-boundaries, cooperative-save, clean-reopen,
layout-holdout) and local/office-matrix/office.py at the base revision.
Use Python 3.10+, patch and Docker with the pinned ARM64 image already cached.
Run from that staging root. Offline checks need no guest.

~~~sh
set -eu
h=local/writer-paragraph-holdout
(cd "$h" && shasum -a 256 -c declaration.sha256)
python3 -B "$h/test.py" "$h/results.jsonl"
python3 -B local/writer-logical-boundaries/test.py
python3 -B local/writer-cooperative-save/test.py
python3 -B local/writer-clean-reopen/test.py local/writer-clean-reopen/results.jsonl
python3 -B local/writer-layout-holdout/test.py local/writer-layout-holdout/results.jsonl
~~~

A new independent trial requires a fresh work folder and disconnected,
disposable Linux guest. Change the plan nonce to a new 16-character hex
string in the private staging copy and reseal before starting any case.
The host fetches SHA256-pinned packages. No mounts, external guest network,
host session or host input. Each case uses its own generated home, Xvfb,
bus and private guest-only UNO pipes. Never reuse a failed run or retry
an uncertain operation. Preserve results on failure before removing scratch.

~~~sh
set -eu
h=local/writer-paragraph-holdout
w=$(mktemp -d)
export TMPDIR="$w"
(cd "$h" && shasum -a 256 plan.json run.sh experiment.patch layout.py test.py >declaration.sha256)
python3 -B local/writer-logical-boundaries/prepare.py "$w"
sed '/docker cp .*cua/,$d' local/writer-reliability/setup.sh >"$w/setup.sh"
trap 'if test -s "$w/id"; then docker rm -f "$(cat "$w/id")" >/dev/null; fi' EXIT
sh "$w/setup.sh" "$w" "$w/id" >"$w/install.log" 2>&1
sh "$h/run.sh" "$w"
~~~

To check the aborted declaration offline, copy run.sh, experiment.patch,
layout.py and test.py into an empty scratch directory. Copy failed/plan.json
and failed/declaration.sha256 there. In that directory run patch -p0 with
failed/reconstruct.diff on stdin and shasum -a 256 -c declaration.sha256.
Do not resume that schedule.

## Independent results

Debian ARM64, LibreOffice Writer GTK3 4:7.4.7-1+deb12u14. All five controls
refused. Split and merge had identical [3787, 2103] fragments with different
UNO and disk boundaries. The suffix differed outside the first fragment.
Wrong recipient made no edit. Stale edited once, replaced the file with the
same bytes on a new inode and refused Save. Each positive edited once, stored
once and reopened at the same path. All nine lifecycle records passed and
no soffice.bin remained at the final guest check.

| Case | Reopened paragraph lengths | Reopened fragment lengths | AT-SPI pages | XML soft breaks | XML explicit spaces |
| --- | --- | --- | --- | --- | --- |
| crossing | 3787, 2097 | 3787, 2097 | 2 | 3787 | 3797 |
| twins | 5045, 28, 28 | 3788, 1257, 28, 28 | 2 | 3788 | 5050, 5078 |
| voyage | 5393, 470 | 2806, 2587, 195, 275 | 3 | 2806, 5588 | 5398 |

The PNGs capture each fresh guest window before shutdown. They show the
inserted x. **Voyage's status bar reads Page 1 of 2** even though both
AT-SPI walks reported three pages and saved XML contained two soft breaks.
The status bar is outside the declared comparison. This discrepancy remains
unresolved. Do not treat the screenshot as independent confirmation of
pagination. The closed session was not replayed.

The four offline tests include rejection of the aborted schedule, ambiguous
pagination, unsupported XML and 17 record mutations. Four of these change
both saved and reopened XML, joining paragraphs, shifting a break along with
its recorded offset, replacing an explicit space or duplicating a break.
