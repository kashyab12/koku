#!/bin/sh
# From the repository root. Nothing from the desktop is mounted.
set -eu
here=local/desktop-matrix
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
curl -qfsSL https://vscode.download.prss.microsoft.com/dbazure/download/stable/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/code-stable-arm64-1797642897.tar.gz -o "$tmp/code.gz"
container=$(docker run -d --rm --platform linux/arm64 -w /work \
    debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null)
docker exec "$container" sh -ec '
    apt-get update
    apt-get -o Dpkg::Options::=--force-unsafe-io install -y --no-install-recommends build-essential pkg-config libatspi2.0-dev \
        libxcb-composite0-dev libxcb-res0-dev libxcb-keysyms1-dev libjson-glib-dev dbus-x11 \
        at-spi2-core xvfb xauth libxtst6 openbox firefox-esr libnss3 libasound2 libgbm1 libxss1 libgtk-3-0 libatk-bridge2.0-0 python3-pil fonts-dejavu-core x11-utils cpio busybox-static qemu-system-arm linux-image-cloud-arm64 python3-gi gir1.2-atspi-2.0 scrot
' >&2
docker network disconnect bridge "$container"
docker cp "$tmp/smoke.py" "$container:/work/"
docker cp "$tmp/code.gz" "$container:/work/"
docker cp "$tmp/cua.gz" "$container:/work/"
COPYFILE_DISABLE=1 tar -cf "$tmp/source.tar" include/md_driver.h include/md_exact.h platform/linux/driver.c \
    platform/linux/x11.c platform/linux/internal.h platform/linux/build.sh engine/build.sh \
    engine/bridge.c engine/bridge.h engine/worker.cpp engine/client.py local/conformance/suite.py local/app-holdout/holdout.py local/chromium-matrix/matrix.py "$here/tasks.py" "$here/session.sh" "$here/init.sh" "$here/trials.sh"
docker exec -i "$container" tar xf - < "$tmp/source.tar"
docker exec -e DIAGNOSTIC="${DIAGNOSTIC:-0}" "$container" sh "$here/session.sh"
