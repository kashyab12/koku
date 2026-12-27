#!/bin/sh
# Run from the driver root with a new output directory.
set -eu
out=${1:?choose a new directory}
mkdir "$out"
tmp=$(mktemp -d)
container=
cleanup() {
    if [ -n "$container" ]; then docker rm -f "$container" >/dev/null || true; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
test "$(docker info --format '{{.Architecture}}')" = aarch64
version=0.86.1-nightly.20261225.51723782266
commit=6d0ed90e7ed372a47125dd87e5144eb5b814a46c
source=https://raw.githubusercontent.com/trycua/cua/$commit/scripts/ci/cua-driver-live-smoke
release=https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v$version
for file in smoke.py fixture_gtk3.py; do
    curl -qfsSL "$source/$file" -o "$tmp/$file"
done
curl -qfsSL "$release/cua-driver-rs-$version-linux-arm64-binary.tar.gz" -o "$tmp/cua.gz"
container=$(docker run -d --rm --platform linux/arm64 -w /work \
    debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null)
docker exec "$container" sh -ec '
    echo force-unsafe-io > /etc/dpkg/dpkg.cfg.d/disposable
    apt-get update
    apt-get install -y --no-install-recommends build-essential pkg-config libatspi2.0-dev \
        libxcb-composite0-dev libxcb-res0-dev libxcb-keysyms1-dev libjson-glib-dev dbus-x11 \
        at-spi2-core xvfb xauth libxtst6 openbox libgtk-3-dev weston python3-pil python3-gi gir1.2-gtk-3.0
' >&2
docker network disconnect bridge "$container"
docker cp "$tmp/." "$container:/work/"
git show bbc4f63da9436ee5bcc4afcead56aa49c8d2fb52:platform/linux/driver.c > "$tmp/original.c"
docker cp "$tmp/original.c" "$container:/work/"
COPYFILE_DISABLE=1 tar cf "$tmp/src.tar" include/md_driver.h include/md_exact.h platform/linux/*.c platform/linux/internal.h \
    platform/linux/build.sh platform/linux/run.sh engine/build.sh engine/worker.cpp engine/bridge.c \
    engine/bridge.h engine/client.py experiments/linux-latest-benchmark/session.sh \
    local/linux-cpp/fixture.c local/linux-cpp/build.sh local/linux-cpp/bench.py \
    local/conformance/suite.py local/conformance/session.sh local/conformance/compare.py \
    local/gtk-cpu/session.sh local/gtk-cpu/extend.py local/gtk-cpu/paired.sh local/gtk-cpu/paired.py
docker exec -i "$container" tar xf - < "$tmp/src.tar"
docker exec "$container" timeout 600 sh local/gtk-cpu/session.sh
docker cp "$container:/work/results/." "$out/"
python3 -B local/gtk-cpu/summary.py "$out"
