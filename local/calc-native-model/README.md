# Native Calc model observation

Fixture only, based on public mako-driver 2cc4296c634bf62bbe2fdec99e728fbd6e9613ba.
Exact 8 stays disabled. No worker, save, input backend or production change.

## Reproduce

From that driver root with this directory extracted, use a new absolute path
in private scratch. Requires Docker with the pinned Debian bookworm-slim
ARM64 image cached, Python 3.10+, curl and standard shell tools.

    sh local/calc-native-model/run.sh "$MAKO_THREAD_SCRATCH_DIR/new-calc"

Only the host fetches 405 digest-pinned Debian packages including the two
SDK packages in extra. The guest has no mounts and only loopback. The
wrapper installs, stages and runs the batch and removes the container on
exit. Remove the work directory after collecting results. Never expose
UNO or run this fixture on a real desktop. Each guest session uses
Xvfb without TCP, a private bus, a fresh home, two separate profiles and
two random Linux OSL pipes. Only fixture setup sends keys, once per step.

build.sh generates SDK headers with cppumaker and builds the C++20
observer and the original independent check.cc with warnings as errors.
binding.py gives only the observer the full LibreOffice fundamentalrc
bootstrap. Default bootstrap crashed in the URP library during development
before setup input. Active sheets are checked by unique name at the
selection index as in the reference. Distinct UNO wrappers for the same
sheet did not compare equal in a pilot.

## Boundary

Each observer holds one connection and pins the sole component, model,
controller, frame and container window. It checks current and reverse
links, service, URL, RuntimeUID, title and XID, including before and after
each model read. It accepts only verify and read on stdin, with no
expected values or phase. The 22 model fields cover dirty state, sheet,
selection endpoints and both 3 by 3 grids. Checks include single-cell
service and address, type, error, canonical numeric display against
getValue and formula text. The cache here is Calc's current numeric
result. It says nothing about persisted recalculation.

Python UNO is absent. Python still generates the ODS, launches and drives
the fixture, checks process group, PID, listener inode, X properties,
foreground and unique AT-SPI window, and reads AT-SPI through PyGObject.
model.py checks the document URI, grid, focus, Name Box, toolbar, visible
values, formulas and focused editor paragraph. Python brackets the reads
with binding checks. Neither channel gives an atomic snapshot. The two
matching passes cannot rule out changes that revert between observations.
The listener itself is powerful. Read-only describes the observer's code,
not a permission on the transport.

## Measured on 2026-12-28 UTC

Debian ARM64, Calc GTK3 and SDK 4:7.4.7-1+deb12u14, g++ 12.2.
The measured guest used separate install, stage and batch commands.
The combined wrapper was syntax checked only. A preliminary install
with the original Python package stopped before any tests. In the
measured guest import uno failed as intended. An additional successful
development session is excluded from the following totals.

All three fresh sessions used the same fixed generated content and
a byte-identical sibling in a different process. Each of 54 paired
target/sibling observations matched the corresponding archived Python
record at local/calc-model-check/results after excluding only session-local
AT-SPI document and grid paths. This is historical parity, not simultaneous
dual instrumentation. The unchanged C++ checker also checked the live
paths for consistency and independently verified 21/21 positive pairs.

| Phase | Selection | Editor | Order A1 / B1 | Dirty |
| --- | --- | --- | --- | --- |
| Idle | Order A1 | absent | 4 / 8 | no |
| Pending | Order A1 | 7 | 4 / 8 | no |
| Tab | Order B1 | absent | 7 / 14 | yes |
| Right | Order C1 | absent | 7 / 14 | yes |
| Down | Order C2 | absent | 7 / 14 | yes |
| Ctrl Home | Order A1 | absent | 7 / 14 | yes |
| Ctrl PageDown | Other A1 | absent | 7 / 14 | yes |

B1 kept =A1*2. Other and the sibling stayed at 4 / 8. Both files
were byte-unchanged at final audit. Only AT-SPI distinguished pending
from idle. Each process reported UID 1, so UID alone cannot bind a book.

48/48 expected refusals across three sessions. Each had five binding
substitutions (sibling URL, observer stream, inode, XID, synthetic UID)
and eleven checker controls. These cover pending mistaken for idle or
commit, a real interleaved C1 to C2 pair, wrong address, real B2:C2
range, wrong sheet, synthetic stale cache, alternate equal-result
formula, changed sibling, changed inactive sheet and open editor.
The stream swap exercises the external identity comparison. No live
in-place model replacement or ABA race was induced. No key was replayed.

results contains per-session raw logs, checker summaries and guest-only
screenshots of the first pending and committed states. The optional
Java launcher warning appeared in each session. No Java was needed.
