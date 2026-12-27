#!/bin/sh
# From the repository root. Nothing from the desktop is mounted.
set -eu
umask 022
here=local/office-matrix
case ${1:-all} in
    all) java="jedit libatk-wrapper-java-jni default-jdk-headless default-jre" ;;
    writer) java= ;;
    *) exit 2 ;;
esac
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
docker exec -e JAVA_PACKAGES="$java" "$container" sh -ec '
    apt-get update
    apt-get install -y --no-install-recommends build-essential pkg-config libatspi2.0-dev \
        libxcb-composite0-dev libxcb-res0-dev libxcb-keysyms1-dev libjson-glib-dev dbus-x11 \
        at-spi2-core xvfb xauth libxtst6 openbox \
        libreoffice-writer libreoffice-gtk3 $JAVA_PACKAGES fonts-dejavu-core \
        x11-utils python3-gi gir1.2-atspi-2.0 scrot
' >&2
docker network disconnect bridge "$container"
docker cp "$tmp/smoke.py" "$container:/work/"
docker cp "$tmp/cua.gz" "$container:/work/"
COPYFILE_DISABLE=1 tar -cf "$tmp/source.tar" include/md_driver.h include/md_exact.h platform/linux/driver.c \
    platform/linux/x11.c platform/linux/internal.h platform/linux/build.sh engine/build.sh \
    engine/bridge.c engine/bridge.h engine/worker.cpp engine/client.py local/conformance/suite.py \
    local/app-holdout/holdout.py "$here/close.c" "$here/Notes.java" "$here/office.py" "$here/session.sh"
docker exec -i "$container" tar xf - < "$tmp/source.tar"
docker exec "$container" sh "$here/session.sh" "${1:-all}"
if test -n "${OFFICE_PROOFS:-}"; then
    mkdir "$OFFICE_PROOFS"
    docker cp "$container:/work/proofs/." "$OFFICE_PROOFS/"
fi
