#!/bin/sh
# Exercise the source bundle without any test fixtures or Python imports.
set -eu
cd "$(dirname "$0")/../.."
d=$(mktemp -d "${MAKO_THREAD_SCRATCH_DIR:?}/native-package.XXXXXX")
trap 'rm -r "$d"' EXIT
sh packaging/native.sh > "$d/source.tar"
tar xf "$d/source.tar" -C "$d"
(cd "$d/koku" && find . -type f | sed 's|^./||' | LC_ALL=C sort) > "$d/files"
git show HEAD:packaging/native.paths > "$d/manifest"
LC_ALL=C sort "$d/manifest" | diff - "$d/files"
if grep -Ei '(^|/)(local|experiments|bench|tests)/|fixture|test|fake|\.py$' "$d/files"; then
    exit 1
fi
cd "$d/koku"
case "$(uname -s)" in
    Darwin|Linux) printf '#include "client/pipes.hpp"\n' | "${CXX:-c++}" -std=c++20 -pthread -x c++ -fsyntax-only - ;;
esac
sh engine/build.sh "$d/out"
case "$(uname -s)" in
    Darwin) MAKO_THREAD_SCRATCH_DIR="$d/out" sh platform/macos/build.sh ;;
    Linux) sh platform/linux/build.sh ;;
    MINGW*|MSYS*) cmake -S platform/windows -B "$d/windows" -DBUILD_TESTING=OFF
                  cmake --build "$d/windows" --target md_driver ;;
    *) exit 1 ;;
esac
