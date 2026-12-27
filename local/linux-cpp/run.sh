#!/bin/sh
# From the repository root. Private Docker display, bus and home only.
set -eu
here=experiments/linux-latest-benchmark
study=local/linux-cpp
out=${1:?provide a new output directory}
mkdir "$out"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/linux-cpp.XXXXXXXX")
c=
cleanup() {
    if [ -n "$c" ]; then docker rm -f "$c" >/dev/null || true; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
curl --max-time 120 -fsSL https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266/cua-driver-rs-0.86.1-nightly.20261225.51723782266-linux-arm64-binary.tar.gz -o "$tmp/cua.gz"
test "$(docker info --format '{{.Architecture}}')" = aarch64
c=$(docker run -d --rm --init --platform linux/arm64 -w /work -e DO_NOT_TRACK=1 \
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
# Build the baseline from the exact old adapter with the same ABI and compiler.
baseline=f803dcee07f77670885789136c55a82be4f05cb3
git archive "$baseline" include/md_driver.h platform/linux | docker exec -i "$c" tar xf -
docker exec "$c" sh -ec 'sh platform/linux/build.sh; mv platform/linux/libmd_linux.so before.so'
COPYFILE_DISABLE=1 tar -cf - include/md_driver.h include/md_exact.h platform/linux/*.c platform/linux/internal.h \
    platform/linux/build.sh platform/linux/run.sh engine/build.sh engine/worker.cpp \
    engine/bridge.c engine/bridge.h engine/client.py local/linux-cpp/fixture.c "$here/session.sh" \
    "$study/build.sh" "$study/bench.py" | docker exec -i "$c" tar xf -
docker exec "$c" sh local/linux-cpp/build.sh >"$out/build.txt"
for round in 1 2 3; do
    case $round in
        1) modes="before pipeline layout" ;;
        2) modes="pipeline layout before" ;;
        3) modes="layout before pipeline" ;;
    esac
    for mode in $modes; do
        for b in x11 wayland; do
            pipeline=0
            layout=0
            if [ "$mode" != before ]; then pipeline=1; fi
            if [ "$mode" = layout ]; then
                if [ "$b" = wayland ]; then continue; fi
                layout=1
            fi
            docker exec -e MODE="$mode" -e ROUND="$round" -e GDK_BACKEND="$b" \
                -e MD_LINUX_PIPELINE="$pipeline" -e MD_LINUX_LAYOUT="$layout" "$c" \
                timeout 120 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh session.sh
            docker cp "$c:/work/result.json" "$out/$mode-$b-$round.json"
        done
    done
done
python3 "$study/report.py" "$out"
for flag in 0 1; do
    docker exec -e MD_LINUX_PIPELINE="$flag" -e MD_LINUX_LAYOUT="$flag" "$c" \
        timeout 120 sh platform/linux/run.sh
done
