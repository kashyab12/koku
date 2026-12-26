#!/bin/sh
# Apply historical patches only to the adapter revision they measured.
set -eu
out=${MAKO_THREAD_SCRATCH_DIR:?}
rev=f803dcee07f77670885789136c55a82be4f05cb3
src=$out/variant/platform/macos
mkdir "$out/variant"
git archive "$rev" platform/macos include/md_driver.h > "$out/variant/source.tar"
tar -xf "$out/variant/source.tar" -C "$out/variant"
MAKO_THREAD_SCRATCH_DIR="$out" sh "$src/build.sh"
patch -s "$src/Driver.m" < "$1"
MAKO_THREAD_SCRATCH_DIR="$out/variant" sh "$src/build.sh"
