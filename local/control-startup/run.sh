#!/bin/bash
# Compile only pinned public control sources. Use already installed dependencies.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "${1:?pass a trusted Mako checkout}" && pwd)
count=${2:-9}
[[ $count =~ ^[1-9][0-9]?$ ]] || exit 2
rev=01f23de51c6ced80ea18bddb19f6b7f460e8b10e
[[ $(git -C "$repo" rev-parse HEAD) == "$rev" ]] || exit 2
umask 077
work=$(mktemp -d "${MAKO_THREAD_SCRATCH_DIR:-/tmp}/bench.XXXXXX")
trap 'rm -rf "$work"' EXIT
short=$(mktemp -d /tmp/cu.XXXXXX)
trap 'rm -rf "$short" "$work"' EXIT
ln -s "$work" "$short/w"
mkdir "$work/home"
cd "$work"
git -C "$repo" archive "$rev" packages/{control,control-runtime,lazy}/{src,package.json,tsconfig.json} | tar -xf -
ln -s "$repo/node_modules" node_modules
mkdir -p packages/node_modules/@mako
for pkg in control control-runtime lazy; do ln -s "../../$pkg" "packages/node_modules/@mako/$pkg"; done
cp "$here/trial.mjs" .
isolated=(env -i HOME="$short/w/home" TMPDIR="$short/w/home" PATH="$(dirname "$(command -v node)"):/usr/bin:/bin" GOMAXPROCS=2)
"${isolated[@]}" node_modules/.bin/tsgo -b packages/control-runtime >&2
for ((i=0;i<count;i++)); do
  "${isolated[@]}" node trial.mjs "$i"
done
