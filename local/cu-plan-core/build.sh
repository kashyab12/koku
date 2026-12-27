#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
out=${1:?provide a fresh absolute build path}
mkdir "$out"
mkdir "$out/engine"
cp engine/bridge.c engine/bridge.h engine/worker.cpp "$out/engine/"
patch -s -F 0 -p1 -d "$out" < local/cu-plan-core/planning.patch
case ${2:-release} in
  release) set -- -O3 ;;
  sanitize) set -- -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all ;;
  *) exit 2 ;;
esac
set -- "$@" -I"$PWD/engine" -Wall -Wextra -Werror -pthread
for unit in "$out/engine/bridge" local/cu-plan-core/fixture; do
    clang -std=gnu11 "$@" -DMW_PLAN_FIXTURE -c "$unit.c" -o "$out/${unit##*/}.o"
done
for arm in reference planned; do
    if [ "$arm" = planned ]; then set -- "$@" -DMW_PLAN_FIXTURE; fi
    clang++ -std=c++20 "$@" "$out/engine/worker.cpp" "$out/bridge.o" "$out/fixture.o" -o "$out/$arm"
done
