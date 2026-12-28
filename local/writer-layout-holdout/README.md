# Writer layout holdout

Cooperative fixture only, 2026-12-27. Base 9f2f68df9c04510f684de0037057c390de91bd19.
The plan was sealed before guest setup. The declaration covers the schedule,
runner, patch, audit and tests before the first case. Each generated positive
has one long ASCII paragraph with different wording, length and font. The
controls use the original long template with the new nonce. The split occurs
at Section 53. The suffix substitution is beyond the first visible fragment.

Apply the patch to the clean-reopen version in staging only. The inherited
reader enumerates UNO paragraphs twice around two complete AT-SPI flow
walks. It checks full ranges, reciprocal edges, focus, bounds and agreement
without a source argument. The runner also captures total-pages from that
same observation. Only after reading do we compare with the generated oracle.
On disk, the independent body parser checks the sequence of logical paragraphs.
The extra saved-file audit takes the sole paragraph's leading text and each
empty soft-page-break's tail in order. It requires exact segment equality
and identical cumulative offsets against the current flow walk, again on
fresh reopen. It never fills gaps, strips spaces or inserts separators.
Offsets are ASCII characters and bytes here. The file stamp includes device,
inode, byte length and modification and change times. Compare hashes of the
whole file around the audit and across close and reopen. The evidence keeps
byte counts, digests and matched offsets, omitting private runtime identifiers.

## Reproduce

Only use a fresh disconnected disposable ARM64 guest with a cached image.
Stage the five referenced writer fixture directories and office-matrix/office.py
at the pinned revision alongside this directory in private scratch. From that
staging root, use Python 3.10+, patch, Docker and a fresh private work folder.
The host downloads SHA256-pinned packages before guest creation. No mounts,
external guest network, user session, input dispatch, worker or host desktop.
The private pipes grant powerful access inside the disposable guest. Each case
gets a separate home, Xvfb and bus. Keep evidence on failure and never retry
an uncertain operation.

~~~sh
set -eu
h=local/writer-layout-holdout
w=$(mktemp -d)
export TMPDIR="$w"
python3 -B local/writer-logical-boundaries/prepare.py "$w"
sed '/docker cp .*cua/,$d' local/writer-reliability/setup.sh >"$w/setup.sh"
trap 'if test -s "$w/id"; then docker rm -f "$(cat "$w/id")" >/dev/null; fi' EXIT
sh "$w/setup.sh" "$w" "$w/id" >"$w/install.log" 2>&1
sh "$h/run.sh" "$w"
~~~

The recorded run separated setup and disposal to inspect results.
The four controls end at refusal. Only the stale control edits, then an
identical-byte replacement invalidates the grant. Disposal is never proof
of clean shutdown. Each successful positive must pass the inherited lifecycle
for the target, fresh process and guard. This cannot exclude races between
observations or guarantee conditional store, durability or arbitrary XML
support. Native long remains refused and exact opcode 8 disabled. No native
or speed claim.

## Aborted first schedule

The first declaration had SHA256
ef51ca0127d8ed2576147ed65afb7837e801a5775ac2dc69aaee3ad90a241576.
The split, suffix and wrong cases passed. Stale edited once and rejected
the replaced file before store. A bug in my post-refusal assertion expected
caret zero solely because the sample label was refused. The dirty model
still required offset one. The case remains unknown, with no store, no
positive attempted and no clean-close claim. See failed/results.jsonl and
failed/stale.txt. Reconstruct the old patch offline using failed/reconstruct.diff
on experiment.patch. The other code hashes are unchanged. Never resume that
run.

The corrected patch uses the original clean-reopen rule for every changed
model, including refusal. A separate declaration with a different nonce and
new document lengths was frozen before provisioning a new container from the
same verified package set. No operation on the old documents was repeated.
The new declaration SHA256 is
0bf0a3e22066704fc8642418d5db0cd1a9cd01a2808bf52340ee243301413042.

## Independent schedule results

Debian ARM64, LibreOffice Writer GTK3 4:7.4.7-1+deb12u14.
All four refusals matched the schedule. Each positive edited once, stored
once, closed cleanly and reopened on the same path with a fresh profile
and process. Each retained one paragraph and the protected sibling. All
nine lifecycle records passed. No soffice.bin was found at final disposal.
The three PNGs show the corresponding reopened guest before shutdown.

| Case | Point size | Original characters | Reopened characters | Pages | Saved and reopened break offsets | Saved bytes |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| harbor | 11 | 5518 | 5519 | 2 | 4555 | 32013 |
| ridge | 14 | 7291 | 7292 | 3 | 2780, 5516 | 33809 |
| orchard | 16 | 7468 | 7469 | 4 | 2238, 4452, 6666 | 34007 |

Ridge originally broke at 2782 and 5523. Inserting one character changed
wrapping, so shifting the old offsets by one would have failed.

Offline verification from the staged driver root follows. The offline
tests use generated text only as an oracle for retained fingerprints.
They cannot reobserve a live session or independently reparse disposed files.

~~~sh
h=local/writer-layout-holdout
(cd "$h" && shasum -a 256 -c declaration.sha256)
python3 -B local/writer-logical-boundaries/test.py
python3 -B local/writer-cooperative-save/test.py
python3 -B local/writer-clean-reopen/test.py local/writer-clean-reopen/results.jsonl
python3 -B "$h/test.py" "$h/results.jsonl"
python3 -B "$h/check_records.py"
~~~

The verifier rejected the aborted schedule and ten evidence mutations.
