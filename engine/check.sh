#!/bin/sh
set -eu
cd "$(dirname "$0")"
out=${MAKO_THREAD_SCRATCH_DIR:-"$PWD/../build"}
mkdir -p "$out"
out=$(cd "$out" && pwd)
blood=${BLOOD:-blood}
case "$(uname -s)" in
  Darwin) set -- -dynamiclib ;;
  Linux) set -- -fPIC -shared ;;
  *) echo "Use a native compiler for the fake on this host." >&2; exit 1 ;;
esac
"$blood" check
"$blood" lint
cc -std=gnu11 -Wall -Wextra -Werror -fsyntax-only bridge.c
cc -std=c11 -Wall -Wextra -Werror -O2 "$@" fake.c -o "$out/md_fake.so"
"$blood" build --release -o "$out/worker"
python3 -B test_worker.py "$out/worker" "$out/md_fake.so"
