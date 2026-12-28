set -eu
id=$1
test "$(docker inspect -f '{{.HostConfig.NetworkMode}} {{len .Mounts}}' "$id")" = "none 0"
here=local/writer-reliability
COPYFILE_DISABLE=1 tar -cf - include/md_driver.h include/md_exact.h platform/linux/driver.c \
    platform/linux/x11.c platform/linux/internal.h platform/linux/build.sh engine/build.sh \
    engine/bridge.c engine/bridge.h engine/worker.cpp engine/client.py local/conformance/suite.py \
    local/app-holdout/holdout.py local/office-matrix/close.c local/office-matrix/office.py \
    local/office-matrix/session.sh "$here"/trial.py "$here"/contract.py "$here"/schedule |
    docker exec -i "$id" tar xf -
docker exec "$id" sh -ec '
test "$(ls /sys/class/net)" = lo
sed "/^: >results.jsonl/,$ d" local/office-matrix/session.sh >build
sed "/^env, layout, arm =/,$ d" local/writer-reliability/trial.py >local/writer-reliability/observer.py
sh build writer'
