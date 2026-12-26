#!/bin/sh
# Run from the repository root. Only copy explicitly named public sources.
set -eu
here=experiments/linux-latest-benchmark
out=${1:?provide a new output directory}
mkdir "$out"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/linux-bench.XXXXXXXX")
c=
cleanup() {
    if [ -n "$c" ]; then docker rm -f "$c" >/dev/null || true; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
curl -fsSL https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v0.86.1-nightly.20261225.51723782266/cua-driver-rs-0.86.1-nightly.20261225.51723782266-linux-arm64-binary.tar.gz -o "$tmp/cua.gz"
c=$(docker run -d --rm --platform linux/arm64 -w /work -e DO_NOT_TRACK=1 \
    -e CUA_TELEMETRY_DISABLED=1 -e CUA_TELEMETRY_ENABLED=0 \
    -e CUA_DRIVER_RS_TELEMETRY_ENABLED=0 -e CUA_DRIVER_RS_UPDATE_CHECK=0 \
    debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null)
docker exec -i "$c" sh < "$here/install.sh"
docker network disconnect bridge "$c"
docker cp "$tmp/cua.gz" "$c:/work/cua.gz"
docker exec "$c" sh -ec '
    echo "b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790  cua.gz" | sha256sum -c -
    tar xzf cua.gz
    test "$(./cua-driver --version)" = "cua-driver 0.86.1-nightly.20261225.51723782266"
'
COPYFILE_DISABLE=1 tar -cf - include/md_driver.h platform/linux/driver.c platform/linux/x11.c \
    platform/linux/internal.h platform/linux/build.sh "$here/fixture.c" "$here/adapter.py" \
    "$here/session.sh" "$here/run.py" | docker exec -i "$c" tar xf -
docker exec "$c" sh -ec '
    sh platform/linux/build.sh
    cc -O2 experiments/linux-latest-benchmark/fixture.c $(pkg-config --cflags --libs gtk+-3.0) -o fixture
'
if [ "${LINUX_SUITE:-}" = 1 ]; then
    . local/linux/sessions.sh
    exit
fi
for round in 1 2 3; do
    for b in x11 wayland; do
        docker exec -e GDK_BACKEND="$b" "$c" xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' \
            dbus-run-session -- sh "$here/session.sh"
        docker cp "$c:/work/$b.jsonl" "$out/$b-$round.jsonl"
        if [ "$b" = x11 ]; then docker cp "$c:/tmp/fixture.png" "$out/fixture.png"; fi
    done
done
python3 "$here/summary.py" "$out"

# The instrumented session is never used for timings.
docker cp "$here/trace.c" "$c:/work/trace.c"
docker exec "$c" sh -ec '
    cc -Wall -Wextra -Werror -shared -fPIC -Iinclude -Iplatform/linux trace.c \
        -o trace.so -Wl,--no-as-needed $(pkg-config --cflags --libs gio-2.0) -ldl
'
for b in x11 wayland; do
    docker exec -e TRACE_EVENTS=1 -e GDK_BACKEND="$b" "$c" xvfb-run -a \
        -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh "$here/session.sh" \
        2>"$tmp/trace.log" || { cat "$tmp/trace.log" >&2; exit 1; }
    python3 "$here/diagnose.py" <"$tmp/trace.log" >"$out/$b-events.csv"
done
