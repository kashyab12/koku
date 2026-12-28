#!/bin/sh
set -eu
out=${1:-${MAKO_THREAD_SCRATCH_DIR:-"$PWD/build"}}
here=$(cd "$(dirname "$0")" && pwd)
sh "$here/build.sh" "$out" "${2:-release}" --with-fake
out=$(cd "$out" && pwd)
worker="$out/worker"
case "$(uname -s)" in
    MINGW*|MSYS*) worker="$out/worker.exe" ;;
esac
export PYTHONPATH="$here"
tests="$here/../local/tests/worker"
for test in test_worker test_bounds test_parity; do
    python3 -B "$tests/$test.py" "$worker" "$out/md_fake.so"
done
python3 -B "$tests/test_exact.py" "$worker" "$out/md_fake.so" "$out/md_fake_exact.so"
