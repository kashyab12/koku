#!/bin/sh
# Run from the repository root. Only copy explicitly named public sources.
set -eu
here=experiments/linux-cua
out=${1:?provide a new output directory}
mkdir "$out"
tmp=$(mktemp -d)
c=
cleanup() {
    if [ -n "$c" ]; then docker rm -f "$c" >/dev/null || true; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
curl -fsSL https://github.com/trycua/cua/releases/download/cua-driver-rs-v0.86.0/cua-driver-rs-0.86.0-linux-arm64-binary.tar.gz -o "$tmp/cua.gz"
c=$(docker run -d --rm --platform linux/arm64 -w /work -e DO_NOT_TRACK=1 \
    -e CUA_TELEMETRY_DISABLED=1 -e CUA_TELEMETRY_ENABLED=0 \
    -e CUA_DRIVER_RS_TELEMETRY_ENABLED=0 -e CUA_DRIVER_RS_UPDATE_CHECK=0 \
    debian:bookworm-slim tail -f /dev/null)
docker exec -i "$c" sh < "$here/install.sh"
docker network disconnect bridge "$c"
docker cp "$tmp/cua.gz" "$c:/work/cua.gz"
docker exec "$c" sh -ec '
    echo "70e048c6a0a0c5e07e9f9f04b3f004ade752c41d5a428b51b09603c8c6290281  cua.gz" | sha256sum -c -
    tar xzf cua.gz
    test "$(./cua-driver --version)" = "cua-driver 0.86.0"
'
COPYFILE_DISABLE=1 tar -cf - include/md_driver.h platform/linux/driver.c platform/linux/x11.c \
    platform/linux/internal.h platform/linux/build.sh "$here/fixture.c" "$here/adapter.py" \
    "$here/session.sh" "$here/run.py" | docker exec -i "$c" tar xf -
docker exec "$c" sh -ec '
    sh platform/linux/build.sh
    cc -O2 experiments/linux-cua/fixture.c $(pkg-config --cflags --libs gtk+-3.0) -o fixture
'
for round in 1 2 3; do
    for b in x11 wayland; do
        docker exec -e GDK_BACKEND="$b" "$c" xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' \
            dbus-run-session -- sh "$here/session.sh"
        docker cp "$c:/work/$b.jsonl" "$out/$b-$round.jsonl"
    done
done
python3 "$here/summary.py" "$out"
