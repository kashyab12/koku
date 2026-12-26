set -eu
docker cp "$tmp/zig.tar.xz" "$c:/work/zig.tar.xz"
COPYFILE_DISABLE=1 tar cf - include/md_driver.h platform/linux/driver.c platform/linux/x11.c \
    platform/linux/internal.h platform/linux/build.sh experiments/linux-latest-benchmark/fixture.c \
    engine/client.py engine/bridge.c engine/fake.c engine/test_worker.py \
    local/duel/cpp/worker.cpp local/duel/zig/worker.zig local/duel/linux/build.sh |
    docker exec -i "$c" tar xf -
docker exec "$c" sh local/duel/linux/build.sh
