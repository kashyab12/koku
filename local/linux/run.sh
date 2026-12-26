#!/bin/sh
# Run from repository root. Use the same pinned image, archive and private sessions.
set -eu
export LINUX_SUITE=1
exec sh experiments/linux-latest-benchmark/isolated.sh "${1:?new output directory}"
