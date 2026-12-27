#!/bin/sh
# Run once in a new disposable build folder.
set -eu
root=${1:?absolute driver root}
here=$root/local/win-action-cost/state
sh "$root/local/win-action-cost/prepare.sh" "$root"
patch -o state.cpp driver.cpp < "$here/state.patch"
if [ "${2:-}" = broad ]; then
    patch state.cpp < "$here/broad.patch"
fi
sh "$here/compile.sh" "$root" state.cpp state.dll
python3 "$here/setup.py" "${2:-}"
sh "$here/tests.sh" "$root"
mkdir -p direct/state direct/action
for variant in action state; do
    cp checks/check.exe direct/$variant/test.exe
    cp "$variant.dll" direct/$variant/md_driver.dll
done
cp "$here/direct.mjs" direct/run.mjs
for file in run.mjs worker.mjs direct/run.mjs; do node --check "$file"; done
zip -qr pilot.zip direct state.dll action.dll bench.exe paired.exe worker.mjs run.mjs \
    Wpf.cs Proof.cs Nested.cs nested.mjs session.cmd exercise.cmd pair.cmd wpf.cmd measure.cmd \
    nested.cmd proof.cmd tests.zip
