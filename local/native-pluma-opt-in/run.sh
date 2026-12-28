#!/bin/sh
set -eu
p=local/native-client-pluma
out=${1:?pass a new absolute output directory}
mkdir "$out"
id=$(docker run --pull=never -d --rm --platform linux/arm64 -w /work debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null)
trap 'docker rm -f "$id" >/dev/null' EXIT
sh "$p/prepare.sh" "$id" >"$out/setup.log" 2>&1
docker exec "$id" sh -ec 'test "$(ls /sys/class/net)" = lo'
COPYFILE_DISABLE=1 tar cf - include/md_driver.h local/native-cu-client/client.hpp local/native-pluma-opt-in/parity.cpp |
    docker exec -i "$id" tar xf -
docker exec "$id" sh -ec '
  g++ -std=c++20 -O2 -Wall -Wextra -Werror local/native-pluma-opt-in/parity.cpp -o parity
  ./parity
' >"$out/parity.log" 2>&1
cat "$out/parity.log"
rc=0
sh "$p/send.sh" "$id" opt-in >"$out/session.log" 2>&1 || rc=$?
cat "$out/session.log"
for n in 14 27 54 81; do
    docker cp "$id:/work/out/$n.png" "$out/" || rc=1
done
awk -f local/native-pluma-opt-in/verify.awk "$out/session.log"
exit "$rc"
