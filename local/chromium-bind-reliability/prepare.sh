set -eu
mkdir "$S/build"
cd "$S/build"
container=$(docker run -d --rm --platform linux/arm64 -w /work \
    debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null)
echo "$container" > owned
docker exec "$container" sh -ec '
    apt-get update
    apt-get -o Dpkg::Options::=--force-unsafe-io install -y --no-install-recommends build-essential pkg-config libatspi2.0-dev \
        libxcb-composite0-dev libxcb-res0-dev libxcb-keysyms1-dev libjson-glib-dev dbus-x11 \
        at-spi2-core xvfb xauth libxtst6 openbox chromium chromium-sandbox libnss3 libasound2 libgbm1 libxss1 libgtk-3-0 libatk-bridge2.0-0 python3-pil fonts-dejavu-core x11-utils cpio busybox-static qemu-system-arm linux-image-cloud-arm64 python3-gi gir1.2-atspi-2.0 scrot
' >&2
docker network disconnect bridge "$container"
