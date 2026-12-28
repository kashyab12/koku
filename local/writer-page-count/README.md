# Voyage page count

Fresh generated files on public driver 4f826984343889e837cef7839ae446e600cc6fd3.
All five windows displayed “Page 1 of 2” and later “Page 1 of 3”.
The first transition occurred even with no probe connection to Writer.
The historical screenshot remains evidence of two displayed at capture.
There is no later frame from that session and no conclusion about its cause.

## What was observed

Each row represents one new document, random 16-character suffix, profile,
Xvfb display, session bus and process group. All had 14 pt default text,
the leading x generated directly, and 5393 and 470 ASCII characters.
This minimal FODT approximates Voyage without saved profile and style
metadata. Four files include generated soft breaks at 2806 and 5588.
Plain has none. No edit, save, navigation or reopening of the old files.
Read-only here describes the probe's operations. Writer opens a normal
editable view so the existing flow reader works. File bytes matched after
shutdown and again after separate headless rendering.

| Arm | First display of 2 / 3 | Layout finished | Later page count event | First UNO / AT return | Frames showing 2 / 3 |
| --- | --- | --- | --- | --- | --- |
| passive | 2349 / 2856 | unobserved | unobserved | neither | 5 / 33 |
| listen | 1628 / 2029 | 1560 | 1932 | neither | 4 / 41 |
| uno | 508 / 1132 | 708 | 1073 | 448 / 752 | 6 / 50 |
| at | 303 / 905 | 429 | 809 | 470 / 468 | 6 / 52 |
| plain | 613 / 1415 | 836 | 1327 | 958 / 954 | 8 / 47 |

Times are approximate milliseconds from the launch marker to the first
sample completion or callback receipt. In passive this includes process
startup. Other arms start timing just before loadComponentFromURL on
an already listening private pipe. Compare order within rows only.
The JSON timestamps are monotonic microseconds from probe initialization.
Each begin/frame pair brackets one guest scrot acquisition of the lower
left strip. The files are deduplicated by SHA256. For example, in at,
both first reads had returned three by 471 ms and the strip still showed
two at 504, 604, 705 and 805 ms. The listener-only arm captured two
four times after OnLayoutFinished. A later OnPageCountChange callback
carries no count in this log. These are sequential observations, never
atomic snapshots. Do not infer which thread or operation changed layout.

Passive uses CLI launch with no UNO or AT queries or listener from this
probe. Writer can still initialize accessibility. Listen adds a UNO
global event listener and document load alone. The other three add
potentially layout-affecting calls immediately after load returns and
again after sampling. UNO reads CurrentController.PageCount. AT walks
Writer twice using the staged logical-boundaries reader with fresh
generated paragraphs as the text oracle. The uno arm reads UNO first,
at and plain read AT first. All six paired reads gave three and flow
lengths 2806, 2587, 195, 275. Removing the logical paragraph boundary
5393 from cumulative internal fragment ends gives 2806 and 5588 for
this single-column subset. Input XML markers are supplied expectations,
never an independent rendering. The unmarked arm reproduced both offsets.
All five separate headless processes with fresh profiles produced three
PDF page objects and a matching flat page-tree count. This corroborates
count only, using the same Writer engine. No PDF text offsets were tested.

## Verification rule

Report the displayed count at the instant sampled. Retain earlier conflicts.
For this bounded experiment require a pair of consecutive final crops
acquired entirely after the latest observed layout or page-count signal,
both matching the separate PDF. For queried arms require matching ordered
early and late controller and AT results bracketing those crops, complete
flow coverage and matching internal breaks with XML where supplied.
Never promote a passive arm to controller verification. A missing sample,
unknown crop, late event, unresolved difference or query mismatch leaves
the claim unverified. A single layout callback, initial status or majority
vote cannot certify agreement. Two samples show agreement in this window
only. Later changes remain possible. The 61 scheduled samples at nominal
100 ms intervals are a measurement budget, never a readiness timeout.
No production behavior, worker or input path changes. Native long stays
refused and exact opcode 8 disabled.

## Reproduce

Offline in this directory run `python3 -B test.py` with Python 3.10+.
The test verifies source hashes, body lengths and XML offsets, visually
classified crop hashes, event and query order, final agreement and flat
PDF counts. It rejects eleven mutations including an overlapping read, a final two, late change,
baseline query, shifted flow and missing evidence. Runtime observations
and document identity cannot be re-established offline.

For a new experiment start in a fresh private scratch root containing
this directory under local/ with results omitted. Stage only dependencies
from the pinned public driver. The host fetches hash-pinned Debian packages.
Docker must already have the pinned ARM64 image. Use disposable scratch
and discard the guest on any failure. Never retry a document.

~~~sh
set -eu
base=4f826984343889e837cef7839ae446e600cc6fd3
git -C "$DRIVER" archive "$base" local/office-matrix/office.py \
  local/writer-fragments/probe.py local/writer-fragments/audit.py \
  local/writer-logical-boundaries local/writer-reliability/packages \
  local/writer-reliability/setup.sh local/writer-reliability/contract.py \
  local/writer-reliability/schedule | tar xf -
w=$(mktemp -d "$PWD/work.XXXXXX")
trap 'if test -s "$w/id"; then docker rm -f "$(cat "$w/id")" >/dev/null; fi' EXIT
python3 -B local/writer-logical-boundaries/prepare.py "$w"
sed '/docker cp .*cua/,$d' local/writer-reliability/setup.sh >"$w/setup.sh"
sh "$w/setup.sh" "$w" "$w/id"
sh local/writer-page-count/run.sh "$w"
python3 -B local/writer-page-count/test.py
~~~

Debian ARM64 LibreOffice 4:7.4.7-1+deb12u14 GTK3, no mounts or guest
network beyond loopback. The inherited session bound remains 75 seconds.
Each session passed the external no-soffice.bin check. The passive
process group was terminated after capture. No clean close claim.
The packaged session script includes a final source copy for convenience.
In this run the same five generated files were collected separately from
their guest homes after measurements, before guest removal. Timing and
intermediate displays may vary. Inspect unfamiliar crops manually.
