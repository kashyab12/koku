set -eu
docker exec "$1" sh -ec '
apt-get update
apt-get install -y --no-install-recommends build-essential pkg-config libatspi2.0-dev libxcb-composite0-dev libxcb-res0-dev libxcb-keysyms1-dev libjson-glib-dev dbus-x11 at-spi2-core xvfb xauth libxtst6 openbox pluma scrot fonts-dejavu-core
'
docker network disconnect bridge "$1"
