#!/bin/sh
# Run from an empty private staging root containing only local/pluma-native-waits.
set -eu
w=local/pluma-native-waits
p=local/pluma-native-paired
test ! -e id && test ! -e "$p" || exit 2
(cd "$w" && shasum -a256 -c preregister)
git -C "$DRIVER" archive 5b0f0239fae00a0de2269ad16da706b7a6d63e25 "$p" | tar xf -
    git -C "$DRIVER" archive f222a9f075db7d3126c0dd169d0fcf182331192c include/md_driver.h include/md_exact.h engine/build.sh engine/bridge.c engine/bridge.h engine/worker.cpp platform/linux/build.sh platform/linux/driver.c platform/linux/x11.c platform/linux/internal.h local/native-cu-client/client.hpp local/native-cu-client/fixture.hpp local/native-client-pluma/run.cpp local/native-client-pluma/prepare.sh local/native-client-pluma/session.sh local/native-client-pluma/send.sh local/native-pluma-opt-in/changes.patch | tar xf -
patch -p1 <local/native-pluma-opt-in/changes.patch
trap 'if test -s id; then docker stop "$(cat id)" >/dev/null; fi' EXIT
sh "$p/setup.sh" >setup.log 2>&1
sh "$p/send.sh" >build.log 2>&1
id=$(cat id)
docker exec "$id" mkdir "$w"
(cd "$w"; COPYFILE_DISABLE=1 tar cf - run.cpp bridge.inc timing.hpp compile.sh session.sh plan protocol verify.sh preregister) | docker exec -i "$id" tar xf - -C "$w"
rc=0
docker exec "$id" sh -ec 'p=local/pluma-native-waits; (cd "$p" && sha256sum -c preregister); sh "$p/compile.sh"; sh "$p/session.sh"' >build-run.log 2>&1 || rc=$?
docker cp "$id":/work/results results
cp "$w/analyze.py" "$w/verify.sh" "$w/plan" .
python3 analyze.py
exit "$rc"
