#!/bin/sh
# Reuse the pinned downloads, digest checks and disconnected chooser image.
set -eu
test -f local/chooser-cost/run.sh
case ${1:-bench} in
    bench|trace|check) ;;
    *) exit 2 ;;
esac
{
    sed -e 's/at-spi2-core xvfb/libgtk-3-dev at-spi2-core xvfb/' \
        -e '/^COPYFILE_DISABLE/,$d' local/chooser-cost/run.sh
    cat <<'INNER'
COPYFILE_DISABLE=1 tar -cf "$tmp/graph.tar" include/md_driver.h include/md_exact.h \
    platform/linux/*.c platform/linux/*.h platform/linux/*.sh platform/linux/targeted.py \
    engine/build.sh engine/bridge.c engine/bridge.h engine/worker.cpp engine/client.py \
    local/conformance/suite.py local/real-apps/flows.py local/gtk-workflow-cost/test_targeted.py \
    local/chooser-cost/*.py local/chooser-cost/session.sh local/gtk-graph/*.py \
    local/gtk-graph/*.c local/gtk-graph/*.sh
docker exec -i "$container" tar xf - < "$tmp/graph.tar"
if test "$1" = check; then
    docker exec "$container" sh local/gtk-graph/check.sh
else
    docker exec "$container" sh local/gtk-graph/session.sh "$1"
fi
INNER
} | sh -s -- "${1:-bench}"
