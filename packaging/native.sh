#!/bin/sh
# Export a single committed revision. Never sweep a directory of test data.
set -eu
cd "$(dirname "$0")/.."
rev=$(git rev-parse --verify HEAD)
manifest=$(git show "$rev:packaging/native.paths")
set --
while IFS= read -r path; do
    case "$path" in
        CMakeLists.txt|components/browser/*|components/calc/*|components/inference/*|docs/sdk.md|graphics/*|client/*|engine/*|harness/*|include/*|platform/*) ;;
        *) echo "Unexpected runtime path $path" >&2; exit 1 ;;
    esac
    test "$(git cat-file -t "$rev:$path")" = blob
    set -- "$@" "$path"
done <<EOF
$manifest
EOF
test "$#" -gt 0
exec git --literal-pathspecs archive --format=tar --prefix=koku/ "$rev" -- "$@"
