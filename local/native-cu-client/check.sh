#!/bin/sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=${1:?fresh private output directory}
sh "$here/build.sh" "$out" "${2:-release}"
out=$(cd "$out" && pwd)
"$out/demo" "$out"
"$out/tests" "$out"
if [ "${3:-}" = --oracle ]; then
    # Tee the unmodified Python client's actual exchange with a separate fake.
    cd "$out"
    PYTHONPATH="$here/../../engine" NATIVE_CU_ORACLE="$out" python3 -B "$here/../../local/tests/worker/test_bounds.py" "$out/tests" "$out/md_fake.so"
    cmp "$out/py.in" "$out/cpp.in"
    cmp "$out/py.out" "$out/cpp.out"
    echo "PASS identical requests and replies"
    (cd "$out" && wc -c cpp.in cpp.out && shasum -a 256 cpp.in cpp.out)
fi
