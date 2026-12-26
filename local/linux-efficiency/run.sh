#!/bin/sh
# From the repository root. Private Docker display, bus and home only.
set -eu
here=experiments/linux-latest-benchmark
study=local/linux-efficiency
out=${1:?provide a new output directory}
mkdir "$out"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/linux-eff.XXXXXXXX")
c=
cleanup() {
    if [ -n "$c" ]; then docker rm -f "$c" >/dev/null || true; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
curl --max-time 120 -fsSL https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266/cua-driver-rs-0.86.1-nightly.20261225.51723782266-linux-arm64-binary.tar.gz -o "$tmp/cua.gz"
test "$(docker info --format '{{.Architecture}}')" = aarch64
c=$(docker run -d --rm --init --cpus=2 --memory=2g --platform linux/arm64 -w /work -e DO_NOT_TRACK=1 \
    -e CUA_TELEMETRY_DISABLED=1 -e CUA_TELEMETRY_ENABLED=0 \
    -e CUA_DRIVER_RS_TELEMETRY_ENABLED=0 -e CUA_DRIVER_RS_UPDATE_CHECK=0 \
    debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null)
docker exec -i "$c" timeout 900 sh < "$here/install.sh"
docker network disconnect bridge "$c"
docker cp "$tmp/cua.gz" "$c:/work/cua.gz"
docker exec "$c" sh -ec '
    echo "b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790  cua.gz" | sha256sum -c -
    tar xzf cua.gz
    test "$(./cua-driver --version)" = "cua-driver 0.86.1-nightly.20261225.51723782266"
'
COPYFILE_DISABLE=1 tar -cf - include/md_driver.h platform/linux/*.c platform/linux/internal.h \
    platform/linux/build.sh platform/linux/run.sh "$here/fixture.c" "$here/adapter.py" \
    "$here/session.sh" "$here/run.py" "$study"/*.py "$study/events.c" "$study/build.sh" |
    docker exec -i "$c" tar xf -
docker exec "$c" timeout 120 sh "$study/build.sh"
for round in 1 2 3; do
    modes="base paced"
    if [ "$round" = 2 ]; then modes="paced base"; fi
    for mode in $modes; do
        for b in x11 wayland; do
            if [ "$b" = wayland ] && [ "$mode" = paced ]; then continue; fi
            docker exec -e LOCAL_MODE=stable -e POLICY="$mode" -e ROUND="$round" -e GDK_BACKEND="$b" "$c" \
                timeout 90 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh session.sh
            docker cp "$c:/work/result.json" "$out/$mode-$b-$round.json"
            if [ "$b" = x11 ]; then docker cp "$c:/tmp/fixture.png" "$out/fixture.png"; fi
        done
    done
done
python3 "$study/report.py" "$out"
python3 -B "$study/test.py" "$out"
docker exec "$c" timeout 120 sh platform/linux/run.sh
