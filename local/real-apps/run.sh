#!/bin/sh
# From the repository root. Nothing from the desktop is mounted.
set -eu
here=local/real-apps
tmp=$(mktemp -d "${TMPDIR:-/tmp}/cu-smoke.XXXXXXXX")
container=
cleanup() {
    if [ -n "$container" ]; then docker rm -f "$container" >/dev/null || true; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
version=0.86.1-nightly.20261225.51723782266
commit=6d0ed90e7ed372a47125dd87e5144eb5b814a46c
source=https://raw.githubusercontent.com/trycua/cua/$commit/scripts/ci/cua-driver-live-smoke
release=https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v$version
curl -qfsSL "$source/smoke.py" -o "$tmp/smoke.py"
curl -qfsSL "$release/cua-driver-rs-$version-linux-arm64-binary.tar.gz" -o "$tmp/cua.gz"
container=$(docker run -d --rm --platform linux/arm64 -w /work \
    debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null)
docker exec "$container" sh -ec '
    apt-get update
    apt-get install -y --no-install-recommends build-essential pkg-config libatspi2.0-dev \
        libxcb-composite0-dev libxcb-res0-dev libxcb-keysyms1-dev libjson-glib-dev dbus-x11 \
        at-spi2-core xvfb xauth libxtst6 openbox mousepad galculator python3-gi gir1.2-atspi-2.0 scrot
' >&2
docker network disconnect bridge "$container"
docker cp "$tmp/." "$container:/work/"
COPYFILE_DISABLE=1 tar -cf "$tmp/source.tar" include/md_driver.h include/md_exact.h platform/linux/driver.c \
    platform/linux/x11.c platform/linux/internal.h platform/linux/build.sh engine/build.sh \
    engine/bridge.c engine/bridge.h engine/worker.cpp engine/client.py local/conformance/suite.py "$here/flows.py" "$here/paired.py" "$here/session.sh"
docker exec -i "$container" tar xf - < "$tmp/source.tar"
if [ "${1:-}" = --paired ]; then
    git archive --prefix=reference/ f9ba8a76639e4ddc5efb17778b07a8a7b840b18c \
        include/md_driver.h platform/linux/driver.c platform/linux/x11.c \
        platform/linux/internal.h platform/linux/build.sh "$here/flows.py" > "$tmp/reference.tar"
    docker exec -i "$container" tar xf - < "$tmp/reference.tar"
fi
docker exec "$container" sh "$here/session.sh" "$@"
