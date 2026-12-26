#!/bin/sh
# Run with a disposable filesystem, X server and session bus. Never mount the desktop.
set -eu
cd "$(dirname "$0")/../.."
container=$(docker run -d --rm debian:bookworm-slim tail -f /dev/null)
trap 'docker stop -t 1 "$container" >/dev/null' EXIT
docker exec "$container" sh -ec '
    apt-get update
    apt-get install -y --no-install-recommends build-essential pkg-config libgtk-3-dev \
        libatspi2.0-dev libxcb-composite0-dev libxcb-res0-dev libxcb-keysyms1-dev \
        libjson-glib-dev dbus-x11 at-spi2-core xvfb xauth weston
    mkdir -p /work/platform/linux
'
tar -cf - include/md_driver.h platform/linux/*.c platform/linux/internal.h \
    platform/linux/build.sh platform/linux/run.sh |
    docker exec -i "$container" tar -C /work -xf -
docker exec -w /work/platform/linux -e CFLAGS="${CFLAGS:--O2}" \
    -e UBSAN_OPTIONS=halt_on_error=1 "$container" sh run.sh
