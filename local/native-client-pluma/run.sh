#!/bin/sh
set -eu
p=local/native-client-pluma
out=${1:?pass a new absolute output directory}
mkdir "$out"
id=$(docker run --pull=never -d --rm --platform linux/arm64 -w /work debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null)
trap 'docker rm -f "$id" >/dev/null' EXIT
sh "$p/prepare.sh" "$id" >"$out/setup.log" 2>&1
rc=0
sh "$p/send.sh" "$id" >"$out/session.log" 2>&1 || rc=$?
cat "$out/session.log"
for n in 10 36 65 92; do
    docker cp "$id:/work/out/$n.png" "$out/" || rc=1
done
awk -f "$p/verify.awk" "$out/session.log"
exit "$rc"
