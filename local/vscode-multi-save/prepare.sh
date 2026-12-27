set -eu
test ! -e builder
curl -qfsSL https://vscode.download.prss.microsoft.com/dbazure/download/stable/5333c1dd678257d8b3d71cbd683e0923ad2d3d0d/code-stable-arm64-1797642897.tar.gz -o code.gz
docker run -d --rm --platform linux/arm64 -w /work debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null >builder
id=$(cat builder)
docker exec "$id" sh -ec 'apt-get update && apt-get install -y --no-install-recommends dbus-x11 at-spi2-core xvfb xauth libxtst6 openbox libnss3 libasound2 libgbm1 libxss1 libgtk-3-0 libatk-bridge2.0-0 python3-pil fonts-dejavu-core x11-utils cpio busybox-static qemu-system-arm linux-image-cloud-arm64 python3-gi gir1.2-atspi-2.0 scrot'
docker network disconnect bridge "$id"
docker cp code.gz "$id:/work/"
docker exec "$id" sh -ec 'test "$(ls /sys/class/net)" = lo
echo "29b3a13fb1e730602330c96406a97a3afb57f95c9ec5d20e9fb59acd4b639404  code.gz" | sha256sum -c
tar xzf code.gz
dpkg-query -W linux-image-cloud-arm64 qemu-system-arm'
