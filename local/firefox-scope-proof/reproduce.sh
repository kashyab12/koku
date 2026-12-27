#!/bin/sh
set -eu
here=$(CDPATH="" cd "$(dirname "$0")" && pwd)
scratch=$(mktemp -d "${MAKO_THREAD_SCRATCH_DIR:?}/scope.XXXXXXXX")
trap 'rm -r "$scratch"' EXIT
serial="$scratch/serial"
git diff --exit-code --quiet f16b204ce5871f884d3f4f81c2041f7b4acabe71 -- engine platform local/firefox-guard-trace local/firefox-focus-membership local/firefox-row-identity local/firefox-reliability-set local/firefox-property-check
python3 -B local/firefox-guard-trace/stage_guard.py "$serial"
manifest="$PWD/local/firefox-guard-trace/staged.sha256"
(cd "$serial" && shasum -a 256 -c "$manifest" && git apply "$here/scope.diff")
side="$serial/local/desktop-matrix"
python3 -B "$side/controls.py" > "$side/controls.jsonl"
python3 -B "$side/compare.py"
for name in controls observations guards trials; do
    cmp "$side/$name.jsonl" "$here/$name.jsonl"
    wc -l < "$side/$name.jsonl"
done
