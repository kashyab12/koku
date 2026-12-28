# Calc editor observation in C++20

Private test fixture for mako-driver 8d7daef263e590cd61759070002dfe3dd5a652ee.
Exact 8 stays disabled. No worker dispatch, save or production integration.

## Reproduce

Extract the ZIP at the pinned driver root. Use a new absolute scratch path.
Requires Python 3.10+, curl, Docker with the pinned ARM64 bookworm-slim
image already cached, and the pinned driver's local fixtures.

    sh local/calc-native-editor/run.sh "$MAKO_THREAD_SCRATCH_DIR/new-calc"

The host downloads 405 digest-checked Debian packages. Only the disposable
Linux guest runs Calc and the observers. It has loopback only, no mounts,
a private Xvfb without TCP, private D-Bus and two separate Calc processes
with distinct profiles and random local UNO pipes. The wrapper removes
the guest on exit. Collect logs and screenshots from the new directory
before removing it. Only setup sends keys, once per transition.

## What reads what

Based on calc-native-model.zip SHA256
5494bfed0b6e92d67d0e12b2fe5811fb6bff58c3a37b834e7456be05ffa164a9.
stage.sh reuses observer.cc and binding.py from local/calc-native-model. The SDK observer pins component,
model, controller, frame and window identities, verifies links and reads
both 3x3 sheets, selection and dirty state. Its numeric checks use current
Calc values. No claim about saved formula caches follows.

Each view.cc invocation locates the unique active AT-SPI window by title,
PID and object path, checks the document URI and focused grid, and samples
the Name Box, Formula/Cancel/Accept states, editor and cell data. A pending
edit requires the named cell editor's sole child to be an active, focused,
editable paragraph containing one ASCII digit. No expected phase, address
or cell value goes to either reader. The unchanged calc-model-check/check.cc
consumes the combined records offline. Only it decides whether the two
observations meet the phase predicate. The range is measured for refusal.

Python still prepares packages and generates ODS files, launches processes,
checks listener ownership, process groups, X properties and foreground,
uses PyGObject for window identity and setup barriers (grid focus, document
child count, Name Box and sheet), drives setup keys and captures evidence.
It also brackets and combines the C++ records and runs binding controls.
No Python UNO. Read-only describes observer behavior, not pipe permissions.

Limited to this Linux GTK3 layout, English labels, generated sheets, fixed
cells and numeric input. No general range support, arbitrary text, IME,
other locales, arbitrary workbooks, save, undo or action safety proof.
Reads are sequential. Matching pairs cannot exclude changes that revert
between samples. No live process replacement or ABA race was induced.

## Evidence from 2026-12-28

Debian ARM64, g++ 12.2, libatspi 2.46.0-5 and LibreOffice
4:7.4.7-1+deb12u14. The measured run used the install portion of run.sh
then stage.sh and batch.sh separately. The complete wrapper was syntax
checked only. batch.sh compares with local/calc-model-check/results.
For the second historical comparison, extract the earlier ZIP separately
and run the following with a fresh work directory containing the raw logs.

    sh local/calc-native-editor/compare-archive.sh /path/to/local/calc-native-model/results "$MAKO_THREAD_SCRATCH_DIR/new-calc"

Both comparisons omit only session-local document and grid paths (fields
25 and 26). The checker gets the unmodified lines. These are historical
comparisons, not concurrent Python and C++ samples.

Three fresh sessions each used a newly generated workbook and an identical
sibling. All 54 target/view/sibling records matched each archive. All 21
positive pairs passed the independent checker. All 60 refusals passed
(5 binding substitutions, 4 native view substitutions and 11 checker
controls per session). The checker includes real interleaving and range
samples plus synthetic stale cache, formula, sibling, inactive sheet and
open-editor controls. Both RuntimeUIDs were 1 in every session.

| Phase | Name Box | Focused editor | Model A1 / B1 | Dirty |
| --- | --- | --- | --- | --- |
| Idle | A1 | absent | 4 / 8 | no |
| Editing | A1 | 7 | 4 / 8 | no |
| Tab | B1 | absent | 7 / 14 | yes |

B1 retained =A1*2. Other and the sibling stayed unchanged. Both disk
files matched their original bytes at each final audit. The pending
screenshot shows the editor overlay while the underlying AT-SPI cells
and UNO values still report 4 / 8. Results include raw logs and checker
summaries for all sessions plus first-session guest screenshots.

No build, session, control or comparison failed. Each Calc launch warned
that javaldx failed to launch. Java was unused. No replay or retries of
setup input. A preliminary header lookup during package installation
found no headers yet. The installed headers were present at build time.
